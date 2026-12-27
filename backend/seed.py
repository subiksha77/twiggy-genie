"""
Database initialization and dataset seeding script.
Run this once after setting up the project:
    python backend/seed.py

It will:
1. Create all tables.
2. Import 120 restaurants from dataset/restaurants.json.
3. Import 3,000 dishes from dataset/dishes.json.
4. Verify record counts.
5. Skip duplicates on subsequent runs.
"""

import json
import os
import sys

# Make sure the backend/app package is importable
backend_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, backend_dir)

from app.database import engine, SessionLocal, Base
from app.models import Restaurant, Dish

# Paths to dataset files
ROOT = os.path.dirname(backend_dir)
RESTAURANTS_JSON = os.path.join(ROOT, "dataset", "restaurants.json")
DISHES_JSON = os.path.join(ROOT, "dataset", "dishes.json")


def create_tables():
    print("Creating database tables…")
    Base.metadata.create_all(bind=engine)
    print("  Tables created.")


def seed_restaurants(db):
    if not os.path.exists(RESTAURANTS_JSON):
        print(f"  ERROR: {RESTAURANTS_JSON} not found. Run: python dataset/generate_dataset.py")
        return 0

    with open(RESTAURANTS_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    added = 0
    skipped = 0
    for r in data:
        # Check for existing record (prevent duplicates)
        existing = db.query(Restaurant).filter(Restaurant.id == r["id"]).first()
        if existing:
            skipped += 1
            continue

        restaurant = Restaurant(
            id=r["id"],
            name=r["name"],
            city=r["city"],
            cuisine=r["cuisine"],
            address=r.get("address"),
            latitude=r.get("latitude"),
            longitude=r.get("longitude"),
            rating=r.get("rating", 0.0),
            price_range=r.get("price_range", "mid"),
            has_veg=r.get("has_veg", True),
            is_open=r.get("is_open", True),
            prep_time_minutes=r.get("prep_time_minutes", 20),
            phone=r.get("phone"),
            description=r.get("description"),  # stored as-is (untrusted)
            image_url=r.get("image_url"),
            opens_at=r.get("opens_at", "10:00"),
            closes_at=r.get("closes_at", "23:00"),
            min_order=r.get("min_order", 0.0),
            delivery_charge=r.get("delivery_charge", 0.0),
        )
        db.add(restaurant)
        added += 1

    db.commit()
    print(f"  Restaurants: {added} added, {skipped} skipped (already exist).")
    return added


def seed_dishes(db):
    if not os.path.exists(DISHES_JSON):
        print(f"  ERROR: {DISHES_JSON} not found. Run: python dataset/generate_dataset.py")
        return 0

    with open(DISHES_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    added = 0
    skipped = 0
    batch_size = 500  # commit in batches for performance

    for i, d in enumerate(data):
        existing = db.query(Dish).filter(Dish.id == d["id"]).first()
        if existing:
            skipped += 1
            continue

        # Allergens may be a list or pipe-separated string (from CSV)
        allergens = d.get("allergens", [])
        if isinstance(allergens, str):
            allergens = [a.strip() for a in allergens.split("|") if a.strip()]

        dish = Dish(
            id=d["id"],
            restaurant_id=d["restaurant_id"],
            name=d["name"],
            description=d.get("description"),
            price=float(d["price"]),
            veg_type=d.get("veg_type", "veg"),
            is_jain_friendly=bool(d.get("is_jain_friendly", False)),
            spice_level=d.get("spice_level", "medium"),
            allergens=allergens,
            prep_time_minutes=int(d.get("prep_time_minutes", 20)),
            rating=float(d.get("rating", 0.0)),
            is_available=bool(d.get("is_available", True)),
            calories=d.get("calories"),
            image_url=d.get("image_url"),
            category=d.get("category"),
        )
        db.add(dish)
        added += 1

        if (i + 1) % batch_size == 0:
            db.commit()
            print(f"    … {i + 1} dishes processed")

    db.commit()
    print(f"  Dishes: {added} added, {skipped} skipped (already exist).")
    return added


def verify_counts(db):
    print("\nVerifying record counts…")
    restaurant_count = db.query(Restaurant).count()
    dish_count = db.query(Dish).count()
    print(f"  Restaurants in DB: {restaurant_count}")
    print(f"  Dishes in DB:      {dish_count}")

    if restaurant_count != 120:
        print(f"  ⚠️  Expected 120 restaurants, found {restaurant_count}")
    else:
        print("  ✅ Restaurant count correct (120)")

    if dish_count != 3000:
        print(f"  ⚠️  Expected 3000 dishes, found {dish_count}")
    else:
        print("  ✅ Dish count correct (3000)")

    # Verify ID format
    first_r = db.query(Restaurant).filter(Restaurant.id == "R001").first()
    last_r = db.query(Restaurant).filter(Restaurant.id == "R120").first()
    first_d = db.query(Dish).filter(Dish.id == "D0001").first()
    last_d = db.query(Dish).filter(Dish.id == "D3000").first()

    print(f"  First restaurant (R001): {'✅' if first_r else '❌'}")
    print(f"  Last restaurant  (R120): {'✅' if last_r else '❌'}")
    print(f"  First dish (D0001): {'✅' if first_d else '❌'}")
    print(f"  Last dish  (D3000): {'✅' if last_d else '❌'}")


def main():
    print("=" * 50)
    print("Twiggy Genie – Database Initialization")
    print("=" * 50)

    create_tables()

    db = SessionLocal()
    try:
        print("\nSeeding restaurants…")
        seed_restaurants(db)

        print("\nSeeding dishes…")
        seed_dishes(db)

        verify_counts(db)

    finally:
        db.close()

    print("\n✅ Database initialization complete!")
    print("   Start the server with: uvicorn app.main:app --reload")


if __name__ == "__main__":
    main()
