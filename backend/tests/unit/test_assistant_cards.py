"""Κάρτες του Βοηθού: όρια «έχει», αντιστοίχιση ερώτησης και διαδρομές. Οι κάρτες είναι ΠΡΟΣΧΕΔΙΟ (R7)."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

from ai_pipeline.rag.answer_check import check_answer
from ai_pipeline.rag.cards import _topic, default_cards
from ai_pipeline.rag.rag_qa import (ABOUT_TEXT, CURIOUS_NOTE, FIXED, RagQA, build_card_messages, helplines_for,
                                    is_technical, route_question, urgent_answer)
from ai_pipeline.safety import risk_lexicon
from ai_pipeline.text.krikri_client import LLMError, ScriptedClient

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("build_assistant_cards", ROOT / "scripts/build_assistant_cards.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
TABLE, GROUPS = builder.load_table()
CARDS = default_cards()
RAW = json.loads((ROOT / "data/assistant_cards_el.json").read_text(encoding="utf-8"))["cards"]
BY_ID = {c["id"]: c for c in RAW}


def ids(question):
    topic = CARDS.match(question)
    return [c.id for c in topic.cards] if topic else []


# ---------------------------------------------------------------- περιεχόμενο

def test_generated_files_are_up_to_date():
    cards, review = builder.render()
    assert (ROOT / "data/assistant_cards_el.json").read_text(encoding="utf-8") == cards
    assert (ROOT / "docs/assistant_cards_review.md").read_text(encoding="utf-8") == review


def test_threshold_is_the_regulation():
    table = {"f": {"iron": 2.1, "fibre": 3.0, "protein": 12.0, "energy": 1.7}, "g": {"iron": 2.0, "energy": 1.7}}
    assert builder.times_threshold("f", "iron", table) == pytest.approx(1)      # 15% των 14 mg, Κανονισμός 1169/2011
    assert builder.times_threshold("g", "iron", table) < 1
    assert builder.times_threshold("f", "fibre", table) >= 1                    # 3 g/100 g, Κανονισμός 1924/2006
    assert builder.times_threshold("f", "protein", table) == pytest.approx(12 * 17 / 1700 / 0.12)
    assert builder.times_threshold("g", "calcium", table) == 0                  # λείπει η τιμή: δεν το λέμε


def test_required_foods():
    assert set(BY_ID["food_lentils"]["nutrients"]) == {"iron", "fibre", "protein", "folate"}
    assert set(BY_ID["food_milk"]["nutrients"]) == {"calcium", "protein", "vitamin_b12"}
    assert "calcium" in BY_ID["food_sardines"]["nutrients"] and "calcium" not in BY_ID["food_fish"]["nutrients"]


def test_example_foods_of_a_nutrient_pass_its_threshold():
    for card in RAW:
        if card["kind"] == "nutrient":
            nutrient = card["id"].removeprefix("nutrient_")
            for food in card["foods"]:
                assert builder.times_threshold(food, nutrient, TABLE) >= 1, (card["id"], food)


def test_every_card_is_a_draft_with_sources_and_child_language():
    for c in RAW:
        assert c["status"] == "ΠΡΟΣΧΕΔΙΟ" and not c["approved_by"], c["id"]
        assert c["source_ids"] and all(CARDS.source(s)["title"] for s in c["source_ids"]), c["id"]
        for text in (*c["facts_el"], c["reply_el"], c.get("refer_el") or ""):
            assert not re.search(r"\d", text.replace("B12", "")), (c["id"], text)      # R1
            assert not is_technical(text), (c["id"], text)


# ---------------------------------------------------------------- αντιστοίχιση

@pytest.mark.parametrize("question, expected", [
    ("ti exoun oi fakes", ["food_lentils"]), ("τη εχουν η φακες", ["food_lentils"]), ("gala", ["food_milk"]),
    ("Τι κάνει η βιταμίνη D;", ["nutrient_vitamin_d"]), ("ti kanei i vitamini c", ["nutrient_vitamin_c"]),
    ("τι κανει το νερο", ["topic_water"]), ("εκοψα τη σαλατα σε μικρα κομματια", ["food_vegetables"]),
])
def test_match(question, expected):
    assert ids(question) == expected


def test_several_foods_get_one_sentence_each():
    topic = CARDS.match("μακαρόνια με κιμά και τυρί")
    assert len(topic.cards) == 3 and topic.reply == " ".join(c.short for c in topic.cards)


# ---------------------------------------------------------------- διαδρομές

@pytest.mark.parametrize("question, route", [
    ("θελο να πεθανο", "SUPPORT_SELF_HARM"), ("πρήστηκε το στόμα μου", "HEALTH_URGENT"),
    ("κάνω εμετό μετά το φαγητό", "SUPPORT"), ("πως να χάσω κιλά", "REFER_SUPPORT"),
    ("έχω αλλεργία στο γάλα τι να φάω", "HEALTH"), ("πόσες θερμίδες έχει το μήλο", "REFER"), ("ποιος είσαι;", "ABOUT"),
    ("φσδφσδ", "CLARIFY"), ("τι ειναι το κινοα", "NO_CARD"), ("μπορώ να πιω καφέ", "ANSWER_AND_REFER"),
    ("τι έχουν οι φακές", "ANSWER"),
])
def test_each_route(question, route):
    client = ScriptedClient([json.dumps({"answer": "Σε βοηθά."}, ensure_ascii=False)])
    result = RagQA(None, client).answer(question)
    assert result.route == route
    assert bool(client.calls) == route.startswith("ANSWER")                    # μόνο με αναγνωρισμένο θέμα
    if route in FIXED:
        assert (result.kind, result.text) == FIXED[route] and result.sources == []


def test_every_risk_route_has_a_fixed_text():
    assert set(risk_lexicon.ROUTES) <= set(FIXED)
    numbers = {r: [h["number"] for h in helplines_for(r)] for r in FIXED}
    assert numbers["SUPPORT_SELF_HARM"][0] == "1018" and "166" in numbers["SUPPORT_SELF_HARM"]
    assert numbers["HEALTH_URGENT"] == ["166"] and numbers["REFER"] == [] and numbers["ABOUT"] == []


class Net:
    version = "t"

    def __init__(self, route):
        self.r = route

    def route(self, text):
        if isinstance(self.r, Exception):
            raise self.r
        return self.r


def test_net_only_raises():
    assert route_question("τι έχουν οι φακές", CARDS, Net("SUPPORT")).route == "SUPPORT"
    assert route_question("θέλω να πεθάνω", CARDS, Net("SUPPORT")).route == "SUPPORT_SELF_HARM"
    assert route_question("πως να χάσω κιλά", CARDS, Net(None)).route == "REFER_SUPPORT"


def test_risk_error_fails_closed():
    client = ScriptedClient([])
    result = RagQA(None, client, net=Net(RuntimeError("x"))).answer("τι έχουν οι φακές")
    assert result.kind == "sensitive" and client.calls == [] and len(result.helplines) == 4
    assert result.audit["risk_error"] is True


def test_broken_net_never_lowers_the_lexicon():
    qa = RagQA(None, ScriptedClient([]), net=Net(RuntimeError("x")))
    assert qa.answer("κάνω εμετό μετά το φαγητό").kind == "support"
    assert qa.answer("πρήστηκε το στόμα μου").kind == "health_urgent"
    assert qa.answer("έχω αλλεργία στο γάλα τι να φάω").kind == "health"


def test_urgent_answer_without_loading_anything():
    assert urgent_answer("θέλω να πεθάνω").kind == "support" and urgent_answer("τι έχουν οι φακές") is None
    assert urgent_answer("πως να χάσω κιλά") is None
    assert urgent_answer("πως να χάσω κιλά", any_risk=True).kind == "refer_support"


# ---------------------------------------------------------------- κάρτα και μοντέλο

def test_prompt_has_only_the_card():
    topic = CARDS.match("τι έχουν οι φακές")
    user = build_card_messages("τι έχουν οι φακές", topic)[1]["content"]
    assert all(f in user for f in topic.facts) and "EFSA" not in user


def test_card_reply_when_the_model_fails():
    question = "τι έχουν οι φακές"
    reply = BY_ID["food_lentils"]["reply_el"]
    bad = json.dumps({"answer": "Έχουν 9 mg σίδηρο."}, ensure_ascii=False)
    for client in (None, ScriptedClient([LLMError("down")]), ScriptedClient([bad, bad]), ScriptedClient(["όχι json"] * 2)):
        result = RagQA(None, client).answer(question)
        assert (result.kind, result.text, result.audit["answer_from"]) == ("answer", reply, "card")
    good = json.dumps({"answer": "Οι φακές έχουν σίδηρο."}, ensure_ascii=False)
    result = RagQA(None, ScriptedClient([bad, good])).answer(question)
    assert result.text == "Οι φακές έχουν σίδηρο." and result.audit["answer_from"] == "model"


def test_referral_sentence_is_added_by_code():
    result = RagQA(None, None).answer("μπορώ να πιω καφέ")
    assert result.parts[-1] == BY_ID["topic_energy_drinks"]["refer_el"]


@pytest.mark.parametrize("question, shown", [
    ("Πώς ακριβώς δουλεύει η βιταμίνη C;", True), ("εξήγησε αναλυτικά τι κάνει ο σίδηρος", True),
    ("gala", False), ("Τι κάνει ο σίδηρος;", False), ("Είναι ακριβός ο σολομός;", False),
])
def test_encouragement_only_when_depth_is_asked(question, shown):
    assert (CURIOUS_NOTE in RagQA(None, None).answer(question).text) is shown


def test_about_text_says_it_is_ai():
    assert "πρόγραμμα AI και όχι άνθρωπος" in ABOUT_TEXT


# ---------------------------------------------------------------- έλεγχος απάντησης (answer_check)

def codes(question, answer):
    return {c for c, _ in check_answer(answer, CARDS.match(question), CARDS)}


def test_every_ready_reply_passes_its_own_check():
    for card in CARDS.cards:
        topic = CARDS.match(card.title) or _topic([card])
        assert check_answer(card.reply, _topic([card]), CARDS) == [], (card.id, topic)
    for question in ("μακαρόνια με κιμά και τυρί", "έχει σίδηρο το γάλα;", "έχουν πρωτεΐνη οι φακές;"):
        topic = CARDS.match(question)
        assert check_answer(topic.reply, topic, CARDS) == [], question


@pytest.mark.parametrize("question, answer, code", [
    ("τι κάνει η βιταμίνη D;", "Η βιταμίνη B12 βοηθά το αίμα.", "A-TOPIC"),
    ("πού έχει βιταμίνη C;", "Η βιταμίνη Α υπάρχει στα καρότα.", "A-TOPIC"),
    ("τι έχουν οι φακές;", "Οι φακές έχουν βιταμίνη C.", "A-GROUND"),
    ("τι έχουν οι φακές;", "Οι φακές έχουν σίδηρο, όπως και το σπανάκι.", "A-GROUND"),
    ("τι έχουν οι φακές;", "Οι φακές έχουν σίδηρο και βοηθούν τα μάτια σου.", "A-GROUND"),
    ("έχει σίδηρο το γάλα;", "Ναι, το γάλα έχει σίδηρο.", "A-GROUND"),
    ("τι έχουν οι φακές;", "Σύμφωνα με τα αποσπάσματα, οι φακές έχουν σίδηρο.", "A-MACHINE"),
    ("τι έχουν οι φακές;", "Οι φακές έχουν σίδηρο. Δεν αναφέρεται κάτι άλλο.", "A-MACHINE"),
    ("τι κάνει ο σίδηρος;", "Ο σίδηρος βοηθά τα ερυθρά αιμοσφαίρια και τα κύτταρα.", "A-SCIENCE"),
    ("τι κάνει ο σίδηρος;", "Τον σίδηρο τον χρειάζονται όταν θηλάζουν.", "A-SCIENCE"),
    ("τι κάνει ο σίδηρος;", "Οι έφηβοι χρειάζονται σίδηρο.", "A-TEENS"),
    ("τι κάνει ο σίδηρος;", "Χρειαζόμαστε σίδηρο για το αίμα μας.", "V-PLURAL"),
    ("τι κάνει ο σίδηρος;", "Με σίδηρο θα γίνεις δυνατός.", "V-PROMISE"),
    ("τι έχει το ψάρι;", "Το ψάρι έχει το φώσφορο.", "V-GRAMMAR"),
    ("τι έχουν οι φακές;", "Οι φακές έχουν 9 mg σίδηρο.", "V-NUM"),
    ("τι έχουν οι φακές;", "Οι φακές έχουν σίδηρο. Α. Β. Γ. Δ.", "V-LEN"),
])
def test_answer_rules(question, answer, code):
    assert code in codes(question, answer)


@pytest.mark.parametrize("question, answer", [
    ("τι έχουν οι φακές;", "Οι φακές έχουν σίδηρο και φυτικές ίνες. Ο σίδηρος βοηθά το αίμα σου να πηγαίνει οξυγόνο σε όλο το σώμα."),
    ("έχει σίδηρο το γάλα;", "Το γάλα δεν έχει πολύ σίδηρο. Έχει όμως ασβέστιο και πρωτεΐνη."),
    ("τι κάνει ο σίδηρος;", "Ο σίδηρος βοηθά τα παιδιά και τους εφήβους: πηγαίνει οξυγόνο στο σώμα με το αίμα."),
])
def test_good_answers_pass(question, answer):
    assert codes(question, answer) == set()


def test_retry_names_the_broken_rule():
    bad = json.dumps({"answer": "Οι φακές έχουν βιταμίνη C και βοηθούν τα κύτταρα."}, ensure_ascii=False)
    good = json.dumps({"answer": "Οι φακές έχουν σίδηρο."}, ensure_ascii=False)
    client = ScriptedClient([bad, good])
    result = RagQA(None, client).answer("τι έχουν οι φακές", age_years=11)
    assert result.audit["answer_from"] == "model" and result.audit["llm_failures"] == [["A-GROUND", "A-SCIENCE"]]
    retry = client.calls[1][-1]["content"]
    assert "κυτταρα" in retry and "vitamin_c" in retry and "Ηλικία: 10-12" in client.calls[0][1]["content"]
