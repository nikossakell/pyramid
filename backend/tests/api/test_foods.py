"""Food tables in the database (migration 005), the loader, the catalog, /health, /foods/search and /food-groups.
Foods come from the test fixtures (backend/tests/fixtures/fixture_*.csv; values are not real)."""
import csv
import shutil

import pytest
from fastapi.testclient import TestClient

from app.db.models import DatasetVersion, FoodNutrient
from app.services.food_catalog import (FoodCatalogError, FoodsUnavailable, build_catalog, drv_unit_numerators,
                                       group_ids, load_display_groups, sha256_file)
from app.services.food_data import TABLES, FoodDataError, load_food_tables

from .conftest import DATA, FIXTURE_FILES, LOCAL_CLIENT, add_participant, admin_headers, assert_no_numbers, build_app, login

RULE_NUTRIENTS = {"iron", "calcium", "sodium", "fibre", "protein", "vitamin_a", "vitamin_c", "folate", "vitamin_d",
                  "vitamin_b12"}


def _rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _variant(tmp_path, table, transform):
    """Copy of the fixture files with one table changed by transform(text)."""
    files = {}
    for t, path in FIXTURE_FILES.items():
        target = tmp_path / path.name
        shutil.copy(path, target)
        files[t] = target
    files[table].write_text(transform(files[table].read_text(encoding="utf-8")), encoding="utf-8")
    return files


def _load(app, files):
    ref = app.state.catalog_store.ref
    with app.state.sessionmaker() as db:
        summary = load_food_tables(db, files, display_groups=ref.display_codes(),
                                   drv_units=drv_unit_numerators(ref.efsa_drv_csv))
        db.commit()
    return summary


def test_fixture_units_match_efsa_drv_numerators():
    drv = {}
    for r in _rows(DATA / "efsa_drv.csv"):
        if r["unit"]:
            drv.setdefault(r["nutrient_id"], set()).add(r["unit"].split("/")[0])
    nutrients = _rows(FIXTURE_FILES["nutrients"])
    assert {n["code"] for n in nutrients} == RULE_NUTRIENTS
    for n in nutrients:
        assert drv[n["code"]] == {n["unit"]}, n["code"]


def test_fixture_is_marked_as_fixture():
    assert [s["name"] for s in _rows(FIXTURE_FILES["food_sources"])] == ["TEST FIXTURE — not real values"]
    assert all(f["source_id"] == "fixture" for f in _rows(FIXTURE_FILES["foods"]))


@pytest.mark.parametrize("table, transform, message", [
    ("nutrients", lambda t: t.replace("sodium,Sodium,,g", "sodium,Sodium,,mg"), "efsa_drv.csv uses 'g'"),
    ("nutrients", lambda t: t.replace("folate,Folate (DFE),,ug_DFE", "folate,Folate (DFE),,ug"), "uses 'ug_DFE'"),
    ("foods", lambda t: t.replace(",legumes,", ",pulses,", 1), "not a display group"),
    ("foods", lambda t: t.replace(",legumes,", ",leafy_greens,", 1), "not a display group"),
    ("foods", lambda t: t.replace("lentils,Φακές", "Lentils,Φακές", 1), "bad food_id"),
    ("foods", lambda t: t.replace(",fixture,", ",nowhere,", 1), "unknown source_id"),
    ("food_nutrients", lambda t: t + "lentils,iron,1\n", "duplicate"),
    ("food_nutrients", lambda t: t + "no_such_food,iron,1\n", "unknown food_id"),
    ("food_nutrients", lambda t: t + "apple,energy,1\n", "unknown food_id 'apple' or nutrient 'energy'"),
    ("food_nutrients", lambda t: t.replace("lentils,iron,3.3", "lentils,iron,"), "empty amount"),
    ("food_nutrients", lambda t: t.replace("lentils,iron,3.3", "lentils,iron,-1"), ">= 0"),
    ("food_portions", lambda t: t.replace("lentils,small,150,group_default", "lentils,small,0,group_default"), "> 0"),
    ("food_portions", lambda t: t.replace("lentils,small,150,group_default", "lentils,small,150,guess"), "method"),
    ("food_aliases", lambda t: t + "κάτι,no_such_food,manual\n", "unknown food_id"),
    ("food_aliases", lambda t: t + "κάτι,lentils,brand\n", "bad source"),
    ("olivegemma_label_map", lambda t: t + "mystery,no_such_food,\n", "unknown food_id"),
    ("foods", lambda t: t.replace("food_id,name_el", "id,name_el"), "missing columns"),
])
def test_loader_rejects_bad_tables_and_writes_nothing(app, tmp_path, table, transform, message):
    with app.state.sessionmaker() as db:
        before = db.query(DatasetVersion).count()
    with pytest.raises(FoodDataError, match=message):
        _load(app, _variant(tmp_path, table, transform))
    with app.state.sessionmaker() as db:
        assert db.query(DatasetVersion).count() == before                       # one transaction: nothing changed


def test_missing_nutrient_has_no_row_and_stays_unknown(app, tmp_path):
    files = _variant(tmp_path, "food_nutrients",
                     lambda t: "\n".join(l for l in t.splitlines() if not l.startswith("lentils,vitamin_d,")) + "\n")
    _load(app, files)
    with app.state.sessionmaker() as db:
        assert db.query(FoodNutrient).filter_by(food_id="lentils", nutrient_code="vitamin_d").count() == 0
    nutrients = app.state.catalog_store.current().foods["lentils"].item.nutrients_per_100g
    assert "vitamin_d" not in nutrients and nutrients["iron"] == 3.3                # unknown, never 0


def test_food_without_all_portions_is_excluded(app, tmp_path):
    files = _variant(tmp_path, "food_portions", lambda t: t.replace("apple,large,", "apple,LARGE_REMOVED,"))
    files["food_portions"].write_text("\n".join(l for l in files["food_portions"].read_text(encoding="utf-8")
                                                .splitlines() if "LARGE_REMOVED" not in l) + "\n", encoding="utf-8")
    _load(app, files)
    catalog = app.state.catalog_store.current()
    assert "apple" not in catalog.foods and catalog.excluded == ("apple",)


def test_catalog_versions_grams_and_reload(app, tmp_path):
    catalog = app.state.catalog_store.current()
    assert set(catalog.versions) == {"efsa_drv.csv", "food_groups.csv", "display_food_groups.csv",
                                     *(f"db:{t}" for t in TABLES)}
    assert catalog.versions["display_food_groups.csv"] == sha256_file(DATA / "display_food_groups.csv")
    assert catalog.versions["db:foods"] == sha256_file(FIXTURE_FILES["foods"])
    assert all(len(v) == 64 for v in catalog.versions.values())
    assert catalog.grams("lentils", "medium") == 250.0
    assert catalog.foods["lentils"].item.nutrients_per_100g["sodium"] == 0.002     # in g, like efsa_drv.csv
    assert catalog.label_map["lentil soup"] == "lentils"
    # A new load (make seed) is picked up without restarting the application.
    _load(app, _variant(tmp_path, "foods", lambda t: t.replace("lentils,Φακές", "lentils,Φακές βραστές", 1)))
    assert app.state.catalog_store.current().foods["lentils"].name_el == "Φακές βραστές"


def test_empty_food_tables_give_503_and_health_says_empty():
    app = build_app(seed_foods=False)
    with pytest.raises(FoodsUnavailable):
        app.state.catalog_store.current()
    with TestClient(app, client=LOCAL_CLIENT) as client:
        assert client.get("/api/v1/health").json() == {"status": "ok", "foods": "empty"}
        headers = login(client, add_participant(app)[1])
        for method, url, kwargs in (("get", "/api/v1/foods/search", {"params": {"q": "φακ"}}),
                                    ("post", "/api/v1/meals/text", {"json": {"text": "φακές"}})):
            r = getattr(client, method)(url, headers=headers, **kwargs)
            assert (r.status_code, r.json()) == (503, {"foods_unavailable": True})
        status = client.get("/api/v1/admin/system-status", headers=admin_headers(app)).json()
        assert status["foods"] == {"rows": 0, "loggable": 0, "excluded": 0} and status["dataset_versions"] == []
    app.state.engine.dispose()


def test_health_reports_food_count(client):
    assert client.get("/api/v1/health").json() == {"status": "ok", "foods": 24}


def test_search_endpoint(client, child):
    _, _, headers = child
    r = client.get("/api/v1/foods/search", params={"q": "φακ"}, headers=headers)
    assert r.status_code == 200
    assert r.json()[0] == {"food_id": "lentils", "name_el": "Φακές", "food_group": "legumes"}
    for q in ("γ", "σ", "μακαρόνια με κιμά", "κοτοπουλο"):
        body = client.get("/api/v1/foods/search", params={"q": q}, headers=headers).json()
        assert len(body) <= 10 and all(set(item) == {"food_id", "name_el", "food_group"} for item in body)
        assert_no_numbers(body)                                                   # R1
    assert client.get("/api/v1/foods/search", params={"q": ""}, headers=headers).json() == []
    assert client.get("/api/v1/foods/search", params={"q": "x" * 101}, headers=headers).status_code == 422


def test_search_requires_token(client):
    assert client.get("/api/v1/foods/search", params={"q": "φακ"}).status_code == 401


# ---------- ομάδες εμφάνισης (data/display_food_groups.csv, ΠΡΟΣΧΕΔΙΟ) ----------

MAIN_GROUPS = ["vegetables", "fruit", "legumes", "whole_grains", "dairy", "fish", "nuts", "meat", "eggs",
               "processed_meat", "salty_snacks"]                              # Απόφαση 16 του 2026-11-10
# Classification-only groups (decision 2026-12-04): shown=false, never in feedback, cards or hints.
EXTRA_GROUPS = ["refined_grains", "potatoes", "sweets_snacks", "sugary_drinks", "fats_oils"]
ALL_GROUPS = MAIN_GROUPS + EXTRA_GROUPS


def test_display_groups_file_has_the_eleven_main_groups_and_five_hidden_ones():
    rows = _rows(DATA / "display_food_groups.csv")
    assert [r["code"] for r in sorted(rows, key=lambda r: int(r["sort"]))] == ALL_GROUPS
    assert {r["code"] for r in rows if r["shown"] == "false"} == {"processed_meat", "salty_snacks", *EXTRA_GROUPS}
    assert all(r["status"] == "ΠΡΟΣΧΕΔΙΟ" and r["label_el"] for r in rows)        # R7: έγκριση διαιτολόγου
    assert "olive_oil" not in {r["code"] for r in rows}                         # ΑΝΟΙΧΤΗ ΑΠΟΦΑΣΗ: δεν υπάρχει ομάδα «ελαιόλαδο»


def test_food_groups_endpoint(client, child):
    _, _, headers = child
    r = client.get("/api/v1/food-groups", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert [g["code"] for g in body] == ALL_GROUPS                              # οι 11 και οι 5 κρυφές, στη σειρά
    assert all(set(g) == {"code", "label_el", "shown", "sort", "description_el", "offers_el"} for g in body)
    assert {k: body[2][k] for k in ("code", "label_el", "shown", "sort")} == {"code": "legumes", "label_el": "Όσπρια",
                                                                             "shown": True, "sort": 3}
    assert all(g["description_el"] and g["offers_el"] for g in body)          # κείμενα της οθόνης «Κατηγορίες»
    assert [g["sort"] for g in body] == sorted(g["sort"] for g in body)         # ακέραιοι του CSV, αύξουσα σειρά
    assert all(type(g["sort"]) is int for g in body)
    assert [g["code"] for g in body if not g["shown"]] == ["processed_meat", "salty_snacks", *EXTRA_GROUPS]
    # Το `sort` είναι σειρά εμφάνισης, όχι τιμή θρεπτικού: επιτρέπεται ΜΟΝΟ εδώ (Απόφαση 28 του 2026-11-12).
    assert_no_numbers(body, allow_int_keys=frozenset({"sort"}))
    with pytest.raises(AssertionError, match="number at"):
        assert_no_numbers(body)                                                 # χωρίς τη ρητή εξαίρεση πιάνεται
    assert client.get("/api/v1/food-groups").status_code == 401


def test_search_by_group(client, child):
    _, _, headers = child
    url = "/api/v1/foods/search"
    legumes = client.get(url, params={"group": "legumes"}, headers=headers).json()
    assert [f["name_el"] for f in legumes] == ["Ρεβίθια", "Φακές", "Φασολάδα"]   # χωρίς q: όλη η ομάδα, αλφαβητικά
    assert all(f["food_group"] == "legumes" for f in legumes)
    hidden = client.get(url, params={"group": "salty_snacks"}, headers=headers).json()
    assert [f["food_id"] for f in hidden] == ["crisps"]                          # shown=false: μένει στις «Κατηγορίες»
    both = client.get(url, params={"q": "φα", "group": "legumes"}, headers=headers).json()
    assert {f["food_id"] for f in both} == {"lentils", "bean_soup"}
    assert client.get(url, params={"q": "φακ", "group": "fruit"}, headers=headers).json() == []
    for group in MAIN_GROUPS:
        body = client.get(url, params={"group": group}, headers=headers).json()
        assert 1 <= len(body) <= 50 and all(set(f) == {"food_id", "name_el", "food_group"} for f in body)
        assert_no_numbers(body)
    for bad in ("olive_oil", "leafy_greens", "", "LEGUMES"):                     # υποομάδες / άγνωστα: όχι
        r = client.get(url, params={"group": bad}, headers=headers)
        assert r.status_code == 422 and r.json() == {"detail": "unknown_group"}


@pytest.mark.parametrize("transform, message", [
    (lambda t: t.replace("legumes,Όσπρια", "pulses,Όσπρια"), "not in food_groups.csv"),
    (lambda t: t + "fruit,Φρούτα,true,12,ΠΡΟΣΧΕΔΙΟ\n", "duplicate group"),
    (lambda t: t.replace("Όσπρια,true", "Όσπρια,yes"), "shown must be true/false"),
    (lambda t: t.replace("Όσπρια,true,3", "Όσπρια,true,x"), "sort a whole number"),
    (lambda t: t.replace(",Όσπρια,", ",,"), "label_el empty"),
    (lambda t: t.replace("code,label_el,shown,sort", "code,label_el,shown"), "missing columns"),
])
def test_display_groups_loader_rejects_bad_files(tmp_path, transform, message):
    (tmp_path / "d.csv").write_text(transform((DATA / "display_food_groups.csv").read_text(encoding="utf-8")),
                                    encoding="utf-8")
    with pytest.raises(FoodCatalogError, match=message):
        load_display_groups(tmp_path / "d.csv", group_ids(DATA / "food_groups.csv"))


def test_food_in_a_group_without_display_row_stops_the_catalog(app, tmp_path):
    (tmp_path / "d.csv").write_text("\n".join(l for l in (DATA / "display_food_groups.csv").read_text(
        encoding="utf-8").splitlines() if not l.startswith("nuts,")) + "\n", encoding="utf-8")
    ref = app.state.catalog_store.ref
    from dataclasses import replace
    with app.state.sessionmaker() as db, pytest.raises(FoodCatalogError, match="not a display group"):
        build_catalog(db, replace(ref, display_groups_csv=tmp_path / "d.csv"))
