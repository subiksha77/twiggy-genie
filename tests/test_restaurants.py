"""Tests for restaurant and menu endpoints."""
import os
import pytest
from app.models import Restaurant, Dish


def seed_restaurant(db, rid="R001", city="Bengaluru", cuisine="North Indian",
                    is_open=True, rating=4.5):
    r = Restaurant(
        id=rid, name=f"Test Restaurant {rid}", city=city,
        cuisine=cuisine, rating=rating, has_veg=True,
        is_open=is_open, prep_time_minutes=20,
        price_range="mid", delivery_charge=30.0,
        opens_at="10:00", closes_at="23:00", min_order=0,
    )
    db.add(r)
    db.commit()
    return r


def seed_dish(db, did, rid="R001", veg_type="veg", price=200.0,
              allergens=None, spice="medium", jain=True):
    d = Dish(
        id=did, restaurant_id=rid, name=f"Dish {did}",
        price=price, veg_type=veg_type,
        is_jain_friendly=jain,
        spice_level=spice,
        allergens=allergens or [],
        prep_time_minutes=15, rating=4.0,
        is_available=True,
    )
    db.add(d)
    db.commit()
    return d


class TestRestaurantSearch:
    def test_list_restaurants(self, client, registered_user, db):
        seed_restaurant(db)
        res = client.get("/api/restaurants", headers=registered_user)
        assert res.status_code == 200
        assert "items" in res.json()

    def test_filter_by_city(self, client, registered_user, db):
        seed_restaurant(db, rid="R010", city="Mumbai")
        res = client.get("/api/restaurants?city=Mumbai", headers=registered_user)
        assert res.status_code == 200
        items = res.json()["items"]
        for r in items:
            assert "mumbai" in r["city"].lower()

    def test_filter_by_cuisine(self, client, registered_user, db):
        seed_restaurant(db, rid="R011", city="Delhi", cuisine="Chinese")
        res = client.get("/api/restaurants?cuisine=Chinese", headers=registered_user)
        assert res.status_code == 200

    def test_closed_restaurant_excluded(self, client, registered_user, db):
        seed_restaurant(db, rid="R012", is_open=False)
        res = client.get("/api/restaurants?is_open=true", headers=registered_user)
        for r in res.json()["items"]:
            assert r["is_open"] is True

    def test_min_rating_filter(self, client, registered_user, db):
        seed_restaurant(db, rid="R013", rating=3.0)
        res = client.get("/api/restaurants?min_rating=4.0", headers=registered_user)
        for r in res.json()["items"]:
            assert r["rating"] >= 4.0

    def test_get_restaurant_detail(self, client, registered_user, db):
        seed_restaurant(db, rid="R020")
        res = client.get("/api/restaurants/R020", headers=registered_user)
        assert res.status_code == 200
        assert res.json()["id"] == "R020"

    def test_restaurant_not_found(self, client, registered_user):
        res = client.get("/api/restaurants/RZZZ", headers=registered_user)
        assert res.status_code == 404


class TestMenuEndpoint:
    def test_get_menu(self, client, registered_user, db):
        seed_restaurant(db, rid="R030")
        seed_dish(db, "D0100", rid="R030")
        res = client.get("/api/restaurants/R030/menu", headers=registered_user)
        assert res.status_code == 200
        assert len(res.json()) >= 1

    def test_menu_veg_filter(self, client, veg_user_headers, db):
        seed_restaurant(db, rid="R031")
        seed_dish(db, "D0101", rid="R031", veg_type="veg")
        seed_dish(db, "D0102", rid="R031", veg_type="nonveg")
        res = client.get(
            "/api/restaurants/R031/menu?apply_user_filters=true",
            headers=veg_user_headers
        )
        assert res.status_code == 200
        for d in res.json():
            assert d["veg_type"] == "veg"

    def test_menu_allergen_filter(self, client, veg_user_headers, db):
        """Veg user with peanut allergy should not see peanut dishes."""
        seed_restaurant(db, rid="R032")
        seed_dish(db, "D0103", rid="R032", allergens=["peanut"])
        seed_dish(db, "D0104", rid="R032", allergens=["gluten"])
        res = client.get(
            "/api/restaurants/R032/menu?apply_user_filters=true",
            headers=veg_user_headers
        )
        assert res.status_code == 200
        for d in res.json():
            assert "peanut" not in [a.lower() for a in d["allergens"]]

    def test_menu_price_filter(self, client, registered_user, db):
        seed_restaurant(db, rid="R033")
        seed_dish(db, "D0105", rid="R033", price=150.0)
        seed_dish(db, "D0106", rid="R033", price=400.0)
        res = client.get(
            "/api/restaurants/R033/menu?max_price=200&apply_user_filters=false",
            headers=registered_user
        )
        for d in res.json():
            assert d["price"] <= 200

    def test_jain_filter(self, client, jain_user_headers, db):
        seed_restaurant(db, rid="R034")
        seed_dish(db, "D0107", rid="R034", veg_type="veg", jain=True)
        seed_dish(db, "D0108", rid="R034", veg_type="veg", jain=False)
        res = client.get(
            "/api/restaurants/R034/menu?apply_user_filters=true",
            headers=jain_user_headers
        )
        for d in res.json():
            assert d["is_jain_friendly"] is True
