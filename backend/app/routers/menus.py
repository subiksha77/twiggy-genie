"""
Menu router – get dishes for a restaurant with filtering.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Restaurant, Dish, User
from app.schemas import DishResponse
from app.dependencies import get_current_user, get_optional_user
from app.services.restaurant_service import get_restaurant_menu

router = APIRouter(prefix="/api/restaurants", tags=["Menus"])


@router.get("/{restaurant_id}/menu", response_model=List[DishResponse])
def get_menu(
    restaurant_id: str,
    veg_type: Optional[str] = Query(None, description="Filter: veg | nonveg | egg"),
    jain_only: bool = Query(False),
    spice_level: Optional[str] = Query(None, description="mild | medium | spicy"),
    max_price: Optional[float] = Query(None),
    exclude_allergens: Optional[str] = Query(None, description="Comma-separated allergens to exclude"),
    sort_by_rating: bool = Query(False),
    apply_user_filters: bool = Query(True, description="Apply logged-in user's dietary/allergen filters"),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """
    Get the menu for a restaurant.
    When authenticated and apply_user_filters=True, automatically applies
    the user's diet and allergen restrictions.
    """
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id.upper()).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail=f"Restaurant {restaurant_id} not found.")

    # Parse allergen exclusion list
    allergen_list = None
    if exclude_allergens:
        allergen_list = [a.strip() for a in exclude_allergens.split(",") if a.strip()]

    # Apply user's restrictions automatically if logged in
    if current_user and apply_user_filters:
        # Merge explicit filter with user allergens
        user_allergens = current_user.allergens or []
        if allergen_list:
            merged = list(set(allergen_list + user_allergens))
        else:
            merged = user_allergens
        allergen_list = merged or None

        # Apply diet-based veg_type filter
        if not veg_type:
            from app.services.safety_service import DIET_ALLOWED
            allowed = DIET_ALLOWED.get(current_user.diet, {"veg", "nonveg", "egg"})
            # We'll filter post-query since diet allows multiple types
            veg_type = None  # Let post-filter handle it

    dishes = get_restaurant_menu(
        db=db,
        restaurant_id=restaurant_id.upper(),
        veg_type=veg_type,
        jain_only=jain_only or (current_user and current_user.diet == "jain"),
        spice_level=spice_level,
        max_price=max_price,
        exclude_allergens=allergen_list,
        sort_by_rating=sort_by_rating,
    )

    # Post-filter for diet compatibility if user is logged in
    if current_user and apply_user_filters:
        from app.services.restaurant_service import apply_user_diet_filter
        dishes = apply_user_diet_filter(dishes, current_user)

    return dishes


@router.get("/dishes/search")
def search_dishes(
    q: Optional[str] = Query(None, description="Dish name keyword"),
    city: Optional[str] = Query(None),
    cuisine: Optional[str] = Query(None),
    veg_type: Optional[str] = Query(None),
    jain_only: bool = Query(False),
    spice_level: Optional[str] = Query(None),
    max_price: Optional[float] = Query(None),
    min_rating: Optional[float] = Query(None, ge=0, le=5),
    exclude_allergens: Optional[str] = Query(None),
    apply_user_filters: bool = Query(True),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Global dish search across all restaurants."""
    query = db.query(Dish).filter(Dish.is_available == True)

    if q:
        query = query.filter(Dish.name.ilike(f"%{q}%"))

    if veg_type:
        query = query.filter(Dish.veg_type == veg_type)

    if jain_only:
        query = query.filter(Dish.is_jain_friendly == True)

    if spice_level:
        query = query.filter(Dish.spice_level == spice_level)

    if max_price is not None:
        query = query.filter(Dish.price <= max_price)

    if min_rating is not None:
        query = query.filter(Dish.rating >= min_rating)

    # Join with restaurant for city/cuisine filtering
    if city or cuisine:
        query = query.join(Restaurant)
        if city:
            query = query.filter(Restaurant.city.ilike(f"%{city}%"))
        if cuisine:
            query = query.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))

    dishes = query.order_by(Dish.rating.desc()).all()

    # Apply allergen filter (missing allergen info excluded for safety)
    if exclude_allergens:
        exclude_list = {a.strip().lower() for a in exclude_allergens.split(",") if a.strip()}
        if exclude_list:
            dishes = [
                d for d in dishes
                if d.allergens and not (exclude_list & {a.lower() for a in d.allergens})
            ]

    # Apply user filters
    if current_user and apply_user_filters:
        from app.services.restaurant_service import apply_user_diet_filter, apply_user_allergen_filter
        dishes = apply_user_diet_filter(dishes, current_user)
        dishes = apply_user_allergen_filter(dishes, current_user)

    total = len(dishes)
    start = (page - 1) * page_size
    page_dishes = dishes[start:start + page_size]

    return {
        "items": [DishResponse.model_validate(d) for d in page_dishes],
        "total": total,
        "page": page,
        "page_size": page_size,
    }
