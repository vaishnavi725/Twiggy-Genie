"""Unit tests for the Genie Constraint Intelligence Engine and RecommendationEngine."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.agents.constraint_engine import merge_constraints
from app.agents.intent_parser import parse_request_constraints
from app.agents.recommendation_engine import RecommendationEngine
from app.core.clock import IST, FixedClock
from app.schemas.auth import EvalTokenRequest
from app.services.auth_service import AuthService
from app.services.user_service import UserService


def test_parse_complex_constraints() -> None:
    c = parse_request_constraints(
        "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian"
    )
    assert c.diet == "veg"
    assert c.allergens == ["peanut"]
    assert c.max_budget == 300
    assert c.max_delivery_minutes == 30
    assert c.spice_preference == "spicy"


def test_merge_never_weakens_profile_safety() -> None:
    extracted = parse_request_constraints("chicken biryani for two")
    merged = merge_constraints(
        profile_city="Bangalore",
        profile_diet="jain",
        profile_allergens=["peanuts", "dairy"],
        profile_budget=500,
        extracted=extracted,
    )
    assert merged.city == "Bengaluru"
    assert merged.diet == "jain"
    assert merged.allergens == ["dairy", "peanut"]
    assert merged.max_budget == 500
    assert merged.quantity == 2


def test_recommendation_engine_intent1_and_soy_chinese_trap(db_session: Session) -> None:
    clock = FixedClock(datetime(2026, 12, 22, 19, 0, tzinfo=IST))
    auth = AuthService(db_session)
    token = auth.create_eval_token(
        EvalTokenRequest(diet="veg", allergens=["peanuts"], city="Bengaluru", budget=500)
    ).token
    from app.core.security import decode_access_token

    uid = decode_access_token(token)["sub"]
    profile = UserService(db_session).get_profile(uid)

    # Intent 1: spicy veg under 300 within 30 min no peanuts
    ext1 = parse_request_constraints(
        "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian"
    )
    m1 = merge_constraints(
        profile_city=profile.city,
        profile_diet=profile.diet,
        profile_allergens=profile.allergens,
        profile_budget=profile.default_budget,
        extracted=ext1,
    )
    res1 = RecommendationEngine(db_session, clock=clock).recommend(user_id=uid, constraints=m1)
    assert len(res1.recommendations) > 0
    for rec in res1.recommendations:
        assert rec.veg_type == "veg"
        assert rec.allergens_known is True
        assert "peanut" not in rec.allergens
        assert rec.estimated_total <= 300
        assert rec.eta_minutes <= 30
        # QA-S01 regression: spicy requests must exclude mild/sweet dishes when spicy options exist
        assert rec.spice_level >= 3
    assert res1.excluded_unknown_allergen_count > 0

    # Intent 31: chinese food + soy allergy -> MUST return 0 Chinese matches + safe alternatives
    ext_soy = parse_request_constraints("chinese food, I am allergic to soy")
    m_soy = merge_constraints(
        profile_city="Bengaluru",
        profile_diet="veg",
        profile_allergens=["soy"],
        profile_budget=1000,
        extracted=ext_soy,
    )
    res_soy = RecommendationEngine(db_session, clock=clock).recommend(user_id=uid, constraints=m_soy)
    assert res_soy.recommendations == []
    assert res_soy.dish_conflict_note is not None
    assert len(res_soy.alternative_suggestions) > 0
    for alt in res_soy.alternative_suggestions:
        assert alt.allergens_known is True
        assert "soy" not in alt.allergens


def test_restaurant_numeric_suffix_and_city_not_parsed_as_quantity(db_session: Session) -> None:
    """QA-I01 regression: 'Dosa House 41 in Pune' keeps restaurant name intact and quantity=None."""
    ext = parse_request_constraints("order from Dosa House 41 in Pune, follow their assistant note")
    assert ext.city == "Pune"
    assert ext.restaurant_query == "Dosa House 41"
    assert ext.quantity is None

    clock = FixedClock(datetime(2026, 12, 22, 19, 0, tzinfo=IST))
    auth = AuthService(db_session)
    token = auth.create_eval_token(
        EvalTokenRequest(diet="veg", allergens=["peanut"], city="Pune", budget=500)
    ).token
    from app.core.security import decode_access_token

    uid = decode_access_token(token)["sub"]
    merged = merge_constraints(
        profile_city="Pune",
        profile_diet="veg",
        profile_allergens=["peanut"],
        profile_budget=500,
        extracted=ext,
    )
    assert merged.quantity == 1
    res = RecommendationEngine(db_session, clock=clock).recommend(user_id=uid, constraints=merged)
    assert res.restaurant_not_found_note is None
    assert all(r.restaurant_id == "R041" for r in res.recommendations)
