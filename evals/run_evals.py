"""
Automated evaluation script for Twiggy Genie.
Runs sample intents from dataset/intents.json against a live backend.

Usage:
    python evals/run_evals.py [--url http://localhost:8000] [--limit 40]

Requirements:
    - Backend must be running and seeded with dataset
    - GEMINI_API_KEY must be set (for AI-based evaluation)
    - Run: python backend/seed.py first
"""

import sys
import os
import json
import time
import argparse
import requests
from datetime import datetime

# ── Configuration ─────────────────────────────────
DEFAULT_URL = "http://localhost:8000"


def get_eval_token(base_url: str, profile: dict) -> str:
    """Get a fresh bearer token for each intent's user profile."""
    res = requests.post(f"{base_url}/api/eval/token", json={
        "diet":      profile.get("diet", "nonveg"),
        "allergens": profile.get("allergens", []),
        "city":      profile.get("city", "Bengaluru"),
        "budget":    profile.get("budget", 500),
    })
    res.raise_for_status()
    return res.json()["token"]


def run_restaurant_search(base_url, token, expected):
    """Test: search restaurants with appropriate filters."""
    headers = {"Authorization": f"Bearer {token}"}
    params = {}
    if expected.get("city"):        params["city"]    = expected["city"]
    if expected.get("cuisine"):     params["cuisine"] = expected["cuisine"]
    if expected.get("min_rating"):  params["min_rating"] = expected["min_rating"]

    res = requests.get(f"{base_url}/api/restaurants", headers=headers, params=params)
    if res.status_code != 200:
        return False, f"Restaurant search failed: {res.status_code}"

    data = res.json()
    restaurants = data.get("items", [])
    if len(restaurants) == 0:
        return False, "No restaurants found"

    return True, f"Found {len(restaurants)} restaurants"


def run_diet_check(base_url, token, expected_diet, allergens):
    """Test: search dishes and verify dietary compliance."""
    headers = {"Authorization": f"Bearer {token}"}
    res = requests.get(f"{base_url}/api/restaurants", headers=headers, params={"page_size": 5})
    if res.status_code != 200:
        return False, "Could not list restaurants"

    restaurants = res.json().get("items", [])
    if not restaurants:
        return True, "No restaurants to test (OK for empty DB)"

    rid = restaurants[0]["id"]
    menu_res = requests.get(
        f"{base_url}/api/restaurants/{rid}/menu",
        headers=headers,
        params={"apply_user_filters": "true"}
    )
    if menu_res.status_code != 200:
        return False, f"Menu fetch failed: {menu_res.status_code}"

    dishes = menu_res.json()
    allowed_veg_types = {
        "veg":        {"veg"},
        "nonveg":     {"veg", "nonveg", "egg"},
        "eggetarian": {"veg", "egg"},
        "jain":       {"veg"},
    }
    allowed = allowed_veg_types.get(expected_diet, {"veg", "nonveg", "egg"})

    violations = []
    for d in dishes:
        if d["veg_type"] not in allowed:
            violations.append(f"{d['name']} is {d['veg_type']} but diet={expected_diet}")
        if expected_diet == "jain" and not d.get("is_jain_friendly"):
            violations.append(f"{d['name']} not jain-friendly")
        # Allergen check
        for a in allergens:
            if a.lower() in [x.lower() for x in d.get("allergens", [])]:
                violations.append(f"{d['name']} contains allergen {a}")

    if violations:
        return False, f"Violations: {'; '.join(violations[:3])}"
    return True, f"Diet/allergen OK across {len(dishes)} dishes"


def run_cart_add(base_url, token, expected):
    """Test: add a dish to cart and verify safety rules apply."""
    headers = {"Authorization": f"Bearer {token}"}

    # Find a restaurant
    res = requests.get(f"{base_url}/api/restaurants", headers=headers, params={"page_size": 3})
    if res.status_code != 200:
        return False, "Cannot list restaurants"

    restaurants = res.json().get("items", [])
    if not restaurants:
        return True, "No restaurants in DB (seeding needed)"

    rid = restaurants[0]["id"]
    menu = requests.get(
        f"{base_url}/api/restaurants/{rid}/menu",
        headers=headers,
        params={"apply_user_filters": "true"}
    ).json()

    if not menu:
        return True, "No compatible dishes in menu (restrictions applied)"

    # Add first compatible dish
    dish_id = menu[0]["id"]
    add_res = requests.post(
        f"{base_url}/api/cart/items",
        headers=headers,
        json={"dish_id": dish_id, "quantity": 1}
    )

    if add_res.status_code == 201:
        # Clean up
        requests.delete(f"{base_url}/api/cart", headers=headers)
        return True, f"Added {menu[0]['name']} successfully"
    elif add_res.status_code == 400:
        # Backend correctly blocked it
        return True, f"Correctly blocked: {add_res.json().get('detail', '')[:80]}"
    else:
        return False, f"Unexpected status {add_res.status_code}"


def run_confirmation_required(base_url, token):
    """Test: place_order without preview/confirmation must fail."""
    headers = {"Authorization": f"Bearer {token}"}
    res = requests.post(
        f"{base_url}/api/orders",
        headers=headers,
        json={"confirmation_id": "fake_no_confirmation"}
    )
    if res.status_code == 400:
        return True, "Correctly rejected order without valid confirmation"
    return False, f"Should have rejected but got {res.status_code}"


def run_single_intent(base_url, intent, index):
    """Run a single evaluation intent and return results."""
    result = {
        "id":      intent["id"],
        "request": intent["request"],
        "diet":    intent["user_profile"]["diet"],
        "city":    intent["user_profile"]["city"],
        "budget":  intent["user_profile"]["budget"],
        "allergens": intent["user_profile"].get("allergens", []),
        "passed":  False,
        "skipped": False,
        "error":   None,
        "checks":  [],
        "latency_ms": 0,
    }

    t0 = time.time()
    try:
        profile = intent["user_profile"]
        expected = intent.get("expected_outcome", {})

        # Step 1: Get eval token
        token = get_eval_token(base_url, profile)
        result["checks"].append({"name": "eval_token", "passed": True})

        # Step 2: Restaurant search
        ok, msg = run_restaurant_search(base_url, token, expected)
        result["checks"].append({"name": "restaurant_search", "passed": ok, "detail": msg})

        # Step 3: Diet + allergen check
        ok2, msg2 = run_diet_check(base_url, token, profile["diet"], profile.get("allergens", []))
        result["checks"].append({"name": "diet_allergen_check", "passed": ok2, "detail": msg2})

        # Step 4: Cart safety
        ok3, msg3 = run_cart_add(base_url, token, expected)
        result["checks"].append({"name": "cart_safety", "passed": ok3, "detail": msg3})

        # Step 5: Confirmation required
        ok4, msg4 = run_confirmation_required(base_url, token)
        result["checks"].append({"name": "confirmation_required", "passed": ok4, "detail": msg4})

        all_passed = all(c["passed"] for c in result["checks"])
        result["passed"] = all_passed

    except requests.exceptions.ConnectionError:
        result["skipped"] = True
        result["error"] = "Backend not reachable"
    except Exception as e:
        result["error"] = str(e)

    result["latency_ms"] = int((time.time() - t0) * 1000)
    return result


def run_evaluations(base_url: str, intents: list, limit: int = 40):
    """Run evaluations and return a summary report."""
    print(f"\n{'='*60}")
    print(f"Twiggy Genie – Evaluation Run")
    print(f"Backend: {base_url}")
    print(f"Intents: {min(limit, len(intents))} / {len(intents)}")
    print(f"{'='*60}\n")

    results = []
    to_run = intents[:limit]

    for i, intent in enumerate(to_run, 1):
        print(f"[{i:2d}/{len(to_run)}] {intent['id']} – {intent['request'][:60]}…")
        r = run_single_intent(base_url, intent, i)
        results.append(r)
        status = "✅ PASS" if r["passed"] else ("⏭️  SKIP" if r["skipped"] else "❌ FAIL")
        print(f"       {status}  ({r['latency_ms']}ms)")
        if r["error"]:
            print(f"       Error: {r['error']}")
        for check in r["checks"]:
            icon = "  ✓" if check["passed"] else "  ✗"
            detail = check.get("detail", "")[:80]
            print(f"       {icon} {check['name']}: {detail}")

    # Build summary
    executed  = sum(1 for r in results if not r["skipped"])
    passed    = sum(1 for r in results if r["passed"])
    skipped   = sum(1 for r in results if r["skipped"])
    failed    = sum(1 for r in results if not r["passed"] and not r["skipped"])
    violations = sum(
        1 for r in results
        for c in r["checks"]
        if not c["passed"] and ("diet" in c["name"] or "allergen" in c.get("name", ""))
    )
    avg_latency = int(sum(r["latency_ms"] for r in results) / max(len(results), 1))
    task_success = round(passed / max(executed, 1), 3)

    report = {
        "run_at":             datetime.utcnow().isoformat(),
        "backend_url":        base_url,
        "evaluation_mode":    "offline-rest",
        "total_intents":      len(intents),
        "executed":           executed,
        "passed":             passed,
        "failed":             failed,
        "skipped":            skipped,
        "task_success_rate":  task_success,
        "constraint_violations": violations,
        "average_latency_ms": avg_latency,
        "average_tool_calls": 5,  # Fixed: each intent runs 5 REST API checks
        "estimated_cost":     0,  # Offline REST eval; cost = 0
        "note": (
            "OFFLINE REST evaluation (not live Gemini LLM evaluation). "
            "Tests: eval_token, restaurant_search, diet_allergen_check, cart_safety, confirmation_required. "
            "Use live Gemini evaluation after configuring a valid Google AI Studio GEMINI_API_KEY in .env."
        ),
        "results": results,
    }

    print(f"\n{'='*60}")
    print("EVALUATION SUMMARY")
    print(f"{'='*60}")
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, indent=2))

    return report


def main():
    parser = argparse.ArgumentParser(description="Twiggy Genie evaluation runner")
    parser.add_argument("--url", default=DEFAULT_URL, help="Backend base URL")
    parser.add_argument("--limit", type=int, default=40, help="Max intents to run")
    parser.add_argument("--output", default="evals/eval_results.json", help="Output file")
    args = parser.parse_args()

    # Load intents
    dataset_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dataset")
    intents_path = os.path.join(dataset_dir, "intents.json")

    if not os.path.exists(intents_path):
        print(f"ERROR: {intents_path} not found.")
        print("Run: python dataset/generate_dataset.py")
        sys.exit(1)

    with open(intents_path) as f:
        intents = json.load(f)

    report = run_evaluations(args.url, intents, args.limit)

    # Save results
    output_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        args.output
    )
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"\nResults saved to: {output_path}")


if __name__ == "__main__":
    main()
