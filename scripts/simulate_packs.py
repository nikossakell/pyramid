#!/usr/bin/env python3
"""Προσομοίωση των πακέτων του Fridge Fight με τους πραγματικούς κανόνες (rule_engine/card_rules.py).

    venv/bin/python scripts/simulate_packs.py [--children 4000]

Γράφει docs/game/tuning/packs.json: ανά προφίλ παιδιού και ημέρα ΚΑΤΑΓΡΑΦΗΣ πόσες κάρτες έχει, πόσα πακέτα είναι άδεια, και για κάθε κάρτα πότε έρχεται. Τα προφίλ είναι παραδοχές, όχι μετρήσεις παιδιών. Τα διαβάζουν το bot
της ρύθμισης (frontend/src/game/bot.ts) και ο οδηγός PDF."""
import argparse
import json
import random
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from rule_engine.card_rules import (CARD_RULES_VERSION, CARD_SETS, DRY_LIMIT, ENCOURAGED_GROUPS, SET_OPENS_AT, STARTER_CARDS,  # noqa: E402
                                    DayActivity, card_chance, has_all, open_day_pack)

DAYS = 84
# γεύματα και ενθαρρυνόμενες ομάδες μιας ημέρας καταγραφής: (τιμές, βάρη)
PROFILES = {
    "light": (((1, 2), (6, 4)), ((0, 1, 2), (3, 5, 2))),
    "typical": (((2, 3, 4), (3, 5, 2)), ((1, 2, 3, 4), (2, 3, 3, 2))),
    "full": (((3, 4, 5), (2, 5, 3)), ((3, 4, 5, 6), (2, 3, 3, 2))),
}
ORDER = [*STARTER_CARDS, *(c for s in CARD_SETS for c in s)]
GROUPS = sorted(ENCOURAGED_GROUPS)


def child(profile: str, seed: int) -> tuple[list[int], dict[str, int], int, int]:
    """(πόσες κάρτες έχει ανά ημέρα, πότε πήρε την καθεμία, πακέτα, άδεια πακέτα)."""
    rng = random.Random(seed)
    (mv, mw), (gv, gw) = PROFILES[profile]
    first: dict[str, int] = {}
    dry = packs = empty = 0
    rows = []
    for n in range(1, DAYS + 1):
        act = DayActivity(date(2027, 1, 1) + timedelta(days=n), rng.choices(mv, mw)[0], False,
                          frozenset(rng.sample(GROUPS, rng.choices(gv, gw)[0])))
        if not has_all(first):                  # γεμάτη συλλογή: κανένα άλλο πακέτο
            pack = open_day_pack(act, n, first, dry, rng)
            dry = 0 if pack.cards else dry + 1
            packs += 1
            empty += not pack.cards
            for c in pack.cards:
                first[c] = n
        rows.append(len(STARTER_CARDS) + len(first))
    return rows, first, packs, empty


def mean(profile: str, i: int) -> float:
    values, weights = PROFILES[profile][i]
    return round(sum(v * w for v, w in zip(values, weights)) / sum(weights), 1)


def example(seed: int = 5) -> list[dict]:
    """Δύο εβδομάδες ενός παιδιού «typical» με δύο ημέρες χωρίς καταγραφή, για τον οδηγό PDF."""
    rng = random.Random(seed)
    (mv, mw), (gv, gw) = PROFILES["typical"]
    owned: list[str] = []
    logged = dry = 0
    out = []
    for n in range(1, 15):
        meals = 0 if n in (5, 10) else rng.choices(mv, mw)[0]
        groups = rng.sample(GROUPS, rng.choices(gv, gw)[0]) if meals else []
        logged += meals > 0
        pack = open_day_pack(DayActivity(date(2027, 1, 1) + timedelta(days=n), meals, False, frozenset(groups)), logged, owned, dry, rng)
        owned += pack.cards
        out.append({"day": n, "meals": meals, "groups": len(groups), "logged": logged, "chance": round(card_chance(meals, len(groups)), 2),
                    "sure": meals > 0 and (logged == 1 or dry >= DRY_LIMIT), "cards": list(pack.cards)})
        if meals:
            dry = 0 if pack.cards else dry + 1
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--children", type=int, default=4000)
    n = p.parse_args().children
    out = {"version": CARD_RULES_VERSION, "children": n, "days": DAYS, "order": ORDER,
           "chance": [[round(card_chance(m, g), 2) for g in range(6)] for m in range(1, 5)],
           "dry_limit": DRY_LIMIT, "set_opens_at": list(SET_OPENS_AT), "example": example(), "profiles": {}}
    for k in PROFILES:
        kids = [child(k, 1000 + i) for i in range(n)]
        by_day = [{"owned": round(statistics.mean(c[0][d] for c in kids), 2)} for d in range(DAYS)]
        cards = {}
        for c in ORDER[len(STARTER_CARDS):]:
            days = sorted(x[1][c] for x in kids if c in x[1])
            got = len(days) / n
            # διάμεσος σε ΟΛΑ τα παιδιά: None αν λιγότερα από τα μισά την πήραν στις 84 ημέρες
            cards[c] = {"got": round(got, 3), "median": days[n // 2] if got > 0.5 else None, "p10": days[int(n * .1)] if got > .1 else None}
        full = sorted(max(x[1].values()) for x in kids if has_all(x[1]))
        out["profiles"][k] = {"empty": round(sum(x[3] for x in kids) / sum(x[2] for x in kids), 3),
                              "all_cards": round(len(full) / n, 3), "all_median": full[n // 2] if len(full) > n / 2 else None,
                              "meals_per_day": mean(k, 0), "groups_per_day": mean(k, 1), "by_day": by_day, "cards": cards}
        print(k, {x: out["profiles"][k][x] for x in ("empty", "all_cards", "all_median")},
              {d: by_day[d - 1]["owned"] for d in (1, 3, 7, 14, 28, 42, 56, 84)})
        print("   ", {c: v["median"] for c, v in cards.items()})
    path = ROOT / "docs/game/tuning/packs.json"
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
