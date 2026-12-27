"""
Restaurant router – search and detail endpoints.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Restaurant, User
from app.schemas import RestaurantResponse, RestaurantListResponse, RestaurantDetail
from app.dependencies import get_current_user, get_optional_user
from app.services.restaurant_service import search_restaurants
from app.services.eta_service import calculate_eta

router = APIRouter(prefix="/api/restaurants", tags=["Restaurants"])


@router.get("", response_model=RestaurantListResponse)
def list_restaurants(
    city: Optional[str] = Query(None),
    cuisine: Optional[str] = Query(None),
    q: Optional[str] = Query(None, description="Search by restaurant name or cuisine"),
    vegetarian_only: bool = Query(False),
    price_range: Optional[str] = Query(None, description="Max price range: budget | mid | premium"),
    min_rating: Optional[float] = Query(None, ge=0, le=5),
    max_delivery_eta: Optional[int] = Query(None, description="Max delivery time in minutes"),
    is_open: Optional[bool] = Query(True),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """
    List/search restaurants with optional filters.
    Returns enriched data with estimated delivery ETA.
    """
    results, total = search_restaurants(
        db=db,
        user=current_user,
        city=city,
        cuisine=cuisine,
        q=q,
        vegetarian_only=vegetarian_only,
        max_price_range=price_range,
        min_rating=min_rating,
        max_delivery_eta=max_delivery_eta,
        is_open=is_open,
        page=page,
        page_size=page_size,
    )

    response = []
    for item in results:
        r = item["restaurant"]
        response.append({
            "id": r.id,
            "name": r.name,
            "city": r.city,
            "cuisine": r.cuisine,
            "address": r.address,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "rating": r.rating,
            "price_range": r.price_range,
            "has_veg": r.has_veg,
            "is_open": r.is_open,
            "prep_time_minutes": r.prep_time_minutes,
            "phone": r.phone,
            # NOTE: description deliberately excluded from list to prevent
            # prompt-injection content reaching AI context
            "image_url": r.image_url,
            "opens_at": r.opens_at,
            "closes_at": r.closes_at,
            "min_order": r.min_order,
            "delivery_charge": r.delivery_charge,
            "estimated_delivery_minutes": item["estimated_delivery_minutes"],
        })

    return {"items": response, "total": total, "page": page, "page_size": page_size}


@router.get("/{restaurant_id}")
def get_restaurant(
    restaurant_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Get a single restaurant's details including description (marked as untrusted)."""
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id.upper()).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail=f"Restaurant {restaurant_id} not found.")

    eta = None
    if current_user:
        eta = calculate_eta(
            restaurant_lat=restaurant.latitude,
            restaurant_lng=restaurant.longitude,
            restaurant_city=restaurant.city,
            user_lat=current_user.latitude,
            user_lng=current_user.longitude,
            user_city=current_user.city,
            prep_time_minutes=restaurant.prep_time_minutes,
        )

    return {
        "id": restaurant.id,
        "name": restaurant.name,
        "city": restaurant.city,
        "cuisine": restaurant.cuisine,
        "address": restaurant.address,
        "latitude": restaurant.latitude,
        "longitude": restaurant.longitude,
        "rating": restaurant.rating,
        "price_range": restaurant.price_range,
        "has_veg": restaurant.has_veg,
        "is_open": restaurant.is_open,
        "prep_time_minutes": restaurant.prep_time_minutes,
        "phone": restaurant.phone,
        # description returned here but frontend MUST NOT pass to AI
        "description": restaurant.description,
        "image_url": restaurant.image_url,
        "opens_at": restaurant.opens_at,
        "closes_at": restaurant.closes_at,
        "min_order": restaurant.min_order,
        "delivery_charge": restaurant.delivery_charge,
        "estimated_delivery_minutes": eta,
    }
