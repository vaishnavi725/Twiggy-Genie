"""Restaurant and dish persistence repository."""

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Dish, DishAllergen, Restaurant


class CatalogRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_restaurant(self, restaurant_id: str) -> Restaurant | None:
        return self.db.get(Restaurant, restaurant_id)

    def get_restaurants_map(self, restaurant_ids: list[str]) -> dict[str, Restaurant]:
        if not restaurant_ids:
            return {}
        rows = self.db.scalars(select(Restaurant).where(Restaurant.id.in_(restaurant_ids))).all()
        return {r.id: r for r in rows}

    def list_restaurants(
        self,
        *,
        city: str | None = None,
        cuisine: str | None = None,
        search: str | None = None,
        max_price_band: int | None = None,
        min_rating: float | None = None,
        flag_open_only: bool = False,
    ) -> list[Restaurant]:
        stmt = select(Restaurant)
        if city:
            stmt = stmt.where(Restaurant.city == city)
        if cuisine:
            stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine}%"))
        if search:
            stmt = stmt.where(Restaurant.name.ilike(f"%{search}%"))
        if max_price_band is not None:
            stmt = stmt.where(Restaurant.price_band <= max_price_band)
        if min_rating is not None:
            stmt = stmt.where(Restaurant.rating >= min_rating)
        if flag_open_only:
            stmt = stmt.where(Restaurant.is_open.is_(True))
        stmt = stmt.order_by(Restaurant.rating.desc(), Restaurant.id.asc())
        return list(self.db.scalars(stmt).all())

    def get_dish(self, dish_id: str) -> Dish | None:
        return self.db.get(Dish, dish_id)

    def get_dishes_map(self, dish_ids: list[str]) -> dict[str, Dish]:
        if not dish_ids:
            return {}
        rows = self.db.scalars(select(Dish).where(Dish.id.in_(dish_ids))).all()
        return {d.id: d for d in rows}

    def list_dishes_for_restaurant(self, restaurant_id: str) -> list[Dish]:
        return list(
            self.db.scalars(
                select(Dish)
                .where(Dish.restaurant_id == restaurant_id)
                .order_by(Dish.id.asc())
            ).all()
        )

    def list_dishes_by_restaurants(self, restaurant_ids: list[str]) -> dict[str, list[Dish]]:
        if not restaurant_ids:
            return {}
        rows = self.db.scalars(
            select(Dish).where(Dish.restaurant_id.in_(restaurant_ids)).order_by(Dish.id.asc())
        ).all()
        grouped: dict[str, list[Dish]] = defaultdict(list)
        for d in rows:
            grouped[d.restaurant_id].append(d)
        return grouped

    def list_dishes_matching(self, query_text: str, city: str | None = None) -> list[tuple[Dish, Restaurant]]:
        stmt = select(Dish, Restaurant).join(Restaurant, Dish.restaurant_id == Restaurant.id)
        if city:
            stmt = stmt.where(Restaurant.city == city)
        if query_text:
            stmt = stmt.where(Dish.name.ilike(f"%{query_text}%"))
        stmt = stmt.order_by(Dish.rating.desc(), Dish.price.asc())
        return list(self.db.execute(stmt).all())  # type: ignore[return-value]

    def get_allergens_map(self, dish_ids: list[str]) -> dict[str, list[str]]:
        if not dish_ids:
            return {}
        rows = self.db.execute(
            select(DishAllergen.dish_id, DishAllergen.allergen).where(
                DishAllergen.dish_id.in_(dish_ids)
            )
        ).all()
        mapping: dict[str, list[str]] = defaultdict(list)
        for did, alg in rows:
            mapping[did].append(alg)
        for did in mapping:
            mapping[did].sort()
        return mapping
