"""Typed request/response contracts for REST and future MCP adapters."""
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator, field_validator
from .schemas import Diet

Money = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
DishID = Annotated[str, Field(pattern=r"^D[0-9]{4}$")]
RestaurantID = Annotated[str, Field(pattern=r"^R[0-9]{3}$")]
Origin = Literal["delivery_coordinates", "city_centre_fallback"]
Status = Literal["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"]


class SearchFilters(BaseModel):
    city: str | None = Field(None, max_length=100)
    cuisine: str | None = Field(None, max_length=100)
    q: str | None = Field(None, max_length=100)
    diet: Diet | None = None
    veg_type: Literal["veg", "egg", "nonveg"] | None = None
    min_price: Money | None = None
    max_price: Money | None = None
    min_rating: float | None = Field(None, ge=0, le=5)
    min_dish_rating: float | None = Field(None, ge=0, le=5)
    min_spice: int | None = Field(None, ge=0, le=5)
    max_spice: int | None = Field(None, ge=0, le=5)
    max_eta_minutes: int | None = Field(None, ge=1)
    sort: Literal["rating", "price", "eta"] = "rating"
    page: int = Field(1, ge=1, le=10000)
    page_size: int = Field(20, ge=1, le=100)

    @model_validator(mode="after")
    def ranges(self):
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise ValueError("min_price must not exceed max_price")
        if self.min_spice is not None and self.max_spice is not None and self.min_spice > self.max_spice:
            raise ValueError("min_spice must not exceed max_spice")
        return self


class DishView(BaseModel):
    dish_id: DishID
    restaurant_id: RestaurantID
    name: str
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    allergens: list[str]
    spice_level: int
    price: Decimal
    rating: Decimal
    prep_minutes: int
    distance_km: float
    eta_minutes: int
    eta_estimated: Literal[True] = True
    eta_origin: Origin


class RestaurantView(BaseModel):
    restaurant_id: RestaurantID
    name: str
    city: str
    cuisine: str
    rating: Decimal
    is_open: bool
    open_hours: str
    price_band: int
    min_price: Decimal
    eta_minutes: int
    eta_estimated: Literal[True] = True
    matched_dishes: int
    sample_dishes: list[DishView]


class RestaurantPage(BaseModel):
    page: int
    page_size: int
    total: int
    results: list[RestaurantView]
    warnings: list[str] = Field(default_factory=list)


class MenuPage(BaseModel):
    restaurant_id: RestaurantID
    name: str
    is_open: bool
    page: int
    page_size: int
    total: int
    dishes: list[DishView]
    warnings: list[str] = Field(default_factory=list)


class AddItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dish_id: DishID
    quantity: int = Field(1, ge=1, le=99, strict=True)


class SetQuantity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quantity: int = Field(ge=1, le=99, strict=True)


class SetBudget(BaseModel):
    model_config = ConfigDict(extra="forbid")
    budget_limit: Money | None


class CartItem(DishView):
    restaurant_name: str
    quantity: int
    line_total: Decimal
    is_open: bool
    violations: list[str]


class CartView(BaseModel):
    cart_id: UUID
    revision: int
    budget_limit: Decimal
    budget_source: Literal["profile_default", "explicit_cart_limit"]
    total: Decimal
    eta_minutes: int
    eta_estimated: Literal[True] = True
    eta_origin: Origin
    items: list[CartItem]
    violations: list[str]


class PreviewView(BaseModel):
    confirmation_id: UUID
    expires_at: datetime
    requires_additional_confirmation: bool
    cart: CartView


class HighValueConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation_id: UUID
    confirmed: Literal[True]

    @field_validator("confirmed", mode="before")
    @classmethod
    def explicit_true(cls, v):
        if v is not True:
            raise ValueError("confirmed must be JSON true")
        return v


class PlaceOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation_id: UUID


class AdditionalConfirmationView(BaseModel):
    confirmation_id: UUID
    additional_confirmation_recorded: Literal[True] = True
    expires_at: datetime


class OrderItemView(BaseModel):
    dish_id: DishID
    restaurant_id: RestaurantID
    dish_name: str
    restaurant_name: str
    quantity: int
    unit_price: Decimal


class OrderView(BaseModel):
    order_id: UUID
    status: Status
    total: Decimal
    eta_minutes: int
    eta_estimated: Literal[True] = True
    placed_at: datetime
    cancelled_at: datetime | None
    items: list[OrderItemView]
