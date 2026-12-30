"""scripts/build_food_tables.py and scripts/build_olivegemma_label_map.py: unit conversions, CoFID values, vitamin A,
portions (method always present) and an end-to-end build on a tiny synthetic USDA download (a missing nutrient gives
no row)."""
import csv
import hashlib
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module                      # dataclasses look the module up while it loads
    spec.loader.exec_module(module)
    return module


bft = _load("build_food_tables")
blm = _load("build_olivegemma_label_map")


# ---------- unit conversions ----------

@pytest.mark.parametrize("value, unit_from, unit_to, expected", [
    (1000, "kJ", "MJ", 1.0),
    (2510, "kJ", "MJ", 2.51),
    (100, "KCAL", "MJ", 0.4184),
    (239, "kcal", "MJ", 0.999976),
    (2300, "MG", "g", 2.3),
    (12.5, "mg", "mg", 12.5),
    (3.1, "G", "g", 3.1),
    (5, "UG", "ug", 5),
    (5, "µg", "ug_RE", 5),
    (400, "mcg", "ug_DFE", 400),
])
def test_unit_conversions(value, unit_from, unit_to, expected):
    assert bft.convert(value, unit_from, unit_to) == pytest.approx(expected)


@pytest.mark.parametrize("unit_from, unit_to", [("IU", "ug"), ("mg", "MJ"), ("kJ", "g"), ("g", "mg")])
def test_unknown_or_missing_conversion_raises(unit_from, unit_to):
    with pytest.raises(ValueError):
        bft.convert(1, unit_from, unit_to)


def test_every_nutrient_unit_has_a_conversion_from_its_sources():
    for code, options in bft.USDA_NAMES.items():
        for _, unit in options:
            bft.convert(1, unit, bft.NUTRIENTS[code][1])
    for code, (_, _, unit) in bft.COFID_COLUMNS.items():
        bft.convert(1, unit, bft.NUTRIENTS[code][1])


def test_vitamin_a_is_efsa_retinol_equivalents_and_needs_every_component():
    assert bft.vitamin_a_re(100, 600, 120, 120) == pytest.approx(100 + 100 + 20)
    assert bft.vitamin_a_re(0, 0, 0, 0) == 0
    assert bft.vitamin_a_re(100, 600, None, 0) is None
    assert bft.vitamin_a_re(None, 600, 0, 0) is None


@pytest.mark.parametrize("cell, expected", [("N", None), ("", None), (None, None), ("Tr", 0.0), ("12.5", 12.5),
                                            (7, 7.0), ("(3)", 3.0), (" 0.4 ", 0.4)])
def test_cofid_values(cell, expected):
    assert bft.parse_cofid(cell) == expected


def test_unexpected_cofid_value_stops_the_build():
    with pytest.raises(ValueError):
        bft.parse_cofid("about 3")


# ---------- portions ----------

def test_range_and_single_value_portions():
    assert bft.portions_from_range(80, 120) == {"small": 80, "medium": 100, "large": 120}
    assert bft.portions_from_range(45, 45) == {"small": 22.5, "medium": 45, "large": 67.5}
    assert bft.ml_to_g(236.588, 244) == pytest.approx(244)
    assert bft.ml_to_g(200, 244) == pytest.approx(206.26, abs=0.01)


def _p(i, text, grams, amount=1.0):
    return bft.UsdaPortion(str(i), text, amount, grams)


DEFAULTS = {
    "rice_cooked": {"lower": "80", "upper": "120", "unit": "g", "source_ref": "Table 25"},
    "milk": {"lower": "200", "upper": "200", "unit": "ml", "source_ref": "Table 24"},
}


def _sel(**kw):
    return {"food_id": "f", "source": "usda_sr_legacy_2018_04", "source_food_id": "1", "portion_class": "",
            "usda_unit": "", **kw}


def test_usda_sizes_are_used_when_nothing_is_curated():
    food = bft.SourceFood("Apples", portions=[_p(1, "cup, sliced", 109), _p(2, "large (3\" dia)", 223),
                                              _p(3, "medium (3\" dia)", 182), _p(4, "small", 149)])
    rows, why = bft.build_portions(_sel(), food, DEFAULTS)
    assert why == "" and {r["size"]: float(r["grams"]) for r in rows} == {"small": 149, "medium": 182, "large": 223}
    assert {r["method"] for r in rows} == {"usda_portion"} and all(r["source_ref"] for r in rows)


def test_usda_sizes_must_be_complete_and_increasing():
    assert bft.usda_size_portions([_p(1, "small", 50), _p(2, "large", 80)]) is None
    assert bft.usda_size_portions([_p(1, "small", 90), _p(2, "medium", 80), _p(3, "large", 100)]) is None
    assert bft.usda_size_portions([_p(1, "extra small", 1), _p(2, "croissant, small", 42), _p(3, "medium", 57),
                                   _p(4, "croissant, large", 67)]) is not None


def test_portion_class_wins_over_usda_item_sizes_and_converts_ml_with_the_cup_weight():
    food = bft.SourceFood("Milk", portions=[_p(1, "cup", 244), _p(2, "small", 1), _p(3, "medium", 2), _p(4, "large", 3)])
    rows, _ = bft.build_portions(_sel(portion_class="milk"), food, DEFAULTS)
    grams = {r["size"]: float(r["grams"]) for r in rows}
    assert grams["medium"] == pytest.approx(200 * 244 / 236.588, rel=1e-5)
    assert grams["small"] == pytest.approx(grams["medium"] / 2, rel=1e-5)
    methods = {r["size"]: r["method"] for r in rows}
    assert methods == {"small": "multiplier_convention", "medium": "group_default", "large": "multiplier_convention"}
    assert all(r["source_id"] == "prolepsis_2014_kids" and "1 cup = 244 g" in r["source_ref"] for r in rows)


def test_range_portions_are_all_group_default_and_say_the_rule_is_ours():
    rows, _ = bft.build_portions(_sel(portion_class="rice_cooked"), bft.SourceFood("Rice"), DEFAULTS)
    assert {r["method"] for r in rows} == {"group_default"}
    assert all("not from a source" in r["source_ref"] for r in rows)


def test_ml_class_can_borrow_the_cup_weight_of_a_named_usda_food():
    donor = bft.SourceFood("Yogurt, plain", portions=[_p(9, "cup", 245)])
    rows, why = bft.build_portions(_sel(portion_class="milk", cup_weight_from="171284"), bft.SourceFood("Greek"),
                                   DEFAULTS, donor)
    assert why == "" and float(next(r["grams"] for r in rows if r["size"] == "medium")) == pytest.approx(
        200 * 245 / 236.588, rel=1e-5)
    assert all("cup_weight_from" in r["source_ref"] for r in rows)
    rows, why = bft.build_portions(_sel(portion_class="milk", cup_weight_from="171284"), bft.SourceFood("Greek"),
                                   DEFAULTS, None)
    assert rows == [] and "cup" in why


def test_ml_class_without_a_cup_weight_gives_no_portions():
    rows, why = bft.build_portions(_sel(portion_class="milk"), bft.SourceFood("Yogurt"), DEFAULTS)
    assert rows == [] and "cup" in why


def test_household_unit_is_medium_with_the_documented_multipliers():
    food = bft.SourceFood("Cola", portions=[_p(1, "fl oz", 30.7), _p(2, "can or bottle (12 fl oz)", 370),
                                            _p(3, "drink, small (16 fl oz)", 492), _p(4, "drink, medium", 676),
                                            _p(5, "drink, large", 984)])
    rows, _ = bft.build_portions(_sel(usda_unit="can or bottle (12 fl oz)"), food, DEFAULTS)
    assert {r["size"]: float(r["grams"]) for r in rows} == {"small": 185, "medium": 370, "large": 555}
    by_size = {r["size"]: r for r in rows}
    assert by_size["medium"]["method"] == "usda_portion"
    assert all(by_size[s]["method"] == "multiplier_convention" and "0.5x/1.5x" in by_size[s]["source_ref"]
               for s in ("small", "large"))


def test_unit_prefix_matches_whole_words_only():
    portions = [_p(1, "cupcake", 10), _p(2, "cup, diced", 150)]
    assert bft.usda_unit_portion(portions, "cup").text == "cup, diced"


def test_no_source_gives_no_portions_and_a_reason():
    rows, why = bft.build_portions(_sel(source="cofid_2021"), bft.SourceFood("Tzatziki"), DEFAULTS)
    assert rows == [] and why
    rows, why = bft.build_portions(_sel(usda_unit="slice"), bft.SourceFood("Ham", portions=[_p(1, "oz", 28)]),
                                   DEFAULTS)
    assert rows == [] and "slice" in why


# ---------- end to end on a tiny synthetic download ----------

def _write(path: Path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def _fake_data(tmp_path: Path) -> Path:
    data = tmp_path / "data"
    sr = data / bft.SR_DIR
    nutrients = [(1, "Energy", "kJ"), (2, "Energy", "KCAL"), (3, "Energy (Atwater General Factors)", "KCAL"),
                 (4, "Protein", "G"), (5, "Fiber, total dietary", "G"), (6, "Calcium, Ca", "MG"),
                 (7, "Iron, Fe", "MG"), (8, "Sodium, Na", "MG"), (9, "Vitamin C, total ascorbic acid", "MG"),
                 (10, "Vitamin D (D2 + D3)", "UG"), (11, "Vitamin B-12", "UG"), (12, "Folate, DFE", "UG"),
                 (13, "Retinol", "UG"), (14, "Carotene, beta", "UG"), (15, "Carotene, alpha", "UG"),
                 (16, "Cryptoxanthin, beta", "UG")]
    _write(sr / "nutrient.csv", ["id", "name", "unit_name", "nutrient_nbr", "rank"],
           [(i, n, u, "", "") for i, n, u in nutrients])
    _write(sr / "food.csv", ["fdc_id", "data_type", "description", "food_category_id", "publication_date"],
           [(100, "sr_legacy_food", "Bread, test", "", ""), (200, "sr_legacy_food", "Juice, test", "", "")])
    amounts = [(100, 2, 250), (100, 4, 9), (100, 8, 450), (100, 6, 100), (100, 13, 0), (100, 14, 6),
               (100, 15, 0), (100, 16, 0),                         # bread: no fibre row, vitamin A complete
               (200, 1, 190), (200, 8, 1), (200, 13, 0), (200, 14, 60)]   # juice: vitamin A incomplete
    _write(sr / "food_nutrient.csv", ["id", "fdc_id", "nutrient_id", "amount"],
           [(n, f, i, a) for n, (f, i, a) in enumerate(amounts)])
    _write(sr / "measure_unit.csv", ["id", "name"], [(9999, "undetermined"), (1000, "cup")])
    _write(sr / "food_portion.csv", ["id", "fdc_id", "seq_num", "amount", "measure_unit_id", "portion_description",
                                     "modifier", "gram_weight"],
           [(1, 100, 1, 1, 9999, "", "slice", 29), (2, 200, 1, 1, 9999, "", "cup", 248)])
    raw = {"usda_sr_legacy_2018_04": bft.RAW_FILES["usda_sr_legacy_2018_04"],
           "prolepsis_2014_kids": bft.RAW_FILES["prolepsis_2014_kids"]}
    sources = []
    for sid, rel in raw.items():
        (data / rel).parent.mkdir(parents=True, exist_ok=True)
        (data / rel).write_bytes(sid.encode())
        sources.append((sid, sid, "1", "test", "https://example.invalid", Path(rel).name,
                        hashlib.sha256(sid.encode()).hexdigest(), "2026-12-04", "", ""))
    _write(data / "sources.csv", ["source_id", "name", "version", "licence", "url", "file_name", "sha256",
                                  "retrieved_at", "role", "notes"], sources)
    _write(data / "portion_group_defaults.csv", ["portion_class", "applies_to", "lower", "upper", "unit", "source_id",
                                                 "source_ref"],
           [("bread_slice", "", 56, 70, "g", "prolepsis_2014_kids", "Table 25"),
            ("fruit_juice", "", 100, 100, "ml", "prolepsis_2014_kids", "Table 22")])
    _write(data / "food_selection.csv", list(bft.SELECTION_COLUMNS),
           [("bread_test", "Ψωμί δοκιμής", "refined_grains", "usda_sr_legacy_2018_04", 100, "false", "bread_slice",
             "", "ψωμάκι δοκιμής", "test bread", "", "", "", "none"),
            ("juice_test", "Χυμός δοκιμής", "fruit", "usda_sr_legacy_2018_04", 200, "false", "fruit_juice", "", "",
             "", "", "", "", "")])
    return data


def test_build_end_to_end_missing_nutrient_gives_no_row(tmp_path):
    files, report = bft.build(_fake_data(tmp_path))
    amounts = list(csv.DictReader(files["food_nutrients.csv"].splitlines()))
    bread = {r["nutrient_code"]: float(r["amount_per_100g"]) for r in amounts if r["food_id"] == "bread_test"}
    juice = {r["nutrient_code"]: float(r["amount_per_100g"]) for r in amounts if r["food_id"] == "juice_test"}
    assert bread["energy"] == pytest.approx(250 * 0.004184)          # only kcal given -> converted
    assert bread["sodium"] == pytest.approx(0.45)                   # mg -> g
    assert bread["vitamin_a"] == pytest.approx(1.0)                  # 6 µg beta-carotene / 6
    assert "fibre" not in bread and "folate" not in bread            # missing -> no row, never 0
    assert juice["energy"] == pytest.approx(0.19)                    # kJ preferred
    assert "vitamin_a" not in juice                                  # alpha-carotene / cryptoxanthin unknown
    portions = list(csv.DictReader(files["food_portions.csv"].splitlines()))
    assert portions and all(r["method"] in ("usda_portion", "group_default", "multiplier_convention")
                            for r in portions)
    juice_medium = next(float(r["grams"]) for r in portions if r["food_id"] == "juice_test" and r["size"] == "medium")
    assert juice_medium == pytest.approx(100 * 248 / 236.588, rel=1e-5)
    aliases = list(csv.DictReader(files["food_aliases.csv"].splitlines()))
    assert {(a["alias"], a["source"]) for a in aliases if a["food_id"] == "bread_test"} == {
        ("Ψωμί δοκιμής", "name_el"), ("ψωμάκι δοκιμής", "manual")}
    assert "| fibre | 2 |" in report and "| folate | 2 |" in report


def test_build_stops_on_a_changed_raw_file(tmp_path):
    data = _fake_data(tmp_path)
    (data / bft.RAW_FILES["usda_sr_legacy_2018_04"]).write_bytes(b"changed")
    with pytest.raises(SystemExit, match="sha256"):
        bft.build(data)


def test_build_stops_on_an_alias_shared_by_two_foods(tmp_path):
    data = _fake_data(tmp_path)
    _set_selection(data, juice_test={"aliases": "Ψωμάκι δοκιμής"})     # same key as bread_test's alias
    with pytest.raises(SystemExit, match="ambiguous"):
        bft.build(data)


# ---------- label map ----------

def test_label_map_matches_selection_and_notes_missing_dishes(tmp_path):
    data = _fake_data(tmp_path)
    _write(data / "missing_dishes.csv", ["dish_el", "dish_en", "searched", "reason", "closest_in_selection",
                                         "olivegemma_labels"], [("Φασολάδα", "bean soup", "", "", "", "Bean Soup")])
    _write(data / "olivegemma_label_map.csv", ["olivegemma_label", "food_id", "default_portion_g", "confidence_floor",
                                               "notes"], [("test bread", "old_id", "", "", ""),
                                                          ("crisps", "crisps", "", "", "")])
    rows = list(csv.DictReader(blm.build(data).splitlines()))
    assert [(r["label"], r["food_id"]) for r in rows] == [("bean soup", ""), ("crisps", ""), ("test bread", "bread_test")]
    assert "missing_dishes" in rows[0]["note"] and "food_selection" in rows[1]["note"]


# ---------- generated data files ----------

GENERATED = ROOT / "data"


@pytest.mark.skipif(not (GENERATED / "foods.csv").exists(), reason="food tables not generated")
def test_generated_files_are_consistent():
    foods = list(csv.DictReader((GENERATED / "foods.csv").open(encoding="utf-8")))
    sources = {r["id"] for r in csv.DictReader((GENERATED / "food_sources.csv").open(encoding="utf-8"))}
    portions = list(csv.DictReader((GENERATED / "food_portions.csv").open(encoding="utf-8")))
    assert 150 <= len(foods) <= 400
    assert {f["source_id"] for f in foods} <= sources and "fixture" not in sources
    assert portions and all(p["method"] and p["source_id"] in sources and p["source_ref"] for p in portions)
    selection = {r["food_id"] for r in csv.DictReader((GENERATED / "food_selection.csv").open(encoding="utf-8"))}
    assert {f["food_id"] for f in foods} == selection


@pytest.mark.skipif(not (GENERATED / "foods.csv").exists(), reason="food tables not generated")
def test_everything_olivegemma_recognises_can_be_picked_from_the_list():
    """The 216 classes OliveGemma was trained on all lead to a food with three portion sizes and nutrients."""
    def read(name):
        return list(csv.DictReader((GENERATED / name).open(encoding="utf-8")))
    classes = {r["label"] for r in read("olivegemma_classes.csv")}
    labels = {r["label"]: r for r in read("olivegemma_label_map.csv")}
    sizes, nutrients = {}, {r["food_id"] for r in read("food_nutrients.csv")}
    for r in read("food_portions.csv"):
        sizes.setdefault(r["food_id"], set()).add(r["size"])
    assert len(classes) == 216 and classes <= set(labels)
    for label in classes:
        food = labels[label]["food_id"]
        assert sizes.get(food) == {"small", "medium", "large"} and food in nutrients, label
    assert {r["food_id"] for r in read("foods.csv")} == set(sizes) == nutrients


def test_label_map_stops_when_a_class_has_no_food(tmp_path):
    data = _fake_data(tmp_path)
    _write(data / "olivegemma_classes.csv", ["label", "match"], [("test bread", "closest"), ("unknown dish", "same")])
    with pytest.raises(SystemExit, match="unknown dish"):
        blm.build(data)
    _write(data / "olivegemma_classes.csv", ["label", "match"], [("test bread", "closest")])
    rows = {r["label"]: r for r in csv.DictReader(blm.build(data).splitlines())}
    assert "closest food" in rows["test bread"]["note"]


# ---------- fortification (decision 2026-12-06_fortification.txt) ----------

@pytest.mark.parametrize("description, expected", [
    ("Milk, whole, 3.25% milkfat, with added vitamin D", True),
    ("Breakfast cereal, cornflakes, fortified", True),
    ("Cookies, butter, commercially prepared, enriched", True),
    ("Milk, whole, 3.25% milkfat, without added vitamin A and vitamin D", False),
    ("Breakfast cereal, cornflakes, unfortified", False),
    ("Pasta, cooked, unenriched, without added salt", False),
    ("Beverages, fruit punch drink, without added nutrients, canned", False),
])
def test_fortified_descriptions(description, expected):
    assert bft.fortified(description) is expected


def test_fortified_source_needs_drop_nutrients_and_rows_are_dropped(tmp_path):
    data = _fake_data(tmp_path)
    food_csv = data / bft.SR_DIR / "food.csv"
    food_csv.write_text(food_csv.read_text(encoding="utf-8").replace("Bread, test", "Bread, test, enriched"),
                        encoding="utf-8")
    with pytest.raises(SystemExit, match="fortified"):
        bft.build(data)
    sel = data / "food_selection.csv"
    rows = list(csv.DictReader(sel.open(encoding="utf-8")))
    for r in rows:
        r["drop_nutrients"] = "sodium;calcium" if r["food_id"] == "bread_test" else ""
    _write(sel, list(bft.SELECTION_COLUMNS), [[r.get(c) or "" for c in bft.SELECTION_COLUMNS] for r in rows])
    files, report = bft.build(data)
    codes = {r["nutrient_code"] for r in csv.DictReader(files["food_nutrients.csv"].splitlines())
             if r["food_id"] == "bread_test"}
    assert "sodium" not in codes and "calcium" not in codes and "energy" in codes
    assert "| bread_test | Bread, test, enriched | sodium, calcium |" in report


# ---------- enriched flour (decision 2026-12-06_fortification.txt) ----------

def _set_selection(data, **fields_by_food):
    sel = data / "food_selection.csv"
    rows = list(csv.DictReader(sel.open(encoding="utf-8")))
    for r in rows:
        r.update(fields_by_food.get(r["food_id"], {}))
    _write(sel, list(bft.SELECTION_COLUMNS), [[r.get(c) or "" for c in bft.SELECTION_COLUMNS] for r in rows])


def test_usda_food_in_a_flour_group_must_say_whether_it_has_flour(tmp_path):
    data = _fake_data(tmp_path)
    _set_selection(data, bread_test={"flour": ""})    # bread_test is refined_grains
    with pytest.raises(SystemExit, match="flour"):
        bft.build(data)
    _set_selection(data, bread_test={"flour": "maybe"})
    with pytest.raises(SystemExit, match="flour must be"):
        bft.build(data)


def test_enriched_wheat_flour_food_must_drop_iron_and_folate(tmp_path):
    data = _fake_data(tmp_path)
    _set_selection(data, bread_test={"flour": "wheat"})
    with pytest.raises(SystemExit, match="unenriched"):
        bft.build(data)
    _set_selection(data, bread_test={"flour": "wheat", "drop_nutrients": "iron"})
    with pytest.raises(SystemExit, match="unenriched"):
        bft.build(data)
    _set_selection(data, bread_test={"flour": "wheat", "drop_nutrients": "iron;folate"})
    files, report = bft.build(data)
    codes = {r["nutrient_code"] for r in csv.DictReader(files["food_nutrients.csv"].splitlines())
             if r["food_id"] == "bread_test"}
    assert not {"iron", "folate"} & codes and "energy" in codes
    assert "| bread_test | refined_grains | wheat | Bread, test | rows dropped: " in report
    assert "enriched flour |" in report


def test_unenriched_or_flourless_foods_keep_their_values(tmp_path):
    data = _fake_data(tmp_path)
    food_csv = data / bft.SR_DIR / "food.csv"
    food_csv.write_text(food_csv.read_text(encoding="utf-8").replace("Bread, test", "Bread, test, unenriched"),
                        encoding="utf-8")
    _set_selection(data, bread_test={"flour": "wheat"})
    files, report = bft.build(data)
    assert "| bread_test | refined_grains | wheat | Bread, test, unenriched | unenriched item |" in report
    _set_selection(data, bread_test={"flour": "none"})
    bft.build(data)


# ---------- Ciqual (decision 2026-12-06_ciqual_primary.txt) ----------

@pytest.mark.parametrize("cell, expected", [("-", None), ("", None), (None, None), ("traces", 0.0), ("Traces", 0.0),
                                            ("< 0,5", 0.25), ("<5", 2.5), ("< 0,25", 0.125), ("12,5", 12.5),
                                            ("1140", 1140.0), (" 0,083 ", 0.083)])
def test_ciqual_values(cell, expected):
    """'< x' -> x/2 (EFSA 2010 middle bound, decision 2026-12-06_ciqual_primary.txt Decision 5)."""
    assert bft.parse_ciqual(cell) == expected


def test_only_left_censored_cells_are_marked_as_imputed():
    assert bft.ciqual_censored("< 0,5") and bft.ciqual_censored("<5")
    assert not any(bft.ciqual_censored(v) for v in ("-", "traces", "0,5", "", None))


@pytest.mark.parametrize("cell", ["1.5", "about 3", "n/a", "1,2,3", "< abc", "<"])
def test_unexpected_ciqual_value_stops_the_build(cell):
    with pytest.raises(ValueError):
        bft.parse_ciqual(cell)


@pytest.mark.parametrize("name, unit", [("Energy, Regulation EU No 1169/2011 (kJ/100g)", "kJ"), ("Protein (g/100g)", "g"),
                                        ("Sodium (mg/100g)", "mg"), ("Vitamin D (µg/100g)", "ug"),
                                        ("Intrinsic folate (µg/100 g)", "ug")])
def test_ciqual_units_come_from_the_name(name, unit):
    assert bft.ciqual_unit(name) == unit


def test_ciqual_conversions_to_rule_engine_units():
    assert bft.convert(bft.parse_ciqual("1140"), bft.ciqual_unit("Energy, Regulation EU No 1169/2011 (kJ/100g)"),
                       "MJ") == pytest.approx(1.14)
    assert bft.convert(bft.parse_ciqual("450"), bft.ciqual_unit("Sodium (mg/100g)"), "g") == pytest.approx(0.45)
    for code, names in bft.CIQUAL_NAMES.items():
        for name in names:
            bft.convert(1, bft.ciqual_unit(name), bft.NUTRIENTS[code][1])


def test_ciqual_vitamin_a_is_retinol_plus_beta_carotene_over_6():
    assert bft.vitamin_a_re_ciqual(10, 60) == pytest.approx(20)
    assert bft.vitamin_a_re_ciqual(10, None) is None and bft.vitamin_a_re_ciqual(None, 60) is None


def test_not_fortified_ciqual_names_pass_the_fortification_guard():
    assert bft.fortified("Corn flakes, plain, not fortified") is False
    assert bft.fortified("Corn flakes, plain, fortified with vitamins and minerals") is True


@pytest.mark.skipif(not (GENERATED / "food_nutrients.csv").exists(), reason="food tables not generated")
def test_generated_imputed_values_are_marked_and_halved():
    rows = list(csv.DictReader((GENERATED / "food_nutrients.csv").open(encoding="utf-8")))
    assert set(rows[0]) == {"food_id", "nutrient_code", "amount_per_100g", "value_note"}
    imputed = [r for r in rows if r["value_note"]]
    assert imputed and all(r["value_note"].startswith("imputed: Ciqual") and "x/2" in r["value_note"] for r in imputed)
    tomato_na = next(r for r in rows if r["food_id"] == "tomato" and r["nutrient_code"] == "sodium")
    assert float(tomato_na["amount_per_100g"]) == pytest.approx(0.0025) and "< 5" in tomato_na["value_note"]
