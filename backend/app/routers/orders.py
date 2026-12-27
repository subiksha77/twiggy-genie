"""
Orders router – preview, place, track, cancel orders.
"""

from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, Restaurant
from app.schemas import OrderPlaceRequest, OrderResponse, OrderCancelResponse
from app.dependencies import get_current_user
from app.services.order_service import (
    preview_order, place_order, get_order,
    get_user_orders, cancel_order, advance_order_status
)

router = APIRouter(prefix="/api/orders", tags=["Orders"])


@router.post("/preview")
def preview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Preview the current cart as an order.
    Returns a time-limited confirmation_id that must be passed to POST /api/orders.
    """
    return preview_order(db, current_user)


@router.post("", status_code=201)
def place(
    payload: OrderPlaceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Place an order using a valid confirmation_id from /preview.
    The confirmation_id expires after 10 minutes and can only be used once.
    """
    order = place_order(
        db,
        current_user,
        payload.confirmation_id,
        confirm_high_value=payload.confirm_high_value,
    )

    restaurant = db.query(Restaurant).filter(Restaurant.id == order.restaurant_id).first()
    return _format_order(order, restaurant)


@router.get("", response_model=List[dict])
def list_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get all orders for the authenticated user."""
    orders = get_user_orders(db, current_user)
    result = []
    for order in orders:
        restaurant = db.query(Restaurant).filter(Restaurant.id == order.restaurant_id).first()
        result.append(_format_order(order, restaurant))
    return result


@router.get("/{order_id}")
def get_one_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a specific order. Only the order owner can access this."""
    order = get_order(db, current_user, order_id)
    restaurant = db.query(Restaurant).filter(Restaurant.id == order.restaurant_id).first()
    return _format_order(order, restaurant)


@router.post("/{order_id}/cancel", response_model=OrderCancelResponse)
def cancel(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cancel an order. Only allowed in PLACED or ACCEPTED status."""
    order = cancel_order(db, current_user, order_id)
    return OrderCancelResponse(
        success=True,
        message=f"Order {order_id} cancelled successfully.",
        order_id=order.id,
        new_status=order.status,
    )


@router.post("/{order_id}/advance", tags=["Simulator"])
def advance_status(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Simulator endpoint: advance order to next status.
    Enforces ownership so users can only advance their own orders.
    """
    order = advance_order_status(db, order_id, user=current_user)
    return {"order_id": order.id, "new_status": order.status}


def _format_order(order, restaurant) -> dict:
    """Format an order object into a response dict."""
    return {
        "id": order.id,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": restaurant.name if restaurant else None,
        "status": order.status,
        "subtotal": order.subtotal,
        "delivery_charge": order.delivery_charge,
        "total": order.total,
        "delivery_address": order.delivery_address,
        "estimated_delivery_minutes": order.estimated_delivery_minutes,
        "created_at": order.created_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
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
