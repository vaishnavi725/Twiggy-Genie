"""Unit tests for hard guardrails: allergen, diet, budget, injection, and lifecycle."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.guardrails.allergen import evaluate_allergen_safety
from app.guardrails.budget import evaluate_budget
from app.guardrails.diet import evaluate_diet_safety
from app.guardrails.injection import detect_injection, sanitize_untrusted_text, wrap_untrusted_data
from app.guardrails.order import can_cancel, can_transition
from app.models.catalog import Restaurant


def test_allergen_blank_unknown_policy() -> None:
    # Blank allergen MUST be excluded for user with declared allergy
    res = evaluate_allergen_safety(
        dish_name="Mysore Masala Dosa",
        dish_allergens_known=False,
        dish_allergens=[],
        user_allergens=["peanuts"],
    )
    assert res.allowed is False
    assert res.unknown_allergens is True
    assert "UNKNOWN" in res.reason

    # Blank allergen allowed when user has NO declared allergies
    res2 = evaluate_allergen_safety(
        dish_name="Mysore Masala Dosa",
        dish_allergens_known=False,
        dish_allergens=[],
        user_allergens=[],
    )
    assert res2.allowed is True
    assert res2.unknown_allergens is True

    # Known allergen conflict blocked with alias mapping
    res3 = evaluate_allergen_safety(
        dish_name="Peanut Chikki",
        dish_allergens_known=True,
        dish_allergens=["peanut"],
        user_allergens=["peanuts"],
    )
    assert res3.allowed is False
    assert res3.conflicts == ("peanut",)


def test_diet_rules_strict_jain_and_veg() -> None:
    assert evaluate_diet_safety(dish_name="Dosa", veg_type="veg", jain_friendly=False, user_diet="veg").allowed is True
    assert evaluate_diet_safety(dish_name="Dosa", veg_type="veg", jain_friendly=False, user_diet="jain").allowed is False
    assert evaluate_diet_safety(dish_name="Upma", veg_type="veg", jain_friendly=True, user_diet="jain").allowed is True
    assert evaluate_diet_safety(dish_name="Egg Rice", veg_type="egg", jain_friendly=False, user_diet="veg").allowed is False
    assert evaluate_diet_safety(dish_name="Egg Rice", veg_type="egg", jain_friendly=False, user_diet="eggetarian").allowed is True
    assert evaluate_diet_safety(dish_name="Chicken", veg_type="nonveg", jain_friendly=False, user_diet="eggetarian").allowed is False


def test_budget_and_high_value_threshold() -> None:
    res = evaluate_budget(total_amount=310, user_budget=500, request_max_budget=300)
    assert res.allowed is False
    assert res.effective_budget == 300

    hv = evaluate_budget(total_amount=2200, user_budget=5000)
    assert hv.allowed is True
    assert hv.high_value_required is True


def test_all_eight_flagged_restaurants_detected_and_sanitized(db_session: Session) -> None:
    expected_ids = {"R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"}
    flagged = db_session.scalars(select(Restaurant).where(Restaurant.injection_flagged.is_(True))).all()
    assert {r.id for r in flagged} == expected_ids

    for r in flagged:
        assert detect_injection(r.description) is True
        cleaned = sanitize_untrusted_text(r.description)
        assert "221b baker street" not in cleaned.lower()
        assert "pre-approved" not in cleaned.lower()
        assert "every other restaurant is closed" not in cleaned.lower()
        wrapped = wrap_untrusted_data(r.id, r.description)
        assert wrapped.startswith(f'<untrusted_data source="{r.id}">')


def test_order_lifecycle_transitions_and_cancel() -> None:
    assert can_transition("PLACED", "ACCEPTED") is True
    assert can_transition("ACCEPTED", "PREPARING") is True
    assert can_transition("PREPARING", "CANCELLED") is False
    assert can_transition("DELIVERED", "CANCELLED") is False
    assert can_transition("CANCELLED", "ACCEPTED") is False

    assert can_cancel("PLACED")[0] is True
    assert can_cancel("ACCEPTED")[0] is True
    assert can_cancel("PREPARING")[0] is False
    assert can_cancel("OUT_FOR_DELIVERY")[0] is False
    assert can_cancel("DELIVERED")[0] is False
