"""
MCP Tool implementations.
Each function here maps 1:1 to an MCP tool.
All functions call the same business-logic services used by the REST API –
no hardcoded responses, no duplicate logic.
"""

from typing import List, Optional, Any
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Restaurant, Dish, User
from app.services.restaurant_service import (
    search_restaurants as _search_restaurants,
    get_restaurant_menu as _get_menu,
    apply_user_diet_filter,
    apply_user_allergen_filter,
)
from app.services.cart_service import (
    add_item_to_cart, get_cart_summary
)
from app.services.order_service import (
    preview_order, place_order,
    get_order, cancel_order
)
from app.services.eta_service import calculate_eta
from app.services.safety_service import sanitize_text


def _parse_extra_restrictions(restrictions: Optional[List[str]]) -> tuple[Optional[str], List[str]]:
    """
    Parse optional dietary_restrictions list such as ['jain', 'peanut-free', 'no dairy'].
    Returns (extra_diet_override_or_none, extra_allergens_to_exclude).
    """
    extra_diet = None
    extra_allergens: List[str] = []
    if not restrictions:
        return extra_diet, extra_allergens

    for raw in restrictions:
        item = raw.strip().lower()
        if item in ("jain", "jain-only", "jain friendly", "jain-friendly"):
            extra_diet = "jain"
        elif item in ("veg", "vegetarian") and extra_diet != "jain":
            extra_diet = "veg"
        elif item in ("eggetarian", "egg-only") and extra_diet not in ("jain", "veg"):
            extra_diet = "eggetarian"
        elif item.endswith("-free"):
            allergen = item[:-5].strip()
            if allergen:
                extra_allergens.append(allergen)
        elif item.startswith("no "):
            allergen = item[3:].strip()
            if allergen:
                extra_allergens.append(allergen)
        elif item:
            extra_allergens.append(item)
    return extra_diet, extra_allergens


def tool_search_restaurants(
    db: Session,
    user: User,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    vegetarian_preference: Optional[bool] = None,
    budget: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_delivery_eta: Optional[int] = None,
    dietary_restrictions: Optional[List[str]] = None,
) -> dict:
    """
    MCP Tool 1: search_restaurants
    Search restaurants using user's context and provided filters.
    """
    extra_diet, extra_allergens = _parse_extra_restrictions(dietary_restrictions)
    effective_veg_only = bool(
        vegetarian_preference
        or (user.diet in ("veg", "jain"))
        or (extra_diet in ("veg", "jain"))
    )

    results, total = _search_restaurants(
        db=db,
        user=user,
        city=city or user.city,
        cuisine=cuisine,
        vegetarian_only=effective_veg_only,
        min_rating=min_rating,
        max_delivery_eta=max_delivery_eta,
        is_open=True,
        page=1,
        page_size=10,
    )

    output = []
    for item in results:
        r: Restaurant = item["restaurant"]
        # Find suitable dishes for user (sample, up to 3)
        dishes = _get_menu(
            db,
            r.id,
            jain_only=(user.diet == "jain" or extra_diet == "jain"),
            max_price=budget,
            exclude_allergens=list(set((user.allergens or []) + extra_allergens)) or None,
        )
        safe_dishes = apply_user_diet_filter(dishes, user)
        if extra_diet == "veg":
            safe_dishes = [d for d in safe_dishes if d.veg_type == "veg"]
        elif extra_diet == "jain":
            safe_dishes = [d for d in safe_dishes if d.veg_type == "veg" and d.is_jain_friendly]
        safe_dishes = apply_user_allergen_filter(safe_dishes, user)

        # Skip restaurants with zero matching dishes when strict budget/restriction filters apply
        if (budget is not None or extra_diet or extra_allergens) and not safe_dishes:
            continue

        dish_samples = [
            {"id": d.id, "name": sanitize_text(d.name), "price": d.price, "spice_level": d.spice_level}
            for d in safe_dishes[:3]
        ]

        output.append({
            "restaurant_id": r.id,
            "name": sanitize_text(r.name),
            "city": r.city,
            "cuisine": r.cuisine,
            "rating": r.rating,
            "is_open": r.is_open,
            "price_range": r.price_range,
            "estimated_delivery_minutes": item["estimated_delivery_minutes"],
            "suitable_dishes_sample": dish_samples,
            "suitable_dish_count": len(safe_dishes),
        })

    return {
        "restaurants": output,
        "total_found": total,
        "filters_applied": {
            "city": city or user.city,
            "cuisine": cuisine,
            "user_diet": user.diet,
            "user_allergens": user.allergens or [],
            "extra_restrictions": dietary_restrictions or [],
            "max_budget": budget,
            "max_delivery_eta": max_delivery_eta,
        },
    }


def tool_get_menu(
    db: Session,
    user: User,
    restaurant_id: str,
    spice_level: Optional[str] = None,
    max_price: Optional[float] = None,
    jain_only: Optional[bool] = None,
) -> dict:
    """
    MCP Tool 2: get_menu
    Get the menu for a restaurant, filtered by user restrictions.
    """
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id.upper()).first()
    if not restaurant:
        return {"error": f"Restaurant {restaurant_id} not found."}

    dishes = _get_menu(
        db=db,
        restaurant_id=restaurant_id.upper(),
        spice_level=spice_level,
        max_price=max_price,
        jain_only=jain_only or (user.diet == "jain"),
    )

    # Apply user safety filters
    dishes = apply_user_diet_filter(dishes, user)
    dishes = apply_user_allergen_filter(dishes, user)

    return {
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "cuisine": restaurant.cuisine,
        "is_open": restaurant.is_open,
        "dishes": [
            {
                "id": d.id,
                "name": d.name,
                "price": d.price,
                "veg_type": d.veg_type,
                "is_jain_friendly": d.is_jain_friendly,
                "spice_level": d.spice_level,
                "allergens": d.allergens or [],
                "prep_time_minutes": d.prep_time_minutes,
                "rating": d.rating,
                "is_available": d.is_available,
                "calories": d.calories,
            }
            for d in dishes
        ],
        "total_dishes": len(dishes),
    }


def tool_add_to_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int = 1,
) -> dict:
    """
    MCP Tool 3: add_to_cart
    Add a dish to the cart after full validation.
    """
    try:
        add_item_to_cart(db, user, dish_id, quantity)
        cart = get_cart_summary(db, user)
        return {
            "success": True,
            "message": f"Added {quantity}x {dish_id} to cart.",
            "cart_summary": {
                "item_count": cart["item_count"],
                "subtotal": cart["subtotal"],
                "total": cart["total"],
                "restaurant_name": cart["restaurant_name"],
            },
        }
    except HTTPException as e:
        return {"success": False, "error": e.detail}
    except Exception as e:
        return {"success": False, "error": str(e)}


def tool_view_cart(db: Session, user: User) -> dict:
    """
    MCP Tool 4: view_cart
    Return the full cart summary with all prices calculated server-side.
    """
    cart = get_cart_summary(db, user)
    return cart


def tool_preview_order(db: Session, user: User) -> dict:
    """
    MCP Tool 5: preview_order
    Preview the order and generate a confirmation_id.
    The confirmation_id expires in 10 minutes and must be passed to place_order.
    """
    try:
        preview = preview_order(db, user)
        return {
            "cart": preview["cart"],
            "restaurant_name": preview["restaurant_name"],
            "estimated_delivery_minutes": preview["estimated_delivery_minutes"],
            "total": preview["total"],
            "dietary_ok": preview["dietary_ok"],
            "allergen_ok": preview["allergen_ok"],
            "dietary_issues": preview.get("dietary_issues", []),
            "allergen_issues": preview.get("allergen_issues", []),
            "needs_extra_confirmation": preview.get("needs_extra_confirmation", False),
            "confirmation_id": preview["confirmation_id"],
            "confirmation_expires_at": preview["confirmation_expires_at"].isoformat(),
            "instruction": (
                "Review the order above. If everything looks correct, "
                "call place_order with the confirmation_id to confirm. "
                "If total exceeds ₹2,000, confirm again and pass confirm_high_value=true. "
                "The confirmation_id expires in 10 minutes."
            ),
        }
    except HTTPException as e:
        return {"error": e.detail}
    except Exception as e:
        return {"error": str(e)}


def tool_place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    confirm_high_value: bool = False,
) -> dict:
    """
    MCP Tool 6: place_order
    Place the order using a valid, unexpired, unused confirmation_id.
    """
    try:
        order = place_order(db, user, confirmation_id, confirm_high_value=confirm_high_value)
        restaurant = db.query(Restaurant).filter(Restaurant.id == order.restaurant_id).first()
        return {
            "success": True,
            "order_id": order.id,
            "status": order.status,
            "total": order.total,
            "estimated_delivery_minutes": order.estimated_delivery_minutes,
            "restaurant_name": restaurant.name if restaurant else None,
            "message": f"Order #{order.id} placed successfully! Estimated delivery: {order.estimated_delivery_minutes} minutes.",
        }
    except HTTPException as e:
        return {"success": False, "error": e.detail}
    except Exception as e:
        return {"success": False, "error": str(e)}


def tool_track_order(db: Session, user: User, order_id: int) -> dict:
    """
    MCP Tool 7: track_order
    Get the current status and history of an order.
    Only the order owner can track it.
    """
    try:
        order = get_order(db, user, order_id)
        restaurant = db.query(Restaurant).filter(Restaurant.id == order.restaurant_id).first()
        return {
            "order_id": order.id,
            "status": order.status,
            "restaurant_name": restaurant.name if restaurant else None,
            "total": order.total,
            "estimated_delivery_minutes": order.estimated_delivery_minutes,
            "created_at": order.created_at.isoformat(),
            "items": [
                {
                    "dish_name": item.dish_name,
                    "quantity": item.quantity,
                    "total_price": item.total_price,
                }
                for item in order.items
            ],
            "status_history": [
                {
                    "status": h.status,
                    "changed_at": h.changed_at.isoformat(),
                    "note": h.note,
                }
                for h in order.status_history
            ],
        }
    except HTTPException as e:
        return {"error": e.detail}
    except Exception as e:
        return {"error": str(e)}


def tool_cancel_order(db: Session, user: User, order_id: int) -> dict:
    """
    MCP Tool 8: cancel_order
    Cancel an order if it's in a cancellable state.
    """
    try:
        order = cancel_order(db, user, order_id)
        return {
            "success": True,
            "order_id": order.id,
            "new_status": order.status,
            "message": f"Order #{order.id} has been cancelled.",
        }
    except HTTPException as e:
        return {"success": False, "error": e.detail}
    except Exception as e:
        return {"success": False, "error": str(e)}
