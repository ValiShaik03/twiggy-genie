"""Commerce service. Caller supplies authenticated user ID and owns transaction.

All mutations lock the user row first, including checkout. No service accepts
a user ID from a request body. REST commits only after successful service calls.
"""
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from .commerce_models import CartView, SearchFilters
from .commerce_rules import (
    compatibility, delivery_origin, diet_allows, estimate, simulated_status,
    allergen_labels, KNOWN_ALLERGENS, HIGH_VALUE_THRESHOLD, CONFIRMATION_TTL_SECONDS,
)

# Explicitly exclude restaurant description (untrusted data) from every projection.
CATALOGUE_COLUMNS = """
SELECT d.id AS dish_id,d.restaurant_id,d.name,d.veg_type,d.jain_friendly,
       d.allergens,d.spice_level,d.price,d.rating,d.prep_minutes,
       r.name AS restaurant_name,r.city,r.cuisine,r.rating AS restaurant_rating,
       r.lat,r.lng,r.is_open,r.open_hours,r.price_band
"""
CATALOGUE = CATALOGUE_COLUMNS + " FROM twiggy.dishes d JOIN twiggy.restaurants r ON r.id=d.restaurant_id"


def fail(status, message):
    raise HTTPException(status, message)


def profile_for(conn, user_id: UUID, *, lock=False):
    # No password fields are required by commerce.
    row = conn.execute(
        """SELECT id,city,address,diet,allergens,budget,delivery_lat,delivery_lng,profile_version
           FROM twiggy.users WHERE id=%s""" + (" FOR UPDATE" if lock else ""),
        (user_id,),
    ).fetchone()
    if row is None:
        fail(401, "User not found")
    return row


def effective_budget(profile, cart=None):
    explicit = cart["budget_limit"] if cart else None
    return (explicit, "explicit_cart_limit") if explicit is not None else (
        Decimal(profile["budget"]), "profile_default"
    )


def search_context(conn, user_id, filters):
    profile = profile_for(conn, user_id)
    if filters.city and filters.city.strip().casefold() != profile["city"].casefold():
        fail(422, "Search city must match the delivery profile; update the profile first")
    cart = conn.execute("SELECT budget_limit FROM twiggy.carts WHERE user_id=%s", (user_id,)).fetchone()
    cap, _ = effective_budget(profile, cart)
    warnings = []
    if allergen_labels(profile["allergens"]) - KNOWN_ALLERGENS:
        warnings.append("Requested allergen cannot be verified; no compatible results")
    return profile, cap, warnings


def dish_view(profile, row):
    return {k: row[k] for k in (
        "dish_id","restaurant_id","name","veg_type","jain_friendly","allergens",
        "spice_level","price","rating","prep_minutes"
    )} | estimate(profile, row)


def matching_dishes(rows, profile, filters, cap):
    matches = []
    for row in rows:
        if compatibility(profile, row):
            continue
        if filters.cuisine and filters.cuisine.casefold().strip() not in row["cuisine"].casefold():
            continue
        if filters.q and filters.q.strip().casefold() not in (row["name"]+" "+row["restaurant_name"]).casefold():
            continue
        if filters.diet and not diet_allows(filters.diet, row):
            continue
        if filters.veg_type and row["veg_type"] != filters.veg_type:
            continue
        if row["price"] > cap:
            continue
        if filters.min_price is not None and row["price"] < filters.min_price:
            continue
        if filters.max_price is not None and row["price"] > filters.max_price:
            continue
        if filters.min_rating is not None and float(row["restaurant_rating"]) < filters.min_rating:
            continue
        if filters.min_dish_rating is not None and float(row["rating"]) < filters.min_dish_rating:
            continue
        if filters.min_spice is not None and row["spice_level"] < filters.min_spice:
            continue
        if filters.max_spice is not None and row["spice_level"] > filters.max_spice:
            continue
        dish = dish_view(profile, row)
        if filters.max_eta_minutes is not None and dish["eta_minutes"] > filters.max_eta_minutes:
            continue
        matches.append((row,dish))
    return matches


def page_slice(items, filters):
    start = (filters.page-1)*filters.page_size
    return items[start:start+filters.page_size]


def dish_sort(dish, sort):
    return {"price": dish["price"], "rating": -dish["rating"], "eta": dish["eta_minutes"]}[sort], dish["dish_id"]


def search_restaurants(conn, user_id: UUID, filters: SearchFilters):
    profile, cap, warnings = search_context(conn,user_id,filters)
    rows = conn.execute(CATALOGUE + " WHERE r.city=%s AND r.is_open", (profile["city"],)).fetchall()
    grouped = {}
    for row,dish in matching_dishes(rows,profile,filters,cap):
        rid = row["restaurant_id"]
        if rid not in grouped:
            grouped[rid] = (row,[])
        grouped[rid][1].append(dish)
    results = []
    for rid,(row,dishes) in grouped.items():
        dishes.sort(key=lambda d: dish_sort(d,filters.sort))
        results.append({
            "restaurant_id":rid,"name":row["restaurant_name"],"city":row["city"],
            "cuisine":row["cuisine"],"rating":row["restaurant_rating"],
            "is_open":row["is_open"],"open_hours":row["open_hours"],"price_band":row["price_band"],
            "min_price":min(d["price"] for d in dishes),
            "eta_minutes":min(d["eta_minutes"] for d in dishes),
            "matched_dishes":len(dishes),"sample_dishes":dishes[:3],
        })
    results.sort(key=lambda r: (
        {"price":r["min_price"],"rating":-r["rating"],"eta":r["eta_minutes"]}[filters.sort],
        r["restaurant_id"]
    ))
    return {"page":filters.page,"page_size":filters.page_size,"total":len(results),
            "results":page_slice(results,filters),"warnings":warnings}


def get_menu(conn, user_id: UUID, restaurant_id: str, filters: SearchFilters):
    profile,cap,warnings = search_context(conn,user_id,filters)
    restaurant = conn.execute(
        "SELECT id,name,is_open FROM twiggy.restaurants WHERE id=%s AND city=%s",
        (restaurant_id,profile["city"]),
    ).fetchone()
    if restaurant is None:
        fail(404,"Restaurant not found in delivery city")
    rows = conn.execute(CATALOGUE + " WHERE r.id=%s", (restaurant_id,)).fetchall()
    dishes = [d for _,d in matching_dishes(rows,profile,filters,cap)]
    dishes.sort(key=lambda d: dish_sort(d,filters.sort))
    if not restaurant["is_open"]:
        warnings.append("Restaurant is closed and cannot accept orders")
    return {"restaurant_id":restaurant_id,"name":restaurant["name"],"is_open":restaurant["is_open"],
            "page":filters.page,"page_size":filters.page_size,"total":len(dishes),
            "dishes":page_slice(dishes,filters),"warnings":warnings}


def lock_cart(conn,user_id):
    # Consistent lock order: user -> cart -> confirmation -> catalogue rows.
    # The Phase 1 profile UPDATE also acquires the user row lock.
    profile = profile_for(conn,user_id,lock=True)
    conn.execute("INSERT INTO twiggy.carts(user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING",(user_id,))
    cart = conn.execute("SELECT * FROM twiggy.carts WHERE user_id=%s FOR UPDATE",(user_id,)).fetchone()
    return profile,cart


def cart_snapshot(conn,profile,cart,*,lock_catalogue=False):
    sql = CATALOGUE_COLUMNS + """
        ,ci.quantity FROM twiggy.cart_items ci
        JOIN twiggy.dishes d ON d.id=ci.dish_id
        JOIN twiggy.restaurants r ON r.id=d.restaurant_id
        WHERE ci.cart_id=%s ORDER BY d.id
    """
    if lock_catalogue:
        sql += " FOR SHARE OF d,r"
    rows = conn.execute(sql,(cart["id"],)).fetchall()
    items = []; total = Decimal("0.00"); violations = []
    budget,source = effective_budget(profile,cart)
    for row in rows:
        issues = compatibility(profile,row)
        line_total = row["price"]*row["quantity"]
        total += line_total
        items.append(dish_view(profile,row) | {
            "restaurant_name":row["restaurant_name"],"quantity":row["quantity"],
            "line_total":line_total,"is_open":row["is_open"],"violations":issues,
        })
        violations.extend(f'{row["dish_id"]}: {issue}' for issue in issues)
    if total > budget:
        violations.append("Cart exceeds budget limit")
    return CartView(cart_id=cart["id"],revision=cart["revision"],budget_limit=budget,
        budget_source=source,total=total,eta_minutes=max((i["eta_minutes"] for i in items),default=0),
        eta_origin=delivery_origin(profile)[1],items=items,violations=violations)


def require_valid_cart(snapshot):
    if not snapshot.items:
        fail(409,"Cart is empty")
    if snapshot.violations:
        fail(409,{"message":"Cart violates ordering restrictions","violations":snapshot.violations})


def bump_revision(conn,cart):
    return conn.execute("UPDATE twiggy.carts SET revision=revision+1 WHERE id=%s RETURNING *",(cart["id"],)).fetchone()


def view_cart(conn,user_id: UUID):
    profile,cart = lock_cart(conn,user_id)
    return cart_snapshot(conn,profile,cart)


def set_cart_budget(conn,user_id: UUID,budget_limit):
    profile,cart = lock_cart(conn,user_id)
    # Explicit limit overrides the default only when the caller deliberately sets it.
    cart = conn.execute(
        "UPDATE twiggy.carts SET budget_limit=%s,revision=revision+1 WHERE id=%s RETURNING *",
        (budget_limit,cart["id"]),
    ).fetchone()
    return cart_snapshot(conn,profile,cart)


def _change_item(conn,user_id,dish_id,quantity,*,increment):
    if type(quantity) is not int or not 1 <= quantity <= 99:
        fail(422,"Quantity must be an integer between 1 and 99")
    profile,cart = lock_cart(conn,user_id)
    row = conn.execute(CATALOGUE+" WHERE d.id=%s",(dish_id,)).fetchone()
    if row is None:
        fail(404,"Dish does not exist")
    existing = conn.execute("SELECT quantity FROM twiggy.cart_items WHERE cart_id=%s AND dish_id=%s",
                            (cart["id"],dish_id)).fetchone()
    if not increment and not existing:
        fail(404,"Dish is not in your cart")
    quantity += existing["quantity"] if increment and existing else 0
    reducing = existing is not None and quantity < existing["quantity"]
    issues = compatibility(profile,row)
    if issues and not reducing:
        fail(409,{"message":"Dish is not compatible","violations":issues})
    if not 1 <= quantity <= 99:
        fail(422,"Total quantity must be between 1 and 99")
    conn.execute(
        """INSERT INTO twiggy.cart_items(cart_id,dish_id,quantity) VALUES (%s,%s,%s)
           ON CONFLICT (cart_id,dish_id) DO UPDATE SET quantity=EXCLUDED.quantity""",
        (cart["id"],dish_id,quantity),
    )
    cart = bump_revision(conn,cart)
    snapshot = cart_snapshot(conn,profile,cart,lock_catalogue=True)
    if not reducing:
        require_valid_cart(snapshot)
    return snapshot


def add_to_cart(conn,user_id: UUID,dish_id: str,quantity: int=1):
    return _change_item(conn,user_id,dish_id,quantity,increment=True)


def set_quantity(conn,user_id: UUID,dish_id: str,quantity: int):
    return _change_item(conn,user_id,dish_id,quantity,increment=False)


def remove_item(conn,user_id: UUID,dish_id: str):
    profile,cart = lock_cart(conn,user_id)
    removed = conn.execute("DELETE FROM twiggy.cart_items WHERE cart_id=%s AND dish_id=%s RETURNING dish_id",
                           (cart["id"],dish_id)).fetchone()
    if removed is None:
        fail(404,"Dish is not in your cart")
    # Removal remains possible even if other items now violate a changed profile.
    return cart_snapshot(conn,profile,bump_revision(conn,cart))


def preview_order(conn,user_id: UUID):
    profile,cart = lock_cart(conn,user_id)
    snapshot = cart_snapshot(conn,profile,cart,lock_catalogue=True)
    require_valid_cart(snapshot)
    row = conn.execute(
        """INSERT INTO twiggy.order_confirmations
           (user_id,cart_id,cart_revision,profile_version,snapshot,total,expires_at)
           VALUES (%s,%s,%s,%s,%s,%s,clock_timestamp() + %s * interval '1 second')
           RETURNING id,expires_at""",
        (user_id,cart["id"],cart["revision"],profile["profile_version"],
         Jsonb(snapshot.model_dump(mode="json")),snapshot.total,CONFIRMATION_TTL_SECONDS),
    ).fetchone()
    return {"confirmation_id":row["id"],"expires_at":row["expires_at"],
            "requires_additional_confirmation":snapshot.total > HIGH_VALUE_THRESHOLD,"cart":snapshot}


def validate_confirmation(conn,user_id,confirmation_id):
    profile,cart = lock_cart(conn,user_id)
    row = conn.execute(
        """SELECT *,clock_timestamp() AS checked_at FROM twiggy.order_confirmations
           WHERE id=%s AND user_id=%s FOR UPDATE""",(confirmation_id,user_id),
    ).fetchone()
    if row is None:
        fail(404,"Confirmation not found")
    if row["used_at"] is not None:
        fail(409,"Confirmation already used")
    if row["expires_at"] <= row["checked_at"]:
        fail(409,"Confirmation expired; request a new preview")
    if (row["cart_id"] != cart["id"] or row["cart_revision"] != cart["revision"]
            or row["profile_version"] != profile["profile_version"]):
        fail(409,"Cart or profile changed; request a new preview")
    snapshot = cart_snapshot(conn,profile,cart,lock_catalogue=True)
    require_valid_cart(snapshot)
    if row["snapshot"] != snapshot.model_dump(mode="json") or row["total"] != snapshot.total:
        fail(409,"Catalogue or cart changed; request a new preview")
    # Use database wall time again after potentially waiting for catalogue locks.
    if conn.execute("SELECT clock_timestamp() AS now").fetchone()["now"] >= row["expires_at"]:
        fail(409,"Confirmation expired; request a new preview")
    return profile,cart,row,snapshot


def confirm_high_value(conn,user_id: UUID,confirmation_id: UUID,confirmed: bool):
    if confirmed is not True:
        fail(422,"Explicit additional confirmation is required")
    _,_,row,snapshot = validate_confirmation(conn,user_id,confirmation_id)
    if snapshot.total <= HIGH_VALUE_THRESHOLD:
        fail(409,"Additional confirmation is not required")
    updated = conn.execute(
        """UPDATE twiggy.order_confirmations SET high_value_confirmed_at=clock_timestamp()
           WHERE id=%s AND user_id=%s AND expires_at>clock_timestamp() AND used_at IS NULL
           RETURNING id""", (confirmation_id,user_id),
    ).fetchone()
    if updated is None:
        fail(409,"Confirmation expired or already used")
    return {"confirmation_id":confirmation_id,"additional_confirmation_recorded":True,
            "expires_at":row["expires_at"]}


def place_order(conn,user_id: UUID,confirmation_id: UUID):
    profile,cart,row,snapshot = validate_confirmation(conn,user_id,confirmation_id)
    if snapshot.total > HIGH_VALUE_THRESHOLD and row["high_value_confirmed_at"] is None:
        fail(409,"Additional explicit confirmation required for orders above INR 2000")
    delivery = {k:profile[k] for k in ("city","address","diet","allergens","budget","delivery_lat","delivery_lng")}
    delivery["eta_origin"] = snapshot.eta_origin
    # Atomically consume the unexpired preview. A concurrent retry must fail.
    consumed = conn.execute(
        """UPDATE twiggy.order_confirmations SET used_at=clock_timestamp()
           WHERE id=%s AND user_id=%s AND used_at IS NULL AND expires_at>clock_timestamp()
           RETURNING id""",(confirmation_id,user_id),
    ).fetchone()
    if consumed is None:
        fail(409,"Confirmation expired or already used")
    order = conn.execute(
        """INSERT INTO twiggy.orders(user_id,confirmation_id,total,eta_minutes,delivery_snapshot)
           VALUES (%s,%s,%s,%s,%s) RETURNING *""",
        (user_id,confirmation_id,snapshot.total,snapshot.eta_minutes,Jsonb(delivery)),
    ).fetchone()
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO twiggy.order_items
               (order_id,dish_id,restaurant_id,dish_name,restaurant_name,quantity,unit_price)
               VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            [(order["id"],i.dish_id,i.restaurant_id,i.name,i.restaurant_name,i.quantity,i.price)
             for i in snapshot.items],
        )
    conn.execute("DELETE FROM twiggy.cart_items WHERE cart_id=%s",(cart["id"],))
    conn.execute("UPDATE twiggy.carts SET revision=revision+1,budget_limit=NULL WHERE id=%s",(cart["id"],))
    return order_view(conn,order)


def order_view(conn,order,items=None):
    if items is None:
        items = conn.execute(
            """SELECT dish_id,restaurant_id,dish_name,restaurant_name,quantity,unit_price
               FROM twiggy.order_items WHERE order_id=%s ORDER BY dish_id""",(order["id"],),
        ).fetchall()
    return {"order_id":order["id"],"status":order["status"],"total":order["total"],
            "eta_minutes":order["eta_minutes"],"placed_at":order["placed_at"],
            "cancelled_at":order["cancelled_at"],"items":items}


def locked_order(conn,user_id,order_id):
    order = conn.execute(
        "SELECT * FROM twiggy.orders WHERE id=%s AND user_id=%s FOR UPDATE",(order_id,user_id),
    ).fetchone()
    if order is None:
        fail(404,"Order not found")
    return order


def current_status(conn,order,now=None):
    if order["status"] == "CANCELLED":
        return "CANCELLED"
    if now is None:
        now = conn.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
    status = simulated_status((now-order["placed_at"]).total_seconds())
    states = ["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]
    return states[max(states.index(status),states.index(order["status"]))]


def list_orders(conn,user_id: UUID):
    """Latest 50 receipts for the authenticated user; no checkout or DB writes."""
    orders = conn.execute(
        """SELECT id,status,total,eta_minutes,placed_at,cancelled_at,
                  clock_timestamp() AS history_now
           FROM twiggy.orders WHERE user_id=%s
           ORDER BY placed_at DESC,id DESC LIMIT 50""",(user_id,),
    ).fetchall()
    if not orders:
        return []
    items_by_order = {order["id"]: [] for order in orders}
    rows = conn.execute(
        """SELECT i.order_id,i.dish_id,i.restaurant_id,i.dish_name,
                  i.restaurant_name,i.quantity,i.unit_price
           FROM twiggy.order_items i JOIN twiggy.orders o ON o.id=i.order_id
           WHERE o.user_id=%s AND i.order_id=ANY(%s)
           ORDER BY i.order_id,i.dish_id""",(user_id,list(items_by_order)),
    ).fetchall()
    for row in rows:
        items_by_order[row["order_id"]].append(row)
    return [
        order_view(conn,{**order,"status":current_status(conn,order,order["history_now"])},
                   items_by_order[order["id"]])
        for order in orders
    ]


def track_order(conn,user_id: UUID,order_id: UUID):
    order = locked_order(conn,user_id,order_id)
    status = current_status(conn,order)
    if status != order["status"]:
        order = conn.execute("UPDATE twiggy.orders SET status=%s WHERE id=%s RETURNING *",
                             (status,order_id)).fetchone()
    return order_view(conn,order)


def cancel_order(conn,user_id: UUID,order_id: UUID):
    order = locked_order(conn,user_id,order_id)
    status = current_status(conn,order)
    if status == "CANCELLED":
        return order_view(conn,order)
    if status not in {"PLACED","ACCEPTED"}:
        fail(409,"Cancellation is only permitted before PREPARING")
    order = conn.execute(
        """UPDATE twiggy.orders SET status='CANCELLED',cancelled_at=clock_timestamp()
           WHERE id=%s AND user_id=%s AND clock_timestamp()<placed_at+interval '60 seconds'
           RETURNING *""", (order_id,user_id),
    ).fetchone()
    if order is None:
        fail(409,"Cancellation is only permitted before PREPARING")
    return order_view(conn,order)
