"""
Cart router – add, update, remove items, view cart.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import CartItemAdd, CartItemUpdate, CartResponse
from app.dependencies import get_current_user
from app.services.cart_service import (
    add_item_to_cart, update_cart_item, remove_cart_item,
    clear_cart, get_cart_summary
)

router = APIRouter(prefix="/api/cart", tags=["Cart"])


@router.get("", response_model=CartResponse)
def view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get the current user's cart with server-calculated totals."""
    return get_cart_summary(db, current_user)


@router.post("/items", status_code=201)
def add_to_cart(
    payload: CartItemAdd,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Add an item to the cart.
    Backend validates dietary restrictions, allergens, restaurant status,
    and dish availability. Prices are NEVER trusted from the client.
    """
    item = add_item_to_cart(db, current_user, payload.dish_id, payload.quantity)
    cart = get_cart_summary(db, current_user)
    return {"message": "Item added to cart.", "cart": cart}


@router.patch("/items/{item_id}")
def update_item(
    item_id: int,
    payload: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update the quantity of a cart item."""
    update_cart_item(db, current_user, item_id, payload.quantity)
    cart = get_cart_summary(db, current_user)
    return {"message": "Cart updated.", "cart": cart}


@router.delete("/items/{item_id}")
def delete_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove a specific item from the cart."""
    remove_cart_item(db, current_user, item_id)
    cart = get_cart_summary(db, current_user)
    return {"message": "Item removed.", "cart": cart}


@router.delete("")
def empty_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Clear the entire cart."""
    clear_cart(db, current_user)
    return {"message": "Cart cleared."}
