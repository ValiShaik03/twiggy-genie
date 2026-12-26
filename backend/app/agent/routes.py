import asyncio
import re
import time
from psycopg.types.json import Jsonb
from fastapi import APIRouter, Depends, HTTPException
from ..security import bearer, get_current_user
from .models import ChatRequest, ChatResponse
from .store import locked_user,reserve,finish
from .graph import run_turn
from .mcp_client import connect_mcp
from .llm import GroqModel

router=APIRouter(prefix="/api",tags=["Genie"])

def sanitize(text,user):
    # Never pass known profile address, email, or obvious credential/address strings.
    for value in (user.get("address"),user.get("email")):
        if value: text=re.sub(re.escape(value),"[private]",text,flags=re.IGNORECASE)
    text=re.sub(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b","[private]",text)
    text=re.sub(r"\b(?:gsk_|sk-)[A-Za-z0-9_-]+","[private]",text)
    text=re.sub(r"(?i)\b(?:address|deliver to|delivery location|my location)\b.*","[private]",text)
    return text

@router.post("/chat",response_model=ChatResponse)
async def chat(data:ChatRequest,user=Depends(get_current_user),credentials=Depends(bearer)):
    start=time.monotonic()
    uid=user["id"]
    async with locked_user(uid) as conn:
        cid,memory,cached=await reserve(conn,uid,data)
        if cached is not None: return ChatResponse.model_validate(cached)
        try:
            profile=await (await conn.execute("SELECT profile_version,allergens FROM twiggy.users WHERE id=%s",(uid,))).fetchone()
            version=profile["profile_version"]
            async with asyncio.timeout(100):
                async with connect_mcp(credentials.credentials) as gateway:
                    state=await run_turn(data.message,sanitize(data.message,user),memory,version,gateway,GroqModel(),profile_allergens=profile["allergens"])
            pending=state["memory"].get("pending")
            result=ChatResponse(conversation_id=cid,request_id=data.request_id,
                assistant_message=state["response"],cart=state.get("cart"),order=state.get("order"),
                pending_confirmation=pending["stage"] if pending else "none",
                preview=pending["preview"] if pending else None,
                tool_trace=state["trace"],latency_ms=round((time.monotonic()-start)*1000),usage=state["usage"])
            await finish(conn,uid,data.request_id,cid,state["memory"],result.model_dump(mode="json"))
            return result
        except Exception:
            # Outcome may be uncertain after a network failure. Reservation remains
            # durable and prevents automatic replay; discard any stale approval.
            memory.pop("pending",None)
            await conn.execute("UPDATE twiggy.chat_conversations SET state=%s WHERE id=%s AND user_id=%s",
                               (Jsonb(memory),cid,uid))
            raise HTTPException(503,"Chat unavailable; request outcome may be uncertain. Inspect cart/orders before a new operation.") from None
