"""
ETA (Estimated Time of Arrival) calculation service.
Uses Haversine distance + a documented travel speed assumption.
"""

import math
from typing import Optional

# City-level fallback coordinates when user has no specific lat/lng
CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai":    (19.0760, 72.8777),
    "Delhi":     (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai":   (13.0827, 80.2707),
    "Pune":      (18.5204, 73.8567),
}

# Assumed average delivery speed in Indian cities (km/h)
# Conservative estimate accounting for traffic
DELIVERY_SPEED_KMH = 20.0

# Minimum delivery time (minutes) even for very close restaurants
MIN_DELIVERY_MINUTES = 5


def haversine_distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Calculate the great-circle distance between two points on Earth.
    Returns distance in kilometres.
    Formula: https://en.wikipedia.org/wiki/Haversine_formula
    """
    R = 6371.0  # Earth's radius in km

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (math.sin(d_phi / 2) ** 2 +
         math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def calculate_eta(
    restaurant_lat: Optional[float],
    restaurant_lng: Optional[float],
    restaurant_city: str,
    user_lat: Optional[float],
    user_lng: Optional[float],
    user_city: Optional[str],
    prep_time_minutes: int,
) -> int:
    """
    Calculate delivery ETA in minutes.

    Formula:
        ETA = prep_time + travel_time
        travel_time = (distance_km / DELIVERY_SPEED_KMH) * 60

    Fallback:
        If user has no coordinates, use the city-centre of their city.
        If restaurant has no coordinates, use its city centre.
        If cities differ, use a fixed 45-minute cross-city assumption.
    """
    # Determine effective coordinates
    r_lat = restaurant_lat
    r_lng = restaurant_lng
    u_lat = user_lat
    u_lng = user_lng

    # Fallback: use city centres if coordinates are missing
    if r_lat is None or r_lng is None:
        city_coords = CITY_CENTERS.get(restaurant_city)
        if city_coords:
            r_lat, r_lng = city_coords

    if u_lat is None or u_lng is None:
        city = user_city or restaurant_city
        city_coords = CITY_CENTERS.get(city)
        if city_coords:
            u_lat, u_lng = city_coords

    # Cross-city fallback documented in architecture
    if user_city and restaurant_city and user_city.strip().lower() != restaurant_city.strip().lower():
        travel_minutes = 45.0
    elif r_lat is None or u_lat is None:
        # Cannot calculate — use a reasonable urban default
        travel_minutes = 25.0
    else:
        distance_km = haversine_distance_km(r_lat, r_lng, u_lat, u_lng)
        travel_minutes = (distance_km / DELIVERY_SPEED_KMH) * 60

    travel_minutes = max(travel_minutes, MIN_DELIVERY_MINUTES)
    total = prep_time_minutes + int(travel_minutes)
    return total


def calculate_eta_details(
    restaurant_lat: Optional[float],
    restaurant_lng: Optional[float],
    restaurant_city: str,
    user_lat: Optional[float],
    user_lng: Optional[float],
    user_city: Optional[str],
    prep_time_minutes: int,
) -> dict:
    """
    Transparent ETA breakdown showing distance, travel time, and fallback usage.
    """
    used_fallback = False
    r_lat, r_lng = restaurant_lat, restaurant_lng
    u_lat, u_lng = user_lat, user_lng

    if r_lat is None or r_lng is None:
        used_fallback = True
        city_coords = CITY_CENTERS.get(restaurant_city)
        if city_coords:
            r_lat, r_lng = city_coords

    if u_lat is None or u_lng is None:
        used_fallback = True
        city = user_city or restaurant_city
        city_coords = CITY_CENTERS.get(city)
        if city_coords:
            u_lat, u_lng = city_coords

    distance_km = None
    if user_city and restaurant_city and user_city.strip().lower() != restaurant_city.strip().lower():
        travel_minutes = 45
        used_fallback = True
    elif r_lat is None or u_lat is None:
        travel_minutes = 25
        used_fallback = True
    else:
        distance_km = round(haversine_distance_km(r_lat, r_lng, u_lat, u_lng), 2)
        travel_minutes = max(int((distance_km / DELIVERY_SPEED_KMH) * 60), MIN_DELIVERY_MINUTES)

    return {
        "prep_time_minutes": prep_time_minutes,
        "distance_km": distance_km,
        "travel_time_minutes": travel_minutes,
        "estimated_delivery_minutes": prep_time_minutes + travel_minutes,
        "speed_assumption_kmh": DELIVERY_SPEED_KMH,
        "used_city_fallback": used_fallback,
    }
