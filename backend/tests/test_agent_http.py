"""Real chat REST -> official MCP HTTP -> development DB, fake model only."""
import asyncio
import os
from uuid import uuid4
import httpx
import pytest
from test_mcp_http import expired_token

@pytest.mark.skipif(os.getenv("RUN_DB_TESTS")!="1",reason="Apply migration 003 to development DB first")
def test_agent_chat_http(live_server,monkeypatch):
    from app.agent import routes
    from app.agent.llm import GroqModel
    from app.database import connect
    from app.security import decode_token
    from app.mcp_server import security_settings,mcp
    from urllib.parse import urlsplit
    monkeypatch.setenv("GENIE_MCP_URL",live_server+"/mcp")
    monkeypatch.setattr(security_settings,"allowed_hosts",security_settings.allowed_hosts+[urlsplit(live_server).netloc])
    monkeypatch.setattr(mcp.session_manager.security_settings,"allowed_hosts",security_settings.allowed_hosts)
    async def choose(self,messages,tools):
        return {"tool_calls":[{"id":"search","function":{"name":"search_restaurants",
            "arguments":'{"city":"Hyderabad","cuisine":"Biryani","max_price":"300","page_size":3}'}}]}, {"prompt_tokens":10,"completion_tokens":5}
    monkeypatch.setattr(GroqModel,"choose",choose)
    users=[]
    async def run():
        async with httpx.AsyncClient(base_url=live_server,timeout=120,trust_env=False) as rest:
            async def user():
                r=await rest.post("/api/eval/token",json={"city":"Hyderabad","diet":"veg","allergens":["peanut"],"budget":3000})
                assert r.status_code==200,r.text
                token=r.json()["token"]; users.append(decode_token(token));return token
            a,b=await user(),await user()
            async def send(token,message,cid=None,rid=None):
                return await rest.post("/api/chat",headers={"Authorization":"Bearer "+token},
                    json={"message":message,"conversation_id":cid,"request_id":rid or str(uuid4())})
            async def ok(token,message,cid=None,rid=None):
                r=await send(token,message,cid,rid); assert r.status_code==200,r.text;return r.json()
            assert (await send("invalid","cart")).status_code==401
            assert (await send(expired_token(users[0]),"cart")).status_code==401
            assert (await rest.post("/api/chat",json={"message":"cart","request_id":str(uuid4())})).status_code==401
            first=await ok(a,"find vegetarian biryani under ₹300")
            cid=first["conversation_id"]
            import re
            did=re.search(r"\bD\d{4}\b",first["assistant_message"])[0]
            rid=str(uuid4())
            added=await ok(a,"add "+did,cid,rid)
            assert added["cart"]["items"][0]["quantity"]==1
            assert await ok(a,"add "+did,cid,rid)==added
            assert (await send(a,"make it two",cid,rid)).status_code==409
            assert (await send(b,"cart",cid)).status_code==404
            other=await ok(b,"cart")
            assert not other["cart"]["items"]
            updated=await ok(a,"make it two",cid)
            assert updated["cart"]["items"][0]["quantity"]==2
            preview=await ok(a,"order this",cid)
            assert preview["pending_confirmation"]=="first" and preview["order"] is None
            assert (await ok(b,"yes",other["conversation_id"]))["order"] is None
            placed=await ok(a,"yes",cid)
            assert placed["order"]["status"]=="PLACED"
            assert (await ok(a,"where is my order",cid))["order"]["order_id"]==placed["order"]["order_id"]
            oid=placed["order"]["order_id"]
            # A fresh conversation needs no prior order memory.
            shorthand=await ok(a,"Track "+oid)
            assert shorthand["order"]["order_id"]==oid
            assert [t["name"] for t in shorthand["tool_trace"]]==["view_cart","track_order"]
            forbidden=await ok(b,"Track "+oid)
            assert forbidden["order"] is None
            assert "not found" in forbidden["assistant_message"].lower()
            assert any(t["name"]=="track_order" and not t["ok"] for t in forbidden["tool_trace"])

            assert not (await ok(a,"yes",cid))["order"]
    try: asyncio.run(run())
    finally:
        with connect() as db:
            for uid in users: db.execute("DELETE FROM twiggy.users WHERE id=%s AND is_eval_user",(uid,))

def test_agent_gateway_actual_http_smoke(live_server,monkeypatch):
    """New agent SDK adapter against actual HTTP; only DB boundary substituted."""
    from app import mcp_server as adapter
    from app.agent.mcp_client import connect_mcp
    from app.commerce_models import CartView
    from app.security import create_token
    from urllib.parse import urlsplit
    uid=uuid4(); cart_id=uuid4()
    monkeypatch.setenv("GENIE_MCP_URL",live_server+"/mcp")
    monkeypatch.setattr(adapter.security_settings,"allowed_hosts",adapter.security_settings.allowed_hosts+[urlsplit(live_server).netloc])
    monkeypatch.setattr(adapter.mcp.session_manager.security_settings,"allowed_hosts",adapter.security_settings.allowed_hosts)
    class UserLookup:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def execute(self,sql,params): self.uid=params[0];return self
        def fetchone(self): return {"id":uid} if self.uid==uid else None
    def fake_transact(user_id,operation,response_model,args):
        assert user_id==uid and operation is adapter.svc.view_cart
        return CartView(cart_id=cart_id,revision=0,budget_limit=500,budget_source="profile_default",
                        total=0,eta_minutes=0,eta_origin="city_centre_fallback",items=[],violations=[])
    monkeypatch.setattr(adapter,"connect",UserLookup)
    monkeypatch.setattr(adapter,"transact",fake_transact)
    async def run():
        async with connect_mcp(create_token(uid)) as gw:
            assert len(gw.tools)==12
            assert (await gw.call("view_cart",{}))["cart_id"]==str(cart_id)
    asyncio.run(run())
