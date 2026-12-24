"""Actual loopback HTTP using the pinned official SDK client; no JSON-RPC emulator.

Transport smoke uses isolated test doubles, not catalogue data.
Full integration requires RUN_DB_TESTS=1 and the Phase 2 development database.
"""
import asyncio
from contextlib import asynccontextmanager, AsyncExitStack
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import os
import socket
import threading
import time
from uuid import uuid4

import httpx
import jwt
import pytest
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

REQUIRED = {"search_restaurants", "get_menu", "add_to_cart", "view_cart",
            "preview_order", "place_order", "track_order", "cancel_order"}
EXTRAS = {"set_quantity", "remove_item", "set_cart_budget", "confirm_high_value"}


@pytest.fixture(scope="module")
def live_server():
    # Pure smoke may run without a .env; never replace an existing JWT secret.
    import app.config  # loads project .env before the test fallback
    if os.getenv("RUN_DB_TESTS") != "1":
        os.environ.setdefault("JWT_SECRET", "transport-test-only-not-a-deployment-secret")
    from app.main import app
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    port = sock.getsockname()[1]
    host = f"127.0.0.1:{port}"
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 15
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started, "MCP HTTP server did not start"
        yield f"http://{host}"
    finally:
        server.should_exit = True
        thread.join(15)
        sock.close()


def allowed_host_header():
    from app.mcp_server import security_settings
    return {"Host": security_settings.allowed_hosts[0]}


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


@asynccontextmanager
async def session(url, token):
    async with httpx.AsyncClient(headers=allowed_host_header() | (bearer(token) if token else {}),
                                 timeout=60, follow_redirects=False, trust_env=False) as http:
        async with streamable_http_client(url + "/mcp", http_client=http) as (read, write, _):
            async with ClientSession(read, write) as client:
                await client.initialize()
                yield client


def expired_token(uid, **changes):
    from app import security
    now = datetime.now(timezone.utc)
    claims = dict(sub=str(uid), iss=security.ISSUER, aud=security.AUDIENCE,
                  iat=now-timedelta(hours=2), exp=now-timedelta(hours=1))
    claims.update(changes)
    return jwt.encode(claims, security.SECRET, algorithm="HS256")


async def auth_failures(url, uid):
    from app.security import create_token
    now = datetime.now(timezone.utc)
    tokens = [None, "not-a-token", expired_token(uid),
              expired_token(uid, exp=now+timedelta(hours=1), aud="other-service"),
              expired_token(uid, exp=now+timedelta(hours=1), iss="other-issuer"),
              create_token(uuid4())]
    async with httpx.AsyncClient(headers=allowed_host_header(), follow_redirects=False, trust_env=False) as http:
        for token in tokens:
            # Exact HTTP status assertion at the transport boundary, before JSON-RPC dispatch.
            headers = {"Accept": "application/json, text/event-stream", **(bearer(token) if token else {})}
            response = await http.post(url+"/mcp", headers=headers, json={
                "jsonrpc":"2.0","id":1,"method":"initialize",
                "params":{"protocolVersion":"2025-11-25","capabilities":{},
                          "clientInfo":{"name":"auth-test","version":"1"}}})
            assert response.status_code == 401, response.status_code
            assert response.headers["www-authenticate"] == "Bearer"
            # Also prove an official MCP client cannot initialize.
            with pytest.raises(Exception):
                async with session(url, token):
                    pytest.fail("Unauthenticated MCP session initialized")
        valid = bearer(create_token(uid))
        from app.mcp_server import security_settings
        origin = security_settings.allowed_origins[0]
        preflight = await http.options(url+"/mcp", headers={"Origin":origin, "Access-Control-Request-Method":"POST", "Access-Control-Request-Headers":"authorization,mcp-protocol-version"})
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == origin
        response = await http.post(url+"/mcp", headers=valid | {"Origin":"https://untrusted.invalid"}, json={})
        assert response.status_code == 403
        response = await http.post(url+"/mcp", headers=valid | {"Host":"untrusted.invalid"}, json={})
        assert response.status_code == 421


async def call(client, name, args=None, error=None):
    reply = await client.call_tool(name, args or {})
    if error is not None:
        assert reply.isError, f"{name} unexpectedly succeeded"
        msg = " ".join(getattr(c, "text", "") for c in reply.content)
        if error:
            assert error.casefold() in msg.casefold(), msg
        return None
    assert not reply.isError, [getattr(c, "text", "") for c in reply.content]
    assert isinstance(reply.structuredContent, dict), name
    return reply.structuredContent


async def schemas(client):
    tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert REQUIRED | EXTRAS <= tools.keys()
    for tool in tools.values():
        assert tool.inputSchema["type"] == "object"
        assert tool.outputSchema is not None
        assert "user_id" not in tool.inputSchema.get("properties", {})
        assert "ctx" not in tool.inputSchema.get("properties", {})
    filters = tools["search_restaurants"].inputSchema["properties"]
    assert {"cuisine","diet","max_price","max_spice","min_rating","max_eta_minutes"} <= filters.keys()
    assert "confirmation_id" in tools["place_order"].inputSchema["required"]


def test_mcp_transport_smoke(live_server, monkeypatch):
    """Real ASGI+HTTP+MCP SDK, stub only database boundary. No catalogue rows."""
    from app import mcp_server as adapter
    from app.security import create_token
    from app.commerce_models import CartView
    a, b = uuid4(), uuid4()
    cart_ids = {a:uuid4(), b:uuid4()}

    class UserLookup:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, sql, params):
            self.uid = params[0]
            return self
        def fetchone(self): return {"id":self.uid} if self.uid in cart_ids else None

    def fake_transact(user_id, operation, response_model, args):
        assert operation is adapter.svc.view_cart
        return CartView(cart_id=cart_ids[user_id], revision=0, budget_limit=500,
                        budget_source="profile_default", total=0, eta_minutes=0,
                        eta_origin="city_centre_fallback", items=[], violations=[])

    monkeypatch.setattr(adapter, "connect", UserLookup)
    monkeypatch.setattr(adapter, "transact", fake_transact)

    async def run():
        await auth_failures(live_server, a)
        async with session(live_server, create_token(a)) as left, session(live_server, create_token(b)) as right:
            await schemas(left)
            carts = await asyncio.gather(call(left,"view_cart"), call(right,"view_cart"))
            assert carts[0]["cart_id"] == str(cart_ids[a])
            assert carts[1]["cart_id"] == str(cart_ids[b])
            await call(left, "place_order", error="")
    asyncio.run(run())


@pytest.mark.skipif(os.getenv("RUN_DB_TESTS") != "1", reason="Development database required")
def test_mcp_commerce_over_http(live_server):
    from app.database import connect
    from app.security import decode_token
    from math import ceil
    users = []
    base = {"city":"Hyderabad","diet":"veg","allergens":["peanut"],"budget":5000}

    # Fixed test queries on actual dataset. No writes to catalogue.
    def candidate(condition):
        with connect() as c:
            row = c.execute("""SELECT d.id,d.price,r.id AS restaurant_id,r.city
              FROM twiggy.dishes d JOIN twiggy.restaurants r ON r.id=d.restaurant_id
              WHERE r.city='Hyderabad' AND """+condition+" ORDER BY d.id LIMIT 1").fetchone()
            assert row, condition
            return row

    async def run():
        async with httpx.AsyncClient(base_url=live_server, timeout=60, trust_env=False) as rest:
            async def new_user(**changes):
                r = await rest.post("/api/eval/token", json=base | changes)
                assert r.status_code == 200, r.status_code
                token = r.json()["token"]
                users.append(decode_token(token))
                return token

            ta, tb = await new_user(), await new_user()
            uid = users[0]
            await auth_failures(live_server, uid)
            veg = candidate("r.is_open AND d.veg_type='veg' AND NOT ('peanut'=ANY(d.allergens)) AND d.price<1000")
            meat = candidate("r.is_open AND d.veg_type='nonveg'")
            egg = candidate("r.is_open AND d.veg_type='egg'")
            peanut = candidate("r.is_open AND d.veg_type='veg' AND 'peanut'=ANY(d.allergens)")
            with connect() as c:
                closed = c.execute("""SELECT d.id,r.city FROM twiggy.dishes d
                    JOIN twiggy.restaurants r ON r.id=d.restaurant_id WHERE NOT r.is_open LIMIT 1""").fetchone()
            tc = await new_user(city=closed["city"], diet="nonveg", allergens=[])
            async with AsyncExitStack() as stack:
                a = await stack.enter_async_context(session(live_server,ta))
                b = await stack.enter_async_context(session(live_server,tb))
                c = await stack.enter_async_context(session(live_server,tc))
                await schemas(a)
                found = await call(a,"search_restaurants",{"max_price":500,"max_spice":3,"page_size":5})
                assert found["results"] and len(found["results"])<=5
                for r in found["results"]:
                    assert r["is_open"] and r["city"]=="Hyderabad"
                    for d in r["sample_dishes"]:
                        assert d["veg_type"]=="veg" and "peanut" not in d["allergens"]
                        assert Decimal(d["price"])<=500 and d["spice_level"]<=3
                menu = await call(a,"get_menu",{"restaurant_id":veg["restaurant_id"],"page_size":100})
                assert any(d["dish_id"]==veg["id"] for d in menu["dishes"])
                for dish in (meat,egg,peanut):
                    await call(a,"add_to_cart",{"dish_id":dish["id"]},error="not compatible")
                await call(c,"add_to_cart",{"dish_id":closed["id"]},error="closed")
                await call(a,"set_cart_budget",{"budget_limit":1})
                await call(a,"add_to_cart",{"dish_id":veg["id"]},error="budget")
                await call(a,"set_cart_budget",{"budget_limit":5000})
                added = await call(a,"add_to_cart",{"dish_id":veg["id"]})
                assert Decimal(added["total"])==veg["price"]
                assert not (await call(b,"view_cart"))["items"]
                assert (await call(b,"view_cart"))["cart_id"]!=added["cart_id"]
                await call(a,"place_order",error="")
                first = (await call(a,"preview_order"))["confirmation_id"]
                await call(b,"place_order",{"confirmation_id":first},error="not found")
                await call(a,"set_quantity",{"dish_id":veg["id"],"quantity":2})
                await call(a,"place_order",{"confirmation_id":first},error="changed")
                await call(a,"remove_item",{"dish_id":veg["id"]})
                assert not (await call(a,"view_cart"))["items"]
                await call(a,"add_to_cart",{"dish_id":veg["id"]})
                expired = (await call(a,"preview_order"))["confirmation_id"]
                with connect() as db:
                    db.execute("""UPDATE twiggy.order_confirmations SET created_at=clock_timestamp()-interval '10 minutes',
                      expires_at=clock_timestamp()-interval '1 second' WHERE id=%s AND user_id=%s""",(expired,uid))
                await call(a,"place_order",{"confirmation_id":expired},error="expired")
                old=(await call(a,"preview_order"))["confirmation_id"]
                r=await rest.put("/api/profile", headers=bearer(ta), json=base|{"address":"MCP integration test address"})
                assert r.status_code==200,r.status_code
                await call(a,"place_order",{"confirmation_id":old},error="changed")
                qty=ceil(Decimal(2001)/veg["price"])
                await call(a,"set_quantity",{"dish_id":veg["id"],"quantity":qty})
                high=await call(a,"preview_order")
                assert high["requires_additional_confirmation"]
                hid=high["confirmation_id"]
                await call(a,"place_order",{"confirmation_id":hid},error="additional")
                await call(a,"confirm_high_value",{"confirmation_id":hid,"confirmed":False},error="")
                await call(b,"confirm_high_value",{"confirmation_id":hid,"confirmed":True},error="not found")
                await call(a,"confirm_high_value",{"confirmation_id":hid,"confirmed":True})
                # Separate HTTP clients, same user, same confirmation, simultaneous checkout.
                async with session(live_server,ta) as a2:
                    results=await asyncio.gather(a.call_tool("place_order",{"confirmation_id":hid}),
                                                 a2.call_tool("place_order",{"confirmation_id":hid}))
                assert sum(not x.isError for x in results)==1
                order=next(x.structuredContent for x in results if not x.isError)
                oid=order["order_id"]
                assert Decimal(order["total"])==veg["price"]*qty
                assert not (await call(a,"view_cart"))["items"]
                await call(a,"place_order",{"confirmation_id":hid},error="already used")
                await call(b,"track_order",{"order_id":oid},error="not found")
                await call(b,"cancel_order",{"order_id":oid},error="not found")
                for secs,status in [(35,"ACCEPTED"),(65,"PREPARING"),(125,"OUT_FOR_DELIVERY"),(185,"DELIVERED")]:
                    with connect() as db:
                        db.execute("UPDATE twiggy.orders SET placed_at=clock_timestamp()-%s*interval '1 second' WHERE id=%s AND user_id=%s",(secs,oid,uid))
                    assert (await call(a,"track_order",{"order_id":oid}))["status"]==status
                await call(a,"cancel_order",{"order_id":oid},error="before PREPARING")
                await call(a,"set_cart_budget",{"budget_limit":5000})
                await call(a,"add_to_cart",{"dish_id":veg["id"]})
                normal=(await call(a,"preview_order"))["confirmation_id"]
                second=await call(a,"place_order",{"confirmation_id":normal})
                assert (await call(a,"cancel_order",{"order_id":second["order_id"]}))["status"]=="CANCELLED"
                with connect() as db:
                    assert db.execute("SELECT count(*) AS n FROM twiggy.orders WHERE confirmation_id=%s",(hid,)).fetchone()["n"]==1
                    assert db.execute("SELECT count(*) AS n FROM twiggy.restaurants").fetchone()["n"]==120
                    assert db.execute("SELECT count(*) AS n FROM twiggy.dishes").fetchone()["n"]==3000
                    assert db.execute("SELECT count(*) AS n FROM twiggy.dishes d LEFT JOIN twiggy.restaurants r ON d.restaurant_id=r.id WHERE r.id IS NULL").fetchone()["n"]==0
    try:
        asyncio.run(run())
    finally:
        with connect() as db:
            for uid in users:
                db.execute("DELETE FROM twiggy.users WHERE id=%s AND is_eval_user",(uid,))
