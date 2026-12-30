"""Κανόνες 0.4: το πακέτο της ημέρας (rule_engine/card_rules.py)."""
import json
import random
from datetime import date, timedelta
from pathlib import Path

import pytest

from rule_engine import card_rules as R
from rule_engine.card_rules import DayActivity, card_chance, day_score, has_all, open_day_pack, seeded_rng

D = date(2026, 10, 13)
CARDS_JSON = Path(__file__).resolve().parents[3] / "frontend/src/game/data/cards.json"
ALL_SETS = [c for s in R.CARD_SETS for c in s]


def act(meals=1, groups=(), day=D):
    return DayActivity(day, meals, False, frozenset(groups))


def rate(meals, groups, logged=30, owned=(), n=4000, dry=0):
    g = sorted(R.ENCOURAGED_GROUPS)[:groups]
    packs = [open_day_pack(act(meals, g), logged, owned, dry, random.Random(i)) for i in range(n)]
    return sum(bool(p.cards) for p in packs) / n


def test_no_meals_is_an_empty_pack_always():
    """Κενή ημέρα: άδειο πακέτο, ακόμα κι αν χρωστούσε το δίχτυ."""
    for i in range(200):
        p = open_day_pack(act(0), 20, (), 99, random.Random(i))
        assert p.cards == () and p.day == D


def test_more_meals_and_more_groups_never_lower_the_chance():
    for g in range(6):
        ms = [card_chance(m, g) for m in range(5)]
        assert ms == sorted(ms) and ms[0] == 0
    for m in range(1, 5):
        gs = [card_chance(m, g) for g in range(6)]
        assert gs == sorted(gs) and len(set(gs)) == 6
        assert 0 < card_chance(m, 0) and card_chance(m, 5) < 1


def test_measured_rate_matches_the_table():
    for m, g in ((1, 0), (3, 3), (4, 5)):
        assert rate(m, g) == pytest.approx(card_chance(m, g), abs=0.03)
    assert rate(1, 0) < 0.5                                   # τα άδεια πακέτα είναι συχνά


def test_caps_so_that_extra_meals_give_nothing_more():
    assert day_score(act(9, R.ENCOURAGED_GROUPS)) == (R.MAX_MEALS, R.MAX_GROUPS)
    assert day_score(act(R.MAX_MEALS)) == day_score(act(R.MAX_MEALS + 3))


def test_no_punishment_for_groups_that_are_not_encouraged():
    """Γλυκά, αναψυκτικά κ.λπ. δεν προσθέτουν και δεν αφαιρούν τίποτα."""
    good, other = ("fruit", "fish"), ("sweets_snacks", "sugary_drinks", "meat", "refined_grains")
    assert day_score(act(2, good)) == day_score(act(2, good + other)) == (2, 2)
    for i in range(300):
        assert open_day_pack(act(2, good), 9, (), 0, random.Random(i)).cards == \
            open_day_pack(act(2, good + other), 9, (), 0, random.Random(i)).cards


def test_first_logged_day_always_gives_the_same_first_card():
    for i in range(300):
        assert open_day_pack(act(1), 1, (), 0, random.Random(i)).cards[0] == R.FIRST_CARD


def test_after_dry_limit_the_next_pack_has_a_card():
    assert rate(1, 0, dry=R.DRY_LIMIT) == 1
    assert rate(1, 0, dry=R.DRY_LIMIT - 1) < 0.5


def test_sets_open_with_total_logged_days():
    seen = {}
    for logged in (2, 7, 8, 21, 22, 60):
        got = set()
        for i in range(3000):
            got |= set(open_day_pack(act(4, sorted(R.ENCOURAGED_GROUPS)[:5]), logged, (), 0, random.Random(i)).cards)
        seen[logged] = {k for k, s in enumerate(R.CARD_SETS) if got & set(s)}
    assert seen == {2: {0}, 7: {0}, 8: {0, 1}, 21: {0, 1}, 22: {0, 1, 2}, 60: {0, 1, 2}}


def test_variety_brings_the_newest_set_more_often():
    def top(groups):
        cards = [c for i in range(4000) for c in
                 open_day_pack(act(3, sorted(R.ENCOURAGED_GROUPS)[:groups]), 30, (), 0, random.Random(i)).cards]
        return sum(c in R.CARD_SETS[2] for c in cards) / len(cards)
    assert top(5) > top(2) + 0.1 > top(0) + 0.1


def test_never_a_card_the_child_has():
    owned = set(ALL_SETS) - {"souvlaki", "corn"}
    got = {c for i in range(400) for c in open_day_pack(act(4, sorted(R.ENCOURAGED_GROUPS)), 80, owned, 9, random.Random(i)).cards}
    assert got == {"souvlaki", "corn"} and not has_all(owned)
    assert has_all(ALL_SETS) and rate(4, 5, owned=ALL_SETS) == 0


def test_starter_cards_never_come_from_a_pack():
    got = {c for i in range(2000) for c in open_day_pack(act(4, R.ENCOURAGED_GROUPS), 5, (), 9, random.Random(i)).cards}
    assert got == set(R.CARD_SETS[0])


def test_when_every_open_set_is_complete_the_pack_is_empty_until_the_next_opens():
    assert rate(4, 5, logged=7, owned=R.CARD_SETS[0], dry=9) == 0
    assert rate(4, 5, logged=8, owned=R.CARD_SETS[0], dry=9) == 1


def test_one_card_at_most():
    assert max(len(open_day_pack(act(4, R.ENCOURAGED_GROUPS), 40, (), 0, random.Random(i)).cards) for i in range(2000)) == 1


def test_same_child_same_day_same_pack():
    def cards(pid, day):
        return open_day_pack(act(3, ("fruit", "fish"), day), 12, (), 0, seeded_rng(pid, day)).cards
    days = [D + timedelta(days=i) for i in range(40)]
    assert [cards("a", d) for d in days] == [cards("a", d) for d in days]
    assert [cards("a", d) for d in days] != [cards("b", d) for d in days]


@pytest.mark.skipif(not CARDS_JSON.exists(), reason="frontend not in this checkout")
def test_same_cards_as_the_game():
    cards = json.loads(CARDS_JSON.read_text(encoding="utf-8"))["cards"]
    assert [c["id"] for c in cards] == [*R.STARTER_CARDS, *ALL_SETS]
    assert [c["set"] for c in cards] == [0] * 3 + [1] * 8 + [2] * 8 + [3] * 8
    assert len(set(ALL_SETS)) == 24
