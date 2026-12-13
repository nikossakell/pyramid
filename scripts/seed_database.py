#!/usr/bin/env python3
"""
scripts/seed_database.py — load the food reference tables into the database (`make seed`).

Reads the generated files in data/ (scripts/build_food_tables.py, scripts/build_olivegemma_label_map.py):
  food_sources.csv, nutrients.csv, foods.csv, food_nutrients.csv, food_portions.csv, food_aliases.csv,
  olivegemma_label_map.csv
and replaces the food tables in one transaction (app/services/food_data.py), recording each file's sha256 and row
count in `dataset_versions`. Idempotent: when every sha256 already equals `dataset_versions`, nothing is written
(--force reloads anyway). A running backend picks the new tables up without a restart (CatalogStore).

Frozen food_ids (Decision 2026-12-13): the load is refused, and the missing ids printed, if any food_id used in
meal_items (soft-deleted rows included) is missing from the new foods.csv. New foods may be added.

Test fixtures (backend/tests/fixtures/fixture_*) are never loaded: only the files above, from --data-dir, and a source
named "fixture" is refused.

Usage:  DATABASE_URL=... python scripts/seed_database.py [--data-dir data] [--force]
Needs only DATABASE_URL (not the app's secrets). Run `make migrate` first.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import inspect  # noqa: E402

from app.config import Settings  # noqa: E402  (type of the optional test configuration)
from app.db.session import make_engine, make_sessionmaker  # noqa: E402
from app.services.food_catalog import (FoodsUnavailable, ReferenceFiles, build_catalog,  # noqa: E402
                                       dataset_signature, drv_unit_numerators, reference_files)
from app.services.food_data import TABLES, FoodDataError, load_food_tables  # noqa: E402

FILES = {t: f"{t}.csv" for t in TABLES}


def file_sha256(path: Path) -> str:
    """Same digest as food_data (sha256 of the raw bytes), so it compares with dataset_versions."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: Optional[list[str]] = None, settings: Optional[Settings] = None) -> int:
    ap = argparse.ArgumentParser(description="Load the food reference tables into the database.")
    ap.add_argument("--data-dir", type=Path, default=None, help="default: the app's DATA_DIR")
    ap.add_argument("--force", action="store_true", help="reload even if dataset_versions already matches")
    args = ap.parse_args(argv)
    if settings is not None:                         # tests: an explicit app configuration
        url, ref, default_data = settings.DATABASE_URL.get_secret_value(), reference_files(settings), settings.DATA_DIR
    else:
        url = os.environ.get("DATABASE_URL", "")
        if not url:
            print("seed_database: set DATABASE_URL (make seed uses the development database)", file=sys.stderr)
            return 2
        default_data = ROOT / "data"
        ref = ReferenceFiles(default_data / "efsa_drv.csv", default_data / "food_groups.csv",
                             default_data / "display_food_groups.csv")
    data = (args.data_dir or default_data).resolve()
    files = {t: data / name for t, name in FILES.items()}
    absent = [str(p) for p in files.values() if not p.exists()]
    if absent:
        print(f"seed_database: missing files {absent}; run scripts/build_food_tables.py", file=sys.stderr)
        return 2
    if any(p.name.startswith("fixture_") for p in files.values()):
        print("seed_database: refusing test fixtures", file=sys.stderr)
        return 2
    with files["food_sources"].open(encoding="utf-8", newline="") as f:
        if any(r["id"].strip() == "fixture" for r in csv.DictReader(f)):
            print("seed_database: refusing a food source named 'fixture'", file=sys.stderr)
            return 2

    engine = make_engine(url)
    if "dataset_versions" not in inspect(engine).get_table_names():
        print("seed_database: no food tables; run `make migrate` first", file=sys.stderr)
        return 2
    wanted = tuple(sorted((t, file_sha256(p)) for t, p in files.items()))
    with make_sessionmaker(engine)() as db:
        if dataset_signature(db) == wanted and not args.force:
            print("seed_database: food tables already up to date (dataset_versions matches every file)")
            return 0
        try:
            summary = load_food_tables(db, files, display_groups=ref.display_codes(),
                                       drv_units=drv_unit_numerators(ref.efsa_drv_csv))
            db.commit()
        except FoodDataError as exc:
            db.rollback()
            print(f"seed_database: {exc}", file=sys.stderr)
            return 1
        try:
            catalog = build_catalog(db, ref)
            loggable, excluded = len(catalog.foods), len(catalog.excluded)
        except FoodsUnavailable:
            loggable, excluded = 0, summary.rows.get("foods", 0)
    for t in TABLES:
        print(f"  {t:22} {summary.rows[t]:6d} rows  sha256 {summary.sha256[t][:12]}…")
    print(f"seed_database: loaded; {loggable} loggable foods, {excluded} without all three portions")
    engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
