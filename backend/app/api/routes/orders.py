"""Authenticated order preview, placement, tracking and cancellation routes."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import CurrentUser
from app.core.database import get_db
from app.schemas.commerce import (
    OrderCreateRequest,
    OrderListResponse,
    OrderPreviewResponse,
    OrderResponse,
)
from app.services.delivery.simulator import advance_order
from app.services.orders.service import (
    cancel_order,
    create_order_preview,
    get_order,
    list_orders,
    order_response,
    place_order,
)

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("/preview", response_model=OrderPreviewResponse)
def preview_current_order(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> OrderPreviewResponse:
    return create_order_preview(db, user)


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreateRequest,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> OrderResponse:
    return order_response(place_order(db, user, payload.confirmation_id))


@router.get("", response_model=OrderListResponse)
def get_orders(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> OrderListResponse:
    return OrderListResponse(orders=list_orders(db, user.id))


@router.get("/{order_id}", response_model=OrderResponse)
def get_order_by_id(
    order_id: UUID,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> OrderResponse:
    return order_response(get_order(db, user.id, order_id))


@router.post("/{order_id}/cancel", response_model=OrderResponse)
def cancel_order_by_id(
    order_id: UUID,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> OrderResponse:
    return cancel_order(db, user.id, order_id)


@router.post("/{order_id}/simulate-next", response_model=OrderResponse)
def simulate_next_delivery_state(
    order_id: UUID,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> OrderResponse:
    return advance_order(db, user.id, order_id)
