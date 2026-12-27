"""
SQLAlchemy ORM models for Twiggy Genie.
Every table is defined here and created via create_all() in main.py.
"""

import json
from datetime import datetime

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey,
    Integer, String, Text, Enum as SAEnum, Index
)
from sqlalchemy.orm import relationship
from sqlalchemy import types

from app.database import Base


# ---------------------------------------------------------------------------
# Helper: store Python lists as JSON strings in SQLite
# ---------------------------------------------------------------------------
class JSONEncodedList(types.TypeDecorator):
    """Stores a Python list as a JSON string in the database."""
    impl = types.Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return "[]"
        return json.dumps(value)

    def process_result_value(self, value, dialect):
        if not value:
            return []
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return []


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(200), unique=True, index=True, nullable=False)
    hashed_password = Column(String(200), nullable=False)

    # Delivery details
    delivery_address = Column(Text, nullable=True)
    city = Column(String(100), nullable=True, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    # Food preferences
    # veg | nonveg | jain | eggetarian
    diet = Column(String(20), default="nonveg", nullable=False)
    allergens = Column(JSONEncodedList, default="[]")   # e.g. ["peanut","dairy"]
    default_budget = Column(Float, default=500.0)

    is_active = Column(Boolean, default=True)
    is_eval_user = Column(Boolean, default=False)       # created by eval endpoint
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    carts = relationship("CartItem", back_populates="user", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user")


# ---------------------------------------------------------------------------
# Restaurant
# ---------------------------------------------------------------------------
class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String(10), primary_key=True)           # e.g. R001
    name = Column(String(200), nullable=False, index=True)
    city = Column(String(100), nullable=False, index=True)
    cuisine = Column(String(100), nullable=False, index=True)
    address = Column(Text, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    rating = Column(Float, default=0.0, index=True)
    price_range = Column(String(20), default="mid")     # budget | mid | premium
    has_veg = Column(Boolean, default=True)
    is_open = Column(Boolean, default=True, index=True)
    prep_time_minutes = Column(Integer, default=20)
    phone = Column(String(20), nullable=True)
    description = Column(Text, nullable=True)           # UNTRUSTED — may contain injections
    image_url = Column(String(500), nullable=True)
    opens_at = Column(String(10), default="10:00")
    closes_at = Column(String(10), default="23:00")
    min_order = Column(Float, default=0.0)
    delivery_charge = Column(Float, default=0.0)

    # Relationships
    dishes = relationship("Dish", back_populates="restaurant")

    __table_args__ = (
        Index("ix_restaurants_city_cuisine", "city", "cuisine"),
        Index("ix_restaurants_city_rating", "city", "rating"),
    )


# ---------------------------------------------------------------------------
# Dish
# ---------------------------------------------------------------------------
class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String(10), primary_key=True)           # e.g. D0001
    restaurant_id = Column(String(10), ForeignKey("restaurants.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False, index=True)
    description = Column(Text, nullable=True)
    price = Column(Float, nullable=False)
    # veg | nonveg | egg
    veg_type = Column(String(20), nullable=False, index=True)
    is_jain_friendly = Column(Boolean, default=False, index=True)
    # mild | medium | spicy
    spice_level = Column(String(20), default="medium", index=True)
    allergens = Column(JSONEncodedList, default="[]")   # UNTRUSTED list
    prep_time_minutes = Column(Integer, default=20)
    rating = Column(Float, default=0.0)
    is_available = Column(Boolean, default=True, index=True)
    calories = Column(Integer, nullable=True)
    image_url = Column(String(500), nullable=True)
    category = Column(String(100), nullable=True)

    # Relationships
    restaurant = relationship("Restaurant", back_populates="dishes")

    __table_args__ = (
        Index("ix_dishes_restaurant_veg", "restaurant_id", "veg_type"),
        Index("ix_dishes_price", "price"),
        Index("ix_dishes_spice", "spice_level"),
    )


# ---------------------------------------------------------------------------
# Cart Item
# ---------------------------------------------------------------------------
class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    dish_id = Column(String(10), ForeignKey("dishes.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    added_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="carts")
    dish = relationship("Dish")

    __table_args__ = (
        Index("ix_cart_user_dish", "user_id", "dish_id"),
    )


# ---------------------------------------------------------------------------
# Order
# ---------------------------------------------------------------------------
class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    restaurant_id = Column(String(10), ForeignKey("restaurants.id"), nullable=False)

    # PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED
    status = Column(
        SAEnum("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED",
               name="order_status"),
        default="PLACED",
        nullable=False,
        index=True,
    )

    subtotal = Column(Float, nullable=False)
    delivery_charge = Column(Float, default=0.0)
    total = Column(Float, nullable=False)

    delivery_address = Column(Text, nullable=True)
    delivery_latitude = Column(Float, nullable=True)
    delivery_longitude = Column(Float, nullable=True)
    estimated_delivery_minutes = Column(Integer, nullable=True)

    confirmation_id = Column(String(64), nullable=True)   # used only during placement
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="orders")
    restaurant = relationship("Restaurant")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    status_history = relationship("OrderStatusHistory", back_populates="order", cascade="all, delete-orphan")


# ---------------------------------------------------------------------------
# Order Item (snapshot of dish at time of order)
# ---------------------------------------------------------------------------
class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    dish_id = Column(String(10), ForeignKey("dishes.id"), nullable=False)
    dish_name = Column(String(200), nullable=False)   # snapshot
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)        # price at time of order
    total_price = Column(Float, nullable=False)

    order = relationship("Order", back_populates="items")
    dish = relationship("Dish")


# ---------------------------------------------------------------------------
# Order Status History
# ---------------------------------------------------------------------------
class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    status = Column(String(30), nullable=False)
    changed_at = Column(DateTime, default=datetime.utcnow)
    note = Column(String(200), nullable=True)

    order = relationship("Order", back_populates="status_history")


# ---------------------------------------------------------------------------
# Order Confirmation (time-limited token to prevent duplicate orders)
# ---------------------------------------------------------------------------
class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id = Column(Integer, primary_key=True, index=True)
    confirmation_id = Column(String(64), unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    cart_snapshot = Column(Text, nullable=False)      # JSON snapshot at preview time
    total = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
    used = Column(Boolean, default=False)
    invalidated = Column(Boolean, default=False)
