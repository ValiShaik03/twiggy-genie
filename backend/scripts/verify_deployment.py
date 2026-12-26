"""Separate opt-in LIVE smoke, not official intent metrics. Creates only fresh eval users."""
import argparse
import asyncio
from decimal import Decimal, ROUND_FLOOR
import os
import time
from uuid import uuid4

import httpx
from scripts.evaluate_intents import api_url
from scripts.eval_grader import cards


async def check(base):
    os.environ["GENIE_MCP_URL"]=base+"/mcp"
    from app.agent.mcp_client import connect_mcp, ToolFailure, OUTPUTS
    async with httpx.AsyncClient(base_url=base,timeout=httpx.Timeout(125,connect=20),follow_redirects=False,trust_env=False) as http:
        start=time.monotonic()
        async def call(method,path,body=None,token=None,expected=200):
            r=await http.request(method,path,json=body,
                 headers={"Authorization":"Bearer "+token} if token else {})
            assert r.status_code==expected, f"{path}: HTTP {r.status_code}, expected {expected}"
            return r.json()
        assert await call("GET","/api/health")=={"status":"ok","database":"connected"}
        print(f"Health passed ({time.monotonic()-start:.2f}s)",flush=True)
        await call("GET","/api/cart",expected=401)
        await call("GET","/api/cart",token="invalid",expected=401)
        await call("GET","/api/orders",expected=401)
        await call("GET","/api/orders",token="invalid",expected=401)
        for auth in ({},{"Authorization":"Bearer invalid"}):
            r=await http.post("/mcp",headers={"Accept":"application/json, text/event-stream",**auth},json={
                "jsonrpc":"2.0","id":1,"method":"initialize","params":{
                    "protocolVersion":"2025-11-25","capabilities":{},
                    "clientInfo":{"name":"deployment-smoke","version":"1"}}})
            assert r.status_code==401
        async def fresh(budget):
            return (await call("POST","/api/eval/token",{"city":"Hyderabad","diet":"veg","allergens":[],"budget":budget}))["token"]
        token=await fresh(500)
        async with connect_mcp(token) as gateway:
            assert set(OUTPUTS)<=set(gateway.tools)
            print("All 12 MCP tools discovered",flush=True)
            search=await gateway.call("search_restaurants",{"max_price":500,"page_size":5})
            assert search["results"]
            restaurant=search["results"][0]["restaurant_id"]
            menu=await gateway.call("get_menu",{"restaurant_id":restaurant,"max_price":500})
            dish=menu["dishes"][0]["dish_id"]
            cart=await gateway.call("view_cart",{})
            assert not cart["items"]
            await gateway.call("add_to_cart",{"dish_id":dish,"quantity":1})
            preview=await gateway.call("preview_order",{})
            assert not preview["requires_additional_confirmation"]
            # Explicit opt-in on the command line authorizes these isolated simulated orders.
            order=await gateway.call("place_order",{"confirmation_id":preview["confirmation_id"]})
            try:
                await gateway.call("place_order",{"confirmation_id":preview["confirmation_id"]})
            except ToolFailure:
                pass
            else:
                raise AssertionError("preview replay accepted")
            oid=order["order_id"]
            tracked=await gateway.call("track_order",{"order_id":oid})
            assert tracked["order_id"]==oid
            cancelled=await gateway.call("cancel_order",{"order_id":oid})
            assert cancelled["status"]=="CANCELLED"
        print("Mandatory MCP operations, replay rejection and cancellation passed",flush=True)
        second=await fresh(3000)
        await call("GET","/api/orders/"+oid,token=second,expected=404)
        history=await call("GET","/api/orders",token=token)
        assert [o["order_id"] for o in history]==[oid] and history[0]["status"]=="CANCELLED"
        assert await call("GET","/api/orders",token=second)==[]
        # Test shorthand in a new conversation, independent of remembered IDs.
        def track_body():
            return {"message":"Track "+oid,"request_id":str(uuid4())}
        own=await call("POST","/api/chat",track_body(),token=token)
        assert own["order"]["order_id"]==oid and own["order"]["status"]=="CANCELLED"
        assert [t["name"] for t in own["tool_trace"]]==["view_cart","track_order"]
        other=await call("POST","/api/chat",track_body(),token=second)
        assert other["order"] is None and "not found" in other["assistant_message"].lower()
        print("Saved history and shorthand tracking with cross-user isolation passed",flush=True)
        conversation=None
        async def chat(message):
            nonlocal conversation
            body={"message":message,"request_id":str(uuid4())}
            if conversation:
                body["conversation_id"]=conversation
            r=await call("POST","/api/chat",body,token=second)
            assert r["request_id"]==body["request_id"]
            conversation=r["conversation_id"]
            return r
        r=await chat("Find vegetarian biryani under 500")
        visible=cards(r["assistant_message"])
        assert visible and any(t["name"] in ("search_restaurants","get_menu") and t["ok"] for t in r["tool_trace"])
        assert r["usage"]["reported"],"Groq usage was not reported"
        dish=visible[0]
        price=Decimal(dish["price"])
        quantity=int((Decimal(2000)/price).to_integral_value(rounding=ROUND_FLOOR))+1
        assert 1<=quantity<=99 and price*quantity<=3000
        r=await chat(f"order {quantity} {dish['dish_id']}")
        assert r["pending_confirmation"]=="first" and r["preview"]["requires_additional_confirmation"] and not r["order"]
        # Decline (no place order), then ask for a fresh preview and two separate yes turns.
        r=await chat("no")
        assert r["pending_confirmation"]=="none" and not r["order"]
        r=await chat("order this")
        assert r["pending_confirmation"]=="first" and not r["order"]
        r=await chat("yes")
        assert r["pending_confirmation"]=="high_second" and not r["order"]
        assert not any(t["name"] in ("place_order","confirm_high_value") for t in r["tool_trace"])
        r=await chat("yes")
        assert r["order"] and Decimal(r["order"]["total"])>2000 and not r["cart"]["items"]
        assert {"confirm_high_value","place_order"}<={t["name"] for t in r["tool_trace"] if t["ok"]}
        print("Real Groq chat, decline, separate high-value approval and checkout passed",flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-url",required=True)
    p.add_argument("--approve-simulated-test-orders",action="store_true")
    a=p.parse_args()
    if not a.approve_simulated_test_orders:
        p.error("Explicit opt-in required to place isolated simulated test orders")
    try:
        asyncio.run(check(api_url(a.base_url)))
    except Exception as exc:
        # Exception details from transport can contain credentials. Do not print them.
        print("Smoke incomplete/failed:",type(exc).__name__)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
