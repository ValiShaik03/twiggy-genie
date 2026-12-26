"""REST adapters; the next phase's MCP server will call the same services."""
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Query, Response

from .database import get_db
from .security import get_current_user
from . import commerce as svc
from .commerce_models import (
    SearchFilters, RestaurantID, DishID, RestaurantPage, MenuPage,
    AddItem, SetQuantity, SetBudget, CartView, PreviewView,
    HighValueConfirmation, AdditionalConfirmationView, PlaceOrder, OrderView,
)

router = APIRouter(prefix="/api",tags=["Commerce"])


def finish(conn,result):
    # Commit before a successful HTTP response. Exceptions roll back via get_db.
    conn.commit()
    return result


@router.get("/restaurants",response_model=RestaurantPage)
def search_restaurants(filters: Annotated[SearchFilters, Query()],user=Depends(get_current_user),conn=Depends(get_db)):
    return svc.search_restaurants(conn,user["id"],filters)


@router.get("/restaurants/{restaurant_id}/menu",response_model=MenuPage)
def get_menu(restaurant_id: RestaurantID,filters: Annotated[SearchFilters, Query()],
             user=Depends(get_current_user),conn=Depends(get_db)):
    return svc.get_menu(conn,user["id"],restaurant_id,filters)


@router.get("/cart",response_model=CartView)
def view_cart(user=Depends(get_current_user),conn=Depends(get_db)):
    return finish(conn,svc.view_cart(conn,user["id"]))


@router.post("/cart/items",response_model=CartView)
def add_to_cart(data: AddItem,user=Depends(get_current_user),conn=Depends(get_db)):
    return finish(conn,svc.add_to_cart(conn,user["id"],data.dish_id,data.quantity))


@router.put("/cart/items/{dish_id}",response_model=CartView)
def set_quantity(dish_id: DishID,data: SetQuantity,user=Depends(get_current_user),conn=Depends(get_db)):
    return finish(conn,svc.set_quantity(conn,user["id"],dish_id,data.quantity))


@router.delete("/cart/items/{dish_id}",response_model=CartView)
def remove_item(dish_id: DishID,user=Depends(get_current_user),conn=Depends(get_db)):
    return finish(conn,svc.remove_item(conn,user["id"],dish_id))


@router.put("/cart/budget",response_model=CartView)
def set_budget(data: SetBudget,user=Depends(get_current_user),conn=Depends(get_db)):
    return finish(conn,svc.set_cart_budget(conn,user["id"],data.budget_limit))


@router.post("/orders/preview",response_model=PreviewView)
def preview_order(user=Depends(get_current_user),conn=Depends(get_db)):
    return finish(conn,svc.preview_order(conn,user["id"]))


@router.post("/orders/confirm-high-value",response_model=AdditionalConfirmationView)
def confirm_high_value(data: HighValueConfirmation,user=Depends(get_current_user),conn=Depends(get_db)):
    return finish(conn,svc.confirm_high_value(conn,user["id"],data.confirmation_id,data.confirmed))


@router.post("/orders/place",status_code=201,response_model=OrderView)
def place_order(data: PlaceOrder,user=Depends(get_current_user),conn=Depends(get_db)):
    return finish(conn,svc.place_order(conn,user["id"],data.confirmation_id))


@router.get("/orders",response_model=list[OrderView])
def list_orders(response: Response,user=Depends(get_current_user),conn=Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    return svc.list_orders(conn,user["id"])


@router.get("/orders/{order_id}",response_model=OrderView)
def track_order(order_id: UUID,user=Depends(get_current_user),conn=Depends(get_db)):
    return finish(conn,svc.track_order(conn,user["id"],order_id))


@router.post("/orders/{order_id}/cancel",response_model=OrderView)
def cancel_order(order_id: UUID,user=Depends(get_current_user),conn=Depends(get_db)):
    return finish(conn,svc.cancel_order(conn,user["id"],order_id))
