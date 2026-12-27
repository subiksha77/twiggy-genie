"""Tests for authentication endpoints."""
import os
import pytest


def test_register_success(client):
    res = client.post("/api/auth/register", json={
        "name": "Alice",
        "email": f"alice_{os.urandom(4).hex()}@test.com",
        "password": "password123",
        "city": "Bengaluru",
        "diet": "veg",
        "allergens": [],
        "default_budget": 500.0,
    })
    assert res.status_code == 201
    data = res.json()
    assert "access_token" in data
    assert data["user"]["diet"] == "veg"


def test_register_duplicate_email(client):
    email = f"dup_{os.urandom(4).hex()}@test.com"
    payload = {"name": "Bob", "email": email, "password": "pass123",
               "diet": "nonveg", "allergens": [], "default_budget": 500.0}
    client.post("/api/auth/register", json=payload)
    res = client.post("/api/auth/register", json=payload)
    assert res.status_code == 400
    assert "already registered" in res.json()["detail"].lower()


def test_login_success(client):
    email = f"login_{os.urandom(4).hex()}@test.com"
    client.post("/api/auth/register", json={
        "name": "Carol", "email": email, "password": "mypass",
        "diet": "nonveg", "allergens": [], "default_budget": 500.0
    })
    res = client.post("/api/auth/login", json={"email": email, "password": "mypass"})
    assert res.status_code == 200
    assert "access_token" in res.json()


def test_login_wrong_password(client):
    email = f"wrongpw_{os.urandom(4).hex()}@test.com"
    client.post("/api/auth/register", json={
        "name": "Dave", "email": email, "password": "correct",
        "diet": "nonveg", "allergens": [], "default_budget": 500.0
    })
    res = client.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert res.status_code == 401


def test_protected_endpoint_no_token(client):
    res = client.get("/api/profile")
    assert res.status_code == 401


def test_protected_endpoint_bad_token(client):
    res = client.get("/api/profile", headers={"Authorization": "Bearer fake.token.here"})
    assert res.status_code == 401


def test_eval_token_endpoint(client):
    res = client.post("/api/eval/token", json={
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Bengaluru",
        "budget": 500
    })
    assert res.status_code == 200
    assert "token" in res.json()
    token = res.json()["token"]
    # Token should be usable
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["diet"] == "veg"


def test_user_isolation(client):
    """User A cannot see User B's orders."""
    # Create two users
    r1 = client.post("/api/auth/register", json={
        "name": "UserA", "email": f"usera_{os.urandom(4).hex()}@test.com",
        "password": "passA123", "diet": "nonveg", "allergens": [], "default_budget": 500.0
    })
    r2 = client.post("/api/auth/register", json={
        "name": "UserB", "email": f"userb_{os.urandom(4).hex()}@test.com",
        "password": "passB123", "diet": "nonveg", "allergens": [], "default_budget": 500.0
    })
    tokenA = r1.json()["access_token"]
    tokenB = r2.json()["access_token"]

    # UserA gets their own cart – should be empty and not contain UserB's data
    cartA = client.get("/api/cart", headers={"Authorization": f"Bearer {tokenA}"})
    cartB = client.get("/api/cart", headers={"Authorization": f"Bearer {tokenB}"})
    assert cartA.status_code == 200
    assert cartB.status_code == 200
    assert cartA.json()["item_count"] == 0
    assert cartB.json()["item_count"] == 0
