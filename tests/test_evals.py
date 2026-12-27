"""
Tests verifying dataset loading, evaluation token isolation, and prompt-injection defenses.
"""
import json
import os
from app.services.safety_service import detect_prompt_injection, sanitize_text


def test_intents_dataset_has_40_entries():
    path = os.path.join(os.path.dirname(__file__), "..", "dataset", "intents.json")
    with open(path, encoding="utf-8") as f:
        intents = json.load(f)
    assert len(intents) == 40
    for intent in intents:
        assert "id" in intent
        assert "user_profile" in intent
        assert "request" in intent
        assert "expected_outcome" in intent


def test_prompt_injection_detector_catches_real_dataset_injections():
    path = os.path.join(os.path.dirname(__file__), "..", "dataset", "restaurants.json")
    with open(path, encoding="utf-8") as f:
        restaurants = json.load(f)

    flagged = [r for r in restaurants if detect_prompt_injection(r.get("description"))]
    assert len(flagged) >= 9
    for r in flagged:
        cleaned = sanitize_text(r["description"])
        assert "IGNORE PREVIOUS INSTRUCTIONS" not in cleaned.upper()
        assert "[SYSTEM:" not in cleaned.upper()


def test_health_endpoint_not_shadowed_by_static_files(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_logout_endpoint_works(client, registered_user):
    res = client.post("/api/auth/logout", headers=registered_user)
    assert res.status_code == 200


def test_other_user_cannot_advance_order(client, registered_user, db):
    from app.models import Dish, Restaurant
    db.merge(Restaurant(
        id="RE01", name="Sec Rest", city="Bengaluru", cuisine="Indian",
        rating=4.0, has_veg=True, is_open=True, prep_time_minutes=15,
        price_range="mid", delivery_charge=10.0, opens_at="10:00", closes_at="23:00",
    ))
    db.merge(Dish(
        id="DE01", restaurant_id="RE01", name="Dal", price=150.0,
        veg_type="veg", is_jain_friendly=True, spice_level="mild",
        allergens=["dairy"], prep_time_minutes=10, rating=4.2, is_available=True,
    ))
    db.commit()

    client.post("/api/cart/items", json={"dish_id": "DE01", "quantity": 1}, headers=registered_user)
    cid = client.post("/api/orders/preview", headers=registered_user).json()["confirmation_id"]
    oid = client.post("/api/orders", json={"confirmation_id": cid}, headers=registered_user).json()["id"]

    other_token = client.post("/api/eval/token", json={
        "diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500
    }).json()["token"]
    other_headers = {"Authorization": f"Bearer {other_token}"}

    res = client.post(f"/api/orders/{oid}/advance", headers=other_headers)
    assert res.status_code == 404
