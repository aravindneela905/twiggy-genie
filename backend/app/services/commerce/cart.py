"""Authenticated cart operations and price calculation."""

from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.entities import Cart, CartItem, Dish, Restaurant, User, UserProfile
from app.schemas.commerce import CartItemResponse, CartResponse
from app.services.constraints.dietary import validate_dish_for_profile

_ZERO = Decimal("0.00")


def _lock_user(db: Session, user_id: UUID) -> None:
    db.scalar(select(User.id).where(User.id == user_id).with_for_update())


def _active_cart(db: Session, user_id: UUID, *, lock: bool = False) -> Cart | None:
    statement = select(Cart).where(Cart.user_id == user_id, Cart.active.is_(True))
    if lock:
        statement = statement.with_for_update()
    return db.scalar(statement)


def _cart_items(db: Session, cart_id: UUID) -> list[CartItemResponse]:
    rows = db.execute(
        select(CartItem, Dish, Restaurant)
        .join(Dish, CartItem.dish_id == Dish.id)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(CartItem.cart_id == cart_id)
        .order_by(Dish.id)
    ).all()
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


def get_cart(db: Session, user_id: UUID) -> CartResponse:
    cart = _active_cart(db, user_id)
    if cart is None:
        return CartResponse(cart_id=None, version=0, items=[], total_inr=_ZERO)
    items = _cart_items(db, cart.id)
    return CartResponse(
        cart_id=cart.id,
        version=cart.version,
        items=items,
        total_inr=sum((item.subtotal_inr for item in items), _ZERO),
    )


def _get_or_create_locked_cart(db: Session, user_id: UUID) -> Cart:
    _lock_user(db, user_id)
    cart = _active_cart(db, user_id, lock=True)
    if cart is None:
        cart = Cart(user_id=user_id, active=True, version=0)
        db.add(cart)
        db.flush()
    return cart


def add_item(
    db: Session,
    user_id: UUID,
    dish_id: str,
    quantity: int,
    *,
    budget_limit: Decimal | None = None,
    set_quantity: bool = False,
    replace_dish_id: str | None = None,
) -> CartResponse:
    if quantity <= 0 or quantity > 99:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cart item quantity must be from 1 to 99",
        )
    cart = _get_or_create_locked_cart(db, user_id)
    dish = db.scalar(select(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id).where(Dish.id == dish_id))
    if dish is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dish not found")
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user_id))
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User profile not found")
    validate_dish_for_profile(profile, dish)
    item = db.scalar(
        select(CartItem)
        .where(CartItem.cart_id == cart.id, CartItem.dish_id == (replace_dish_id or dish_id))
        .with_for_update()
    )
    if replace_dish_id is not None and item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dish to replace is not in the cart")
    if replace_dish_id is not None and replace_dish_id != dish_id:
        duplicate = db.scalar(
            select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id)
        )
        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Replacement dish is already in the cart",
            )
    current_items = _cart_items(db, cart.id)
    current_total = sum((entry.subtotal_inr for entry in current_items), _ZERO)
    removed_total = Decimal("0.00")
    if item is not None:
        old_dish = db.get(Dish, item.dish_id)
        removed_total = old_dish.price_inr * item.quantity
    resulting_quantity = quantity if set_quantity or replace_dish_id is not None else (item.quantity if item else 0) + quantity
    new_total = current_total - removed_total + dish.price_inr * resulting_quantity
    if budget_limit is not None and new_total > budget_limit:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Budget exceeded: cart total would be INR {new_total} over saved budget INR {budget_limit}",
        )
    if item is not None and replace_dish_id is None and not set_quantity and item.quantity + quantity > 99:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Cart item quantity cannot exceed 99")
    if item is None:
        db.add(CartItem(cart_id=cart.id, dish_id=dish_id, quantity=quantity))
    else:
        item.dish_id = dish_id
        item.quantity = resulting_quantity
    cart.version += 1
    db.commit()
    return get_cart(db, user_id)


def update_item(
    db: Session,
    user_id: UUID,
    item_id: UUID,
    quantity: int,
    *,
    budget_limit: Decimal | None = None,
) -> CartResponse:
    if quantity <= 0 or quantity > 99:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cart item quantity must be from 1 to 99",
        )
    _lock_user(db, user_id)
    cart = _active_cart(db, user_id, lock=True)
    if cart is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    item = db.scalar(
        select(CartItem)
        .where(CartItem.id == item_id, CartItem.cart_id == cart.id)
        .with_for_update()
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    if item.quantity != quantity:
        if budget_limit is not None and quantity > item.quantity:
            dish = db.get(Dish, item.dish_id)
            if dish is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dish not found")
            current_items = _cart_items(db, cart.id)
            current_total = sum((entry.subtotal_inr for entry in current_items), _ZERO)
            new_total = current_total - (dish.price_inr * item.quantity) + (dish.price_inr * quantity)
            if new_total > budget_limit:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Budget exceeded: cart total would be INR {new_total} over saved budget INR {budget_limit}",
                )
        item.quantity = quantity
        cart.version += 1
        db.commit()
    return get_cart(db, user_id)


def remove_item(db: Session, user_id: UUID, item_id: UUID) -> CartResponse:
    _lock_user(db, user_id)
    cart = _active_cart(db, user_id, lock=True)
    if cart is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    item = db.scalar(
        select(CartItem)
        .where(CartItem.id == item_id, CartItem.cart_id == cart.id)
        .with_for_update()
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    db.delete(item)
    cart.version += 1
    db.commit()
    return get_cart(db, user_id)


def clear_cart(db: Session, user_id: UUID) -> CartResponse:
    _lock_user(db, user_id)
    cart = _active_cart(db, user_id, lock=True)
    if cart is None:
        return get_cart(db, user_id)
    db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
    cart.version += 1
    db.commit()
    return get_cart(db, user_id)
