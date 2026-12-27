"""
Pydantic schemas for request validation and response serialization.
Separating schemas from models keeps the API contract explicit.
"""

from __future__ import annotations
from datetime import datetime
from typing import List, Optional, Any
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


ALLOWED_DIETS = {"veg", "nonveg", "jain", "eggetarian"}


# ---------------------------------------------------------------------------
# Auth / User
# ---------------------------------------------------------------------------

class UserRegister(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=100)
    city: Optional[str] = None
    delivery_address: Optional[str] = None
    diet: str = Field(default="nonveg")
    allergens: List[str] = Field(default_factory=list)
    default_budget: float = Field(default=500.0, gt=0)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        if v not in ALLOWED_DIETS:
            raise ValueError(f"diet must be one of {sorted(ALLOWED_DIETS)}")
        return v


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    city: Optional[str] = None
    delivery_address: Optional[str] = None
    diet: str
    allergens: List[str]
    default_budget: float
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    created_at: datetime


class UserUpdate(BaseModel):
    name: Optional[str] = None
    city: Optional[str] = None
    delivery_address: Optional[str] = None
    diet: Optional[str] = None
    allergens: Optional[List[str]] = None
    default_budget: Optional[float] = Field(default=None, gt=0)
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if v not in ALLOWED_DIETS:
            raise ValueError(f"diet must be one of {sorted(ALLOWED_DIETS)}")
        return v


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ---------------------------------------------------------------------------
# Evaluation token
# ---------------------------------------------------------------------------

class EvalTokenRequest(BaseModel):
    diet: str = Field(default="nonveg")
    allergens: List[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru")
    budget: float = Field(default=500.0, gt=0)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        if v not in ALLOWED_DIETS:
            raise ValueError(f"diet must be one of {sorted(ALLOWED_DIETS)}")
        return v


class EvalTokenResponse(BaseModel):
    token: str


# ---------------------------------------------------------------------------
# Restaurant
# ---------------------------------------------------------------------------

class RestaurantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str
    cuisine: str
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    rating: float
    price_range: str
    has_veg: bool
    is_open: bool
    prep_time_minutes: int
    phone: Optional[str] = None
    # NOTE: description is NOT returned in list responses to prevent
    # prompt-injection content reaching the AI.
    image_url: Optional[str] = None
    opens_at: str
    closes_at: str
    min_order: float
    delivery_charge: float
    estimated_delivery_minutes: Optional[int] = None   # calculated per request


class RestaurantListResponse(BaseModel):
    items: List[RestaurantResponse]
    total: int
    page: int
    page_size: int


class RestaurantDetail(RestaurantResponse):
    # Description only included in full detail view, never in search results.
    # Frontend must NOT pass this to the AI.
    description: Optional[str] = None


# ---------------------------------------------------------------------------
# Dish
# ---------------------------------------------------------------------------

class DishResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    name: str
    description: Optional[str] = None
    price: float
    veg_type: str           # veg | nonveg | egg
    is_jain_friendly: bool
    spice_level: str        # mild | medium | spicy
    allergens: List[str]
    prep_time_minutes: int
    rating: float
    is_available: bool
    calories: Optional[int] = None
    image_url: Optional[str] = None
    category: Optional[str] = None


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------

class CartItemAdd(BaseModel):
    dish_id: str
    quantity: int = Field(..., ge=1, le=50)


class CartItemUpdate(BaseModel):
    quantity: int = Field(..., ge=1, le=50)


class CartItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    quantity: int
    unit_price: float
    total_price: float
    veg_type: str
    allergens: List[str]


class CartResponse(BaseModel):
    items: List[CartItemResponse]
    item_count: int
    subtotal: float
    delivery_charge: float
    total: float
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None


# ---------------------------------------------------------------------------
# Order
# ---------------------------------------------------------------------------

class OrderPreviewResponse(BaseModel):
    cart: CartResponse
    restaurant_name: Optional[str] = None
    estimated_delivery_minutes: Optional[int] = None
    dietary_ok: bool
    allergen_ok: bool
    dietary_issues: List[str]
    allergen_issues: List[str]
    needs_extra_confirmation: bool = False
    confirmation_id: str
    confirmation_expires_at: datetime
    total: float


class OrderPlaceRequest(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    dish_id: str
    dish_name: str
    quantity: int
    unit_price: float
    total_price: float


class OrderStatusHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str
    changed_at: datetime
    note: Optional[str] = None


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    restaurant_id: str
    restaurant_name: Optional[str] = None
    status: str
    subtotal: float
    delivery_charge: float
    total: float
    delivery_address: Optional[str] = None
    estimated_delivery_minutes: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    items: List[OrderItemResponse]
    status_history: List[OrderStatusHistoryResponse]


class OrderCancelResponse(BaseModel):
    success: bool
    message: str
    order_id: int
    new_status: str


# ---------------------------------------------------------------------------
# Generic
# ---------------------------------------------------------------------------

class MessageResponse(BaseModel):
    message: str


class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    page_size: int
