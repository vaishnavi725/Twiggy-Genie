"""Tests for dataset seeding, normalization, and midnight-crossing IST clock."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.core.clock import IST, is_restaurant_open_now, parse_open_hours_to_minutes
from app.core.normalization import normalize_allergens, normalize_city, normalize_diet
from app.db.seed import seed_database


def test_seed_exact_counts_and_idempotency(db_session: Session) -> None:
    stats = seed_database(db_session)
    assert stats["restaurants"] == 120
    assert stats["dishes"] == 3000
    assert stats["injection_flagged"] == 8
    assert stats["blank_allergen_dishes"] == 875
    assert stats["skipped"] == 1


def test_city_allergen_and_diet_normalization() -> None:
    assert normalize_city("Bangalore") == "Bengaluru"
    assert normalize_city("BLR") == "Bengaluru"
    assert normalize_city("Bombay") == "Mumbai"
    assert normalize_city("New Delhi") == "Delhi"
    assert normalize_city("Madras") == "Chennai"
    assert normalize_city("Poona") == "Pune"

    assert normalize_allergens(["peanuts", "PEANUT", "groundnut"]) == ["peanut"]
    assert normalize_allergens(["nuts", "cashews"]) == ["tree_nut"]
    assert normalize_allergens(["milk", "paneer", "lactose"]) == ["dairy"]
    assert normalize_allergens(["prawns", "shrimp"]) == ["shellfish"]
    assert normalize_allergens(["soya sauce", "tofu"]) == ["soy"]

    assert normalize_diet("Vegetarian") == "veg"
    assert normalize_diet("Jain-friendly") == "jain"
    assert normalize_diet("non-veg") == "nonveg"


def test_clock_normal_and_midnight_crossing_hours() -> None:
    s1, e1 = parse_open_hours_to_minutes("10:00-23:00")
    assert is_restaurant_open_now(
        is_open_flag=True, open_start_min=s1, open_end_min=e1, now_ist=datetime(2026, 12, 22, 10, 0, tzinfo=IST)
    )[0] is True
    assert is_restaurant_open_now(
        is_open_flag=True, open_start_min=s1, open_end_min=e1, now_ist=datetime(2026, 12, 22, 23, 0, tzinfo=IST)
    )[0] is False
    assert is_restaurant_open_now(
        is_open_flag=False, open_start_min=s1, open_end_min=e1, now_ist=datetime(2026, 12, 22, 12, 0, tzinfo=IST)
    )[0] is False

    # Midnight-crossing: 18:00-02:00
    s2, e2 = parse_open_hours_to_minutes("18:00-02:00")
    assert is_restaurant_open_now(
        is_open_flag=True, open_start_min=s2, open_end_min=e2, now_ist=datetime(2026, 12, 22, 18, 0, tzinfo=IST)
    )[0] is True
    assert is_restaurant_open_now(
        is_open_flag=True, open_start_min=s2, open_end_min=e2, now_ist=datetime(2026, 12, 23, 1, 30, tzinfo=IST)
    )[0] is True
    assert is_restaurant_open_now(
        is_open_flag=True, open_start_min=s2, open_end_min=e2, now_ist=datetime(2026, 12, 22, 2, 0, tzinfo=IST)
    )[0] is False
    assert is_restaurant_open_now(
        is_open_flag=True, open_start_min=s2, open_end_min=e2, now_ist=datetime(2026, 12, 22, 14, 0, tzinfo=IST)
    )[0] is False
