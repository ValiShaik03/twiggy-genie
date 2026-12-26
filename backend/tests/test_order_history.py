"""Deterministic service checks; real PostgreSQL coverage in commerce integration."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.commerce import list_orders


class ReadOnlyFixture:
    def __init__(self, user, orders, items):
        self.user, self.orders, self.items = user, orders, items
        self.calls = []

    def execute(self, query, params):
        query = " ".join(query.split())
        assert query.startswith("SELECT ")
        assert params[0] == self.user
        self.calls.append(query)
        if len(self.calls) == 1:
            assert "WHERE user_id=%s ORDER BY placed_at DESC,id DESC LIMIT 50" in query
            self.result = self.orders
        else:
            assert "WHERE o.user_id=%s AND i.order_id=ANY(%s)" in query
            assert params[1] == [o["id"] for o in self.orders]
            self.result = self.items
        return self

    def fetchall(self):
        return self.result


def test_history_empty_has_no_item_query():
    conn = ReadOnlyFixture(uuid4(), [], [])
    assert list_orders(conn, conn.user) == []
    assert len(conn.calls) == 1


def test_history_uses_bounded_scoped_queries_and_current_status_without_writes():
    now = datetime.now(timezone.utc)
    def order(status, seconds):
        return dict(id=uuid4(), status=status, total="228.00", eta_minutes=20,
                    placed_at=now-timedelta(seconds=seconds), cancelled_at=None,
                    history_now=now)
    orders = [order("CANCELLED", 12), order("PLACED", 190), order("DELIVERED", 200)]
    items = [dict(order_id=o["id"], dish_id="D0001", dish_name="Test", quantity=1,
                  unit_price="228.00", restaurant_id="R001", restaurant_name="Kitchen")
             for o in orders]
    conn = ReadOnlyFixture(uuid4(), orders, items)
    history = list_orders(conn, conn.user)
    assert len(conn.calls) == 2
    assert [h["order_id"] for h in history] == [o["id"] for o in orders]
    assert [h["status"] for h in history] == ["CANCELLED", "DELIVERED", "DELIVERED"]
    assert all(h["items"][0]["dish_id"] == "D0001" for h in history)
    assert all("history_now" not in h and "user_id" not in h for h in history)
