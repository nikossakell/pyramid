#!/usr/bin/env python3
"""
scripts/build_food_tables.py — build the food reference tables from the raw sources.

Inputs (all under data/):
  food_selection.csv           the only hand-written list: which source food stands for which PYRAMID food
                               (food_id, name_el, food_group, source, source_food_id, is_composite, portion_class,
                               usda_unit, aliases, olivegemma_labels, notes, cup_weight_from, drop_nutrients, flour,
                               portion_usda_id; aliases / labels / drop_nutrients are ';'-separated)
  sources.csv                  name, version, licence, URL and sha256 of every raw file
  portion_group_defaults.csv   reference portions from Prolepsis 2014, Tables 22-25
  raw/ciqual_2025/..., raw/usda/..., raw/cofid_2021/...   the downloads named in sources.csv (gitignored; sha256
                               checked here)

Outputs (data/, UTF-8, header row; formats in backend/app/services/food_data.py and docs/database.md):
  food_sources.csv, nutrients.csv, foods.csv, food_nutrients.csv, food_portions.csv, food_aliases.csv
  (food_nutrients.csv has a value_note column marking imputed values; the loader ignores it)
  docs/food_tables_report.md   what is missing: nutrients per food, foods without portions, portions by method

Rules (documented in docs/cleanup_2026-12.md, Phase 2 and §6):
  * Nutrient source per food (decision docs/decisions/2026-12-06_ciqual_primary.txt): Ciqual 2025 > CoFID (composite
    dishes only) > USDA (only if neither has the food). Portions may still come from a USDA food (portion_usda_id).
  * Nutrients are found BY NAME in each source's own nutrient table (Ciqual const_*.xml, USDA nutrient.csv, CoFID
    column headers);
    no source IDs are hard-coded. Units are converted to the unit the rule engine sums (numerator of the
    efsa_drv.csv unit) with the explicit conversions in CONVERSIONS.
  * A nutrient the source does not give (missing row, CoFID "N", empty) gets NO row: the rule engine treats it as
    unknown, never as 0. CoFID "Tr" (trace) and Ciqual "traces" are written as 0. Ciqual "< x" (below the limit of
    quantification) is written as x/2, the EFSA (2010) middle bound for left-censored data, and marked in value_note.
  * Vitamin A is EFSA retinol equivalents (µg RE = retinol + beta-carotene/6 + (alpha-carotene +
    beta-cryptoxanthin)/12), the unit of the EFSA DRVs. USDA: computed from its components, all four required.
    CoFID: its "Retinol Equivalent" column (same definition). Ciqual: retinol + beta-carotene/6 (both required).
  * Folate is µg DFE. USDA "Folate, DFE". Ciqual "total folates, DFE" where given, else total folate (equal for
    non-fortified foods). CoFID gives total folate only, so CoFID foods have no folate row.
  * Fortification (decision docs/decisions/2026-12-06_fortification.txt): Greek foods are not fortified like US/UK ones.
    A source item whose description says fortified / enriched / "with added …" (and not unfortified / unenriched /
    "without added …") must either be replaced by a non-fortified item in food_selection.csv or name in
    drop_nutrients the rows to drop (unknown, never a wrong number); otherwise the build stops. Dropped rows are listed
    in the report. Products fortified without saying so in the description cannot be detected this way.
  * Enriched flour (same decision): US wheat flour and cornmeal are enriched with iron, folic acid, thiamin, riboflavin
    and niacin; Greek flour is not mandatorily fortified. Every USDA food in refined_grains, sweets_snacks and
    salty_snacks must say in the `flour` column whether it is made from wheat flour, corn (meal) or neither. A wheat or
    corn food whose USDA description does not say "unenriched" must drop iron and folate (drop_nutrients); otherwise
    the build stops. Thiamin, riboflavin and niacin are not in these tables at all. Whole-grain foods (other groups)
    keep their values.
  * Portions, first rule that applies (food_selection names at most one of usda_unit / portion_class). The method
    column says where each ROW comes from:
      1. Household unit: when food_selection names a usda_unit, the first USDA food_portion row whose description
         starts with it (e.g. "tbsp", "slice", "can or bottle (12 fl oz)") is medium (method usda_portion), with its
         gram weight as described; small = 0.5x and large = 1.5x of it (method multiplier_convention). The curator
         names a unit when USDA's own size words do not fit a child's portion (US fast-food cup sizes, whole melons)
         or are missing; the reason is in the food's notes.
      2. Reference portion: the food's portion_class in portion_group_defaults.csv (Prolepsis 2014 reference
         portions for ages 7-18). A range gives small = lower bound, medium = midpoint, large = upper bound (all
         method group_default). A single value gives medium = value (group_default), small = 0.5x and large = 1.5x
         (multiplier_convention). ml are converted with a USDA "cup" weight (1 cup = 236.588 ml): the food's own, or
         that of the USDA food named in cup_weight_from (same source; e.g. plain yogurt for a yogurt without
         weights); without one, no portions. The class is preferred to USDA's size words because those describe one
         item (one strawberry, one mushroom, a head of cabbage), not a portion.
    BOTH ways of turning one reference value or range into three sizes (range -> lower/midpoint/upper; single value
    -> 0.5x/1.5x) are PYRAMID conventions, not from a source (ΠΡΟΣΧΕΔΙΟ, for dietitian approval; decision
    docs/decisions/2026-12-04_portion_conventions.txt). They are to be replaced by IUNA P25/P50/P75 (method
    iuna_percentile) when that source is added.
      3. USDA sizes: USDA food_portion rows named small / medium / large (also "<item>, small" etc.; not "extra"),
         all three present and increasing: whole items such as an apple, a banana, a tomato (method usda_portion).
    Otherwise the food gets no portions: it is loaded but cannot be logged, and the report lists it.
    The method "iuna_percentile" is reserved for a later source (Irish Food Portion Sizes Database).
  * Aliases: name_el (source name_el) and the hand-written synonyms (source manual). An alias that normalises to
    the same key for two foods stops the build.

Usage:  python scripts/build_food_tables.py [--data-dir data] [--check]   (--check: verify, write nothing)
Needs openpyxl (build-only dependency, `pip install -e "backend[build]"`).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from ai_pipeline.food_resolver import key as alias_key  # noqa: E402  (same normalisation as the app)

SR_DIR = "raw/usda/FoodData_Central_sr_legacy_food_csv_2018-04/FoodData_Central_sr_legacy_food_csv_2018-04"
FF_DIR = "raw/usda/FoodData_Central_foundation_food_csv_2026-04-30/FoodData_Central_foundation_food_csv_2026-04-30"
COFID_XLSX = "raw/cofid_2021/McCance_Widdowsons_Composition_of_Foods_Integrated_Dataset_2021.xlsx"
CIQUAL_DIR = "raw/ciqual_2025"
CIQUAL_FILES = {"alim": "alim_2025_11_03.xml", "const": "const_2025_11_03.xml", "compo": "compo_2025_11_03.xml"}
RAW_FILES = {   # source_id -> raw file whose sha256 must equal sources.csv (other files: sha256 listed in its notes)
    "ciqual_2025": f"{CIQUAL_DIR}/{CIQUAL_FILES['compo']}",
    "usda_sr_legacy_2018_04": "raw/usda/FoodData_Central_sr_legacy_food_csv_2018-04.zip",
    "usda_foundation_2026_04_30": "raw/usda/FoodData_Central_foundation_food_csv_2026-04-30.zip",
    "cofid_2021": COFID_XLSX,
    "prolepsis_2014_kids": "raw/prolepsis_2014/KIDS_PRO.pdf",
}
USDA_DIRS = {"usda_sr_legacy_2018_04": SR_DIR, "usda_foundation_2026_04_30": FF_DIR}
GUIDE_SOURCE = "prolepsis_2014_kids"
PORTION_SOURCE = "usda_sr_legacy_2018_04"       # household units, item sizes and cup weights (portion_usda_id)
SOURCE_LABEL = {"ciqual_2025": "Ciqual", "cofid_2021": "CoFID", "usda_sr_legacy_2018_04": "USDA",
                "usda_foundation_2026_04_30": "USDA"}

ML_PER_CUP = 236.588                  # US customary cup
SINGLE_VALUE_FACTORS = {"small": 0.5, "medium": 1.0, "large": 1.5}
SIZES = ("small", "medium", "large")
CONVENTION = "small/large = 0.5x/1.5x of medium (PYRAMID convention, not from a source, ΠΡΟΣΧΕΔΙΟ)"
RANGE_RULE = ("small = lower bound, medium = midpoint, large = upper bound (PYRAMID convention, not from a source, "
              "ΠΡΟΣΧΕΔΙΟ)")
MULTIPLIER_METHOD = "multiplier_convention"

# ---------- nutrients ----------
# code -> (English name, unit the rule engine sums; must equal the efsa_drv.csv numerator, checked at load)
NUTRIENTS = {
    "energy": ("Energy", "MJ"),
    "protein": ("Protein", "g"),
    "fibre": ("Dietary fibre", "g"),
    "calcium": ("Calcium", "mg"),
    "iron": ("Iron", "mg"),
    "sodium": ("Sodium", "g"),
    "vitamin_a": ("Vitamin A (retinol equivalents)", "ug_RE"),
    "vitamin_c": ("Vitamin C", "mg"),
    "vitamin_d": ("Vitamin D", "ug"),
    "vitamin_b12": ("Vitamin B12", "ug"),
    "folate": ("Folate (dietary folate equivalents)", "ug_DFE"),
}

# Explicit unit conversions (source unit, target unit) -> function. Tested in backend/tests/unit/test_build_food_tables.py.
CONVERSIONS: dict[tuple[str, str], Callable[[float], float]] = {
    ("kJ", "MJ"): lambda v: v / 1000.0,
    ("kcal", "MJ"): lambda v: v * 4.184 / 1000.0,       # thermochemical calorie
    ("g", "g"): lambda v: v,
    ("mg", "g"): lambda v: v / 1000.0,
    ("mg", "mg"): lambda v: v,
    ("ug", "ug"): lambda v: v,
    ("ug", "ug_RE"): lambda v: v,
    ("ug", "ug_DFE"): lambda v: v,
}
_UNIT_ALIASES = {"kj": "kJ", "kcal": "kcal", "g": "g", "mg": "mg", "ug": "ug", "µg": "ug", "mcg": "ug"}


def norm_unit(unit: str) -> str:
    u = (unit or "").strip()
    if u.lower() not in _UNIT_ALIASES:
        raise ValueError(f"unknown unit {unit!r}")
    return _UNIT_ALIASES[u.lower()]


def convert(value: float, unit_from: str, unit_to: str) -> float:
    fn = CONVERSIONS.get((norm_unit(unit_from), unit_to))
    if fn is None:
        raise ValueError(f"no conversion {unit_from!r} -> {unit_to!r}")
    return fn(value)


def vitamin_a_re(retinol: Optional[float], beta_carotene: Optional[float], alpha_carotene: Optional[float],
                 beta_cryptoxanthin: Optional[float]) -> Optional[float]:
    """EFSA retinol equivalents (µg). None (unknown) if any component is unknown."""
    if None in (retinol, beta_carotene, alpha_carotene, beta_cryptoxanthin):
        return None
    return retinol + beta_carotene / 6.0 + (alpha_carotene + beta_cryptoxanthin) / 12.0


# USDA nutrient names (nutrient.csv "name", "unit_name"), in order of preference.
USDA_NAMES = {
    "energy": [("Energy", "kJ"), ("Energy", "KCAL"), ("Energy (Atwater General Factors)", "KCAL")],
    "protein": [("Protein", "G")],
    "fibre": [("Fiber, total dietary", "G")],
    "calcium": [("Calcium, Ca", "MG")],
    "iron": [("Iron, Fe", "MG")],
    "sodium": [("Sodium, Na", "MG")],
    "vitamin_c": [("Vitamin C, total ascorbic acid", "MG")],
    "vitamin_d": [("Vitamin D (D2 + D3)", "UG")],
    "vitamin_b12": [("Vitamin B-12", "UG")],
    "folate": [("Folate, DFE", "UG")],
}
USDA_VITAMIN_A = {"retinol": ("Retinol", "UG"), "beta_carotene": ("Carotene, beta", "UG"),
                  "alpha_carotene": ("Carotene, alpha", "UG"), "beta_cryptoxanthin": ("Cryptoxanthin, beta", "UG")}

# CoFID column headers (row 1 of each sheet) and their unit.
COFID_COLUMNS = {
    "energy": ("1.3 Proximates", "Energy (kJ) (kJ)", "kJ"),
    "protein": ("1.3 Proximates", "Protein (g)", "g"),
    "fibre": ("1.3 Proximates", "AOAC fibre (g)", "g"),
    "sodium": ("1.4 Inorganics", "Sodium (mg)", "mg"),
    "calcium": ("1.4 Inorganics", "Calcium (mg)", "mg"),
    "iron": ("1.4 Inorganics", "Iron (mg)", "mg"),
    "vitamin_a": ("1.5 Vitamins", "Retinol Equivalent (µg)", "ug"),
    "vitamin_d": ("1.5 Vitamins", "Vitamin D (µg)", "ug"),
    "vitamin_b12": ("1.5 Vitamins", "Vitamin B12 (µg)", "ug"),
    "vitamin_c": ("1.5 Vitamins", "Vitamin C (mg)", "mg"),
    # folate: CoFID "Folate (µg)" is total folate, not DFE -> not mapped (reported)
}


def parse_cofid(value) -> Optional[float]:
    """CoFID cell -> number. "N" (not determined) and empty -> None; "Tr" (trace) -> 0.0."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if text in ("", "N"):
        return None
    if text == "Tr":
        return 0.0
    m = re.fullmatch(r"\(?\s*([0-9]+(?:\.[0-9]+)?)\s*\)?", text)
    if not m:
        raise ValueError(f"unexpected CoFID value {value!r}")
    return float(m.group(1))


# Ciqual constituent names (const_nom_eng), in order of preference. The unit is read from the name: "(mg/100g)".
CIQUAL_NAMES = {
    "energy": ["Energy, Regulation EU No 1169/2011 (kJ/100g)"],
    "protein": ["Protein (g/100g)"],
    "fibre": ["Fibres (g/100g)"],
    "sodium": ["Sodium (mg/100g)"],
    "calcium": ["Calcium (mg/100g)"],
    "iron": ["Iron (mg/100g)"],
    "vitamin_c": ["Vitamin C (mg/100g)"],
    "vitamin_d": ["Vitamin D (µg/100g)"],
    "vitamin_b12": ["Vitamin B12 (µg/100g)"],
    # DFE where Ciqual gives it; otherwise total folate (= DFE for foods without folic acid; Ciqual items chosen here
    # are not fortified). Decision 2026-12-06_ciqual_primary.txt.
    "folate": ["Vitamin B9 or total folates, dietary folate equivalents, DFE (µg/100g)",
               "Vitamin B9 or total folates (µg/100g)"],
}
CIQUAL_VITAMIN_A = {"retinol": "Retinol (µg/100g)", "beta_carotene": "Beta-carotene (µg/100g)"}
_CIQUAL_UNIT = re.compile(r"\(([^()/]+)/100 ?g\)$")


def ciqual_unit(name: str) -> str:
    m = _CIQUAL_UNIT.search(name)
    if not m:
        raise ValueError(f"no unit in Ciqual constituent name {name!r}")
    return norm_unit(m.group(1).strip())


LEFT_CENSORED_RULE = "x/2 (EFSA 2010 middle bound for left-censored data)"


def parse_ciqual(value) -> Optional[float]:
    """Ciqual cell -> number. "-" or empty -> None (not determined: no row); "traces" -> 0.0; "< x" (below the limit
    of quantification) -> x/2, the EFSA (2010) middle bound for left-censored data (decision
    2026-12-06_ciqual_primary.txt; marked in food_nutrients.csv value_note); "1,5" -> 1.5 (comma decimals)."""
    text = (value or "").strip()
    if text in ("", "-"):
        return None
    if text.lower() == "traces":
        return 0.0
    m = re.fullmatch(r"<\s*([0-9]+(?:,[0-9]+)?)", text)
    if m:
        return float(m.group(1).replace(",", ".")) / 2.0
    if not re.fullmatch(r"[0-9]+(,[0-9]+)?", text):
        raise ValueError(f"unexpected Ciqual value {value!r}")
    return float(text.replace(",", "."))


def ciqual_censored(value) -> bool:
    """True for a "< x" cell (the parsed value is imputed as x/2)."""
    return (value or "").strip().startswith("<")


def vitamin_a_re_ciqual(retinol: Optional[float], beta_carotene: Optional[float]) -> Optional[float]:
    """EFSA retinol equivalents from Ciqual: retinol + beta-carotene/6 (Ciqual gives no other provitamin A
    carotenoids). None if either is unknown."""
    if retinol is None or beta_carotene is None:
        return None
    return retinol + beta_carotene / 6.0


def portions_from_range(lower: float, upper: float) -> dict[str, float]:
    if lower == upper:
        return {s: lower * f for s, f in SINGLE_VALUE_FACTORS.items()}
    return {"small": lower, "medium": (lower + upper) / 2.0, "large": upper}


def ml_to_g(ml: float, cup_grams: float) -> float:
    return ml * cup_grams / ML_PER_CUP


# ---------- helpers ----------

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]


def fmt(x: float) -> str:
    return f"{x:.6g}"


@dataclass
class UsdaPortion:
    id: str
    text: str          # modifier, or "<unit> <description>" (Foundation)
    amount: float
    grams: float


@dataclass
class SourceFood:
    description: str
    nutrients: dict[str, float] = field(default_factory=dict)   # code -> amount per 100 g in the target unit
    nutrient_refs: dict[str, str] = field(default_factory=dict)
    nutrient_notes: dict[str, str] = field(default_factory=dict)     # code -> value_note (imputed values)
    portions: list[UsdaPortion] = field(default_factory=list)


def load_usda(data: Path, source_id: str, fdc_ids: set[str]) -> dict[str, SourceFood]:
    d = data / USDA_DIRS[source_id]
    names = {(r["name"], r["unit_name"]): r["id"] for r in read_csv(d / "nutrient.csv")}
    wanted: dict[str, tuple[str, str]] = {}        # nutrient id -> (key, unit)
    for code, options in USDA_NAMES.items():
        for name, unit in options:
            if (name, unit) not in names:
                raise SystemExit(f"{source_id}: nutrient {name!r} [{unit}] not in nutrient.csv")
            wanted[names[(name, unit)]] = (f"{code}|{name}|{unit}", unit)
    for comp, (name, unit) in USDA_VITAMIN_A.items():
        wanted[names[(name, unit)]] = (f"vitA|{comp}|{unit}", unit)

    foods = {r["fdc_id"]: SourceFood(r["description"]) for r in read_csv(d / "food.csv") if r["fdc_id"] in fdc_ids}
    missing = fdc_ids - set(foods)
    if missing:
        raise SystemExit(f"{source_id}: fdc_id not found: {sorted(missing)}")
    raw: dict[str, dict[str, float]] = defaultdict(dict)
    with (d / "food_nutrient.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["fdc_id"] in foods and r["nutrient_id"] in wanted and r["amount"] != "":
                raw[r["fdc_id"]][wanted[r["nutrient_id"]][0]] = float(r["amount"])

    units = {r["id"]: r["name"] for r in read_csv(d / "measure_unit.csv")}
    for r in read_csv(d / "food_portion.csv"):
        if r["fdc_id"] not in foods or not r["gram_weight"]:
            continue
        if r["modifier"]:
            text = r["modifier"]
        else:
            unit = units.get(r["measure_unit_id"], "")
            text = " ".join(t for t in (unit if unit != "undetermined" else "", r["portion_description"]) if t)
        amount = float(r["amount"]) if r["amount"] else 1.0
        foods[r["fdc_id"]].portions.append(UsdaPortion(r["id"], text, amount, float(r["gram_weight"])))
    for p in foods.values():
        p.portions.sort(key=lambda x: int(x.id))

    for fdc_id, food in foods.items():
        values = raw[fdc_id]
        for code, options in USDA_NAMES.items():
            for name, unit in options:
                k = f"{code}|{name}|{unit}"
                if k in values:
                    food.nutrients[code] = convert(values[k], unit, NUTRIENTS[code][1])
                    food.nutrient_refs[code] = f"{name} [{unit}]"
                    break
        comps = {c: values.get(f"vitA|{c}|UG") for c in USDA_VITAMIN_A}
        re_value = vitamin_a_re(**comps)
        if re_value is not None:
            food.nutrients["vitamin_a"] = re_value
            food.nutrient_refs["vitamin_a"] = "Retinol + Carotene, beta/6 + (Carotene, alpha + Cryptoxanthin, beta)/12"
    return foods


def load_cofid(data: Path, codes: set[str]) -> dict[str, SourceFood]:
    import openpyxl                                     # build-only dependency
    wb = openpyxl.load_workbook(data / COFID_XLSX, read_only=True, data_only=True)
    foods: dict[str, SourceFood] = {}
    for sheet in sorted({s for s, _, _ in COFID_COLUMNS.values()}):
        rows = wb[sheet].iter_rows(values_only=True)
        header = [str(h).strip() if h is not None else "" for h in next(rows)]
        cols = {code: header.index(col) for code, (s, col, _) in COFID_COLUMNS.items() if s == sheet}
        for row in rows:
            food_code = str(row[0]).strip() if row[0] is not None else ""
            if food_code not in codes:
                continue
            food = foods.setdefault(food_code, SourceFood(str(row[1]).strip()))
            for code, i in cols.items():
                value = parse_cofid(row[i])
                if value is not None:
                    _, col, unit = COFID_COLUMNS[code]
                    food.nutrients[code] = convert(value, unit, NUTRIENTS[code][1])
                    food.nutrient_refs[code] = col
    missing = codes - set(foods)
    if missing:
        raise SystemExit(f"cofid_2021: food code not found: {sorted(missing)}")
    return foods


def load_ciqual(data: Path, codes: set[str]) -> dict[str, SourceFood]:
    import xml.etree.ElementTree as ET
    d = data / CIQUAL_DIR
    const = {}
    for c in ET.parse(d / CIQUAL_FILES["const"]).getroot():
        const[(c.findtext("const_nom_eng") or "").strip()] = (c.findtext("const_code") or "").strip()
    wanted: dict[str, str] = {}                     # const_code -> constituent name
    for names in [*CIQUAL_NAMES.values(), list(CIQUAL_VITAMIN_A.values())]:
        for name in names:
            if name not in const:
                raise SystemExit(f"ciqual_2025: constituent {name!r} not in {CIQUAL_FILES['const']}")
            wanted[const[name]] = name
    foods = {}
    for a in ET.parse(d / CIQUAL_FILES["alim"]).getroot():
        code = (a.findtext("alim_code") or "").strip()
        if code in codes:
            foods[code] = SourceFood((a.findtext("alim_nom_eng") or "").strip() or (a.findtext("alim_nom_fr") or "").strip())
    missing = codes - set(foods)
    if missing:
        raise SystemExit(f"ciqual_2025: alim_code not found: {sorted(missing)}")
    raw: dict[str, dict[str, Optional[float]]] = defaultdict(dict)
    text: dict[str, dict[str, str]] = defaultdict(dict)              # the cell as published, for value_note
    cur: dict[str, str] = {}
    for _, el in ET.iterparse(d / CIQUAL_FILES["compo"]):
        if el.tag in ("alim_code", "const_code", "teneur"):
            cur[el.tag] = (el.text or "").strip()
        elif el.tag == "COMPO":
            if cur.get("alim_code") in foods and cur.get("const_code") in wanted:
                raw[cur["alim_code"]][wanted[cur["const_code"]]] = parse_ciqual(cur.get("teneur"))
                text[cur["alim_code"]][wanted[cur["const_code"]]] = cur.get("teneur") or ""
            cur = {}
            el.clear()
    for code, food in foods.items():
        values = raw[code]
        for nutrient, names in CIQUAL_NAMES.items():
            for name in names:
                if values.get(name) is not None:
                    food.nutrients[nutrient] = convert(values[name], ciqual_unit(name), NUTRIENTS[nutrient][1])
                    food.nutrient_refs[nutrient] = name
                    if ciqual_censored(text[code].get(name)):
                        food.nutrient_notes[nutrient] = (f"imputed: Ciqual '{text[code][name]}' {ciqual_unit(name)} "
                                                         f"-> {LEFT_CENSORED_RULE}")
                    break
        ret_name, bc_name = CIQUAL_VITAMIN_A["retinol"], CIQUAL_VITAMIN_A["beta_carotene"]
        re_value = vitamin_a_re_ciqual(values.get(ret_name), values.get(bc_name))
        if re_value is not None:
            food.nutrients["vitamin_a"] = re_value
            food.nutrient_refs["vitamin_a"] = "Retinol + Beta-carotene/6"
            censored = [f"{label} '{text[code][n]}'" for label, n in (("retinol", ret_name), ("beta-carotene", bc_name))
                        if ciqual_censored(text[code].get(n))]
            if censored:
                food.nutrient_notes["vitamin_a"] = f"imputed: Ciqual {', '.join(censored)} -> {LEFT_CENSORED_RULE}"
    return foods


# ---------- portions ----------

_SIZE_RX = {s: re.compile(rf"^(?:[a-z][a-z ]*, )?{s}\b", re.I) for s in SIZES}    # "large", "croissant, large"


def usda_size_portions(portions: list[UsdaPortion]) -> Optional[dict[str, tuple[float, UsdaPortion]]]:
    found: dict[str, tuple[float, UsdaPortion]] = {}
    for size in SIZES:
        hit = next((p for p in portions if _SIZE_RX[size].search(p.text)), None)
        if hit is None:
            return None
        found[size] = (hit.grams / hit.amount, hit)
    g = [found[s][0] for s in SIZES]
    return found if g[0] < g[1] < g[2] else None


def usda_unit_portion(portions: list[UsdaPortion], unit: str) -> Optional[UsdaPortion]:
    """First portion whose description starts with `unit` (case-insensitive, whole words)."""
    rx = re.compile(rf"^{re.escape(unit)}(?![a-z])", re.I)
    return next((p for p in portions if rx.search(p.text)), None)


def cup_grams(portions: list[UsdaPortion]) -> Optional[tuple[float, UsdaPortion]]:
    p = usda_unit_portion(portions, "cup")
    return (p.grams / p.amount, p) if p else None


def build_portions(sel: dict, food: Optional[SourceFood], defaults: dict[str, dict],
                   cup_donor: Optional[SourceFood] = None, portion_food: Optional[SourceFood] = None
                   ) -> tuple[list[dict], str]:
    """Rows for food_portions.csv and a note when there are none. Portions come from a USDA food: the food itself when
    its source is USDA, else `portion_food` (food_selection column portion_usda_id). cup_donor: the USDA food named in
    cup_weight_from."""
    fid = sel["food_id"]
    if portion_food is not None:
        src, sfid, food = PORTION_SOURCE, sel.get("portion_usda_id", ""), portion_food
    else:
        src, sfid = sel["source"], sel["source_food_id"]
    usda = src in USDA_DIRS and food is not None
    unit = sel["usda_unit"]
    if unit:
        p = usda_unit_portion(food.portions, unit) if usda else None
        if p is None:
            return [], f"no USDA portion named {unit!r}"
        base = f"fdc_id {sfid}, food_portion {p.id}: household unit {p.amount:g} {p.text} = {p.grams:g} g"
        return [{"food_id": fid, "size": s, "grams": fmt(p.grams * f),
                 "method": "usda_portion" if s == "medium" else MULTIPLIER_METHOD, "source_id": src,
                 "source_ref": f"{base} as medium" if s == "medium" else f"{base} x {f:g}; {CONVENTION}"}
                for s, f in SINGLE_VALUE_FACTORS.items()], ""
    cls = sel["portion_class"]
    if cls:
        d = defaults[cls]
        single = d["lower"] == d["upper"]
        grams = portions_from_range(float(d["lower"]), float(d["upper"]))
        conv = ""
        if d["unit"] == "ml":
            donor_id = sel.get("cup_weight_from", "")
            donor = cup_donor if donor_id else food
            cup = cup_grams(donor.portions) if usda and donor is not None else None
            if cup is None:
                return [], f"portion class {cls} is in ml and there is no USDA cup weight"
            g_cup, p = cup
            grams = {s: ml_to_g(v, g_cup) for s, v in grams.items()}
            whose = f"fdc_id {donor_id} (cup_weight_from)" if donor_id else f"fdc_id {sfid}"
            conv = f"; ml -> g with {whose} food_portion {p.id} (1 cup = {g_cup:g} g = {ML_PER_CUP} ml)"
        rows = []
        for s, g in grams.items():
            if single and s != "medium":
                method = MULTIPLIER_METHOD
                ref = f"{d['source_ref']}{conv}; medium x {SINGLE_VALUE_FACTORS[s]:g}; {CONVENTION}"
            else:
                method = "group_default"
                ref = f"{d['source_ref']}{conv}" + ("; single value = medium" if single else f"; {RANGE_RULE}")
            rows.append({"food_id": fid, "size": s, "grams": fmt(g), "method": method, "source_id": GUIDE_SOURCE,
                         "source_ref": ref})
        return rows, ""
    if usda:
        sized = usda_size_portions(food.portions)
        if sized:
            return [{"food_id": fid, "size": s, "grams": fmt(g), "method": "usda_portion", "source_id": src,
                     "source_ref": f"fdc_id {sfid}, food_portion {p.id}: {p.amount:g} {p.text} = {p.grams:g} g"}
                    for s, (g, p) in sized.items()], ""
        have = "; ".join(p.text for p in food.portions[:6]) or "none"
        return [], f"no small/medium/large USDA portions and no portion class (USDA portions: {have})"
    return [], "no portion source (no USDA portion food and no portion class applies)"


# ---------- main ----------

SELECTION_COLUMNS = ("food_id", "name_el", "food_group", "source", "source_food_id", "is_composite", "portion_class",
                     "usda_unit", "aliases", "olivegemma_labels", "notes", "cup_weight_from", "drop_nutrients", "flour",
                     "portion_usda_id")
FLOUR_GROUPS = ("refined_grains", "sweets_snacks", "salty_snacks")
FLOUR_VALUES = ("wheat", "corn", "none")
ENRICHED_FLOUR_DROP = ("iron", "folate")       # thiamin, riboflavin, niacin are not in the tables
FORTIFIED = re.compile(r"\b(fortified|enriched|with added (vitamins?|calcium|nutrients))\b", re.I)
NOT_FORTIFIED = re.compile(r"\b(unfortified|unenriched|not fortified|without added (vitamins?|nutrients|vitamin a))\b",
                           re.I)


def fortified(description: str) -> bool:
    return bool(FORTIFIED.search(description)) and not NOT_FORTIFIED.search(description)
OUTPUT_HEADERS = {
    "food_sources.csv": ("id", "name", "version", "licence", "url", "file_sha256", "retrieved_at"),
    "nutrients.csv": ("code", "name_en", "name_el", "unit", "source_nutrient_id"),
    "foods.csv": ("food_id", "name_el", "name_en", "food_group", "source_id", "source_food_id", "is_composite", "notes"),
    "food_nutrients.csv": ("food_id", "nutrient_code", "amount_per_100g", "value_note"),   # value_note: CSV only
    "food_portions.csv": ("food_id", "size", "grams", "method", "source_id", "source_ref"),
    "food_aliases.csv": ("alias", "food_id", "source"),
}


def split(text: str) -> list[str]:
    return [t.strip() for t in text.split(";") if t.strip()]


def to_csv(header: Iterable[str], rows: Iterable[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(header), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def build(data: Path) -> tuple[dict[str, str], str]:
    """Returns ({file name: CSV text}, report markdown)."""
    sources = {r["source_id"]: r for r in read_csv(data / "sources.csv")}
    selection = read_csv(data / "food_selection.csv")
    for sid, rel in RAW_FILES.items():
        if sid != GUIDE_SOURCE and not any(r.get("source") == sid for r in selection):
            continue                                    # only the sources the selection uses (and the guide)
        got = sha256(data / rel)
        if got != sources[sid]["sha256"]:
            raise SystemExit(f"{rel}: sha256 {got} differs from sources.csv ({sources[sid]['sha256']})")
        for name, expected in re.findall(r"(\S+\.(?:xml|pdf|csv|xlsx)) ([0-9a-f]{64})", sources[sid].get("notes", "")):
            extra = (data / rel).parent / name
            if extra.exists() and sha256(extra) != expected:
                raise SystemExit(f"{extra}: sha256 differs from sources.csv notes ({expected})")
    defaults = {r["portion_class"]: r for r in read_csv(data / "portion_group_defaults.csv")}
    if not selection or tuple(selection[0]) != SELECTION_COLUMNS:
        raise SystemExit(f"food_selection.csv: header must be {','.join(SELECTION_COLUMNS)}")
    for r in selection:
        if r["source"] not in sources or r["source"] == GUIDE_SOURCE:
            raise SystemExit(f"food_selection.csv {r['food_id']}: unknown food source {r['source']!r}")
        if r["portion_class"] and r["portion_class"] not in defaults:
            raise SystemExit(f"food_selection.csv {r['food_id']}: unknown portion_class {r['portion_class']!r}")
        if r["portion_class"] and r["usda_unit"]:
            raise SystemExit(f"food_selection.csv {r['food_id']}: name usda_unit or portion_class, not both")
        if r["flour"] not in ("", *FLOUR_VALUES):
            raise SystemExit(f"food_selection.csv {r['food_id']}: flour must be one of {FLOUR_VALUES} or empty")
        if r["source"] in USDA_DIRS and r["food_group"] in FLOUR_GROUPS and not r["flour"]:
            raise SystemExit(f"food_selection.csv {r['food_id']}: USDA food in {r['food_group']}: say in `flour` whether "
                             "it is made from wheat flour, corn or neither (enriched-flour check)")
        bad = [c for c in split(r["drop_nutrients"]) if c not in NUTRIENTS]
        if bad:
            raise SystemExit(f"food_selection.csv {r['food_id']}: unknown nutrient codes in drop_nutrients: {bad}")
        if r["is_composite"] not in ("true", "false"):
            raise SystemExit(f"food_selection.csv {r['food_id']}: is_composite must be true/false")

    by_source: dict[str, set[str]] = defaultdict(set)
    for r in selection:
        by_source[r["source"]].add(r["source_food_id"])
        for col in ("cup_weight_from", "portion_usda_id"):      # USDA SR foods used for portions only
            if r[col]:
                by_source[PORTION_SOURCE].add(r[col])
    loaded: dict[tuple[str, str], SourceFood] = {}
    for sid, ids in by_source.items():
        if sid == "cofid_2021":
            got = load_cofid(data, ids)
        elif sid == "ciqual_2025":
            got = load_ciqual(data, ids)
        else:
            got = load_usda(data, sid, ids)
        loaded.update({(sid, k): v for k, v in got.items()})

    used_sources = set(by_source) | {GUIDE_SOURCE}
    out_sources = [{"id": sid, "name": s["name"], "version": s["version"], "licence": s["licence"], "url": s["url"],
                    "file_sha256": s["sha256"], "retrieved_at": s["retrieved_at"]}
                   for sid, s in sources.items() if sid in used_sources]
    refs: dict[str, set[str]] = defaultdict(set)
    foods, amounts, portions, aliases = [], [], [], []
    missing_nutrients: dict[str, list[str]] = {}
    dropped: dict[str, tuple[str, list[str]]] = {}
    no_portions: dict[str, str] = {}
    alias_owner: dict[str, str] = {}

    def add_alias(text: str, fid: str, source: str):
        k = alias_key(text)
        if not k:
            return
        if alias_owner.setdefault(k, fid) != fid:
            raise SystemExit(f"alias {text!r} ({k}) used for {alias_owner[k]} and {fid}: ambiguous, list it in the "
                             "report instead")
        aliases.append({"alias": text, "food_id": fid, "source": source})

    for r in selection:
        sf = loaded[(r["source"], r["source_food_id"])]
        fid = r["food_id"]
        drop = split(r["drop_nutrients"])
        if fortified(sf.description) and not drop:
            raise SystemExit(f"{fid}: source item {sf.description!r} is fortified; choose a non-fortified item or "
                             "name the fortified nutrients in drop_nutrients")
        flour_based = r["flour"] in ("wheat", "corn") and r["source"] in USDA_DIRS
        if flour_based and "unenriched" not in sf.description.lower() and not set(ENRICHED_FLOUR_DROP) <= set(drop):
            raise SystemExit(f"{fid}: {sf.description!r} is made from US (enriched) {r['flour']} flour: choose an "
                             f"'unenriched' item or drop {', '.join(ENRICHED_FLOUR_DROP)} in drop_nutrients")
        if drop:
            dropped[fid] = (sf.description, [c for c in drop if c in sf.nutrients],
                            "enriched flour" if flour_based else "fortification")
            for c in drop:
                sf.nutrients.pop(c, None)
        foods.append({"food_id": fid, "name_el": r["name_el"], "name_en": sf.description, "food_group": r["food_group"],
                      "source_id": r["source"], "source_food_id": r["source_food_id"],
                      "is_composite": r["is_composite"], "notes": r["notes"]})
        for code in NUTRIENTS:
            if code in sf.nutrients:
                amounts.append({"food_id": fid, "nutrient_code": code, "amount_per_100g": fmt(sf.nutrients[code]),
                                "value_note": sf.nutrient_notes.get(code, "")})
                refs[code].add(f"{SOURCE_LABEL[r['source']]} {sf.nutrient_refs[code]}")
        miss = [c for c in NUTRIENTS if c not in sf.nutrients]
        if miss:
            missing_nutrients[fid] = miss
        donor = loaded.get((PORTION_SOURCE, r["cup_weight_from"])) if r["cup_weight_from"] else None
        pfood = loaded.get((PORTION_SOURCE, r["portion_usda_id"])) if r["portion_usda_id"] else None
        rows, why = build_portions(r, sf, defaults, donor, pfood)
        portions.extend(rows)
        if not rows:
            no_portions[fid] = why
        add_alias(r["name_el"], fid, "name_el")
        for a in split(r["aliases"]):
            add_alias(a, fid, "manual")

    nutrients = [{"code": c, "name_en": n, "name_el": "", "unit": u,
                  "source_nutrient_id": ("by name: " + "; ".join(sorted(refs[c])))[:64]}
                 for c, (n, u) in NUTRIENTS.items()]
    files = {
        "food_sources.csv": to_csv(OUTPUT_HEADERS["food_sources.csv"], out_sources),
        "nutrients.csv": to_csv(OUTPUT_HEADERS["nutrients.csv"], nutrients),
        "foods.csv": to_csv(OUTPUT_HEADERS["foods.csv"], foods),
        "food_nutrients.csv": to_csv(OUTPUT_HEADERS["food_nutrients.csv"], amounts),
        "food_portions.csv": to_csv(OUTPUT_HEADERS["food_portions.csv"], portions),
        "food_aliases.csv": to_csv(OUTPUT_HEADERS["food_aliases.csv"], aliases),
    }
    checked = [(r["food_id"], r["food_group"], loaded[(r["source"], r["source_food_id"])].description, r["notes"])
               for r in selection if r["food_group"] == "dairy" or r["portion_class"] == "breakfast_cereal"
               or r["food_id"] == "porridge" or "cookie" in r["food_id"]]
    flour_checked = [(r["food_id"], r["food_group"], r["flour"], loaded[(r["source"], r["source_food_id"])].description,
                      r["notes"]) for r in selection if r["flour"]]
    by_src = [(r["food_id"], r["source"], loaded[(r["source"], r["source_food_id"])].description, r["notes"])
              for r in selection]
    return files, report(foods, missing_nutrients, portions, no_portions, refs, dropped, checked, flour_checked,
                         by_src, amounts)


AMBIGUOUS = {   # words a child may type that name more than one food; never used as aliases
    "σουβλάκι": "skewer (καλαμάκι) or pitta wrap (πίτα με καλαμάκι); pork or chicken",
    "τοστ": "toasted sandwich: bread and filling vary; only «τοστ ζαμπόν τυρί» (Ciqual croque-monsieur) is a food",
    "γεμιστά": "stuffed tomatoes / peppers / courgettes, with rice or rice and mince; only tomatoes with mince exist",
    "πίτα": "pitta bread (αραβική πίτα) or a pie (σπανακόπιτα, τυρόπιτα)",
    "χόρτα": "many different boiled wild greens; only ραδίκια (dandelion) is in the selection",
    "τυρί": "feta, graviera, gouda, edam, ... (the child should pick one)",
    "τυρί τοστ": "usually gouda or edam type sliced cheese; the brand decides",
    "πίτες": "pies: only τυρόπιτα (Ciqual cheese puff pastry) is a food; σπανακόπιτα, χορτόπιτα have no source",
    "λουκάνικο χωριάτικο": "Greek village sausage; no source item (frankfurter is used for λουκάνικο)",
}


def report(foods, missing_nutrients, portions, no_portions, refs, dropped=None, checked=(), flour_checked=(),
           by_src=(), amounts=()) -> str:
    groups = Counter(f["food_group"] for f in foods)
    loggable = Counter(f["food_group"] for f in foods if f["food_id"] not in no_portions)
    methods = {size: Counter(p["method"] for p in portions if p["size"] == size) for size in SIZES}
    all_methods = sorted({m for c in methods.values() for m in c})
    pattern = Counter(" / ".join(p["method"] for p in sorted((q for q in portions if q["food_id"] == fid),
                                                            key=lambda q: SIZES.index(q["size"])))
                      for fid in dict.fromkeys(p["food_id"] for p in portions))
    lines = ["# Food tables build report", "",
             "Generated by `scripts/build_food_tables.py` — do not edit by hand.", "",
             f"Foods: {len(foods)}; loggable (all three portion sizes): {len(foods) - len(no_portions)}.", "",
             "## Foods per group", "", "| group | foods | loggable |", "|---|---|---|"]
    lines += [f"| {g} | {n} | {loggable[g]} |" for g, n in sorted(groups.items())]
    src_count = Counter(s for _, s, _, _ in by_src)
    lines += ["", "## Foods per nutrient source (preference: Ciqual > CoFID composite dishes > USDA)", "",
              "| source | foods |", "|---|---|"]
    lines += [f"| {s} | {n} |" for s, n in src_count.most_common()]
    lines += ["", "Foods not from Ciqual, with the reason:", "", "| food_id | source | item | reason |",
              "|---|---|---|---|"]
    lines += [f"| {fid} | {s} | {desc} | {notes} |" for fid, s, desc, notes in by_src if s != "ciqual_2025"]
    lines += ["", "## Portions by method", "", "Foods per method of each size:", "",
              "| method | small | medium | large |", "|---|---|---|---|"]
    lines += [f"| {m} | {methods['small'][m]} | {methods['medium'][m]} | {methods['large'][m]} |" for m in all_methods]
    lines += ["", "Foods per combination (small / medium / large):", "", "| methods | foods |", "|---|---|"]
    lines += [f"| {k} | {n} |" for k, n in sorted(pattern.items())]
    lines += ["", "## Foods without portions (loaded, not loggable)", "", "| food_id | reason |", "|---|---|"]
    lines += [f"| {fid} | {why} |" for fid, why in sorted(no_portions.items())]
    imputed = Counter(a["nutrient_code"] for a in amounts if a.get("value_note"))
    lines += ["", f"## Imputed values (Ciqual \"< x\" -> {LEFT_CENSORED_RULE})", "",
              "Rows marked in `data/food_nutrients.csv` column `value_note` (not loaded into the database).", "",
              "| nutrient | rows imputed |", "|---|---|"]
    lines += [f"| {c} | {imputed.get(c, 0)} |" for c in NUTRIENTS]
    per_nutrient = Counter(c for miss in missing_nutrients.values() for c in miss)
    lines += ["", "## Missing nutrients (no row = unknown to the rule engine)", "", "| nutrient | foods missing |",
              "|---|---|"]
    lines += [f"| {c} | {per_nutrient.get(c, 0)} |" for c in NUTRIENTS]
    lines += ["", "| food_id | missing |", "|---|---|"]
    lines += [f"| {fid} | {', '.join(miss)} |" for fid, miss in sorted(missing_nutrients.items())]
    lines += ["", "## Nutrient rows dropped for fortification or enriched flour (decision 2026-12-06_fortification.txt)",
              "", "| food_id | source item | rows dropped | reason |", "|---|---|---|---|"]
    lines += [f"| {fid} | {desc} | {', '.join(codes) or '(none present)'} | {why} |"
              for fid, (desc, codes, why) in sorted((dropped or {}).items())]
    lines += ["", "Fortification check of every dairy food, breakfast cereal and cookie (source description, outcome):", "",
              "| food_id | group | source item | outcome |", "|---|---|---|---|"]
    for fid, group, desc, notes in checked:
        outcome = (f"rows dropped: {', '.join((dropped or {})[fid][1])}" if fid in (dropped or {}) else
                   "replaced by a non-fortified item" if "replaced" in notes or "without added vitamins" in notes else
                   "not fortified (by description)")
        lines.append(f"| {fid} | {group} | {desc} | {outcome} |")
    lines += ["", "Enriched-flour check of every USDA food in refined_grains, sweets_snacks, salty_snacks (flour, source "
              "item, outcome; reason for drops: US enriched flour; Greek flour is not mandatorily fortified):", "",
              "| food_id | group | flour | source item | outcome |", "|---|---|---|---|---|"]
    for fid, group, flour, desc, notes in flour_checked:
        if flour == "none":
            outcome = "no flour"
        elif fid in (dropped or {}):
            outcome = f"rows dropped: {', '.join((dropped or {})[fid][1])}"
        elif "replaced" in notes:
            outcome = "replaced by an unenriched item"
        else:
            outcome = "unenriched item"
        lines.append(f"| {fid} | {group} | {flour} | {desc} | {outcome} |")
    lines += ["", "## Nutrient source columns", ""]
    lines += [f"- `{c}`: " + "; ".join(sorted(refs[c])) for c in NUTRIENTS]
    lines += ["", "## Ambiguous words (not aliases)", "", "| word | why |", "|---|---|"]
    lines += [f"| {w} | {why} |" for w, why in AMBIGUOUS.items()]
    return "\n".join(lines) + "\n"


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data-dir", type=Path, default=ROOT / "data")
    ap.add_argument("--report", type=Path, default=ROOT / "docs" / "food_tables_report.md")
    ap.add_argument("--check", action="store_true", help="build and compare with the files on disk; write nothing")
    args = ap.parse_args(argv)
    files, rep = build(args.data_dir)
    targets = {args.data_dir / name: text for name, text in files.items()} | {args.report: rep}
    if args.check:
        stale = [str(p) for p, text in targets.items() if not p.exists() or p.read_text(encoding="utf-8") != text]
        print("up to date" if not stale else "stale: " + ", ".join(stale))
        return 1 if stale else 0
    for path, text in targets.items():
        path.write_text(text, encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
