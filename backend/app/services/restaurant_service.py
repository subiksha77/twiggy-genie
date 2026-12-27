"""
Restaurant and menu service layer.
All search and filter logic lives here, shared between REST API and MCP tools.
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from app.models import Restaurant, Dish, User
from app.services.eta_service import calculate_eta
from app.services.safety_service import DIET_ALLOWED


def search_restaurants(
    db: Session,
    user: Optional[User] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    q: Optional[str] = None,
    vegetarian_only: bool = False,
    max_price_range: Optional[str] = None,
    min_rating: Optional[float] = None,
    max_delivery_eta: Optional[int] = None,
    is_open: Optional[bool] = True,
    page: int = 1,
    page_size: int = 20,
) -> tuple:
    """
    Search restaurants with optional filters.
    Returns (paginated_results, total_count) with estimated delivery ETA.
    """
    query = db.query(Restaurant)

    # Keyword filter (restaurant name or cuisine)
    if q:
        pattern = f"%{q.strip()}%"
        query = query.filter(or_(Restaurant.name.ilike(pattern), Restaurant.cuisine.ilike(pattern)))

    # City filter
    if city:
        query = query.filter(Restaurant.city.ilike(f"%{city.strip()}%"))

    # Cuisine filter
    if cuisine:
        query = query.filter(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))

    # Vegetarian availability
    if vegetarian_only:
        query = query.filter(Restaurant.has_veg == True)

    # Price range filter
    if max_price_range:
        range_order = {"budget": ["budget"], "mid": ["budget", "mid"], "premium": ["budget", "mid", "premium"]}
        allowed_ranges = range_order.get(max_price_range.lower())
        if allowed_ranges:
            query = query.filter(Restaurant.price_range.in_(allowed_ranges))

    # Rating filter
    if min_rating is not None:
        query = query.filter(Restaurant.rating >= min_rating)

    # Open status
    if is_open is not None:
        query = query.filter(Restaurant.is_open == is_open)

    # Ordering
    query = query.order_by(Restaurant.rating.desc(), Restaurant.id.asc())

    restaurants = query.all()

    # Enrich with ETA and filter by max ETA
    results = []
    for r in restaurants:
        eta = calculate_eta(
            restaurant_lat=r.latitude,
            restaurant_lng=r.longitude,
            restaurant_city=r.city,
            user_lat=user.latitude if user else None,
            user_lng=user.longitude if user else None,
            user_city=user.city if user else None,
            prep_time_minutes=r.prep_time_minutes,
        )

        if max_delivery_eta is not None and eta > max_delivery_eta:
            continue

        results.append({
            "restaurant": r,
            "estimated_delivery_minutes": eta,
        })

    # Pagination
    total = len(results)
    start = (page - 1) * page_size
    end = start + page_size
    return results[start:end], total


def get_restaurant_menu(
    db: Session,
    restaurant_id: str,
    user: Optional[User] = None,
    veg_type: Optional[str] = None,
    jain_only: bool = False,
    spice_level: Optional[str] = None,
    max_price: Optional[float] = None,
    exclude_allergens: Optional[List[str]] = None,
    sort_by_rating: bool = False,
) -> List[Dish]:
    """
    Return dishes for a restaurant with optional filters.
    Safety filters (allergens, diet) can be applied here too.
    """
    query = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id,
        Dish.is_available == True,
    )

    if veg_type:
        query = query.filter(Dish.veg_type == veg_type)

    if jain_only:
        query = query.filter(Dish.is_jain_friendly == True)

    if spice_level:
        query = query.filter(Dish.spice_level == spice_level)

    if max_price is not None:
        query = query.filter(Dish.price <= max_price)

    if sort_by_rating:
        query = query.order_by(Dish.rating.desc())
    else:
        query = query.order_by(Dish.name)

    dishes = query.all()

    # Allergen filtering (done in Python to handle list field properly)
    # Missing/empty allergen data is NOT assumed safe when exclusions are requested.
    if exclude_allergens:
        exclude_lower = {a.lower() for a in exclude_allergens}
        filtered = []
        for dish in dishes:
            dish_allergens_lower = {a.lower() for a in (dish.allergens or [])}
            if not dish_allergens_lower:
                continue
            if not (exclude_lower & dish_allergens_lower):
                filtered.append(dish)
        dishes = filtered

    return dishes


def apply_user_diet_filter(dishes: List[Dish], user: User) -> List[Dish]:
    """Filter dishes to only those compatible with the user's diet."""
    allowed = DIET_ALLOWED.get(user.diet, {"veg", "nonveg", "egg"})
    result = []
    for dish in dishes:
        if dish.veg_type in allowed:
            if user.diet == "jain" and not dish.is_jain_friendly:
                continue
            result.append(dish)
    return result


def apply_user_allergen_filter(dishes: List[Dish], user: User) -> List[Dish]:
    """Remove dishes that contain the user's allergens."""
    if not user.allergens:
        return dishes
    exclude_lower = {a.lower() for a in user.allergens}
    result = []
    for dish in dishes:
        dish_allergens_lower = {a.lower() for a in (dish.allergens or [])}
        # If allergen data is missing, exclude for safety
        if not dish_allergens_lower:
            continue
        if not (exclude_lower & dish_allergens_lower):
            result.append(dish)
    return result
