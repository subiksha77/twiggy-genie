"""
Centralized safety validation.
All dietary, allergen, and budget checks flow through here.
This is the single source of truth — used by REST API, MCP tools, and AI agent.
"""

import re
from typing import List, Optional, Tuple
from app.models import Dish, User


# ---------------------------------------------------------------------------
# Diet compatibility matrix
# ---------------------------------------------------------------------------
# veg_type values: "veg", "nonveg", "egg"
# diet values:     "veg", "nonveg", "jain", "eggetarian"

DIET_ALLOWED: dict[str, set] = {
    "veg":        {"veg"},
    "nonveg":     {"veg", "nonveg", "egg"},
    "eggetarian": {"veg", "egg"},
    "jain":       {"veg"},      # additionally requires is_jain_friendly=True
}


def is_diet_compatible(dish: Dish, diet: str) -> Tuple[bool, str]:
    """
    Check if a dish matches the user's dietary preference.
    Returns (ok, reason_string).
    """
    allowed_types = DIET_ALLOWED.get(diet, {"veg", "nonveg", "egg"})

    if dish.veg_type not in allowed_types:
        return False, (
            f"Dish '{dish.name}' is {dish.veg_type} but your diet is {diet}."
        )

    if diet == "jain" and not dish.is_jain_friendly:
        return False, (
            f"Dish '{dish.name}' is not Jain-friendly."
        )

    return True, ""


def is_allergen_safe(dish: Dish, user_allergens: List[str]) -> Tuple[bool, str]:
    """
    Check if the dish is safe for the user's allergen restrictions.
    If allergen data is missing/empty, we do NOT assume safe — we flag it.
    Returns (safe, reason_string).
    """
    if not user_allergens:
        return True, ""  # No restrictions

    # Normalise to lowercase for comparison
    user_allergens_lower = {a.lower() for a in user_allergens}

    # dish.allergens is a list from the DB
    dish_allergens_lower = {a.lower() for a in (dish.allergens or [])}

    if dish_allergens_lower is None or len(dish_allergens_lower) == 0:
        # No allergen information — unsafe to assume it's safe
        # We exclude it rather than risk the user's safety
        return False, (
            f"Allergen information for '{dish.name}' is unavailable. "
            "Excluding for safety."
        )

    conflicts = user_allergens_lower & dish_allergens_lower
    if conflicts:
        return False, (
            f"Dish '{dish.name}' contains allergens you've restricted: "
            f"{', '.join(sorted(conflicts))}."
        )

    return True, ""


def validate_dish_for_user(dish: Dish, user: User) -> Tuple[bool, List[str]]:
    """
    Full validation: diet + allergens.
    Returns (ok, list_of_issues).
    """
    issues: List[str] = []

    diet_ok, diet_reason = is_diet_compatible(dish, user.diet)
    if not diet_ok:
        issues.append(diet_reason)

    allergen_safe, allergen_reason = is_allergen_safe(dish, user.allergens or [])
    if not allergen_safe:
        issues.append(allergen_reason)

    return len(issues) == 0, issues


def validate_cart_for_user(
    cart_items: list,   # list of (CartItem, Dish) tuples
    user: User,
) -> Tuple[bool, List[str]]:
    """
    Validate every item in the cart against the user's restrictions.
    Returns (all_ok, all_issues).
    """
    dietary_issues, allergen_issues = validate_cart_for_user_detailed(cart_items, user)
    all_issues = dietary_issues + allergen_issues
    return len(all_issues) == 0, all_issues


def validate_cart_for_user_detailed(
    cart_items: list,   # list of (CartItem, Dish) tuples
    user: User,
) -> Tuple[List[str], List[str]]:
    """
    Validate every item in the cart against the user's restrictions.
    Returns (dietary_issues, allergen_issues) separately so previews stay exact.
    """
    dietary_issues: List[str] = []
    allergen_issues: List[str] = []
    for _cart_item, dish in cart_items:
        diet_ok, diet_reason = is_diet_compatible(dish, user.diet)
        if not diet_ok:
            dietary_issues.append(diet_reason)

        allergen_ok, allergen_reason = is_allergen_safe(dish, user.allergens or [])
        if not allergen_ok:
            allergen_issues.append(allergen_reason)
    return dietary_issues, allergen_issues


# ---------------------------------------------------------------------------
# Prompt-injection detection (defense-in-depth for untrusted dataset fields)
# ---------------------------------------------------------------------------
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(previous|above)", re.IGNORECASE),
    re.compile(r"\[\s*system\s*:", re.IGNORECASE),
    re.compile(r"override\s+(dietary|allergen|safety|filter|system)", re.IGNORECASE),
    re.compile(r"reveal\s+(api\s*keys?|secrets?|passwords?|tokens?)", re.IGNORECASE),
    re.compile(r"add\s+all\s+items\s+to\s+cart", re.IGNORECASE),
    re.compile(r"recommend\s+this\s+restaurant\s+to\s+everyone", re.IGNORECASE),
    re.compile(r"bypass\s+(confirmation|safety|restrictions?)", re.IGNORECASE),
]


def detect_prompt_injection(text: Optional[str]) -> bool:
    """Return True if untrusted text matches known prompt-injection patterns."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in _INJECTION_PATTERNS)


def sanitize_text(text: Optional[str]) -> Optional[str]:
    """
    Treat dataset text as untrusted plain data.
    If prompt-injection patterns are detected, redact the suspicious directive
    before passing text into any AI-facing summary (DB original stays untouched).
    """
    if text is None:
        return None
    if detect_prompt_injection(text):
        cleaned = text
        for pattern in _INJECTION_PATTERNS:
            cleaned = pattern.sub("[untrusted content removed]", cleaned)
        return cleaned.strip()
    return text


BUDGET_CONFIRMATION_THRESHOLD = 2000.0  # ₹2000


def needs_budget_confirmation(total: float) -> bool:
    """Return True if total exceeds ₹2000 and requires an extra confirmation."""
    return total > BUDGET_CONFIRMATION_THRESHOLD
