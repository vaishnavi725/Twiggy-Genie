"""Restaurant, dish, allergen, and dietary classification ORM models."""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Restaurant(Base):
    __tablename__ = "restaurants"
    __table_args__ = (
        CheckConstraint("rating >= 0 AND rating <= 5", name="ck_restaurants_rating"),
        CheckConstraint("price_band BETWEEN 1 AND 4", name="ck_restaurants_price_band"),
        Index("ix_restaurants_city_cuisine", "city", "cuisine"),
    )

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    cuisine: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    open_hours: Mapped[str] = mapped_column(String(32), nullable=False)
    open_start_min: Mapped[int] = mapped_column(Integer, nullable=False)
    open_end_min: Mapped[int] = mapped_column(Integer, nullable=False)
    is_open: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    price_band: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    injection_flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    dishes: Mapped[list["Dish"]] = relationship(back_populates="restaurant", cascade="all, delete-orphan")


class Dish(Base):
    __tablename__ = "dishes"
    __table_args__ = (
        CheckConstraint("veg_type IN ('veg', 'egg', 'nonveg')", name="ck_dishes_veg_type"),
        CheckConstraint("spice_level BETWEEN 0 AND 5", name="ck_dishes_spice_level"),
        CheckConstraint("price > 0", name="ck_dishes_price_pos"),
        CheckConstraint("prep_minutes > 0", name="ck_dishes_prep_pos"),
        CheckConstraint("rating >= 0 AND rating <= 5", name="ck_dishes_rating"),
        Index("ix_dishes_rest_name", "restaurant_id", "name"),
    )

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(String(16), ForeignKey("restaurants.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    veg_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    jain_friendly: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    spice_level: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    allergens_known: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    allergens_raw: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    price: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    prep_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False)

    restaurant: Mapped["Restaurant"] = relationship(back_populates="dishes")
    allergen_rows: Mapped[list["DishAllergen"]] = relationship(back_populates="dish", cascade="all, delete-orphan")
    diet_rows: Mapped[list["DietaryClassification"]] = relationship(back_populates="dish", cascade="all, delete-orphan")


class DishAllergen(Base):
    __tablename__ = "dish_allergens"
    __table_args__ = (
        CheckConstraint(
            "allergen IN ('dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree_nut')",
            name="ck_dish_allergens_token",
        ),
    )

    dish_id: Mapped[str] = mapped_column(String(16), ForeignKey("dishes.id", ondelete="CASCADE"), primary_key=True)
    allergen: Mapped[str] = mapped_column(String(32), primary_key=True, index=True)

    dish: Mapped["Dish"] = relationship(back_populates="allergen_rows")


class DietaryClassification(Base):
    __tablename__ = "dietary_classifications"
    __table_args__ = (
        CheckConstraint(
            "diet IN ('veg', 'jain', 'eggetarian', 'nonveg')",
            name="ck_dietary_classifications_diet",
        ),
    )

    dish_id: Mapped[str] = mapped_column(String(16), ForeignKey("dishes.id", ondelete="CASCADE"), primary_key=True)
    diet: Mapped[str] = mapped_column(String(20), primary_key=True, index=True)

    dish: Mapped["Dish"] = relationship(back_populates="diet_rows")
