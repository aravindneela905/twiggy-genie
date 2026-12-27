"""Cart and order API schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.entities import OrderState


class CartItemCreate(BaseModel):
    dish_id: str = Field(min_length=1, max_length=8)
    quantity: int = Field(gt=0, le=99)


class CartItemQuantityUpdate(BaseModel):
    quantity: int = Field(gt=0, le=99)


class CartItemResponse(BaseModel):
    item_id: UUID
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    quantity: int
    unit_price_inr: Decimal
    subtotal_inr: Decimal
    dietary_classification: str
    allergens: list[str]


class CartResponse(BaseModel):
    cart_id: UUID | None
    version: int
    items: list[CartItemResponse]
    total_inr: Decimal


class OrderPreviewResponse(BaseModel):
    confirmation_id: str
    expires_at: datetime
    items: list[CartItemResponse]
    total_inr: Decimal
    delivery_address: str | None
    city: str | None
    estimated_delivery_minutes: int | None


class OrderCreateRequest(BaseModel):
    confirmation_id: str = Field(min_length=20, max_length=200)


class OrderItemResponse(BaseModel):
    dish_id: str
    restaurant_id: str
    dish_name: str
    unit_price_inr: Decimal
    quantity: int
    subtotal_inr: Decimal
    dietary_classification: str
    allergens: list[str]


class OrderStatusHistoryResponse(BaseModel):
    status: OrderState
    note: str | None
    created_at: datetime


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: OrderState
    total_inr: Decimal
    estimated_delivery_minutes: int | None
    delivery_address: str | None
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemResponse]
    status_history: list[OrderStatusHistoryResponse]


class OrderListResponse(BaseModel):
    orders: list[OrderResponse]
