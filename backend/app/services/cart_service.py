"""
Cart service – manages cart items for a user.
All prices are calculated server-side; never trust client-supplied prices.
"""

from typing import List, Tuple, Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models import CartItem, Dish, OrderConfirmation, Restaurant, User
from app.services.safety_service import validate_dish_for_user


def _invalidate_user_confirmations(db: Session, user_id: int) -> None:
    """Invalidate any unused order confirmation IDs whenever the cart changes."""
    db.query(OrderConfirmation).filter(
        OrderConfirmation.user_id == user_id,
        OrderConfirmation.used == False,
        OrderConfirmation.invalidated == False,
    ).update({"invalidated": True})


def _get_dish_or_404(db: Session, dish_id: str) -> Dish:
    dish = db.query(Dish).filter(Dish.id == dish_id).first()
    if not dish:
        raise HTTPException(status_code=404, detail=f"Dish {dish_id} not found.")
    return dish


def add_item_to_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int,
) -> CartItem:
    """
    Add a dish to the user's cart after validating:
    1. Dish exists and is available.
    2. Restaurant is open.
    3. User's dietary restrictions.
    4. User's allergen restrictions.
    5. Cart currently only supports one restaurant.
    """
    if quantity < 1:
        raise HTTPException(status_code=400, detail="Quantity must be at least 1.")

    dish = _get_dish_or_404(db, dish_id)

    if not dish.is_available:
        raise HTTPException(status_code=400, detail=f"Dish '{dish.name}' is not currently available.")

    restaurant = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found.")
    if not restaurant.is_open:
        raise HTTPException(status_code=400, detail=f"Restaurant '{restaurant.name}' is currently closed.")

    # Validate against user restrictions
    ok, issues = validate_dish_for_user(dish, user)
    if not ok:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot add item: {'; '.join(issues)}",
        )

    # Check if cart already has items from a DIFFERENT restaurant
    existing_items = db.query(CartItem).filter(CartItem.user_id == user.id).all()
    if existing_items:
        existing_dish = db.query(Dish).filter(Dish.id == existing_items[0].dish_id).first()
        if existing_dish and existing_dish.restaurant_id != dish.restaurant_id:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Your cart already has items from '{existing_dish.restaurant_id}'. "
                    "Please clear your cart before ordering from a different restaurant."
                ),
            )

    # Update existing item or add new one
    existing = db.query(CartItem).filter(
        CartItem.user_id == user.id,
        CartItem.dish_id == dish_id,
    ).first()

    if existing:
        new_qty = existing.quantity + quantity
        if new_qty > 50:
            raise HTTPException(status_code=400, detail="Maximum quantity per dish is 50.")
        existing.quantity = new_qty
        _invalidate_user_confirmations(db, user.id)
        db.commit()
        db.refresh(existing)
        return existing

    if quantity > 50:
        raise HTTPException(status_code=400, detail="Maximum quantity per dish is 50.")

    item = CartItem(
        user_id=user.id,
        dish_id=dish_id,
        quantity=quantity,
    )
    db.add(item)
    _invalidate_user_confirmations(db, user.id)
    db.commit()
    db.refresh(item)
    return item


def update_cart_item(
    db: Session,
    user: User,
    item_id: int,
    quantity: int,
) -> CartItem:
    """Update the quantity of a cart item after re-validating safety & availability."""
    item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.user_id == user.id,  # Enforce ownership
    ).first()

    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found.")

    if quantity < 1 or quantity > 50:
        raise HTTPException(status_code=400, detail="Quantity must be between 1 and 50.")

    dish = _get_dish_or_404(db, item.dish_id)
    if not dish.is_available:
        raise HTTPException(status_code=400, detail=f"Dish '{dish.name}' is no longer available.")

    restaurant = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
    if not restaurant or not restaurant.is_open:
        raise HTTPException(status_code=400, detail="Restaurant is currently closed.")

    ok, issues = validate_dish_for_user(dish, user)
    if not ok:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot update item: {'; '.join(issues)}",
        )

    item.quantity = quantity
    _invalidate_user_confirmations(db, user.id)
    db.commit()
    db.refresh(item)
    return item


def remove_cart_item(db: Session, user: User, item_id: int) -> None:
    """Remove a specific item from the cart."""
    item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.user_id == user.id,  # Enforce ownership
    ).first()

    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found.")

    db.delete(item)
    _invalidate_user_confirmations(db, user.id)
    db.commit()


def clear_cart(db: Session, user: User) -> None:
    """Remove all items from the user's cart."""
    db.query(CartItem).filter(CartItem.user_id == user.id).delete()
    _invalidate_user_confirmations(db, user.id)
    db.commit()


def get_cart_summary(db: Session, user: User) -> dict:
    """
    Build a full cart summary with prices calculated from the DB.
    Never uses prices supplied by the client.
    """
    items = db.query(CartItem).filter(CartItem.user_id == user.id).all()

    if not items:
        return {
            "items": [],
            "item_count": 0,
            "subtotal": 0.0,
            "delivery_charge": 0.0,
            "total": 0.0,
            "restaurant_id": None,
            "restaurant_name": None,
        }

    restaurant_id = None
    restaurant_name = None
    delivery_charge = 0.0
    subtotal = 0.0
    item_responses = []

    for ci in items:
        dish = db.query(Dish).filter(Dish.id == ci.dish_id).first()
        if not dish:
            continue

        if restaurant_id is None:
            restaurant_id = dish.restaurant_id
            restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
            if restaurant:
                restaurant_name = restaurant.name
                delivery_charge = restaurant.delivery_charge or 0.0

        line_total = round(dish.price * ci.quantity, 2)
        subtotal += line_total

        item_responses.append({
            "id": ci.id,
            "dish_id": dish.id,
            "dish_name": dish.name,
            "restaurant_id": dish.restaurant_id,
            "restaurant_name": restaurant_name,
            "quantity": ci.quantity,
            "unit_price": dish.price,
            "total_price": line_total,
            "veg_type": dish.veg_type,
            "allergens": dish.allergens or [],
        })

    subtotal = round(subtotal, 2)
    total = round(subtotal + delivery_charge, 2)
    total_qty = sum(item["quantity"] for item in item_responses)

    return {
        "items": item_responses,
        "item_count": total_qty,
        "subtotal": subtotal,
        "delivery_charge": delivery_charge,
        "total": total,
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant_name,
    }
