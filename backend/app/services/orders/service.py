"""Order preview, placement, ownership-scoped tracking and cancellation."""

import hashlib
import math
import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.entities import (
    Cart,
    CartItem,
    Dish,
    Order,
    OrderItem,
    OrderPreview,
    OrderState,
    OrderStatusHistory,
    Restaurant,
    User,
    UserProfile,
)
from app.schemas.commerce import (
    CartItemResponse,
    OrderItemResponse,
    OrderPreviewResponse,
    OrderResponse,
    OrderStatusHistoryResponse,
)
from app.services.constraints.dietary import validate_cart_for_profile

_ZERO = Decimal("0.00")
_CANCELLABLE = {OrderState.PLACED, OrderState.ACCEPTED}


def _confirmation_hash(confirmation_id: str) -> str:
    return hashlib.sha256(confirmation_id.encode("utf-8")).hexdigest()


def _delivery_snapshot(profile: UserProfile) -> dict[str, str | None]:
    return {
        "delivery_address": profile.delivery_address,
        "city": profile.city,
        "latitude": str(profile.latitude) if profile.latitude is not None else None,
        "longitude": str(profile.longitude) if profile.longitude is not None else None,
    }


def _cart_snapshot(
    db: Session, cart: Cart, profile: UserProfile, *, lock_catalog: bool = False
) -> tuple[dict, list[tuple[CartItem, Dish, Restaurant]]]:
    statement = (
        select(CartItem, Dish, Restaurant)
        .join(Dish, CartItem.dish_id == Dish.id)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(CartItem.cart_id == cart.id)
        .order_by(Dish.id)
    )
    if lock_catalog:
        statement = statement.with_for_update(of=(Dish, Restaurant))
    rows = db.execute(statement).all()
    snapshot = {
        "cart_id": str(cart.id),
        "cart_version": cart.version,
        "delivery": _delivery_snapshot(profile),
        "items": [
            {
                "cart_item_id": str(item.id),
                "dish_id": dish.id,
                "dish_name": dish.name,
                "restaurant_id": restaurant.id,
                "quantity": item.quantity,
                "unit_price_inr": str(dish.price_inr),
                "dietary_classification": dish.dietary_classification.value,
                "allergens": sorted(dish.allergens),
            }
            for item, dish, restaurant in rows
        ],
    }
    return snapshot, rows


def _response_items(rows: list[tuple[CartItem, Dish, Restaurant]]) -> list[CartItemResponse]:
    return [
        CartItemResponse(
            item_id=item.id,
            dish_id=dish.id,
            dish_name=dish.name,
            restaurant_id=restaurant.id,
            restaurant_name=restaurant.name,
            quantity=item.quantity,
            unit_price_inr=dish.price_inr,
            subtotal_inr=dish.price_inr * item.quantity,
            dietary_classification=dish.dietary_classification.value,
            allergens=dish.allergens,
        )
        for item, dish, restaurant in rows
    ]


def _estimate_delivery(rows: list[tuple[CartItem, Dish, Restaurant]], profile: UserProfile) -> int | None:
    if profile.latitude is None or profile.longitude is None or not rows:
        return None
    estimates: list[int] = []
    for _, dish, restaurant in rows:
        if restaurant.latitude is None or restaurant.longitude is None:
            return None
        lat1, lon1 = map(math.radians, (float(profile.latitude), float(profile.longitude)))
        lat2, lon2 = map(math.radians, (float(restaurant.latitude), float(restaurant.longitude)))
        delta_lat, delta_lon = lat2 - lat1, lon2 - lon1
        haversine = math.sin(delta_lat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
        distance_km = 6371 * 2 * math.asin(math.sqrt(min(1.0, haversine)))
        estimates.append(dish.preparation_time_minutes + math.ceil(distance_km * 3) + 10)
    return max(estimates)


def create_order_preview(db: Session, user: User) -> OrderPreviewResponse:
    cart = db.scalar(
        select(Cart).where(Cart.user_id == user.id, Cart.active.is_(True)).with_for_update()
    )
    if cart is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cart is empty")
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id).with_for_update())
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User profile not found")
    snapshot, rows = _cart_snapshot(db, cart, profile)
    if not rows:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cart is empty")
    validate_cart_for_profile(profile, [dish for _, dish, _ in rows])

    items = _response_items(rows)
    total = sum((item.subtotal_inr for item in items), _ZERO)
    confirmation_id = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=get_settings().order_preview_expire_minutes)
    preview = OrderPreview(
        user_id=user.id,
        cart_snapshot=snapshot,
        total_inr=total,
        expires_at=expires_at,
        confirmation_token_hash=_confirmation_hash(confirmation_id),
    )
    db.add(preview)
    db.commit()
    return OrderPreviewResponse(
        confirmation_id=confirmation_id,
        expires_at=expires_at,
        items=items,
        total_inr=total,
        delivery_address=profile.delivery_address,
        city=profile.city,
        estimated_delivery_minutes=_estimate_delivery(rows, profile),
    )


def _owned_preview(db: Session, user_id: UUID, confirmation_id: str) -> OrderPreview:
    preview = db.scalar(
        select(OrderPreview)
        .where(OrderPreview.confirmation_token_hash == _confirmation_hash(confirmation_id))
        .with_for_update()
    )
    if preview is None or preview.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order confirmation not found")
    if preview.consumed_at is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order confirmation has already been used")
    if preview.expires_at <= datetime.now(UTC):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Order confirmation has expired")
    return preview


def place_order(db: Session, user: User, confirmation_id: str) -> Order:
    preview = _owned_preview(db, user.id, confirmation_id)
    try:
        cart_id = UUID(str(preview.cart_snapshot.get("cart_id")))
    except (AttributeError, ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order confirmation snapshot is invalid") from None
    cart = db.scalar(
        select(Cart).where(Cart.id == cart_id, Cart.user_id == user.id).with_for_update()
    )
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id).with_for_update())
    if cart is None or not cart.active or profile is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cart or delivery profile changed after preview")
    current_snapshot, rows = _cart_snapshot(db, cart, profile, lock_catalog=True)
    if not rows or current_snapshot != preview.cart_snapshot:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cart or delivery profile changed after preview")
    validate_cart_for_profile(profile, [dish for _, dish, _ in rows])
    closed = [restaurant.id for _, _, restaurant in rows if not restaurant.is_open]
    if closed:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot place an order from a closed restaurant")

    items = _response_items(rows)
    order = Order(
        user_id=user.id,
        preview_id=preview.id,
        status=OrderState.PLACED,
        total_inr=preview.total_inr,
        estimated_delivery_minutes=_estimate_delivery(rows, profile),
        delivery_address_snapshot=profile.delivery_address or "",
        delivery_latitude_snapshot=profile.latitude,
        delivery_longitude_snapshot=profile.longitude,
    )
    db.add(order)
    db.flush()
    for (cart_item, dish, restaurant), item_response in zip(rows, items, strict=True):
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=dish.id,
                restaurant_id=restaurant.id,
                dish_name_snapshot=dish.name,
                unit_price_inr_snapshot=dish.price_inr,
                quantity=cart_item.quantity,
                dietary_snapshot=dish.dietary_classification.value,
                allergens_snapshot=list(dish.allergens),
            )
        )
    now = datetime.now(UTC)
    db.add(OrderStatusHistory(order_id=order.id, status=OrderState.PLACED, note="Order placed", created_at=now))
    preview.consumed_at = now
    cart.active = False
    cart.version += 1
    db.commit()
    db.refresh(order)
    return order


def _order_response(order: Order) -> OrderResponse:
    return OrderResponse(
        id=order.id,
        status=order.status,
        total_inr=order.total_inr,
        estimated_delivery_minutes=order.estimated_delivery_minutes,
        delivery_address=order.delivery_address_snapshot or None,
        created_at=order.created_at,
        updated_at=order.updated_at,
        items=[
            OrderItemResponse(
                dish_id=item.dish_id,
                restaurant_id=item.restaurant_id,
                dish_name=item.dish_name_snapshot,
                unit_price_inr=item.unit_price_inr_snapshot,
                quantity=item.quantity,
                subtotal_inr=item.unit_price_inr_snapshot * item.quantity,
                dietary_classification=item.dietary_snapshot,
                allergens=item.allergens_snapshot,
            )
            for item in order.items
        ],
        status_history=[
            OrderStatusHistoryResponse(status=entry.status, note=entry.note, created_at=entry.created_at)
            for entry in order.history
        ],
    )


def list_orders(db: Session, user_id: UUID) -> list[OrderResponse]:
    orders = db.scalars(
        select(Order)
        .where(Order.user_id == user_id)
        .options(selectinload(Order.items), selectinload(Order.history))
        .order_by(Order.created_at.desc())
    ).all()
    return [_order_response(order) for order in orders]


def get_order(db: Session, user_id: UUID, order_id: UUID, *, lock: bool = False) -> Order:
    statement = (
        select(Order)
        .where(Order.id == order_id, Order.user_id == user_id)
        .options(selectinload(Order.items), selectinload(Order.history))
    )
    if lock:
        statement = statement.with_for_update()
    order = db.scalar(statement)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


def order_response(order: Order) -> OrderResponse:
    return _order_response(order)


def cancel_order(db: Session, user_id: UUID, order_id: UUID) -> OrderResponse:
    order = get_order(db, user_id, order_id, lock=True)
    if order.status not in _CANCELLABLE:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order can no longer be cancelled")
    now = datetime.now(UTC)
    order.status = OrderState.CANCELLED
    order.history.append(OrderStatusHistory(status=OrderState.CANCELLED, note="Cancelled by user", created_at=now))
    db.commit()
    db.refresh(order)
    return order_response(get_order(db, user_id, order_id))
