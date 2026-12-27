"""Manual, one-step order delivery simulator with enforced transitions."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import OrderState, OrderStatusHistory, Restaurant
from app.services.orders.service import get_order, order_response

_NEXT = {
    OrderState.PLACED: OrderState.ACCEPTED,
    OrderState.ACCEPTED: OrderState.PREPARING,
    OrderState.PREPARING: OrderState.READY,
    OrderState.READY: OrderState.OUT_FOR_DELIVERY,
    OrderState.OUT_FOR_DELIVERY: OrderState.DELIVERED,
}


def advance_order(db: Session, user_id: UUID, order_id: UUID):
    order = get_order(db, user_id, order_id, lock=True)
    next_status = _NEXT.get(order.status)
    if next_status is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order has no valid next delivery state")
    if order.status == OrderState.PLACED:
        restaurant_ids = {item.restaurant_id for item in order.items}
        closed = db.scalars(
            select(Restaurant.id).where(Restaurant.id.in_(restaurant_ids), Restaurant.is_open.is_(False))
        ).all()
        if closed:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A closed restaurant cannot be automatically accepted",
            )
    order.status = next_status
    order.history.append(OrderStatusHistory(status=next_status, note="Advanced by delivery simulator"))
    db.commit()
    db.refresh(order)
    return order_response(get_order(db, user_id, order_id))
