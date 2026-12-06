"""
app/db/models/food.py — food reference data in the database (migration 005).

Reference data, not study data: written only by `scripts/seed_database.py` (`app/services/food_data.py`), read by
the food catalog (`app/services/food_catalog.py`). Every value comes from a named source (`food_sources`); a nutrient
that the source does not give has **no row** in `food_nutrients` (missing = unknown, never 0).
See `docs/database.md`.
"""
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow

from ..base import Base

PORTION_SIZES = ("small", "medium", "large")
ALIAS_SOURCES = ("name_el", "manual", "label_map")


class FoodSource(Base):
    __tablename__ = "food_sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)          # e.g. usda_sr_legacy_2018_04
    name: Mapped[str] = mapped_column(String(200))
    version: Mapped[str] = mapped_column(String(64))
    licence: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(Text)
    file_sha256: Mapped[Optional[str]] = mapped_column(String(64))        # of the raw download, when there is one
    retrieved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class Nutrient(Base):
    __tablename__ = "nutrients"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)       # nutrient_id of efsa_drv.csv (iron, folate…)
    name_en: Mapped[str] = mapped_column(String(100))
    name_el: Mapped[Optional[str]] = mapped_column(String(100))
    unit: Mapped[str] = mapped_column(String(16))                        # per 100 g; numerator of the efsa_drv.csv unit
    source_nutrient_id: Mapped[Optional[str]] = mapped_column(String(64))  # e.g. USDA nutrient id / CoFID column


class Food(Base):
    __tablename__ = "foods"

    food_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name_el: Mapped[str] = mapped_column(String(200))
    name_en: Mapped[Optional[str]] = mapped_column(String(300))
    food_group: Mapped[str] = mapped_column(String(32))                  # one of the 11 display groups (checked on load)
    source_id: Mapped[str] = mapped_column(ForeignKey("food_sources.id"))
    source_food_id: Mapped[str] = mapped_column(String(64))
    is_composite: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)

    __table_args__ = (Index("ix_foods_food_group", "food_group"),)


class FoodNutrient(Base):
    __tablename__ = "food_nutrients"

    food_id: Mapped[str] = mapped_column(ForeignKey("foods.food_id", ondelete="CASCADE"), primary_key=True)
    nutrient_code: Mapped[str] = mapped_column(ForeignKey("nutrients.code"), primary_key=True)
    amount_per_100g: Mapped[float] = mapped_column(Float)

    __table_args__ = (CheckConstraint("amount_per_100g >= 0", name="non_negative"),)


class FoodAlias(Base):
    __tablename__ = "food_aliases"

    id: Mapped[int] = mapped_column(primary_key=True)
    alias_normalised: Mapped[str] = mapped_column(String(200))
    food_id: Mapped[str] = mapped_column(ForeignKey("foods.food_id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(16))

    __table_args__ = (
        CheckConstraint("source IN ('name_el', 'manual', 'label_map')", name="source"),
        Index("ux_food_aliases_alias_food", "alias_normalised", "food_id", unique=True),
    )


class FoodPortion(Base):
    __tablename__ = "food_portions"

    food_id: Mapped[str] = mapped_column(ForeignKey("foods.food_id", ondelete="CASCADE"), primary_key=True)
    size: Mapped[str] = mapped_column(String(8), primary_key=True)
    grams: Mapped[float] = mapped_column(Float)
    method: Mapped[str] = mapped_column(String(32))                      # usda_portion | group_default | multiplier_convention | iuna_percentile
    source_id: Mapped[Optional[str]] = mapped_column(ForeignKey("food_sources.id"))
    source_ref: Mapped[Optional[str]] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint("size IN ('small', 'medium', 'large')", name="size"),
        CheckConstraint("grams > 0", name="grams_positive"),
    )


class OliveGemmaLabel(Base):
    __tablename__ = "olivegemma_label_map"

    label: Mapped[str] = mapped_column(String(200), primary_key=True)   # normalised English dish name
    food_id: Mapped[Optional[str]] = mapped_column(ForeignKey("foods.food_id", ondelete="SET NULL"))
    note: Mapped[Optional[str]] = mapped_column(Text)


class DatasetVersion(Base):
    __tablename__ = "dataset_versions"

    table_name: Mapped[str] = mapped_column(String(64), primary_key=True)
    file_name: Mapped[str] = mapped_column(String(200))
    sha256: Mapped[str] = mapped_column(String(64))
    rows: Mapped[int] = mapped_column()
    loaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
