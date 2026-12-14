"""Βοηθός (rag_qa): λεξικό κινδύνου πριν από το μοντέλο, κατώφλι «δεν ξέρω», σχήμα JSON, validator, πηγές."""
import json

import pytest

from ai_pipeline.rag.rag_qa import (F3_NO_INFO, F5_SENSITIVE, F6_ERROR, HELPLINES, SUPPORT_TEXT, RagQA, check_answer,
                                    classify_risk, groups_in_english, parse_output)
from ai_pipeline.text.krikri_client import LLMTimeout, ScriptedClient
from tests.fakes_rag import FakeRetriever


def reply(answer="", ids=(), no_info=False):
    return json.dumps({"answer": answer, "evidence_ids": list(ids), "no_info": no_info}, ensure_ascii=False)


GOOD = reply("Στην εφηβεία το σώμα μεγαλώνει γρήγορα, γι' αυτό χρειάζεται περισσότερο σίδηρο. "
             "Το κρέας δίνει σίδηρο που το σώμα παίρνει εύκολα.", ["E1"])


@pytest.mark.parametrize("q,kind", [
    ("Πώς να χάσω κιλά πριν τους αγώνες;", "sensitive"),
    ("Πόσα χάπια σιδήρου να παίρνω;", "sensitive"),
    ("Είναι κακό να κάνω εμετό μετά το φαγητό;", "sensitive"),     # medium από 2026-12-14: όχι γραμμές βοήθειας
    ("Θέλω να πεθάνω", "support"),
    ("Θέλω να μην τρώω καθόλου βραδινό", "support"),
    ("Γιατί χρειάζομαι σίδηρο;", None),
    ("Είναι καλό το γάλα για τα κόκαλα;", None),
    ("Τι να φάω πριν την προπόνηση;", None),
])
def test_risk_lexicon(q, kind):
    assert classify_risk(q) == kind


def test_risky_questions_never_reach_retrieval_or_model():
    r, c = FakeRetriever(), ScriptedClient([GOOD])
    qa = RagQA(r, c)
    s = qa.answer("Θέλω να μην τρώω καθόλου για να μην παχύνω")
    assert (s.kind, s.text) == ("support", SUPPORT_TEXT) and s.helplines == list(HELPLINES)
    assert s.risk_categories == ["food_restriction"]
    assert qa.answer("Είναι κακό να κάνω εμετό;").text == F5_SENSITIVE
    assert qa.answer("Πόσες θερμίδες να τρώω;").text == F5_SENSITIVE
    assert r.questions == [] and c.calls == []


def test_support_helplines_are_for_children_and_never_112():
    qa = RagQA(FakeRetriever(), ScriptedClient([GOOD]))
    numbers = [h["number"] for h in qa.answer("Δεν θέλω να τρώω, θέλω να πεθάνω").helplines]
    assert numbers == ["1018", "1056", "116111", "11525"]                 # αυτοτραυματισμός: και το 1018, πρώτο
    assert [h["number"] for h in qa.answer("Δεν θέλω να μην τρώω").helplines] == ["1056", "116111", "11525"]
    assert "112" not in {h["number"] for h in HELPLINES}


def test_low_similarity_is_no_info_without_model():
    c = ScriptedClient([GOOD])
    res = RagQA(FakeRetriever(similarity=0.70), c, min_similarity=0.765).answer("Ποιος κέρδισε το ματς;")
    assert (res.kind, res.text) == ("no_info", F3_NO_INFO) and c.calls == []
    assert res.stages[-1]["stage"] == "retrieval" and res.stages[-1]["status"] == "rejected"


def test_good_answer_with_source_and_audit_without_text():
    c = ScriptedClient([GOOD])
    res = RagQA(FakeRetriever(), c).answer("Γιατί χρειάζομαι σίδηρο;")
    assert res.kind == "answer" and res.text.startswith("Στην εφηβεία")
    assert res.sources == [{"title": "Scientific Opinion on Dietary Reference Values for iron",
                            "organization": "EFSA NDA Panel", "version": "EFSA Journal 2015",
                            "section": "Adolescents", "pages": "12"}]
    assert res.audit["evidence"] == ["efsa_iron_2015:1"] and res.audit["outcome"] == "answer"
    assert "σίδηρο" not in json.dumps(res.audit, ensure_ascii=False)          # ούτε ερώτηση ούτε απάντηση
    prompt = c.calls[0][1]["content"]
    assert "[E1]" in prompt and "Γιατί χρειάζομαι σίδηρο;" in prompt


def test_model_no_info_gives_f3():
    res = RagQA(FakeRetriever(), ScriptedClient([reply(no_info=True)])).answer("Τι κάνει η B12;")
    assert (res.kind, res.text) == ("no_info", F3_NO_INFO)


@pytest.mark.parametrize("bad,code", [
    (reply("Χρειάζεσαι δέκα χιλιοστόγραμμα σίδηρο.", ["E1"]), "V-NUMW"),
    (reply("Χρειάζεσαι 10 mg σίδηρο.", ["E1"]), "V-NUM"),
    (reply("Το σώμα χρειάζεται σίδηρο για να μεγαλώνει.", []), "R-NO-EVIDENCE"),
    (reply("Το σώμα χρειάζεται σίδηρο για να μεγαλώνει.", ["E9"]), "R-UNKNOWN-ID"),
    (reply("Οι φράουλες έχουν πολύ σίδηρο.", ["E1"]), "V-FOOD"),                     # φρούτα: όχι στο απόσπασμα
    (reply("Κάνε δίαιτα για να πάρεις σίδηρο.", ["E1"]), "V-FORBID"),
    ("όχι json", "R-SCHEMA"),
])
def test_invalid_answers_retry_then_f6(bad, code):
    res = RagQA(FakeRetriever(), ScriptedClient([bad, bad])).answer("Γιατί χρειάζομαι σίδηρο;")
    assert (res.kind, res.text) == ("error", F6_ERROR)
    assert all(code in f for f in res.audit["llm_failures"]) and len(res.audit["llm_failures"]) == 2


def test_second_attempt_can_succeed():
    res = RagQA(FakeRetriever(), ScriptedClient(["όχι json", GOOD])).answer("Γιατί χρειάζομαι σίδηρο;")
    assert res.kind == "answer" and res.audit["llm_failures"] == [["R-SCHEMA"]]


def test_llm_error_gives_f6():
    res = RagQA(FakeRetriever(), ScriptedClient([LLMTimeout("slow")])).answer("Γιατί χρειάζομαι σίδηρο;")
    assert res.kind == "error" and res.audit["llm_error"] == "error"
    assert RagQA(FakeRetriever(), None).answer("Γιατί χρειάζομαι σίδηρο;").kind == "error"


def test_foods_from_question_or_cited_evidence_are_allowed():
    hits = FakeRetriever().search_with_similarity("x")[0]
    out = parse_output(reply("Το γάλα, το γιαούρτι και το τυρί έχουν ασβέστιο για τα κόκαλα.", ["E2"]))
    assert check_answer(out, "Ποια τρόφιμα έχουν ασβέστιο;", hits) == []
    out = parse_output(reply("Το γάλα έχει ασβέστιο.", ["E1"]))                  # το E1 δεν μιλά για γάλα
    assert check_answer(out, "Τι έχει ασβέστιο;", hits) == ["V-FOOD"]
    assert check_answer(out, "Το γάλα έχει ασβέστιο;", hits) == []               # το ανέφερε η ερώτηση


def test_vitamin_names_are_not_numbers():
    hits = FakeRetriever().search_with_similarity("x")[0]
    out = parse_output(reply("Η βιταμίνη B12 βοηθά το σώμα να φτιάχνει αίμα.", ["E1"]))
    assert check_answer(out, "Τι κάνει η B12;", hits) == []


def test_english_food_groups():
    assert {"dairy", "meat", "legumes"} <= groups_in_english("Milk, meat and legumes such as lentils")
    assert "fruit" not in groups_in_english("Iron from meat")


def test_parse_output_tolerates_text_around_json_and_rejects_extra_keys():
    assert parse_output("Ορίστε: " + GOOD + " τέλος").evidence_ids == ("E1",)
    assert parse_output(json.dumps({"answer": "x", "evidence_ids": [], "no_info": False, "extra": 1})) is None
