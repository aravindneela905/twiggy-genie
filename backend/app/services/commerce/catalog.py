"""Shared restaurant and menu queries for HTTP and MCP adapters."""

from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import DietaryPreference, Dish, Restaurant
from app.schemas.restaurant import (
    DishResponse,
    MenuResponse,
    RestaurantResponse,
    RestaurantSearchResponse,
)


def search_restaurants(
    db: Session,
    *,
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: Decimal | None = None,
    price_band: int | None = None,
    is_open: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> RestaurantSearchResponse:
    filters = []
    if city:
        filters.append(Restaurant.city.ilike(f"%{city.strip()}%"))
    if cuisine:
        filters.append(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if min_rating is not None:
        filters.append(Restaurant.rating >= min_rating)
    if price_band is not None:
        filters.append(Restaurant.price_band == price_band)
    if is_open is not None:
        filters.append(Restaurant.is_open.is_(is_open))
    total = db.scalar(select(func.count()).select_from(Restaurant).where(*filters)) or 0
    statement = (
        select(Restaurant)
        .where(*filters)
        .order_by(Restaurant.rating.desc(), Restaurant.name.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    restaurants = db.scalars(statement).all()
    return RestaurantSearchResponse(
        total=total,
        page=page,
        page_size=page_size,
        restaurants=[RestaurantResponse.model_validate(restaurant) for restaurant in restaurants],
    )


def get_menu(
    db: Session,
    restaurant_id: str,
    dietary_preference: str | None = None,
) -> MenuResponse:
    restaurant = db.scalar(select(Restaurant).where(Restaurant.id == restaurant_id))
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    statement = select(Dish).where(Dish.restaurant_id == restaurant_id)
    if dietary_preference == "jain":
        statement = statement.where(
            Dish.dietary_classification == DietaryPreference.VEG,
            Dish.jain_friendly.is_(True),
        )
    elif dietary_preference is not None:
        statement = statement.where(Dish.dietary_classification == DietaryPreference(dietary_preference))
    dishes = db.scalars(statement.order_by(Dish.name.asc())).all()
    return MenuResponse(
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        total=len(dishes),
        dishes=[DishResponse.model_validate(dish) for dish in dishes],
    )
