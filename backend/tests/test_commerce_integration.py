"""Opt in with RUN_DB_TESTS=1. Uses real official catalogue, never alters it."""
import os
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from math import ceil
from uuid import uuid4

import pytest

pytestmark = pytest.mark.skipif(os.getenv("RUN_DB_TESTS")!="1",reason="Development database required")


def test_commerce_lifecycle_and_guardrails():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.database import connect

    client=TestClient(app)
    user_ids=[]
    base={"city":"Hyderabad","diet":"veg","allergens":["peanut"],"budget":5000}

    def user(**changes):
        reply=client.post("/api/eval/token",json=base | changes)
        assert reply.status_code==200,reply.text
        h={"Authorization":"Bearer "+reply.json()["token"]}
        profile=client.get("/api/profile",headers=h)
        assert profile.status_code==200,profile.text
        user_ids.append(profile.json()["id"])
        return h

    def call(method,path,h,body=None,expected=200):
        kwargs={"headers":h}
        if body is not None: kwargs["json"]=body
        resp=client.request(method,"/api"+path,**kwargs)
        assert resp.status_code==expected,(method,path,resp.status_code,resp.text)
        return resp.json()

    def candidate(where):
        # All where clauses below are fixed test expressions, never user input.
        with connect() as c:
            row=c.execute(
                """SELECT d.id,d.price,r.id AS restaurant_id,r.city,r.cuisine
                   FROM twiggy.dishes d JOIN twiggy.restaurants r ON d.restaurant_id=r.id
                   WHERE r.city='Hyderabad' AND """+where+" ORDER BY d.id LIMIT 1"
            ).fetchone()
            assert row,where
            return row

    def preview(h):
        return call("POST","/orders/preview",h)["confirmation_id"]

    try:
        a=user(); b=user()
        assert client.get("/api/orders").status_code==401
        assert client.get("/api/orders",headers={"Authorization":"Bearer invalid"}).status_code==401
        assert call("GET","/orders",a)==[]
        assert call("GET","/orders",b)==[]
        veg=candidate("r.is_open AND d.veg_type='veg' AND NOT ('peanut'=ANY(d.allergens)) AND d.price<1000")
        forbidden=candidate("r.is_open AND d.veg_type='nonveg'")
        egg=candidate("r.is_open AND d.veg_type='egg' AND NOT ('peanut'=ANY(d.allergens))")
        peanut=candidate("r.is_open AND d.veg_type='veg' AND 'peanut'=ANY(d.allergens)")
        non_jain=candidate("r.is_open AND d.veg_type='veg' AND NOT d.jain_friendly")
        jain_safe=candidate("r.is_open AND d.veg_type='veg' AND d.jain_friendly AND NOT ('peanut'=ANY(d.allergens))")
        # Closed restaurant may belong to another city; use an exact real record.
        with connect() as c:
            closed=c.execute("""SELECT d.id,r.id AS restaurant_id,r.city FROM twiggy.dishes d
                    JOIN twiggy.restaurants r ON r.id=d.restaurant_id WHERE NOT r.is_open LIMIT 1""").fetchone()

        search=call("GET","/restaurants?max_price=500&min_rating=3&max_spice=3&max_eta_minutes=120&page_size=5&sort=price",a)
        assert len(search["results"])<=5
        for restaurant in search["results"]:
            assert restaurant["city"]=="Hyderabad" and restaurant["is_open"]
            assert Decimal(restaurant["rating"])>=3
            for dish in restaurant["sample_dishes"]:
                assert Decimal(dish["price"])<=500 and dish["spice_level"]<=3
                assert dish["veg_type"]=="veg" and "peanut" not in dish["allergens"]
                assert dish["eta_minutes"]<=120 and dish["eta_estimated"]
        assert call("GET","/restaurants?city=Mumbai",a,expected=422)
        menu=call("GET",f'/restaurants/{veg["restaurant_id"]}/menu',a)
        assert any(x["dish_id"]==veg["id"] for x in menu["dishes"]) or menu["total"]>20
        assert all(x["veg_type"]=="veg" and "peanut" not in x["allergens"] for x in menu["dishes"])

        for row in (forbidden,egg,peanut):
            call("POST","/cart/items",a,{"dish_id":row["id"]},409)
        call("POST","/cart/items",a,{"dish_id":"D9999"},404)
        call("POST","/cart/items",a,{"dish_id":veg["id"],"quantity":0},422)
        closed_user=user(city=closed["city"],diet="nonveg",allergens=[])
        call("POST","/cart/items",closed_user,{"dish_id":closed["id"]},409)
        assert call("GET",f'/restaurants/{closed["restaurant_id"]}/menu',closed_user)["total"]==0
        j=user(diet="jain")
        call("POST","/cart/items",j,{"dish_id":non_jain["id"]},409)
        assert call("POST","/cart/items",j,{"dish_id":jain_safe["id"]})["items"]
        e=user(diet="eggetarian")
        assert call("POST","/cart/items",e,{"dish_id":egg["id"]})["items"]
        call("POST","/cart/items",e,{"dish_id":forbidden["id"]},409)
        u=user(allergens=["unverifiable-allergen"])
        call("POST","/cart/items",u,{"dish_id":veg["id"]},409)
        assert call("GET","/restaurants",u)["total"]==0

        call("PUT","/cart/budget",a,{"budget_limit":1})
        call("POST","/cart/items",a,{"dish_id":veg["id"]},409)
        assert not call("GET","/cart",a)["items"]
        call("PUT","/cart/budget",a,{"budget_limit":5000})
        cart=call("POST","/cart/items",a,{"dish_id":veg["id"]})
        assert Decimal(cart["total"])==veg["price"]
        assert not call("GET","/cart",b)["items"]
        call("PUT",f'/cart/items/{veg["id"]}',b,{"quantity":2},404)
        revision=cart["revision"]; first=preview(a)
        call("POST","/orders/place",a,{},422)
        call("POST","/orders/place",b,{"confirmation_id":first},404)
        cart=call("PUT",f'/cart/items/{veg["id"]}',a,{"quantity":2})
        assert cart["revision"]>revision and Decimal(cart["total"])==veg["price"]*2
        call("POST","/orders/place",a,{"confirmation_id":first},409)
        call("DELETE",f'/cart/items/{veg["id"]}',a)
        assert not call("GET","/cart",a)["items"]
        call("POST","/orders/preview",a,expected=409)
        call("POST","/cart/items",a,{"dish_id":veg["id"]})
        expired=preview(a)
        with connect() as c:
            c.execute("""UPDATE twiggy.order_confirmations SET created_at=clock_timestamp()-interval '10 minutes',
                        expires_at=clock_timestamp()-interval '1 second' WHERE id=%s AND user_id=%s""",
                      (expired,user_ids[0]))
        call("POST","/orders/place",a,{"confirmation_id":expired},409)

        old=preview(a)
        changed=base | {"address":"Temporary test address","delivery_lat":17.385,"delivery_lng":78.4867}
        assert call("PUT","/profile",a,changed)["delivery_lat"]==17.385
        call("POST","/orders/place",a,{"confirmation_id":old},409)
        assert call("GET","/cart",a)["eta_origin"]=="delivery_coordinates"
        # High-value checkout must have a separate confirmation step.
        quantity=ceil(Decimal(2001)/veg["price"])
        cart=call("PUT",f'/cart/items/{veg["id"]}',a,{"quantity":quantity})
        assert Decimal(cart["total"])>2000
        high=call("POST","/orders/preview",a)
        assert high["requires_additional_confirmation"]
        hid=high["confirmation_id"]
        call("POST","/orders/place",a,{"confirmation_id":hid},409)
        call("POST","/orders/confirm-high-value",a,{"confirmation_id":hid,"confirmed":False},422)
        call("POST","/orders/confirm-high-value",b,{"confirmation_id":hid,"confirmed":True},404)
        call("POST","/orders/confirm-high-value",a,{"confirmation_id":hid,"confirmed":True})
        # Two concurrent requests for one confirmation: exactly one order.
        def checkout(_):
            return client.post("/api/orders/place",headers=a,json={"confirmation_id":hid})
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses=list(pool.map(checkout,range(2)))
        assert sorted(r.status_code for r in responses)==[201,409],[r.text for r in responses]
        order=next(r.json() for r in responses if r.status_code==201)
        oid=order["order_id"]
        assert order["status"]=="PLACED" and Decimal(order["total"])==Decimal(cart["total"])
        assert Decimal(order["items"][0]["unit_price"])==veg["price"]
        assert not call("GET","/cart",a)["items"]
        call("POST","/orders/place",a,{"confirmation_id":hid},409)
        call("GET",f"/orders/{oid}",b,expected=404)
        call("POST",f"/orders/{oid}/cancel",b,expected=404)

        # Advance ONLY this test-created order's timestamp; don't sleep for minutes.
        for seconds,status in [(35,"ACCEPTED"),(65,"PREPARING"),(125,"OUT_FOR_DELIVERY"),(185,"DELIVERED")]:
            with connect() as c:
                c.execute("UPDATE twiggy.orders SET placed_at=clock_timestamp()-%s*interval '1 second' WHERE id=%s AND user_id=%s",
                          (seconds,oid,user_ids[0]))
            history=call("GET","/orders",a)
            assert len(history)==1 and history[0]["order_id"]==oid
            assert history[0]["status"]==status
            assert history[0]["items"]==order["items"]
            assert call("GET",f"/orders/{oid}",a)["status"]==status
            if status=="PREPARING":
                call("POST",f"/orders/{oid}/cancel",a,expected=409)
        call("POST","/cart/items",a,{"dish_id":veg["id"]})
        normal=preview(a)
        order2=call("POST","/orders/place",a,{"confirmation_id":normal},201)
        second=order2["order_id"]
        assert call("POST",f"/orders/{second}/cancel",a)["status"]=="CANCELLED"
        assert call("GET",f"/orders/{second}",a)["status"]=="CANCELLED"
        history_reply=client.get("/api/orders",headers=a)
        assert history_reply.status_code==200
        assert history_reply.headers["cache-control"]=="private, no-store"
        history=history_reply.json()
        assert [o["order_id"] for o in history]==[second,oid]
        assert [o["status"] for o in history]==["CANCELLED","DELIVERED"]
        assert call("GET","/orders",b)==[]

        with connect() as c:
            assert c.execute("SELECT count(*) AS n FROM twiggy.orders WHERE confirmation_id=%s",(hid,)).fetchone()["n"]==1
            assert c.execute("SELECT count(*) AS n FROM twiggy.restaurants").fetchone()["n"]==120
            assert c.execute("SELECT count(*) AS n FROM twiggy.dishes").fetchone()["n"]==3000
            assert c.execute("""SELECT count(*) AS n FROM twiggy.dishes d LEFT JOIN twiggy.restaurants r
                              ON r.id=d.restaurant_id WHERE r.id IS NULL""").fetchone()["n"]==0
    finally:
        with connect() as c:
            for uid in user_ids:
                # Cascades remove ONLY these freshly generated test users' commerce records.
                c.execute("DELETE FROM twiggy.users WHERE id=%s AND is_eval_user",(uid,))
