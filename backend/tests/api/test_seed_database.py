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
