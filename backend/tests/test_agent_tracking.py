"""Tracking shorthand regression tests: deterministic model/gateway fixtures."""
from uuid import uuid4

import pytest

from app.agent.mcp_client import ToolFailure
from test_agent import Fake, Model, turn


class TrackingFake(Fake):
    def __init__(self):
        super().__init__()
        self.order = {"order_id":str(uuid4()),"status":"DELIVERED",
                      "total":"456.00","eta_minutes":20}

    async def call(self,name,args):
        if name=="track_order" and args["order_id"]!=self.order["order_id"]:
            self.calls.append((name,args))
            raise ToolFailure("Order not found")
        return await super().call(name,args)


@pytest.mark.parametrize("template",[
    "Track {}", "track order {}", "Please track {}",
    "TRACK {}", "track order id: {}", "where is {}", "status of {}",
    "Can you track {}", "Could you track {}",
])
def test_tracking_id_with_or_without_order_keyword(template):
    g=TrackingFake(); oid=g.order["order_id"]
    result=turn(g,{},template.format(oid),model=Model("429"))
    assert result["order"]==g.order
    assert "DELIVERED" in result["response"] and "456.00" in result["response"]
    assert g.calls==[("view_cart",{}),("track_order",{"order_id":oid})]


@pytest.mark.parametrize("template",[
    "track {}", "track {}-extra", "track {} and {}",
])
def test_invalid_or_multiple_ids_never_fall_back_to_single_known_order(template):
    g=TrackingFake(); oid=g.order["order_id"]
    if template=="track {}":
        message=template.format(oid[:8])
    else:
        message=template.format(oid,str(uuid4()))
    result=turn(g,{"orders":[oid]},message)
    assert "full order ID" in result["response"]
    assert g.calls==[("view_cart",{})]


def test_unknown_tracking_order_preserves_server_denial():
    g=TrackingFake()
    result=turn(g,{},"track "+str(uuid4()))
    assert "not found" in result["response"]
    assert [name for name,_ in g.calls]==["view_cart","track_order","view_cart"]


def test_tracking_is_not_cancellation_or_approval():
    g=TrackingFake()
    result=turn(g,{},"track "+g.order["order_id"]+" and cancel order")
    assert "separately" in result["response"]
    assert g.calls==[("view_cart",{})]


def test_track_without_id_in_new_conversation_asks_for_id():
    g=TrackingFake()
    assert "full order ID" in turn(g,{},"track")["response"]
    assert g.calls==[("view_cart",{})]


def test_short_cancellation_id_cannot_cancel_cached_order():
    g=TrackingFake()
    result=turn(g,{"orders":[g.order["order_id"]]},"cancel order "+g.order["order_id"][:8])
    assert "full order ID" in result["response"]
    assert g.calls==[("view_cart",{})]
