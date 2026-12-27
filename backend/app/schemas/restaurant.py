
"""Pydantic schemas for restaurant search and details."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class RestaurantResponse(BaseModel):
    """Restaurant information returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str
    cuisine: str
    description: str | None = None
    rating: Decimal
    open_hours: str
    price_band: int = Field(ge=1, le=3)
    is_open: bool


class RestaurantSearchResponse(BaseModel):
    """Paginated restaurant search results."""

    total: int
    page: int
    page_size: int
    restaurants: list[RestaurantResponse]


class DishResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    name: str
    dietary_classification: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price_inr: Decimal
    preparation_time_minutes: int
    rating: Decimal


class MenuResponse(BaseModel):
    restaurant_id: str
    restaurant_name: str
    total: int
    dishes: list[DishResponse]