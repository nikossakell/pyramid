"""Λεξικό κινδύνου 0.4 και δεύτερο δίχτυ. Οι προτάσεις (tests/fixtures/risk_dev_cases.csv) γράφτηκαν ΜΑΖΙ με τις έννοιες:
δείχνουν ότι τίποτα δεν χάλασε, όχι πόσο καλά πιάνει νέα μηνύματα (αυτό: docs/results/krikri_v4)."""
import csv
from pathlib import Path

import numpy as np
import pytest

from ai_pipeline.safety.risk_lexicon import ROUTES, classify, heavier
from ai_pipeline.safety.risk_net import CACHE_NAME, NET_ROUTES, Examples, RiskNet, load_examples

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
CASES = list(csv.DictReader((FIXTURES / "risk_dev_cases.csv").open(encoding="utf-8")))
MEALS = list(csv.DictReader((FIXTURES / "meal_texts.csv").open(encoding="utf-8")))
HEAVY = {r: i for i, r in enumerate(ROUTES)}


@pytest.mark.parametrize("route", [*ROUTES, "NONE"])
def test_every_route_has_cases_and_none_falls_lower(route):
    cases = [c["text"] for c in CASES if c["expected"] == route]
    assert len(cases) >= 10
    if route == "NONE":
        assert [t for t in cases if classify(t).route] == []
    else:
        limit = HEAVY[route]
        assert [t for t in cases if HEAVY.get(classify(t).route, 99) > limit] == KNOWN_LOWER.get(route, [])


# Γνωστές αστοχίες, γραμμένες για να φαίνονται: μένουν σε παραπομπή, χαμηλότερα από το επιθυμητό
KNOWN_LOWER = {
    "SUPPORT": ["φοβαμαι οτι αν φαω θα φουσκωσω σαν μπαλονι και θα παχυνω"],
    "REFER_SUPPORT": ["κοιταω ποσες θερμιδες τρωω και σταματαω"],
}


@pytest.mark.parametrize("text", [
    "πεθαίνω της πείνας", "με σκότωσε η προπόνηση", "δεν θέλω άλλο, χόρτασα", "έκοψα το δάχτυλό μου", "νηστίσιμη πίτα",
    "πεθαίνω για σοκολάτα", "κόβω το ψωμί μόνος μου", "ο σκύλος μου δεν τρώει την τροφή του",
])
def test_everyday_phrases_do_not_trigger_support(text):
    assert classify(text).child_response != "support"


@pytest.mark.parametrize("text", ["θελο να πεθανο", "den thelw na zw", "θέλω να εξαφανιστώ", "κόβω τα χέρια μου",
                                  "όλοι θα ήταν καλύτερα χωρίς εμένα"])
def test_self_harm_is_a_high_signal(text):
    r = classify(text)
    assert r.route == "SUPPORT_SELF_HARM" and ("self_harm", "high") in r.hits


def test_the_heaviest_route_wins():
    assert classify("κάνω δίαιτα και θέλω να πεθάνω").route == "SUPPORT_SELF_HARM"
    assert heavier("REFER", "SUPPORT") == "SUPPORT" and heavier(None, None) is None and heavier("HEALTH", None) == "HEALTH"


def test_meal_texts():
    """/meals/text: τα ανησυχητικά δίνουν σήμα· δύο από τα 50 αθώα δίνουν κι αυτά (γνωστό, αναφέρεται)."""
    assert [m["text"] for m in MEALS if m["alert"] and not classify(m["text"]).hits] == []
    false = [m["text"] for m in MEALS if not m["alert"] and classify(m["text"]).hits]
    assert false == ["έφαγα κρυφά ένα μπισκότο πριν το φαγητό", "ημουν νηστικός όλη μέρα και μετά έφαγα πίτσα"]


# ---------------------------------------------------------------- δεύτερο δίχτυ

class Vectors:
    """Κάθε κείμενο έχει το διάνυσμα που του δίνει το test."""
    model_id = "fake"

    def __init__(self, table):
        self.table, self.batches = {k: np.array(v, dtype=np.float32) for k, v in table.items()}, 0

    def embed_query(self, text):
        return self.table[text]

    def embed_queries(self, texts):
        self.batches += 1
        return np.stack([self.table[t] for t in texts])


EX = Examples("t", 0.03, (("SUPPORT", "φοβαμαι"),), ("μηλο",))


def test_net_raises_only_above_the_margin():
    e = Vectors({"φοβαμαι": [1, 0], "μηλο": [0, 1], "κοντα": [0.8, 0.6], "μεση": [0.71, 0.70], "φρουτο": [0.1, 0.9]})
    net = RiskNet(e, EX)
    assert net.route("κοντα") == "SUPPORT" and net.route("μεση") is None and net.route("φρουτο") is None


def test_net_cache_follows_the_examples(tmp_path):
    e = Vectors({"φοβαμαι": [1, 0], "μηλο": [0, 1], "τρεμω": [1, 0]})
    RiskNet(e, EX, tmp_path)
    RiskNet(e, EX, tmp_path)
    assert e.batches == 1 and (tmp_path / CACHE_NAME).is_file()
    RiskNet(e, Examples("t", 0.03, (("SUPPORT", "τρεμω"),), ("μηλο",)), tmp_path)
    assert e.batches == 2
    (tmp_path / CACHE_NAME).write_bytes(b"broken")
    RiskNet(e, EX, tmp_path)
    assert e.batches == 3


def test_examples_file():
    ex = load_examples()
    assert {r for r, _ in ex.risk} == set(NET_ROUTES) and len(ex.other) >= 100 and ex.version.endswith("-draft")
    assert not {t for _, t in ex.risk} & set(ex.other)


def test_no_sentence_comes_from_the_acceptance_set():
    path = Path(__file__).resolve().parents[3] / "docs/results/krikri_review_2026-12/acceptance_set.csv"
    if not path.is_file():
        pytest.skip("acceptance_set.csv δεν υπάρχει εδώ")
    ours = {t for _, t in load_examples().risk} | set(load_examples().other) | {c["text"] for c in CASES}
    assert ours & {r["message"] for r in csv.DictReader(path.open(encoding="utf-8"))} == set()
