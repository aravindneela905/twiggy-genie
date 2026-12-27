
"""Restaurant search API endpoints."""

from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.restaurant import MenuResponse, RestaurantSearchResponse
from app.services.commerce.catalog import get_menu
from app.services.commerce.catalog import search_restaurants as search_catalog

router = APIRouter(prefix="/restaurants", tags=["restaurants"])


@router.get("", response_model=RestaurantSearchResponse)
def search_restaurants(
    city: str | None = Query(default=None, min_length=1),
    cuisine: str | None = Query(default=None, min_length=1),
    min_rating: Decimal | None = Query(default=None, ge=0, le=5),  # noqa: B008
    price_band: int | None = Query(default=None, ge=1, le=3),
    is_open: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),  # noqa: B008
) -> RestaurantSearchResponse:
    """Search restaurants using optional filters."""

    return search_catalog(
        db,
        city=city,
        cuisine=cuisine,
        min_rating=min_rating,
        price_band=price_band,
        is_open=is_open,
        page=page,
        page_size=page_size,
    )


@router.get("/{restaurant_id}/menu", response_model=MenuResponse)
def get_restaurant_menu(
    restaurant_id: str,
    dietary_classification: str | None = Query(
        default=None,
        pattern="^(veg|jain|eggetarian|nonveg)$",
    ),
    db: Session = Depends(get_db),  # noqa: B008
) -> MenuResponse:
    """Get restaurant menu with optional dietary filtering."""

    return get_menu(db, restaurant_id, dietary_classification)
