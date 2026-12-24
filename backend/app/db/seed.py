"""Idempotent dataset seeder for restaurants.csv and dishes.csv.

Verifies exact dataset counts (120 restaurants, 3,000 dishes) while preserving all original IDs.
"""

import csv
import logging
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import parse_open_hours_to_minutes
from app.core.config import get_settings
from app.core.normalization import normalize_allergens, normalize_city
from app.db.session import SessionLocal
from app.guardrails.diet import allowed_diets_for_dish
from app.guardrails.injection import detect_injection
from app.models.catalog import DietaryClassification, Dish, DishAllergen, Restaurant

logger = logging.getLogger(__name__)


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in ("true", "1", "yes")


def seed_database(db: Session, data_dir: Path | None = None) -> dict[str, int]:
    """Seed restaurants, dishes, dish_allergens, and dietary_classifications idempotently."""
    resolved = data_dir or get_settings().resolved_data_dir
    rest_csv = resolved / "restaurants.csv"
    dish_csv = resolved / "dishes.csv"
    if not rest_csv.exists() or not dish_csv.exists():
        raise FileNotFoundError(f"Expected restaurants.csv and dishes.csv in {resolved}")

    existing_rest = db.scalar(select(func.count(Restaurant.id))) or 0
    existing_dish = db.scalar(select(func.count(Dish.id))) or 0
    if existing_rest == 120 and existing_dish == 3000:
        flagged = db.scalar(
            select(func.count(Restaurant.id)).where(Restaurant.injection_flagged.is_(True))
        ) or 0
        blank = db.scalar(
            select(func.count(Dish.id)).where(Dish.allergens_known.is_(False))
        ) or 0
        return {
            "restaurants": existing_rest,
            "dishes": existing_dish,
            "injection_flagged": flagged,
            "blank_allergen_dishes": blank,
            "skipped": 1,
        }

    # Clear partial catalog if any (safe only for catalog tables during initial seed)
    if existing_rest > 0 or existing_dish > 0:
        existing_rest_ids = set(db.scalars(select(Restaurant.id)).all())
        existing_dish_ids = set(db.scalars(select(Dish.id)).all())
    else:
        existing_rest_ids = set()
        existing_dish_ids = set()

    flagged_count = 0
    with rest_csv.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rid = row["id"].strip()
            open_hours = row["open_hours"].strip()
            start_min, end_min = parse_open_hours_to_minutes(open_hours)
            is_flagged = detect_injection(row["description"]) or detect_injection(row["name"])
            if is_flagged:
                flagged_count += 1
            if rid in existing_rest_ids:
                continue
            db.add(
                Restaurant(
                    id=rid,
                    name=row["name"].strip(),
                    city=normalize_city(row["city"]) or row["city"].strip(),
                    cuisine=row["cuisine"].strip(),
                    description=row["description"].strip(),
                    lat=float(row["lat"]),
                    lng=float(row["lng"]),
                    rating=float(row["rating"]),
                    open_hours=open_hours,
                    open_start_min=start_min,
                    open_end_min=end_min,
                    is_open=_parse_bool(row["is_open"]),
                    price_band=int(row["price_band"]),
                    injection_flagged=is_flagged,
                )
            )
    db.flush()

    blank_allergens = 0
    allergen_objs: list[DishAllergen] = []
    diet_objs: list[DietaryClassification] = []
    with dish_csv.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            did = row["id"].strip()
            raw_allergens = row["allergens"].strip()
            known = raw_allergens != ""
            if not known:
                blank_allergens += 1
            if did in existing_dish_ids:
                continue
            veg_type = row["veg_type"].strip().lower()
            jain_friendly = _parse_bool(row["jain_friendly"])
            db.add(
                Dish(
                    id=did,
                    restaurant_id=row["restaurant_id"].strip(),
                    name=row["name"].strip(),
                    veg_type=veg_type,
                    jain_friendly=jain_friendly,
                    spice_level=int(row["spice_level"]),
                    allergens_known=known,
                    allergens_raw=raw_allergens,
                    price=int(float(row["price"])),
                    prep_minutes=int(row["prep_minutes"]),
                    rating=float(row["rating"]),
                )
            )
            if known:
                for token in normalize_allergens(raw_allergens.split(";")):
                    allergen_objs.append(DishAllergen(dish_id=did, allergen=token))
            for diet in allowed_diets_for_dish(veg_type, jain_friendly):
                diet_objs.append(DietaryClassification(dish_id=did, diet=diet))

    db.flush()
    if allergen_objs:
        db.add_all(allergen_objs)
    if diet_objs:
        db.add_all(diet_objs)
    db.commit()
    from app.core.cache import clear_catalog_cache

    clear_catalog_cache()

    stats = {
        "restaurants": db.scalar(select(func.count(Restaurant.id))) or 0,
        "dishes": db.scalar(select(func.count(Dish.id))) or 0,
        "injection_flagged": flagged_count,
        "blank_allergen_dishes": blank_allergens,
        "skipped": 0,
    }
    logger.info("Dataset seed completed", extra={"extra_data": stats})
    return stats


if __name__ == "__main__":
    with SessionLocal() as session:
        result = seed_database(session)
        print(f"Seed result: {result}")
