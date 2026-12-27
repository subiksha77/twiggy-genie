"""
Order service – handles preview, placement, tracking, cancellation,
and the order-status lifecycle simulator.
"""

import json
import secrets
from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import (
    CartItem, Dish, Order, OrderItem, OrderStatusHistory,
    OrderConfirmation, Restaurant, User
)
from app.services.cart_service import get_cart_summary, clear_cart
from app.services.eta_service import calculate_eta
from app.services.safety_service import (
    validate_cart_for_user,
    validate_cart_for_user_detailed,
    needs_budget_confirmation,
)

# How long a confirmation ID is valid (minutes)
CONFIRMATION_TTL_MINUTES = 10

# Valid status transitions
VALID_TRANSITIONS = {
    "PLACED":           ["ACCEPTED", "CANCELLED"],
    "ACCEPTED":         ["PREPARING", "CANCELLED"],
    "PREPARING":        ["OUT_FOR_DELIVERY"],
    "OUT_FOR_DELIVERY": ["DELIVERED"],
    "DELIVERED":        [],
    "CANCELLED":        [],
}

# Statuses that allow cancellation by the user
CANCELLABLE_STATUSES = {"PLACED", "ACCEPTED"}


def preview_order(db: Session, user: User) -> dict:
    """
    Generate an order preview with:
    - Full cart summary
    - Delivery ETA
    - Dietary and allergen validation
    - A time-limited confirmation ID

    The confirmation ID must be passed to place_order().
    """
    cart = get_cart_summary(db, user)

    if not cart["items"]:
        raise HTTPException(status_code=400, detail="Your cart is empty.")

    # Validate all items in cart against user profile
    cart_items_with_dishes = []
    for ci_summary in cart["items"]:
        cart_item = db.query(CartItem).filter(
            CartItem.id == ci_summary["id"],
            CartItem.user_id == user.id,
        ).first()
        dish = db.query(Dish).filter(Dish.id == ci_summary["dish_id"]).first()
        if cart_item and dish:
            cart_items_with_dishes.append((cart_item, dish))

    dietary_issues, allergen_issues = validate_cart_for_user_detailed(cart_items_with_dishes, user)

    # Check restaurant is open and compute ETA = max(dish prep time) + travel time
    restaurant = None
    eta = None
    if cart["restaurant_id"]:
        restaurant = db.query(Restaurant).filter(Restaurant.id == cart["restaurant_id"]).first()
        if not restaurant:
            raise HTTPException(status_code=404, detail="Restaurant not found.")
        if not restaurant.is_open:
            raise HTTPException(
                status_code=400,
                detail=f"Restaurant '{restaurant.name}' is currently closed.",
            )
        dish_prep_times = [d.prep_time_minutes for _ci, d in cart_items_with_dishes if d.prep_time_minutes]
        prep_time = max(dish_prep_times) if dish_prep_times else restaurant.prep_time_minutes
        eta = calculate_eta(
            restaurant_lat=restaurant.latitude,
            restaurant_lng=restaurant.longitude,
            restaurant_city=restaurant.city,
            user_lat=user.latitude,
            user_lng=user.longitude,
            user_city=user.city,
            prep_time_minutes=prep_time,
        )

    # Generate confirmation ID and store it
    confirmation_id = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(minutes=CONFIRMATION_TTL_MINUTES)

    # Invalidate any old unused confirmations for this user
    db.query(OrderConfirmation).filter(
        OrderConfirmation.user_id == user.id,
        OrderConfirmation.used == False,
        OrderConfirmation.invalidated == False,
    ).update({"invalidated": True})

    confirmation = OrderConfirmation(
        confirmation_id=confirmation_id,
        user_id=user.id,
        cart_snapshot=json.dumps(cart["items"]),
        total=cart["total"],
        expires_at=expires_at,
    )
    db.add(confirmation)
    db.commit()

    return {
        "cart": cart,
        "restaurant_name": cart["restaurant_name"],
        "estimated_delivery_minutes": eta,
        "dietary_ok": len(dietary_issues) == 0,
        "allergen_ok": len(allergen_issues) == 0,
        "dietary_issues": dietary_issues,
        "allergen_issues": allergen_issues,
        "confirmation_id": confirmation_id,
        "confirmation_expires_at": expires_at,
        "total": cart["total"],
        "needs_extra_confirmation": needs_budget_confirmation(cart["total"]),
    }


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    confirm_high_value: bool = False,
) -> Order:
    """
    Place an order using a valid confirmation ID.
    Validates:
    1. Confirmation exists, belongs to this user, is not expired, not used, not invalidated.
    2. Cart has not changed since preview.
    3. Re-validates the cart against user restrictions and dish availability.
    4. Restaurant is still open.
    5. High-value orders (> ₹2,000) require explicit extra confirmation.
    6. Creates the order and clears the cart.
    """
    # Look up confirmation
    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.confirmation_id == confirmation_id,
        OrderConfirmation.user_id == user.id,
    ).first()

    if not confirmation:
        raise HTTPException(status_code=400, detail="Invalid confirmation ID.")
    if confirmation.used:
        raise HTTPException(status_code=400, detail="This confirmation has already been used.")
    if confirmation.invalidated:
        raise HTTPException(status_code=400, detail="This confirmation is no longer valid.")
    if datetime.utcnow() > confirmation.expires_at:
        raise HTTPException(
            status_code=400,
            detail=f"Confirmation expired at {confirmation.expires_at.isoformat()}. Please preview again.",
        )

    # Re-validate cart
    cart = get_cart_summary(db, user)
    if not cart["items"]:
        raise HTTPException(status_code=400, detail="Cart is empty. Cannot place order.")

    # Verify cart snapshot matches what was previewed
    try:
        snapshot = json.loads(confirmation.cart_snapshot)
        snap_sig = sorted((i["dish_id"], i["quantity"]) for i in snapshot)
        cart_sig = sorted((i["dish_id"], i["quantity"]) for i in cart["items"])
    except (ValueError, KeyError, TypeError):
        snap_sig, cart_sig = [], [("", -1)]

    if snap_sig != cart_sig or round(confirmation.total, 2) != round(cart["total"], 2):
        confirmation.invalidated = True
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="Cart or prices changed after preview. Please preview your order again.",
        )

    # Extra confirmation safeguard for orders exceeding ₹2,000
    if needs_budget_confirmation(cart["total"]) and not confirm_high_value:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Order total ₹{cart['total']} exceeds ₹2,000. "
                "Please re-confirm explicitly with confirm_high_value=true."
            ),
        )

    # Re-validate restrictions & availability
    cart_items_with_dishes = []
    for ci_summary in cart["items"]:
        cart_item = db.query(CartItem).filter(
            CartItem.id == ci_summary["id"],
            CartItem.user_id == user.id,
        ).first()
        dish = db.query(Dish).filter(Dish.id == ci_summary["dish_id"]).first()
        if not dish or not dish.is_available:
            raise HTTPException(
                status_code=400,
                detail=f"Dish '{ci_summary['dish_name']}' is no longer available.",
            )
        if cart_item and dish:
            cart_items_with_dishes.append((cart_item, dish))

    all_ok, issues = validate_cart_for_user(cart_items_with_dishes, user)
    if not all_ok:
        raise HTTPException(
            status_code=400,
            detail=f"Cart validation failed: {'; '.join(issues)}",
        )

    # Check restaurant is open
    restaurant_id = cart["restaurant_id"]
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=400, detail="Restaurant not found.")
    if not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail=f"Restaurant '{restaurant.name}' is now closed. Cannot place order.",
        )

    # Calculate ETA = max(dish prep time) + travel time
    dish_prep_times = [d.prep_time_minutes for _ci, d in cart_items_with_dishes if d.prep_time_minutes]
    prep_time = max(dish_prep_times) if dish_prep_times else restaurant.prep_time_minutes
    eta = calculate_eta(
        restaurant_lat=restaurant.latitude,
        restaurant_lng=restaurant.longitude,
        restaurant_city=restaurant.city,
        user_lat=user.latitude,
        user_lng=user.longitude,
        user_city=user.city,
        prep_time_minutes=prep_time,
    )

    # Create the Order
    order = Order(
        user_id=user.id,
        restaurant_id=restaurant_id,
        status="PLACED",
        subtotal=cart["subtotal"],
        delivery_charge=cart["delivery_charge"],
        total=cart["total"],
        delivery_address=user.delivery_address,
        delivery_latitude=user.latitude,
        delivery_longitude=user.longitude,
        estimated_delivery_minutes=eta,
        confirmation_id=confirmation_id,
    )
    db.add(order)
    db.flush()  # get order.id before adding items

    # Create OrderItems (snapshot of prices)
    for item in cart["items"]:
        order_item = OrderItem(
            order_id=order.id,
            dish_id=item["dish_id"],
            dish_name=item["dish_name"],
            quantity=item["quantity"],
            unit_price=item["unit_price"],
            total_price=item["total_price"],
        )
        db.add(order_item)

    # Record initial status history
    history = OrderStatusHistory(
        order_id=order.id,
        status="PLACED",
        note="Order placed by customer.",
    )
    db.add(history)

    # Mark confirmation as used
    confirmation.used = True

    # Clear the cart
    db.query(CartItem).filter(CartItem.user_id == user.id).delete()

    db.commit()
    db.refresh(order)
    return order


def get_order(db: Session, user: User, order_id: int) -> Order:
    """Get a specific order. Only the owner can view it."""
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id,  # Strict ownership check
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")

    return order


def get_user_orders(db: Session, user: User) -> list:
    """Get all orders for the authenticated user."""
    return db.query(Order).filter(Order.user_id == user.id).order_by(Order.created_at.desc()).all()


def cancel_order(db: Session, user: User, order_id: int) -> Order:
    """
    Cancel an order if it's in a cancellable state.
    Only PLACED and ACCEPTED orders can be cancelled.
    """
    order = get_order(db, user, order_id)

    if order.status not in CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel order in status '{order.status}'. "
                   f"Cancellation is only allowed before: {', '.join(sorted(CANCELLABLE_STATUSES))}.",
        )

    order.status = "CANCELLED"
    order.updated_at = datetime.utcnow()

    history = OrderStatusHistory(
        order_id=order.id,
        status="CANCELLED",
        note="Cancelled by customer.",
    )
    db.add(history)
    db.commit()
    db.refresh(order)
    return order


def advance_order_status(db: Session, order_id: int, user: Optional[User] = None) -> Order:
    """
    Advance the order to the next logical status.
    If user is provided, enforces strict ownership.
    """
    query = db.query(Order).filter(Order.id == order_id)
    if user is not None:
        query = query.filter(Order.user_id == user.id)
    order = query.first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")

    next_statuses = VALID_TRANSITIONS.get(order.status, [])
    # Pick the first valid non-cancel transition
    next_status = next((s for s in next_statuses if s != "CANCELLED"), None)

    if not next_status:
        raise HTTPException(
            status_code=400,
            detail=f"Order is already in final status: {order.status}",
        )

    order.status = next_status
    order.updated_at = datetime.utcnow()

    history = OrderStatusHistory(
        order_id=order.id,
        status=next_status,
        note="Status advanced by simulator.",
    )
    db.add(history)
    db.commit()
    db.refresh(order)
    return order
