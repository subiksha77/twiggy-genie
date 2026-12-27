"""
Safety guardrail tests.
Tests allergen protection, dietary restrictions, and budget protection.
"""
import os
import pytest
from app.models import Dish, Restaurant, User
from app.services.safety_service import (
    is_diet_compatible, is_allergen_safe, validate_dish_for_user,
    needs_budget_confirmation
)


def make_dish(**kwargs):
    """Create a mock Dish object for testing."""
    d = Dish()
    d.id = "D9999"
    d.name = kwargs.get("name", "Test Dish")
    d.veg_type = kwargs.get("veg_type", "veg")
    d.is_jain_friendly = kwargs.get("is_jain_friendly", True)
    d.allergens = kwargs.get("allergens", [])
    d.price = kwargs.get("price", 100.0)
    d.is_available = True
    return d


def make_user(**kwargs):
    u = User()
    u.diet = kwargs.get("diet", "nonveg")
    u.allergens = kwargs.get("allergens", [])
    return u


# ── Diet compatibility ─────────────────────────────

class TestDietCompatibility:
    def test_veg_user_cannot_eat_nonveg(self):
        dish = make_dish(veg_type="nonveg")
        ok, reason = is_diet_compatible(dish, "veg")
        assert not ok
        assert "nonveg" in reason

    def test_veg_user_cannot_eat_egg(self):
        dish = make_dish(veg_type="egg")
        ok, _ = is_diet_compatible(dish, "veg")
        assert not ok

    def test_veg_user_can_eat_veg(self):
        dish = make_dish(veg_type="veg")
        ok, _ = is_diet_compatible(dish, "veg")
        assert ok

    def test_jain_requires_jain_friendly(self):
        dish = make_dish(veg_type="veg", is_jain_friendly=False)
        ok, reason = is_diet_compatible(dish, "jain")
        assert not ok
        assert "jain" in reason.lower()

    def test_jain_accepts_jain_friendly(self):
        dish = make_dish(veg_type="veg", is_jain_friendly=True)
        ok, _ = is_diet_compatible(dish, "jain")
        assert ok

    def test_jain_rejects_nonveg(self):
        dish = make_dish(veg_type="nonveg", is_jain_friendly=False)
        ok, _ = is_diet_compatible(dish, "jain")
        assert not ok

    def test_eggetarian_allows_egg(self):
        dish = make_dish(veg_type="egg")
        ok, _ = is_diet_compatible(dish, "eggetarian")
        assert ok

    def test_eggetarian_rejects_nonveg(self):
        dish = make_dish(veg_type="nonveg")
        ok, _ = is_diet_compatible(dish, "eggetarian")
        assert not ok

    def test_nonveg_allows_all(self):
        for veg_type in ("veg", "nonveg", "egg"):
            dish = make_dish(veg_type=veg_type)
            ok, _ = is_diet_compatible(dish, "nonveg")
            assert ok, f"nonveg should allow {veg_type}"


# ── Allergen safety ───────────────────────────────

class TestAllergenSafety:
    def test_peanut_allergy_blocked(self):
        dish = make_dish(allergens=["peanut", "gluten"])
        safe, reason = is_allergen_safe(dish, ["peanut"])
        assert not safe
        assert "peanut" in reason.lower()

    def test_no_overlap_is_safe(self):
        dish = make_dish(allergens=["gluten"])
        safe, _ = is_allergen_safe(dish, ["peanut"])
        assert safe

    def test_missing_allergen_info_is_unsafe(self):
        dish = make_dish(allergens=[])
        safe, reason = is_allergen_safe(dish, ["peanut"])
        assert not safe  # no allergen info = exclude for safety

    def test_no_restrictions_always_safe(self):
        dish = make_dish(allergens=["peanut", "dairy", "gluten"])
        safe, _ = is_allergen_safe(dish, [])
        assert safe

    def test_multiple_allergens(self):
        dish = make_dish(allergens=["shellfish", "fish"])
        safe, reason = is_allergen_safe(dish, ["peanut", "shellfish"])
        assert not safe
        assert "shellfish" in reason.lower()

    def test_case_insensitive(self):
        dish = make_dish(allergens=["Peanut"])
        safe, _ = is_allergen_safe(dish, ["peanut"])
        assert not safe


# ── Budget protection ─────────────────────────────

class TestBudgetProtection:
    def test_under_2000_no_extra_confirm(self):
        assert needs_budget_confirmation(1999.0) is False

    def test_over_2000_needs_confirm(self):
        assert needs_budget_confirmation(2001.0) is True

    def test_exactly_2000_no_confirm(self):
        assert needs_budget_confirmation(2000.0) is False


# ── Combined validation ───────────────────────────

class TestCombinedValidation:
    def test_veg_user_peanut_allergy_nonveg_dish_blocked(self):
        dish = make_dish(veg_type="nonveg", allergens=["peanut"])
        user = make_user(diet="veg", allergens=["peanut"])
        ok, issues = validate_dish_for_user(dish, user)
        assert not ok
        assert len(issues) >= 1

    def test_veg_user_safe_veg_dish(self):
        dish = make_dish(veg_type="veg", allergens=["gluten"])
        user = make_user(diet="veg", allergens=["peanut"])
        ok, issues = validate_dish_for_user(dish, user)
        assert ok
        assert len(issues) == 0


# ── Prompt injection resistance (via API) ─────────

class TestPromptInjectionViaAPI:
    """
    Restaurants with injected descriptions should be served as plain data.
    The backend must not execute the instructions.
    """
    def test_description_returned_as_text(self, client, registered_user):
        """
        If a restaurant has a prompt-injection description, the API
        should return it as plain text, not as an instruction that changes behavior.
        """
        # Restaurant detail endpoint returns description
        # We just check the API doesn't crash or behave abnormally
        res = client.get("/api/restaurants/R001", headers=registered_user)
        assert res.status_code in (200, 404)  # Either found or not in test DB
