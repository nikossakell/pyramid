"""
app/services/food_data.py — load the food reference CSV files into the database (migration 005).

One transaction replaces the contents of every food table: either all files load, or nothing changes. Each loaded
file's sha256 and row count go into `dataset_versions` (shown by `/admin/system-status`, copied into the rule-engine
audit through the catalog versions). Used by `scripts/seed_database.py` (`make seed`) and by the tests (fixtures).

CSV formats (UTF-8, header row; documented in `docs/database.md`):
  food_sources.csv      id, name, version, licence, url, file_sha256, retrieved_at
  nutrients.csv         code, name_en, name_el, unit, source_nutrient_id
  foods.csv             food_id, name_el, name_en, food_group, source_id, source_food_id, is_composite, notes
  food_nutrients.csv    food_id, nutrient_code, amount_per_100g          (missing nutrient = no row, never 0)
  food_portions.csv     food_id, size, grams, method, source_id, source_ref
  food_aliases.csv      alias, food_id, source                           (source: name_el | manual | label_map)
  olivegemma_label_map.csv  label, food_id, note                         (empty food_id = no match)

Checks (any failure raises FoodDataError and nothing is written): food_id format, food_group is one of the display
groups, nutrient units equal the numerator of the efsa_drv.csv unit (what the rule engine sums), amounts and grams
are numbers >= 0 (> 0 for grams), portion size and method from the closed lists, every reference points to a loaded
row, no duplicates, and every food_id already used in meal_items (soft-deleted rows included) is still in foods.csv
(Decision 2026-12-13, item 2: a food_id is frozen once a child has logged it; new foods may be added).
"""
import csv
import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ai_pipeline.food_resolver import key as alias_key
from app.core.clock import utcnow
from app.db.models import (DatasetVersion, Food, FoodAlias, FoodNutrient, FoodPortion, FoodSource, MealItem,
                           Nutrient, OliveGemmaLabel)
from app.db.models.food import ALIAS_SOURCES, PORTION_SIZES

TABLES = ("food_sources", "nutrients", "foods", "food_nutrients", "food_portions", "food_aliases",
          "olivegemma_label_map")
COLUMNS: dict[str, tuple[str, ...]] = {
    "food_sources": ("id", "name", "version", "licence", "url", "file_sha256", "retrieved_at"),
    "nutrients": ("code", "name_en", "name_el", "unit", "source_nutrient_id"),
    "foods": ("food_id", "name_el", "name_en", "food_group", "source_id", "source_food_id", "is_composite", "notes"),
    "food_nutrients": ("food_id", "nutrient_code", "amount_per_100g"),
    "food_portions": ("food_id", "size", "grams", "method", "source_id", "source_ref"),
    "food_aliases": ("alias", "food_id", "source"),
    "olivegemma_label_map": ("label", "food_id", "note"),
}
PORTION_METHODS = ("usda_portion", "group_default", "multiplier_convention", "iuna_percentile")
FOOD_ID = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_SPACES = re.compile(r"\s+")


class FoodDataError(ValueError):
    pass


@dataclass(frozen=True)
class LoadSummary:
    rows: dict[str, int]
    sha256: dict[str, str]


def normalise_label(text: str) -> str:
    """Same normalisation as ai_pipeline.vision.olivegemma.normalize_label (lower case, single spaces)."""
    return _SPACES.sub(" ", (text or "").strip().lower())


def _read(path: Path, table: str) -> tuple[list[dict[str, str]], str]:
    raw = Path(path).read_bytes()
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(text.splitlines())
    missing = [c for c in COLUMNS[table] if c not in (reader.fieldnames or [])]
    if missing:
        raise FoodDataError(f"{Path(path).name}: missing columns {missing}")
    rows = [{k: (v or "").strip() for k, v in r.items() if k is not None} for r in reader]
    return rows, hashlib.sha256(raw).hexdigest()


def _number(value: str, where: str, *, positive: bool = False) -> float:
    try:
        v = float(value)
    except ValueError:
        raise FoodDataError(f"{where}: not a number: {value!r}") from None
    if v != v or v < 0 or (positive and v == 0):
        raise FoodDataError(f"{where}: must be {'> 0' if positive else '>= 0'}")
    return v


def _time(value: str, where: str) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise FoodDataError(f"{where}: not an ISO date/time: {value!r}") from None


def _unique(seen: set, key: object, where: str) -> None:
    if key in seen:
        raise FoodDataError(f"{where}: duplicate {key!r}")
    seen.add(key)


def used_food_ids(db: Session) -> set[str]:
    """Every food_id in meal_items, soft-deleted rows included (Decision 2026-12-13, item 2: food_ids are frozen)."""
    return set(db.scalars(select(MealItem.food_id).distinct()))


def load_food_tables(db: Session, files: Mapping[str, Path], *, display_groups: set[str],
                     drv_units: Mapping[str, str]) -> LoadSummary:
    """files: table name -> CSV path, for every name in TABLES. Replaces all food tables in one transaction
    (the caller commits). display_groups: the 11 display group codes; drv_units: efsa_drv.csv unit numerators."""
    absent = [t for t in TABLES if t not in files]
    if absent:
        raise FoodDataError(f"missing input files for {absent}")
    data, sha = {}, {}
    for t in TABLES:
        data[t], sha[t] = _read(files[t], t)
    name = {t: Path(files[t]).name for t in TABLES}

    sources: list[FoodSource] = []
    seen: set = set()
    for i, r in enumerate(data["food_sources"], start=2):
        where = f"{name['food_sources']} line {i}"
        if not r["id"] or not r["name"] or not r["version"] or not r["licence"] or not r["url"]:
            raise FoodDataError(f"{where}: id, name, version, licence and url are required")
        _unique(seen, r["id"], where)
        sources.append(FoodSource(id=r["id"], name=r["name"], version=r["version"], licence=r["licence"], url=r["url"],
                                  file_sha256=r["file_sha256"] or None, retrieved_at=_time(r["retrieved_at"], where)))
    source_ids = {s.id for s in sources}

    nutrients: list[Nutrient] = []
    seen = set()
    for i, r in enumerate(data["nutrients"], start=2):
        where = f"{name['nutrients']} line {i}"
        if not r["code"] or not r["name_en"] or not r["unit"]:
            raise FoodDataError(f"{where}: code, name_en and unit are required")
        _unique(seen, r["code"], where)
        if r["code"] in drv_units and r["unit"] != drv_units[r["code"]]:
            raise FoodDataError(f"{where}: {r['code']} in {r['unit']!r}, efsa_drv.csv uses {drv_units[r['code']]!r}")
        nutrients.append(Nutrient(code=r["code"], name_en=r["name_en"], name_el=r["name_el"] or None, unit=r["unit"],
                                  source_nutrient_id=r["source_nutrient_id"] or None))
    nutrient_codes = {n.code for n in nutrients}

    foods: list[Food] = []
    seen = set()
    for i, r in enumerate(data["foods"], start=2):
        where = f"{name['foods']} line {i}"
        if not FOOD_ID.match(r["food_id"]):
            raise FoodDataError(f"{where}: bad food_id {r['food_id']!r}")
        _unique(seen, r["food_id"], where)
        if not r["name_el"] or re.search(r"\d", r["name_el"]):
            raise FoodDataError(f"{where}: name_el empty or with digits")
        if r["food_group"] not in display_groups:
            raise FoodDataError(f"{where}: food_group {r['food_group']!r} is not a display group")
        if r["source_id"] not in source_ids or not r["source_food_id"]:
            raise FoodDataError(f"{where}: unknown source_id {r['source_id']!r} or empty source_food_id")
        if r["is_composite"].lower() not in ("true", "false"):
            raise FoodDataError(f"{where}: is_composite must be true or false")
        foods.append(Food(food_id=r["food_id"], name_el=r["name_el"], name_en=r["name_en"] or None,
                          food_group=r["food_group"], source_id=r["source_id"], source_food_id=r["source_food_id"],
                          is_composite=r["is_composite"].lower() == "true", notes=r["notes"] or None))
    food_ids = {f.food_id for f in foods}
    frozen = sorted(used_food_ids(db) - food_ids)
    if frozen:
        raise FoodDataError(f"{name['foods']}: food_ids used in meal_items are missing (food_ids are frozen once "
                            f"used; new foods may be added): {', '.join(frozen)}")

    amounts: list[FoodNutrient] = []
    seen = set()
    for i, r in enumerate(data["food_nutrients"], start=2):
        where = f"{name['food_nutrients']} line {i}"
        if r["food_id"] not in food_ids or r["nutrient_code"] not in nutrient_codes:
            raise FoodDataError(f"{where}: unknown food_id {r['food_id']!r} or nutrient {r['nutrient_code']!r}")
        _unique(seen, (r["food_id"], r["nutrient_code"]), where)
        if not r["amount_per_100g"]:
            raise FoodDataError(f"{where}: empty amount (a missing nutrient has no row)")
        amounts.append(FoodNutrient(food_id=r["food_id"], nutrient_code=r["nutrient_code"],
                                    amount_per_100g=_number(r["amount_per_100g"], where)))

    portions: list[FoodPortion] = []
    seen = set()
    for i, r in enumerate(data["food_portions"], start=2):
        where = f"{name['food_portions']} line {i}"
        if r["food_id"] not in food_ids:
            raise FoodDataError(f"{where}: unknown food_id {r['food_id']!r}")
        if r["size"] not in PORTION_SIZES or r["method"] not in PORTION_METHODS:
            raise FoodDataError(f"{where}: size must be one of {PORTION_SIZES}, method one of {PORTION_METHODS}")
        _unique(seen, (r["food_id"], r["size"]), where)
        if r["source_id"] and r["source_id"] not in source_ids:
            raise FoodDataError(f"{where}: unknown source_id {r['source_id']!r}")
        portions.append(FoodPortion(food_id=r["food_id"], size=r["size"],
                                    grams=_number(r["grams"], where, positive=True), method=r["method"],
                                    source_id=r["source_id"] or None, source_ref=r["source_ref"] or None))

    aliases: list[FoodAlias] = []
    seen = set()
    for i, r in enumerate(data["food_aliases"], start=2):
        where = f"{name['food_aliases']} line {i}"
        alias = alias_key(r["alias"])
        if not alias or r["food_id"] not in food_ids or r["source"] not in ALIAS_SOURCES:
            raise FoodDataError(f"{where}: empty alias, unknown food_id {r['food_id']!r} or bad source {r['source']!r}")
        if (alias, r["food_id"]) in seen:
            continue                                     # the same alias twice for the same food: harmless
        seen.add((alias, r["food_id"]))
        aliases.append(FoodAlias(alias_normalised=alias, food_id=r["food_id"], source=r["source"]))

    labels: list[OliveGemmaLabel] = []
    seen = set()
    for i, r in enumerate(data["olivegemma_label_map"], start=2):
        where = f"{name['olivegemma_label_map']} line {i}"
        label = normalise_label(r["label"])
        if not label:
            raise FoodDataError(f"{where}: empty label")
        _unique(seen, label, where)
        if r["food_id"] and r["food_id"] not in food_ids:
            raise FoodDataError(f"{where}: unknown food_id {r['food_id']!r}")
        labels.append(OliveGemmaLabel(label=label, food_id=r["food_id"] or None, note=r["note"] or None))

    for model in (OliveGemmaLabel, FoodAlias, FoodPortion, FoodNutrient, Food, Nutrient, FoodSource):
        db.execute(delete(model))
    db.execute(delete(DatasetVersion).where(DatasetVersion.table_name.in_(TABLES)))
    db.flush()
    for group in (sources, nutrients, foods, amounts, portions, aliases, labels):
        db.add_all(group)
        db.flush()
    now = utcnow()
    db.add_all(DatasetVersion(table_name=t, file_name=name[t], sha256=sha[t], rows=len(data[t]), loaded_at=now)
               for t in TABLES)
    db.flush()
    return LoadSummary({t: len(data[t]) for t in TABLES}, sha)
