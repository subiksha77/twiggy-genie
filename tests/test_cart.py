"""Tests for cart operations and business rules."""
import os
import pytest
from app.models import Restaurant, Dish


def _seed(db):
    r = Restaurant(
        id="RC01", name="Cart Test Restaurant", city="Bengaluru",
        cuisine="North Indian", rating=4.5, has_veg=True,
        is_open=True, prep_time_minutes=20,
        price_range="mid", delivery_charge=40.0,
        opens_at="10:00", closes_at="23:00", min_order=0,
    )
    # veg dish
    d1 = Dish(id="DC01", restaurant_id="RC01", name="Paneer Dish",
              price=180.0, veg_type="veg", is_jain_friendly=True,
              spice_level="mild", allergens=["dairy"],
              prep_time_minutes=15, rating=4.0, is_available=True)
    # nonveg dish
    d2 = Dish(id="DC02", restaurant_id="RC01", name="Chicken Dish",
              price=250.0, veg_type="nonveg", is_jain_friendly=False,
              spice_level="spicy", allergens=[],
              prep_time_minutes=20, rating=4.3, is_available=True)
    # peanut dish
    d3 = Dish(id="DC03", restaurant_id="RC01", name="Peanut Sauce",
              price=120.0, veg_type="veg", is_jain_friendly=True,
              spice_level="mild", allergens=["peanut"],
              prep_time_minutes=10, rating=3.8, is_available=True)
    # closed restaurant dish
    r2 = Restaurant(
        id="RC02", name="Closed Restaurant", city="Bengaluru",
        cuisine="Chinese", rating=3.5, has_veg=True,
        is_open=False, prep_time_minutes=20,
        price_range="mid", delivery_charge=0.0,
        opens_at="10:00", closes_at="23:00", min_order=0,
    )
    d4 = Dish(id="DC04", restaurant_id="RC02", name="Closed Dish",
              price=100.0, veg_type="veg", is_jain_friendly=True,
              spice_level="mild", allergens=[],
              prep_time_minutes=10, rating=3.5, is_available=True)
    for obj in [r, d1, d2, d3, r2, d4]:
        db.merge(obj)
    db.commit()


class TestCartOperations:
    def test_add_item(self, client, registered_user, db):
        _seed(db)
        res = client.post("/api/cart/items",
                          json={"dish_id": "DC01", "quantity": 2},
                          headers=registered_user)
        assert res.status_code == 201
        cart = res.json()["cart"]
        assert cart["item_count"] == 2
        assert cart["subtotal"] == 360.0

    def test_view_cart(self, client, registered_user, db):
        _seed(db)
        client.post("/api/cart/items", json={"dish_id": "DC01", "quantity": 1},
                    headers=registered_user)
        res = client.get("/api/cart", headers=registered_user)
        assert res.status_code == 200
        assert res.json()["item_count"] == 1

    def test_server_calculates_price(self, client, registered_user, db):
        """Price must come from DB, not from client."""
        _seed(db)
        res = client.post("/api/cart/items",
                          json={"dish_id": "DC01", "quantity": 1},
                          headers=registered_user)
        cart = res.json()["cart"]
        assert cart["items"][0]["unit_price"] == 180.0  # DB price, not client-supplied

    def test_update_quantity(self, client, registered_user, db):
        _seed(db)
        add = client.post("/api/cart/items", json={"dish_id": "DC01", "quantity": 1},
                          headers=registered_user)
        item_id = add.json()["cart"]["items"][0]["id"]
        res = client.patch(f"/api/cart/items/{item_id}",
                           json={"quantity": 3}, headers=registered_user)
        assert res.status_code == 200
        assert res.json()["cart"]["items"][0]["quantity"] == 3

    def test_remove_item(self, client, registered_user, db):
        _seed(db)
        add = client.post("/api/cart/items", json={"dish_id": "DC01", "quantity": 1},
                          headers=registered_user)
        item_id = add.json()["cart"]["items"][0]["id"]
        res = client.delete(f"/api/cart/items/{item_id}", headers=registered_user)
        assert res.status_code == 200
        assert res.json()["cart"]["item_count"] == 0

    def test_clear_cart(self, client, registered_user, db):
        _seed(db)
        client.post("/api/cart/items", json={"dish_id": "DC01", "quantity": 2},
                    headers=registered_user)
        res = client.delete("/api/cart", headers=registered_user)
        assert res.status_code == 200
        cart = client.get("/api/cart", headers=registered_user).json()
        assert cart["item_count"] == 0

    def test_negative_quantity_rejected(self, client, registered_user, db):
        _seed(db)
        res = client.post("/api/cart/items",
                          json={"dish_id": "DC01", "quantity": -1},
                          headers=registered_user)
        assert res.status_code == 422  # Pydantic validation

    def test_closed_restaurant_blocked(self, client, registered_user, db):
        _seed(db)
        res = client.post("/api/cart/items",
                          json={"dish_id": "DC04", "quantity": 1},
                          headers=registered_user)
        assert res.status_code == 400
        assert "closed" in res.json()["detail"].lower()

    def test_veg_user_blocked_from_nonveg(self, client, veg_user_headers, db):
        _seed(db)
        res = client.post("/api/cart/items",
                          json={"dish_id": "DC02", "quantity": 1},
                          headers=veg_user_headers)
        assert res.status_code == 400

    def test_peanut_allergy_blocked(self, client, veg_user_headers, db):
        _seed(db)
        res = client.post("/api/cart/items",
                          json={"dish_id": "DC03", "quantity": 1},
                          headers=veg_user_headers)
        assert res.status_code == 400
        assert "peanut" in res.json()["detail"].lower()

    def test_total_includes_delivery(self, client, registered_user, db):
        _seed(db)
        client.post("/api/cart/items", json={"dish_id": "DC01", "quantity": 1},
                    headers=registered_user)
        cart = client.get("/api/cart", headers=registered_user).json()
        assert cart["total"] == cart["subtotal"] + cart["delivery_charge"]
