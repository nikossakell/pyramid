"""
app/services/food_catalog.py — the food catalog, read from the database (migration 005, docs/database.md).

Foods, nutrients per 100 g, portions, aliases and the OliveGemma label map come from the food tables, loaded by
`scripts/seed_database.py` (`app/services/food_data.py`). There is no built-in or fallback list: with an empty `foods`
table the catalog is unavailable, `/health` reports `foods: empty` and text, search and photo return
503 `{"foods_unavailable": true}`.

Still read from CSV (reference data that is not food composition): `efsa_drv.csv` (the unit numerators the rule
engine sums), `food_groups.csv` and `display_food_groups.csv` (the 11 display groups, ΠΡΟΣΧΕΔΙΟ — έγκριση
διαιτολόγου). Every food's group must be a display group.

A nutrient with no row in `food_nutrients` is unknown, never zero. A food without all three portion sizes cannot be
logged and is left out of the catalog (listed in `excluded`, logged at load).

`CatalogStore` caches the catalog and rebuilds it when `dataset_versions` changes, so `make seed` takes effect without
restarting the application. Versions (file sha256 and `db:<table>` sha256 of each loaded CSV) go into the rule-engine
audit (Κανόνας 5).
"""
import csv
import hashlib
import logging
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from ai_pipeline.food_resolver import CANDIDATE_MIN_PREFIX, CANDIDATE_MIN_RATIO, FoodResolver, key as resolver_key
from rule_engine.models import FoodItem

from ai_pipeline.text.child_language import unify_bones
from app.db.models import (DatasetVersion, Food, FoodAlias, FoodNutrient, FoodPortion, FoodSource, Nutrient,
                           OliveGemmaLabel)
from app.db.models.enums import Portion

log = logging.getLogger("pyramid.foods")


class FoodCatalogError(ValueError):
    pass


class FoodsUnavailable(Exception):
    """The food tables are empty or inconsistent: text, search and photo return 503 foods_unavailable."""


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@dataclass(frozen=True)
class CatalogFood:
    item: FoodItem                     # what the rule engine needs (nutrients per 100 g)
    portions_g: dict[str, float]       # small | medium | large -> grams

    @property
    def food_id(self) -> str:
        return self.item.food_id

    @property
    def name_el(self) -> str:
        return self.item.name_el

    @property
    def food_group(self) -> str:
        return self.item.food_group


@dataclass(frozen=True)
class DisplayGroup:
    code: str
    label_el: str
    shown: bool                        # False: not shown as «a group you had»
    sort: int                          # display order (returned by /food-groups; not a nutrient value)
    description_el: str = ""           # optional column: what the group is (the «Κατηγορίες» screen, ΠΡΟΣΧΕΔΙΟ)
    offers_el: str = ""                # optional column: what it gives the body, in words, no numbers (R1)


@dataclass(frozen=True)
class FoodCatalog:
    foods: dict[str, CatalogFood]
    resolver: FoodResolver
    versions: dict[str, str]           # file name or db:<table> -> sha256
    display_groups: tuple[DisplayGroup, ...] = ()   # sorted by sort
    label_map: dict[str, str] = field(default_factory=dict)   # normalised OliveGemma label -> food_id (loaded foods)
    excluded: tuple[str, ...] = ()     # food_ids left out (incomplete portions)

    def get(self, food_id: str) -> Optional[CatalogFood]:
        return self.foods.get(food_id)

    def grams(self, food_id: str, portion: str) -> float:
        return self.foods[food_id].portions_g[portion]

    def food_items(self) -> dict[str, FoodItem]:
        return {fid: f.item for fid, f in self.foods.items()}

    @property
    def group_codes(self) -> frozenset[str]:
        """The main groups the API accepts (the display groups)."""
        return frozenset(g.code for g in self.display_groups) or frozenset(f.food_group for f in self.foods.values())

    def shown_groups(self, codes: Iterable[str]) -> list[str]:
        """Only the codes with shown=true, in display order."""
        codes = set(codes)
        if not self.display_groups:
            return sorted(codes)
        return [g.code for g in self.display_groups if g.shown and g.code in codes]

    def display_group(self, code: str) -> Optional[DisplayGroup]:
        return next((g for g in self.display_groups if g.code == code), None)

    def foods_in_group(self, code: str) -> list[CatalogFood]:
        return sorted((f for f in self.foods.values() if f.food_group == code), key=lambda f: resolver_key(f.name_el))


def drv_unit_numerators(efsa_drv_csv: Path) -> dict[str, str]:
    """nutrient_id -> numerator of the efsa_drv.csv unit (e.g. "g/kg_bw/d" -> "g")."""
    out: dict[str, str] = {}
    with Path(efsa_drv_csv).open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            unit = (r.get("unit") or "").strip()
            if not unit:
                continue
            num = unit.split("/")[0]
            if out.setdefault(r["nutrient_id"].strip(), num) != num:
                raise FoodCatalogError(f"efsa_drv.csv: {r['nutrient_id']} has more than one unit")
    return out


def group_ids(food_groups_csv: Path) -> set[str]:
    with Path(food_groups_csv).open(encoding="utf-8", newline="") as f:
        return {r["group_id"].strip() for r in csv.DictReader(f)}


DISPLAY_COLUMNS = ("code", "label_el", "shown", "sort")


def load_display_groups(display_csv: Path, known_groups: set[str]) -> tuple[DisplayGroup, ...]:
    display_csv = Path(display_csv)
    out: dict[str, DisplayGroup] = {}
    with display_csv.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in DISPLAY_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise FoodCatalogError(f"{display_csv.name}: missing columns {missing}")
        for line, r in enumerate(reader, start=2):
            where = f"{display_csv.name} line {line}"
            code, label = (r["code"] or "").strip(), (r["label_el"] or "").strip()
            shown, sort = (r["shown"] or "").strip().lower(), (r["sort"] or "").strip()
            if code not in known_groups:
                raise FoodCatalogError(f"{where}: group {code!r} not in food_groups.csv")
            if code in out:
                raise FoodCatalogError(f"{where}: duplicate group {code!r}")
            if not label or re.search(r"\d", label):
                raise FoodCatalogError(f"{where}: label_el empty or with digits")
            if shown not in ("true", "false") or not sort.isdigit():
                raise FoodCatalogError(f"{where}: shown must be true/false and sort a whole number")
            description, offers = unify_bones((r.get("description_el") or "").strip()), unify_bones((r.get("offers_el") or "").strip())
            if re.search(r"\d", description + offers):
                raise FoodCatalogError(f"{where}: description_el / offers_el with digits (R1)")
            out[code] = DisplayGroup(code, label, shown == "true", int(sort), description, offers)
    if not out:
        raise FoodCatalogError(f"{display_csv.name}: no groups")
    return tuple(sorted(out.values(), key=lambda g: (g.sort, g.code)))


@dataclass(frozen=True)
class ReferenceFiles:
    efsa_drv_csv: Path
    food_groups_csv: Path
    display_groups_csv: Path
    candidate_prefix_min: int = CANDIDATE_MIN_PREFIX
    candidate_min_ratio: float = CANDIDATE_MIN_RATIO

    def display_codes(self) -> set[str]:
        return {g.code for g in load_display_groups(self.display_groups_csv, group_ids(self.food_groups_csv))}


def reference_files(settings) -> ReferenceFiles:
    """From app.config.Settings: efsa_drv.csv, food_groups.csv, the display groups and the resolver thresholds."""
    return ReferenceFiles(settings.DATA_DIR / "efsa_drv.csv", settings.DATA_DIR / "food_groups.csv",
                          settings.data_path(settings.DISPLAY_FOOD_GROUPS_CSV),
                          candidate_prefix_min=settings.CANDIDATE_PREFIX_MIN,
                          candidate_min_ratio=settings.CANDIDATE_MIN_RATIO)


def dataset_versions(db: Session) -> list[dict]:
    return [{"table_name": v.table_name, "file_name": v.file_name, "sha256": v.sha256, "rows": v.rows,
             "loaded_at": v.loaded_at}
            for v in db.scalars(select(DatasetVersion).order_by(DatasetVersion.table_name))]


def dataset_signature(db: Session) -> tuple[tuple[str, str], ...]:
    rows = db.execute(select(DatasetVersion.table_name, DatasetVersion.sha256).order_by(DatasetVersion.table_name))
    return tuple((t, s) for t, s in rows)


def build_catalog(db: Session, ref: ReferenceFiles) -> FoodCatalog:
    """Read the food tables. Raises FoodsUnavailable if there are no loggable foods, FoodCatalogError if the data
    contradict the reference files."""
    units = drv_unit_numerators(ref.efsa_drv_csv)
    display = load_display_groups(ref.display_groups_csv, group_ids(ref.food_groups_csv))
    codes = {g.code for g in display}

    nutrient_units = dict(db.execute(select(Nutrient.code, Nutrient.unit)).all())
    for code, unit in nutrient_units.items():
        if code in units and unit != units[code]:
            raise FoodCatalogError(f"nutrients: {code} in {unit!r}, efsa_drv.csv uses {units[code]!r}")
    amounts: dict[str, dict[str, float]] = {}
    for fid, code, amount in db.execute(select(FoodNutrient.food_id, FoodNutrient.nutrient_code,
                                               FoodNutrient.amount_per_100g)):
        if code in units:                               # the rule engine reads only nutrients with reference values
            amounts.setdefault(fid, {})[code] = float(amount)
    portions: dict[str, dict[str, float]] = {}
    for fid, size, grams in db.execute(select(FoodPortion.food_id, FoodPortion.size, FoodPortion.grams)):
        portions.setdefault(fid, {})[size] = float(grams)
    sources = {s.id: f"{s.name} {s.version}" for s in db.scalars(select(FoodSource))}

    sizes = [p.value for p in Portion]
    foods: dict[str, CatalogFood] = {}
    excluded: list[str] = []
    for f in db.scalars(select(Food).order_by(Food.food_id)):
        if f.food_group not in codes:
            raise FoodCatalogError(f"foods: {f.food_id} has group {f.food_group!r}, not a display group")
        p = portions.get(f.food_id, {})
        if any(s not in p for s in sizes):
            excluded.append(f.food_id)
            continue
        source = f"{sources.get(f.source_id, f.source_id)} #{f.source_food_id}"
        foods[f.food_id] = CatalogFood(FoodItem(f.food_id, f.name_el, f.food_group, amounts.get(f.food_id, {}), source),
                                       {s: p[s] for s in sizes})
    if excluded:
        log.warning("foods_excluded", extra={"fields": {"reason": "incomplete_portions", "count": len(excluded)}})
    if not foods:
        raise FoodsUnavailable("no loggable foods")

    aliases = [(fid, a) for a, fid in db.execute(select(FoodAlias.alias_normalised, FoodAlias.food_id)) if fid in foods]
    try:
        resolver = FoodResolver(((fid, f.name_el) for fid, f in foods.items()), aliases,
                                candidate_prefix_min=ref.candidate_prefix_min,
                                candidate_min_ratio=ref.candidate_min_ratio)
    except ValueError as e:
        raise FoodCatalogError(f"food_aliases: {e}") from e
    label_map = {label: fid for label, fid in db.execute(select(OliveGemmaLabel.label, OliveGemmaLabel.food_id))
                 if fid in foods}

    versions = {Path(p).name: sha256_file(p) for p in (ref.efsa_drv_csv, ref.food_groups_csv, ref.display_groups_csv)}
    versions.update({f"db:{t}": s for t, s in dataset_signature(db)})
    return FoodCatalog(foods, resolver, versions, display, label_map, tuple(excluded))


class CatalogStore:
    """Cached catalog, rebuilt when dataset_versions changes. Thread-safe. on_reload callbacks get the new catalog
    (e.g. the OliveGemma recognizer takes the new label map and foods)."""

    def __init__(self, session_factory: sessionmaker, ref: ReferenceFiles):
        self._sessions = session_factory
        self.ref = ref
        self._lock = threading.Lock()
        self._signature: Optional[tuple] = None
        self._catalog: Optional[FoodCatalog] = None
        self._error: Optional[str] = None
        self.on_reload: list[Callable[[FoodCatalog], None]] = []

    def _refresh(self) -> None:
        with self._sessions() as db:
            signature = dataset_signature(db)
            if signature == self._signature and (self._catalog is not None or self._error is not None):
                return
            with self._lock:
                if signature == self._signature and (self._catalog is not None or self._error is not None):
                    return
                try:
                    catalog, error = build_catalog(db, self.ref), None
                except FoodsUnavailable as e:
                    catalog, error = None, str(e)
                except FoodCatalogError as e:
                    log.error("food_catalog_invalid", extra={"fields": {"error": str(e)}})
                    catalog, error = None, "invalid_food_data"
                self._signature, self._catalog, self._error = signature, catalog, error
        if catalog is not None:
            for callback in self.on_reload:
                callback(catalog)

    def current(self) -> FoodCatalog:
        try:
            self._refresh()
        except SQLAlchemyError:                         # e.g. database not migrated: no food tables
            log.error("food_tables_unreadable")
            raise FoodsUnavailable("food_tables_unreadable") from None
        if self._catalog is None:
            raise FoodsUnavailable(self._error or "no foods")
        return self._catalog

    def peek(self) -> Optional[FoodCatalog]:
        """The catalog or None (never raises FoodsUnavailable)."""
        try:
            return self.current()
        except FoodsUnavailable:
            return None

    def food_count(self, db: Session) -> int:
        return int(db.scalar(select(func.count()).select_from(Food)) or 0)
