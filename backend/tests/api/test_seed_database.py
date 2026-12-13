"""scripts/seed_database.py (`make seed`): loads the real generated food tables, is idempotent, records
dataset_versions, never loads test fixtures. Also checks that the real tables give a working catalog."""
import importlib.util
import shutil
import sys

import pytest
from sqlalchemy import select

from app.db.base import Base
from app.db.models import DatasetVersion, Food
from app.db.session import make_engine, make_sessionmaker
from app.services.food_catalog import build_catalog, reference_files

from .conftest import DATA, FIXTURE_FILES, make_settings

pytestmark = pytest.mark.skipif(not (DATA / "foods.csv").exists(), reason="food tables not generated")


def _seed_module():
    spec = importlib.util.spec_from_file_location("seed_database", DATA.parent / "scripts" / "seed_database.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["seed_database"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def settings(tmp_path):
    s = make_settings(DATABASE_URL=f"sqlite:///{tmp_path / 'seed.db'}")
    engine = make_engine(s.DATABASE_URL.get_secret_value())
    Base.metadata.create_all(engine)
    engine.dispose()
    return s


def test_seed_loads_real_tables_once_and_the_catalog_works(settings, capsys):
    seed = _seed_module()
    assert seed.main([], settings=settings) == 0
    engine = make_engine(settings.DATABASE_URL.get_secret_value())
    with make_sessionmaker(engine)() as db:
        versions = {v.table_name: (v.sha256, v.loaded_at) for v in db.scalars(select(DatasetVersion))}
        assert set(versions) == set(seed.TABLES)
        n_foods = db.query(Food).count()
        catalog = build_catalog(db, reference_files(settings))
    assert n_foods >= 150
    assert len(catalog.foods) + len(catalog.excluded) == n_foods
    assert len(catalog.foods) >= 150
    assert all(f.food_group in {g.code for g in catalog.display_groups} for f in catalog.foods.values())
    assert set(catalog.label_map.values()) <= set(catalog.foods) | set(catalog.excluded)

    capsys.readouterr()
    assert seed.main([], settings=settings) == 0                   # second run: nothing to do
    assert "up to date" in capsys.readouterr().out
    with make_sessionmaker(engine)() as db:
        again = {v.table_name: (v.sha256, v.loaded_at) for v in db.scalars(select(DatasetVersion))}
    assert again == versions
    engine.dispose()


def test_seed_refuses_fixture_data(settings, tmp_path, capsys):
    fake = tmp_path / "data"
    fake.mkdir()
    for table, path in FIXTURE_FILES.items():
        shutil.copy(path, fake / f"{table}.csv")
    assert _seed_module().main(["--data-dir", str(fake)], settings=settings) == 2
    assert "fixture" in capsys.readouterr().err


def test_seed_without_generated_files_says_what_to_run(settings, tmp_path, capsys):
    assert _seed_module().main(["--data-dir", str(tmp_path)], settings=settings) == 2
    assert "build_food_tables" in capsys.readouterr().err


# ---------- frozen food_ids (Decision 2026-12-13, item 2)

def _copy_data(tmp_path, seed):
    out = tmp_path / "data"
    out.mkdir()
    for name in seed.FILES.values():
        shutil.copy(DATA / name, out / name)
    return out


def _rewrite_foods(path, drop=(), add_from=None, new_id=None):
    import csv
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fields, rows = reader.fieldnames, [r for r in reader]
    kept = [r for r in rows if r["food_id"] not in drop]
    if add_from:
        kept.append({**next(r for r in rows if r["food_id"] == add_from), "food_id": new_id})
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(kept)


def test_seed_refuses_to_drop_a_food_id_used_in_meal_items(settings, tmp_path, capsys):
    """Every food_id in meal_items (soft-deleted rows too) must stay in foods.csv; new foods may be added."""
    from datetime import date

    from app.core.clock import utcnow
    from app.db.models import Meal, MealItem, Participant
    seed = _seed_module()
    assert seed.main([], settings=settings) == 0
    engine = make_engine(settings.DATABASE_URL.get_secret_value())
    with make_sessionmaker(engine)() as db:
        used = sorted(db.scalars(select(Food.food_id).limit(2)))
        p = Participant(key_hmac="h" * 64, sex="F", age_years_at_enrollment=12, arm="intervention",
                        enrollment_date=date(2026, 11, 2))
        db.add(p)
        db.flush()
        meal = Meal(participant_id=p.id, eaten_on=date(2026, 11, 3), meal_slot="lunch", source="manual")
        meal.items = [MealItem(position=0, food_id=used[0], portion="small", grams=10, ai_suggested=False),
                      MealItem(position=1, food_id=used[1], portion="small", grams=10, ai_suggested=False)]
        db.add(meal)
        db.flush()
        meal.items[1].deleted_at = utcnow()                    # soft-deleted: still frozen
        db.commit()
        before = {v.table_name: v.sha256 for v in db.scalars(select(DatasetVersion))}
    data = _copy_data(tmp_path, seed)
    _rewrite_foods(data / "foods.csv", drop=used[:2])
    capsys.readouterr()
    assert seed.main(["--data-dir", str(data), "--force"], settings=settings) == 1
    err = capsys.readouterr().err
    assert "food_ids used in meal_items are missing" in err and f"{used[0]}, {used[1]}" in err
    with make_sessionmaker(engine)() as db:                    # nothing written
        assert {v.table_name: v.sha256 for v in db.scalars(select(DatasetVersion))} == before
        assert db.get(Food, used[0]) is not None

    engine.dispose()


def test_seed_may_add_new_foods_while_meals_exist(settings, tmp_path):
    from datetime import date

    from app.db.models import Meal, MealItem, Participant
    seed = _seed_module()
    assert seed.main([], settings=settings) == 0
    engine = make_engine(settings.DATABASE_URL.get_secret_value())
    with make_sessionmaker(engine)() as db:
        fid = db.scalar(select(Food.food_id).limit(1))
        p = Participant(key_hmac="h" * 64, sex="F", age_years_at_enrollment=12, arm="intervention",
                        enrollment_date=date(2026, 11, 2))
        db.add(p)
        db.flush()
        meal = Meal(participant_id=p.id, eaten_on=date(2026, 11, 3), meal_slot="lunch", source="manual")
        meal.items = [MealItem(position=0, food_id=fid, portion="small", grams=10, ai_suggested=False)]
        db.add(meal)
        db.commit()
    data = _copy_data(tmp_path, seed)
    _rewrite_foods(data / "foods.csv", add_from=fid, new_id="zz_new_food")
    assert seed.main(["--data-dir", str(data)], settings=settings) == 0
    with make_sessionmaker(engine)() as db:
        assert db.get(Food, "zz_new_food") is not None and db.get(Food, fid) is not None
    engine.dispose()
