"""
Typed Pydantic input and output schemas for all 8 Twiggy Genie MCP tools.
Used for strict validation and JSON Schema generation for MCP clients.
"""

from typing import List, Optional, Any
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Tool 1: search_restaurants
# ---------------------------------------------------------------------------
class SearchRestaurantsInput(BaseModel):
    city: Optional[str] = Field(default=None, description="City name (defaults to user's city)")
    cuisine: Optional[str] = Field(default=None, description="Cuisine type (e.g. North Indian, Biryani)")
    vegetarian_preference: Optional[bool] = Field(default=None, description="Only vegetarian-friendly restaurants")
    budget: Optional[float] = Field(default=None, gt=0, description="Maximum price per dish in INR")
    min_rating: Optional[float] = Field(default=None, ge=0, le=5, description="Minimum restaurant rating (0-5)")
    max_delivery_eta: Optional[int] = Field(default=None, gt=0, description="Maximum delivery ETA in minutes")
    dietary_restrictions: Optional[List[str]] = Field(
        default=None,
        description="Extra restrictions (e.g. ['jain', 'peanut-free', 'gluten-free'])",
    )


class DishSummary(BaseModel):
    id: str
    name: str
    price: float
    spice_level: str


class RestaurantSearchItem(BaseModel):
    restaurant_id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    price_range: str
    estimated_delivery_minutes: int
    suitable_dishes_sample: List[DishSummary]
    suitable_dish_count: int


class SearchRestaurantsOutput(BaseModel):
    restaurants: List[RestaurantSearchItem]
    total_found: int
    filters_applied: dict


# ---------------------------------------------------------------------------
# Tool 2: get_menu
# ---------------------------------------------------------------------------
class GetMenuInput(BaseModel):
    restaurant_id: str = Field(..., min_length=1, description="Original restaurant ID (e.g. R001)")
    spice_level: Optional[str] = Field(default=None, pattern="^(mild|medium|spicy)$")
    max_price: Optional[float] = Field(default=None, gt=0)
    jain_only: Optional[bool] = Field(default=None)


class MenuDishOutput(BaseModel):
    id: str
    name: str
    price: float
    veg_type: str
    is_jain_friendly: bool
    spice_level: str
    allergens: List[str]
    prep_time_minutes: int
    rating: float
    is_available: bool
    calories: Optional[int] = None


class GetMenuOutput(BaseModel):
    restaurant_id: str
    restaurant_name: str
    cuisine: str
    is_open: bool
    dishes: List[MenuDishOutput]
    total_dishes: int


# ---------------------------------------------------------------------------
# Tool 3: add_to_cart
# ---------------------------------------------------------------------------
class AddToCartInput(BaseModel):
    dish_id: str = Field(..., min_length=1, description="Original dish ID (e.g. D0001)")
    quantity: int = Field(default=1, ge=1, le=50, description="Quantity to add (1-50)")


class AddToCartOutput(BaseModel):
    success: bool
    message: Optional[str] = None
    error: Optional[str] = None
    cart_summary: Optional[dict] = None


# ---------------------------------------------------------------------------
# Tool 4: view_cart
# ---------------------------------------------------------------------------
class ViewCartInput(BaseModel):
    pass


# ---------------------------------------------------------------------------
# Tool 5: preview_order
# ---------------------------------------------------------------------------
class PreviewOrderInput(BaseModel):
    pass


# ---------------------------------------------------------------------------
# Tool 6: place_order
# ---------------------------------------------------------------------------
class PlaceOrderInput(BaseModel):
    confirmation_id: str = Field(..., min_length=1, description="Valid confirmation ID from preview_order")
    confirm_high_value: bool = Field(
        default=False,
        description="Must be true to confirm orders exceeding ₹2,000",
    )


# ---------------------------------------------------------------------------
# Tool 7: track_order
# ---------------------------------------------------------------------------
class TrackOrderInput(BaseModel):
    order_id: int = Field(..., gt=0, description="Numeric order ID owned by the user")


# ---------------------------------------------------------------------------
# Tool 8: cancel_order
# ---------------------------------------------------------------------------
class CancelOrderInput(BaseModel):
    order_id: int = Field(..., gt=0, description="Numeric order ID owned by the user")


# ---------------------------------------------------------------------------
# Registry mapping MCP tool name -> Pydantic input schema
# ---------------------------------------------------------------------------
TOOL_INPUT_SCHEMAS: dict[str, type[BaseModel]] = {
    "search_restaurants": SearchRestaurantsInput,
    "get_menu": GetMenuInput,
    "add_to_cart": AddToCartInput,
    "view_cart": ViewCartInput,
    "preview_order": PreviewOrderInput,
    "place_order": PlaceOrderInput,
    "track_order": TrackOrderInput,
    "cancel_order": CancelOrderInput,
}

TOOL_DESCRIPTIONS: dict[str, str] = {
    "search_restaurants": (
        "Search for restaurants matching preferences. Automatically enforces the "
        "authenticated user's dietary and allergen restrictions."
    ),
    "get_menu": (
        "Get the menu for a restaurant by ID (e.g. R001). Filtered by user's "
        "dietary and allergen restrictions automatically."
    ),
    "add_to_cart": (
        "Add a dish to the cart after backend validation of diet, allergens, "
        "availability, restaurant open status, and server-side pricing."
    ),
    "view_cart": (
        "View the authenticated user's cart with server-calculated subtotal, "
        "delivery charge, and total."
    ),
    "preview_order": (
        "Preview the order, compute ETA, validate diet/allergens, and generate "
        "a time-limited one-time confirmation_id."
    ),
    "place_order": (
        "Place the order using a valid confirmation_id from preview_order. "
        "Orders over ₹2,000 require confirm_high_value=true."
    ),
    "track_order": (
        "Track the status, history, and ETA of an order owned by the authenticated user."
    ),
    "cancel_order": (
        "Cancel an order owned by the authenticated user if still in PLACED or ACCEPTED status."
    ),
}


def get_mcp_tools_manifest() -> List[dict[str, Any]]:
    """Return MCP tools/list metadata generated directly from Pydantic schemas."""
    tools = []
    for name, schema_cls in TOOL_INPUT_SCHEMAS.items():
        json_schema = schema_cls.model_json_schema()
        json_schema.pop("title", None)
        tools.append({
            "name": name,
            "description": TOOL_DESCRIPTIONS[name],
            "inputSchema": json_schema,
        })
    return tools
