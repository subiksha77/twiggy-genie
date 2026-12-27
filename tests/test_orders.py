"""Tests for order preview, placement, lifecycle, cancellation, tracking."""
import os
import time
import pytest
from app.models import Restaurant, Dish


def _seed(db):
    r = Restaurant(
        id="RO01", name="Order Test Restaurant", city="Bengaluru",
        cuisine="North Indian", rating=4.5, has_veg=True,
        is_open=True, prep_time_minutes=20,
        price_range="mid", delivery_charge=30.0,
        opens_at="10:00", closes_at="23:00", min_order=0,
    )
    d = Dish(id="DO01", restaurant_id="RO01", name="Test Paneer",
             price=200.0, veg_type="veg", is_jain_friendly=True,
             spice_level="mild", allergens=["dairy"],
             prep_time_minutes=15, rating=4.0, is_available=True)
    for obj in [r, d]:
        db.merge(obj)
    db.commit()


def _add_item_and_preview(client, headers, db):
    _seed(db)
    client.post("/api/cart/items", json={"dish_id": "DO01", "quantity": 1},
                headers=headers)
    preview = client.post("/api/orders/preview", headers=headers)
    assert preview.status_code == 200
    return preview.json()


class TestOrderPreview:
    def test_preview_returns_confirmation_id(self, client, registered_user, db):
        p = _add_item_and_preview(client, registered_user, db)
        assert "confirmation_id" in p
        assert p["confirmation_id"]

    def test_preview_empty_cart_fails(self, client, registered_user):
        res = client.post("/api/orders/preview", headers=registered_user)
        assert res.status_code == 400

    def test_preview_includes_total(self, client, registered_user, db):
        p = _add_item_and_preview(client, registered_user, db)
        assert p["total"] == 230.0  # 200 + 30 delivery


class TestOrderPlacement:
    def test_place_order_success(self, client, registered_user, db):
        p = _add_item_and_preview(client, registered_user, db)
        res = client.post("/api/orders", json={"confirmation_id": p["confirmation_id"]},
                          headers=registered_user)
        assert res.status_code == 201
        assert res.json()["status"] == "PLACED"

    def test_place_order_invalid_confirmation(self, client, registered_user, db):
        _seed(db)
        res = client.post("/api/orders", json={"confirmation_id": "invalid_id_xxx"},
                          headers=registered_user)
        assert res.status_code == 400

    def test_confirmation_cannot_be_reused(self, client, registered_user, db):
        p = _add_item_and_preview(client, registered_user, db)
        cid = p["confirmation_id"]
        # Place once
        r1 = client.post("/api/orders", json={"confirmation_id": cid}, headers=registered_user)
        assert r1.status_code == 201
        # Try again with same ID – must fail
        # First restore cart
        client.post("/api/cart/items", json={"dish_id": "DO01", "quantity": 1},
                    headers=registered_user)
        r2 = client.post("/api/orders", json={"confirmation_id": cid}, headers=registered_user)
        assert r2.status_code == 400

    def test_cart_cleared_after_order(self, client, registered_user, db):
        p = _add_item_and_preview(client, registered_user, db)
        client.post("/api/orders", json={"confirmation_id": p["confirmation_id"]},
                    headers=registered_user)
        cart = client.get("/api/cart", headers=registered_user).json()
        assert cart["item_count"] == 0


class TestOrderLifecycle:
    def test_track_order(self, client, registered_user, db):
        p = _add_item_and_preview(client, registered_user, db)
        order = client.post("/api/orders", json={"confirmation_id": p["confirmation_id"]},
                            headers=registered_user).json()
        res = client.get(f"/api/orders/{order['id']}", headers=registered_user)
        assert res.status_code == 200
        assert res.json()["id"] == order["id"]

    def test_advance_status(self, client, registered_user, db):
        p = _add_item_and_preview(client, registered_user, db)
        order = client.post("/api/orders", json={"confirmation_id": p["confirmation_id"]},
                            headers=registered_user).json()
        res = client.post(f"/api/orders/{order['id']}/advance", headers=registered_user)
        assert res.status_code == 200
        assert res.json()["new_status"] == "ACCEPTED"

    def test_cancel_placed_order(self, client, registered_user, db):
        p = _add_item_and_preview(client, registered_user, db)
        order = client.post("/api/orders", json={"confirmation_id": p["confirmation_id"]},
                            headers=registered_user).json()
        res = client.post(f"/api/orders/{order['id']}/cancel", headers=registered_user)
        assert res.status_code == 200
        assert res.json()["new_status"] == "CANCELLED"

    def test_cannot_cancel_delivered(self, client, registered_user, db):
        p = _add_item_and_preview(client, registered_user, db)
        order = client.post("/api/orders", json={"confirmation_id": p["confirmation_id"]},
                            headers=registered_user).json()
        oid = order["id"]
        # Advance to DELIVERED
        for _ in range(4):
            client.post(f"/api/orders/{oid}/advance", headers=registered_user)
        res = client.post(f"/api/orders/{oid}/cancel", headers=registered_user)
        assert res.status_code == 400

    def test_other_user_cannot_see_order(self, client, registered_user, db):
        # Place order as registered_user
        p = _add_item_and_preview(client, registered_user, db)
        order = client.post("/api/orders", json={"confirmation_id": p["confirmation_id"]},
                            headers=registered_user).json()
        # Create different user
        r2 = client.post("/api/auth/register", json={
            "name": "Other", "email": f"other_{os.urandom(4).hex()}@test.com",
            "password": "pass123", "diet": "nonveg", "allergens": [], "default_budget": 500.0
        })
        h2 = {"Authorization": f"Bearer {r2.json()['access_token']}"}
        res = client.get(f"/api/orders/{order['id']}", headers=h2)
        assert res.status_code == 404  # Other user cannot see this order
