"""Authenticated cart endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import CurrentUser
from app.core.database import get_db
from app.schemas.commerce import CartItemCreate, CartItemQuantityUpdate, CartResponse
from app.services.commerce import cart as cart_service

router = APIRouter(prefix="/cart", tags=["cart"])


@router.post("/items", response_model=CartResponse)
def add_cart_item(
    payload: CartItemCreate,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> CartResponse:
    return cart_service.add_item(
        db,
        user.id,
        payload.dish_id,
        payload.quantity,
        budget_limit=user.profile.default_budget_inr if user.profile else None,
    )
@router.get("", response_model=CartResponse)
def get_current_cart(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> CartResponse:
    return cart_service.get_cart(db, user.id)


@router.patch("/items/{item_id}", response_model=CartResponse)
def update_cart_item(
    item_id: UUID,
    payload: CartItemQuantityUpdate,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> CartResponse:
    return cart_service.update_item(
        db,
        user.id,
        item_id,
        payload.quantity,
        budget_limit=user.profile.default_budget_inr if user.profile else None,
    )


@router.delete("/items/{item_id}", response_model=CartResponse)
def remove_cart_item(
    item_id: UUID,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> CartResponse:
    return cart_service.remove_item(db, user.id, item_id)


@router.delete("", response_model=CartResponse)
def clear_current_cart(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> CartResponse:
    return cart_service.clear_cart(db, user.id)
