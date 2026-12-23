#!/usr/bin/env python3
"""
scripts/apply_withdrawals.py — re-apply every consent withdrawal (`make apply-withdrawals`; docs/withdrawal.md).

For every participant_id in `withdrawals`, deletes again the participant's rows in the study tables (meal_items, meals,
day_status, feedback_records, card_drops) and the `participants` row, and unlinks their alerts
(app/services/withdrawal_service.purge: the same code as POST /admin/participants/{id}/withdraw). `audit_log` is never touched. Idempotent:
a second run deletes nothing.

MUST run after every database restore (backups, decision 6): a backup taken before a withdrawal still holds that child's
data. If the backup is also older than the `withdrawals` rows, pass the list the Principal Investigator keeps
(GET /admin/withdrawals, exported) with --ids-file: one participant_id per line, optionally ",withdrawn_at" (ISO 8601);
missing ids are added to `withdrawals` first.

Usage:  DATABASE_URL=... python scripts/apply_withdrawals.py [--ids-file withdrawals.csv]
Needs only DATABASE_URL (not the app's secrets). Run `make migrate` first.
"""
from __future__ import annotations

import argparse
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import inspect  # noqa: E402

from app.core.clock import aware, utcnow  # noqa: E402
from app.db.models import Withdrawal  # noqa: E402
from app.db.session import make_engine, make_sessionmaker  # noqa: E402
from app.services.withdrawal_service import reapply  # noqa: E402


def read_ids(path: Path) -> list[tuple[uuid.UUID, Optional[datetime]]]:
    """participant_id[,withdrawn_at] per line; empty lines, '#' comments and a header line are skipped."""
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#") or line.lower().startswith("participant_id"):
            continue
        pid, _, at = (part.strip() for part in line.partition(","))
        try:
            out.append((uuid.UUID(pid), aware(datetime.fromisoformat(at)) if at else None))
        except ValueError:
            raise SystemExit(f"apply_withdrawals: {path} line {n}: expected participant_id[,withdrawn_at]") from None
    return out


def main(argv: Optional[list[str]] = None, url: Optional[str] = None) -> int:
    ap = argparse.ArgumentParser(description="Re-apply every consent withdrawal (after a database restore).")
    ap.add_argument("--ids-file", type=Path, help="extra withdrawn participant_ids (one per line) to add first")
    args = ap.parse_args(argv)
    url = url or os.environ.get("DATABASE_URL", "")
    if not url:
        print("apply_withdrawals: set DATABASE_URL (make apply-withdrawals uses the development database)", file=sys.stderr)
        return 2
    extra = read_ids(args.ids_file) if args.ids_file else []
    engine = make_engine(url)
    if "withdrawals" not in inspect(engine).get_table_names():
        print("apply_withdrawals: no withdrawals table; run `make migrate` first", file=sys.stderr)
        return 2
    with make_sessionmaker(engine)() as db:
        added = 0
        for pid, at in extra:
            if db.get(Withdrawal, pid) is None:
                db.add(Withdrawal(participant_id=pid, withdrawn_at=at or utcnow()))
                added += 1
        db.flush()
        done = reapply(db)
        db.commit()
    engine.dispose()
    deleted = {pid: sum(v for k, v in c.items() if k != "alerts_unlinked") for pid, c in done.items()}
    for pid, c in done.items():
        if deleted[pid] or c["alerts_unlinked"]:
            print(f"  {pid}: deleted " + ", ".join(f"{k}={v}" for k, v in c.items() if v))
    print(f"apply_withdrawals: {len(done)} withdrawn participant(s) ({added} added from --ids-file); "
          f"{sum(deleted.values())} row(s) deleted, {sum(c['alerts_unlinked'] for c in done.values())} alert(s) unlinked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
