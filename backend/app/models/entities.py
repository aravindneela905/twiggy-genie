"""Database foundation. Dataset-owned IDs remain string identifiers."""

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class DietaryPreference(str, enum.Enum):
    VEG = "veg"
    JAIN = "jain"
    EGGETARIAN = "eggetarian"
    NONVEG = "nonveg"


class OrderState(str, enum.Enum):
    DRAFT = "draft"
    PLACED = "placed"
    ACCEPTED = "accepted"
    PREPARING = "preparing"
    READY = "ready"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    profile: Mapped["UserProfile"] = relationship(back_populates="user", uselist=False)
    preferences: Mapped[list["UserPreference"]] = relationship(back_populates="user")
    cart: Mapped["Cart | None"] = relationship(back_populates="user", uselist=False)


class UserProfile(TimestampMixin, Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    delivery_address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(120), index=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    dietary_preference: Mapped[DietaryPreference] = mapped_column(
        Enum(DietaryPreference, name="dietary_preference", values_callable=lambda e: [x.value for x in e]),
        nullable=False,
        server_default=DietaryPreference.VEG.value,
    )
    allergens: Mapped[list[str]] = mapped_column(ARRAY(String(80)), nullable=False, server_default=text("'{}'"))
    default_budget_inr: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    user: Mapped[User] = relationship(back_populates="profile")

    __table_args__ = (
        CheckConstraint("latitude IS NULL OR latitude BETWEEN -90 AND 90", name="ck_profile_latitude"),
        CheckConstraint("longitude IS NULL OR longitude BETWEEN -180 AND 180", name="ck_profile_longitude"),
        CheckConstraint("default_budget_inr IS NULL OR default_budget_inr >= 0", name="ck_profile_budget_nonnegative"),
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="ck_profile_coordinates_pair"),
    )


class Restaurant(TimestampMixin, Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String(8), primary_key=True)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    cuisine: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    rating: Mapped[Decimal] = mapped_column(Numeric(2, 1), nullable=False)
    open_hours: Mapped[str] = mapped_column(String(30), nullable=False)
    price_band: Mapped[int] = mapped_column(Integer, nullable=False)
    is_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    address: Mapped[str | None] = mapped_column(Text)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))

    dishes: Mapped[list["Dish"]] = relationship(back_populates="restaurant")

    __table_args__ = (
        CheckConstraint(
            "(latitude IS NULL) = (longitude IS NULL)",
            name="ck_restaurant_coordinates_pair",
        ),
        CheckConstraint(
            "rating >= 0 AND rating <= 5",
            name="ck_restaurant_rating_range",
        ),
        CheckConstraint(
            "price_band BETWEEN 1 AND 3",
            name="ck_restaurant_price_band_range",
        ),
    )


class Dish(TimestampMixin, Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(String(8), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(
        String(8),
        ForeignKey("restaurants.id", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    dietary_classification: Mapped[DietaryPreference] = mapped_column(
        Enum(
            DietaryPreference,
            name="dish_dietary_classification",
            values_callable=lambda e: [x.value for x in e],
        ),
        nullable=False,
    )

    jain_friendly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    spice_level: Mapped[int] = mapped_column(Integer, nullable=False)
    allergens: Mapped[list[str]] = mapped_column(
        ARRAY(String(80)),
        nullable=False,
        server_default=text("'{}'"),
    )
    price_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    preparation_time_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    rating: Mapped[Decimal] = mapped_column(Numeric(2, 1), nullable=False)

    restaurant: Mapped[Restaurant] = relationship(back_populates="dishes")

    __table_args__ = (
        Index(
            "ix_dishes_restaurant_diet_price",
            "restaurant_id",
            "dietary_classification",
            "price_inr",
        ),
        Index("ix_dishes_allergens", "allergens", postgresql_using="gin"),
        CheckConstraint("price_inr >= 0", name="ck_dish_price_nonnegative"),
        CheckConstraint(
            "preparation_time_minutes > 0",
            name="ck_dish_prep_positive",
        ),
        CheckConstraint("spice_level BETWEEN 0 AND 5", name="ck_dish_spice_level_range"),
        CheckConstraint(
            "rating >= 0 AND rating <= 5",
            name="ck_dish_rating_range",
        ),
    )


class Cart(TimestampMixin, Base):
    __tablename__ = "carts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    user: Mapped[User] = relationship(back_populates="cart")
    items: Mapped[list["CartItem"]] = relationship(back_populates="cart", cascade="all, delete-orphan")

    __table_args__ = (
        Index("uq_carts_one_active_per_user", "user_id", unique=True, postgresql_where=text("active")),
        CheckConstraint("version >= 0", name="ck_cart_version_nonnegative"),
    )


class CartItem(TimestampMixin, Base):
    __tablename__ = "cart_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cart_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("carts.id", ondelete="CASCADE"), nullable=False)
    dish_id: Mapped[str] = mapped_column(String(8), ForeignKey("dishes.id", ondelete="RESTRICT"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    cart: Mapped[Cart] = relationship(back_populates="items")

    __table_args__ = (
        UniqueConstraint("cart_id", "dish_id", name="uq_cart_item_dish"),
        CheckConstraint("quantity > 0", name="ck_cart_item_quantity_positive"),
    )


class OrderPreview(TimestampMixin, Base):
    __tablename__ = "order_previews"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    cart_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    total_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmation_token_hash: Mapped[str | None] = mapped_column(String(128), unique=True)
    __table_args__ = (Index("ix_order_previews_user_expiry", "user_id", "expires_at"),)


class Order(TimestampMixin, Base):
    __tablename__ = "orders"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    preview_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("order_previews.id", ondelete="RESTRICT"), unique=True)
    status: Mapped[OrderState] = mapped_column(
        Enum(OrderState, name="order_state", values_callable=lambda e: [x.value for x in e]),
        nullable=False,
        default=OrderState.PLACED,
    )
    total_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    estimated_delivery_minutes: Mapped[int | None] = mapped_column(Integer)
    delivery_address_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_latitude_snapshot: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    delivery_longitude_snapshot: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    history: Mapped[list["OrderStatusHistory"]] = relationship(back_populates="order", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint(
            "estimated_delivery_minutes IS NULL OR estimated_delivery_minutes > 0",
            name="ck_order_eta_positive",
        ),
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    dish_id: Mapped[str] = mapped_column(String(8), ForeignKey("dishes.id", ondelete="RESTRICT"), nullable=False)
    restaurant_id: Mapped[str] = mapped_column(String(8), ForeignKey("restaurants.id", ondelete="RESTRICT"), nullable=False)
    dish_name_snapshot: Mapped[str] = mapped_column(String(250), nullable=False)
    unit_price_inr_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    dietary_snapshot: Mapped[str] = mapped_column(String(30), nullable=False)
    allergens_snapshot: Mapped[list[str]] = mapped_column(ARRAY(String(80)), nullable=False)
    order: Mapped[Order] = relationship(back_populates="items")

    __table_args__ = (
        CheckConstraint("unit_price_inr_snapshot >= 0", name="ck_order_item_price_nonnegative"),
        CheckConstraint("quantity > 0", name="ck_order_item_quantity_positive"),
    )


class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[OrderState] = mapped_column(
        Enum(OrderState, name="order_state", values_callable=lambda e: [x.value for x in e]), nullable=False
    )
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    order: Mapped[Order] = relationship(back_populates="history")

    __table_args__ = (Index("ix_order_status_history_order_created", "order_id", "created_at"),)


class UserPreference(TimestampMixin, Base):
    __tablename__ = "user_preferences"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    key: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    user: Mapped[User] = relationship(back_populates="preferences")

    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_user_preference_key"),)

class ChatConversation(TimestampMixin, Base):
    __tablename__ = "chat_conversations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    messages: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    pending_confirmation_id: Mapped[str | None] = mapped_column(String(128))
    pending_total_inr: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    awaiting_high_value_confirmation: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )

    __table_args__ = (
        Index("ix_chat_conversations_user_updated", "user_id", "updated_at"),
    )
