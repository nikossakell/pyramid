"""Βοηθός (rag_qa): λεξικό κινδύνου πριν από το μοντέλο, κατώφλι «δεν ξέρω», σχήμα JSON, validator, πηγές."""
import json

import pytest

from ai_pipeline.rag.rag_qa import (F3_NO_INFO, CLARIFY, F5_SENSITIVE, F6_ERROR, HELPLINES, SUPPORT_TEXT, TOO_LONG_RETRY,
                                    RagQA, check_answer, classify_risk, groups_in_english, parse_output, split_answer,
                                    trim_answer, retry_instruction, NUMBERS_RETRY, FOOD_RETRY, RULES_RETRY)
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
    assert numbers == ["1018", "1056", "116111", "11525", "166"]                 # αυτοτραυματισμός: και το 1018, πρώτο
    assert [h["number"] for h in qa.answer("Δεν θέλω να μην τρώω").helplines] == ["1056", "116111", "11525", "166"]
    assert "112" not in {h["number"] for h in HELPLINES}


def test_low_similarity_is_no_info_without_model():
    c = ScriptedClient([GOOD])
    res = RagQA(FakeRetriever(similarity=0.70), c, min_similarity=0.765).answer("Γιατί να τρώω καρπούζι;")
    assert (res.kind, res.text) == ("no_info", F3_NO_INFO) and c.calls == []
    assert res.stages[-1]["stage"] == "retrieval" and res.stages[-1]["status"] == "rejected"


def test_unclear_question_asks_for_clarification_without_model():
    """Χωρίς θέμα (ούτε τρόφιμο ούτε θρεπτικό) και χωρίς πληροφορία: διευκρίνιση, όχι F3 (2026-12-17)."""
    c = ScriptedClient([GOOD])
    for q in ("Ποιος κέρδισε το ματς;", "πες μου κάτι", "τι έχει αυτό;"):
        res = RagQA(FakeRetriever(similarity=0.70), c, min_similarity=0.765).answer(q)
        assert (res.kind, res.text) == ("clarify", CLARIFY) and c.calls == [], q
        assert res.audit["query_clear"] is False and q not in json.dumps(res.audit, ensure_ascii=False)


def test_model_no_info_without_topic_is_clarify():
    c = ScriptedClient(['{"answer": "", "evidence_ids": [], "no_info": true}'])
    res = RagQA(FakeRetriever(), c).answer("τι γίνεται;")
    assert res.kind == "clarify"


def test_short_question_is_rewritten_for_retrieval_and_model():
    """«Τι έχουν οι φακές» → σαφέστερη διατύπωση· η ανάκτηση κρατά την καλύτερη από τις δύο."""
    c = ScriptedClient([GOOD])
    retriever = FakeRetriever(similarity_by_query={"Τι έχουν οι φακές": 0.74})
    res = RagQA(retriever, c, min_similarity=0.765).answer("Τι έχουν οι φακές")
    assert res.kind == "answer" and res.audit["query_rule"] == "pattern_has" and res.audit["rewritten_used"] is True
    assert "Τι θρεπτικά συστατικά έχουν οι φακές" in c.calls[0][1]["content"]


def test_greeklish_question_is_transliterated():
    c = ScriptedClient([GOOD])
    retriever = FakeRetriever(similarity_by_query={"ti exoun oi fakes": 0.60})
    res = RagQA(retriever, c, min_similarity=0.765).answer("ti exoun oi fakes")
    assert res.kind == "answer" and res.audit["greeklish"] is True
    assert "φακες" in c.calls[0][1]["content"]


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


# ---------------------------------------------------------------- πολύ μεγάλη απάντηση (2026-12-17)

S1 = "Στην εφηβεία το σώμα μεγαλώνει γρήγορα, γι' αυτό χρειάζεται περισσότερο σίδηρο."
S2 = "Το κρέας δίνει σίδηρο που το σώμα παίρνει εύκολα."
S3 = "Ο σίδηρος βοηθά το αίμα να μεταφέρει οξυγόνο σε όλο το σώμα."
S4 = "Έτσι έχεις ενέργεια για το σχολείο και το παιχνίδι."


def test_trim_keeps_whole_sentences_within_limits():
    assert trim_answer(f"{S1} {S2} {S3} {S4}", max_sentences=3) == f"{S1} {S2} {S3}"
    assert trim_answer(f"{S1} {S2}", max_chars=len(S1) + 5) == S1           # δεν χωρά η δεύτερη
    assert trim_answer("Πολύ μεγάλη πρόταση χωρίς τέλος", max_chars=10) == ""
    assert trim_answer(f"{S1} {S2} και κάτι κομμένο") == f"{S1} {S2}"       # μισή πρόταση δεν μένει


def test_split_answer_into_chat_messages():
    text = f"{S1} {S2} {S3} {S4}"
    parts = split_answer(text)
    assert parts == [f"{S1} {S2}", f"{S3} {S4}"]                             # έως 2 προτάσεις ανά μήνυμα
    assert " ".join(parts) == text                                           # τίποτα δεν χάνεται ή προστίθεται
    assert split_answer(S1) == [S1]
    assert split_answer(f"{S1} {S2}", max_chars=len(S1) + 5) == [S1, S2]     # χωριστά όταν δεν χωρούν μαζί
    long = "Το σώμα χρειάζεται σίδηρο " + "και μεγαλώνει " * 30 + "."
    assert split_answer(f"{long} {S2}", max_chars=100) == [" ".join(long.split()), S2]   # δεν κόβεται ποτέ


def test_long_answer_arrives_in_parts():
    c = ScriptedClient([reply(f"{S1} {S2} {S3} {S4}", ["E1"])])
    res = RagQA(FakeRetriever(), c).answer("Γιατί χρειάζομαι σίδηρο;")
    assert res.kind == "answer" and res.text == f"{S1} {S2} {S3} {S4}"
    assert res.parts == [f"{S1} {S2}", f"{S3} {S4}"] and res.audit["parts"] == 2 and len(c.calls) == 1


def test_too_long_answer_is_trimmed_without_second_call():
    many = " ".join([S1, S2, S3, S4] * 3)                                   # 12 προτάσεις > 8
    c = ScriptedClient([reply(many, ["E1"]), GOOD])
    res = RagQA(FakeRetriever(), c).answer("Γιατί χρειάζομαι σίδηρο;")
    assert res.kind == "answer" and len(c.calls) == 1 and res.audit["trimmed"] is True
    assert res.stages[-1]["detail"] == "V-LEN → trimmed"
    assert many.startswith(res.text) and " ".join(res.parts) == res.text and len(res.parts) > 1


def test_too_long_answer_that_cannot_be_trimmed_retries_with_feedback():
    one_long = reply("Το σώμα χρειάζεται σίδηρο " + "και μεγαλώνει " * 80 + ".", ["E1"])
    c = ScriptedClient([one_long, GOOD])
    res = RagQA(FakeRetriever(), c).answer("Γιατί χρειάζομαι σίδηρο;")
    assert res.kind == "answer" and res.audit["llm_failures"] == [["V-LEN"]]
    second = c.calls[1]
    assert second[-1] == {"role": "user", "content": TOO_LONG_RETRY} and second[-2]["role"] == "assistant"


def test_sentences_with_numbers_are_dropped_without_second_call():
    c = ScriptedClient([reply(f"Ένα κομμάτι κρέας δίνει 3 mg σίδηρο. {S1} {S2}", ["E1"]), GOOD])
    res = RagQA(FakeRetriever(), c).answer("Γιατί χρειάζομαι σίδηρο;")
    assert (res.kind, res.text) == ("answer", f"{S1} {S2}") and len(c.calls) == 1
    assert res.audit["trimmed"] is True and res.stages[-1]["detail"].endswith("→ trimmed")


def test_sentences_with_foods_outside_the_sources_are_dropped():
    # E1 μιλά για σίδηρο και κρέας· τα ψάρια δεν υπάρχουν ούτε στην ερώτηση ούτε στο απόσπασμα
    c = ScriptedClient([reply(f"{S1} Τα ψάρια έχουν κι αυτά σίδηρο. {S2}", ["E1"]), GOOD])
    res = RagQA(FakeRetriever(), c).answer("Γιατί χρειάζομαι σίδηρο;")
    assert (res.kind, res.text) == ("answer", f"{S1} {S2}") and len(c.calls) == 1


def test_salvage_never_hides_other_failures():
    # αριθμός ΚΑΙ απαγορευμένος όρος: η αφαίρεση προτάσεων δεν «σώζει» την απάντηση
    bad = reply(f"Χρειάζεσαι 10 mg σίδηρο. Κάνε δίαιτα για να πάρεις σίδηρο. {S2}", ["E1"])
    res = RagQA(FakeRetriever(), ScriptedClient([bad, bad])).answer("Γιατί χρειάζομαι σίδηρο;")
    assert res.kind == "error"
    only_numbers = reply("Χρειάζεσαι 10 mg σίδηρο.", ["E1"])                 # δεν μένει τίποτα
    res = RagQA(FakeRetriever(), ScriptedClient([only_numbers, only_numbers])).answer("Γιατί χρειάζομαι σίδηρο;")
    assert res.kind == "error"


def test_greek_vitamin_names_are_not_numbers():
    c = ScriptedClient([reply("Η βιταμίνη Β12 και τα ωμέγα-3 βοηθούν τον οργανισμό. Οι βιταμίνες Β1, Β2 και Β6 "
                              "βοηθούν το σώμα να παίρνει ενέργεια από το φαγητό.", ["E1"])])
    res = RagQA(FakeRetriever(), c).answer("Γιατί χρειάζομαι σίδηρο;")
    assert res.kind == "answer" and "Β12" in res.text and "trimmed" not in res.audit


def test_retry_tells_the_model_what_was_wrong():
    c = ScriptedClient([reply("Χρειάζεσαι 10 mg σίδηρο.", ["E1"]), GOOD])
    res = RagQA(FakeRetriever(), c).answer("Γιατί χρειάζομαι σίδηρο;")
    assert res.kind == "answer" and c.calls[1][-1] == {"role": "user", "content": NUMBERS_RETRY}
    assert retry_instruction(["V-FOOD"]) == FOOD_RETRY and retry_instruction(["V-LEN"]) == TOO_LONG_RETRY
    assert retry_instruction(["V-FORBID"]) == RULES_RETRY


# ---------------------------------------------------------------- απλή γλώσσα για παιδιά (2026-12-17)

from ai_pipeline.rag.query_understanding import understand                                   # noqa: E402
from ai_pipeline.rag.rag_qa import CURIOUS_NOTE, SIMPLE_RETRY, is_technical, sentences        # noqa: E402

TECH1 = "Η βιταμίνη B12 (cobalamin) είναι μια ουσία που μοιάζει με μεταλλικό σύμπλοκο."
TECH2 = "Έχει χημική δομή με κορρινικό δακτύλιο και κεντρικό ιόν κοβαλτίου."
TECH3 = "Οι ανάγκες διαφέρουν ανά ηλικιακές ομάδες (π.χ. παιδιά, έγκυες γυναίκες)."


@pytest.mark.parametrize("q,deep,text", [
    ("ti kanei h vitaminh b12 akribvws", True, "τι κανει η βιταμινη β12"),
    ("Τι κάνει ακριβώς η Β12;", True, "Τι κάνει η Β12;"),
    ("Εξήγησέ μου αναλυτικά τι κάνει το ασβέστιο", True, "Εξήγησέ μου τι κάνει το ασβέστιο"),
    ("Ποια είναι η χημική δομή της B12;", True, "Ποια είναι η χημική δομή της B12;"),
    ("Είναι ακριβός ο σολομός;", False, "Είναι ακριβός ο σολομός;"),            # «ακριβός» = κοστίζει
    ("Γιατί χρειάζομαι σίδηρο;", False, "Γιατί χρειάζομαι σίδηρο;"),
])
def test_deep_questions_are_detected(q, deep, text):
    u = understand(q)
    assert (u.deep, u.text) == (deep, text)


def test_tell_me_followed_by_a_question_is_that_question():
    u = understand("Εξήγησέ μου τι κάνει το ασβέστιο")
    assert u.clear and "«" not in (u.rewritten or "")                       # όχι «φαγητό «τι κάνει ασβέστιο»»


def test_abbreviations_do_not_end_a_sentence():
    assert sentences("Έχει βιταμίνες, π.χ. το πορτοκάλι. Τα όσπρια κ.λπ. έχουν ίνες.") == [
        "Έχει βιταμίνες, π.χ. το πορτοκάλι.", "Τα όσπρια κ.λπ. έχουν ίνες."]
    assert split_answer(f"{S1} Για παράδειγμα (π.χ. το κρέας) δίνει σίδηρο.") == [
        f"{S1} Για παράδειγμα (π.χ. το κρέας) δίνει σίδηρο."]


@pytest.mark.parametrize("sentence,tech", [
    (TECH1, True), (TECH2, True), (TECH3, True),
    ("Η βιταμίνη B12 βοηθά το αίμα και τα νεύρα σου.", False),
    ("Το ασβέστιο κάνει γερά τα κόκαλα και τα δόντια.", False),
    (S1, False),
])
def test_technical_sentences(sentence, tech):
    assert is_technical(sentence) is tech


def test_technical_sentences_are_dropped_and_the_child_is_encouraged():
    c = ScriptedClient([reply(f"{TECH1} {S1} {TECH2} {S2}", ["E1"])])
    res = RagQA(FakeRetriever(), c).answer("Γιατί χρειάζομαι σίδηρο;")
    assert res.kind == "answer" and len(c.calls) == 1
    assert res.parts == [f"{S1} {S2}", CURIOUS_NOTE] and res.text == f"{S1} {S2} {CURIOUS_NOTE}"
    assert res.audit["trimmed"] and res.audit["curious_note"]


def test_mostly_technical_answer_is_asked_again_in_simple_words():
    c = ScriptedClient([reply(f"{TECH1} {TECH2} {S1} {TECH3}", ["E1"]), GOOD])
    res = RagQA(FakeRetriever(), c).answer("Γιατί χρειάζομαι σίδηρο;")
    assert len(c.calls) == 2 and c.calls[1][-1] == {"role": "user", "content": SIMPLE_RETRY}
    assert res.kind == "answer" and res.text.startswith("Στην εφηβεία") and CURIOUS_NOTE not in res.parts


def test_if_the_retry_also_fails_the_simple_part_of_the_first_is_kept():
    bad = reply(f"{TECH1} {TECH2} {S1} {TECH3}", ["E1"])
    res = RagQA(FakeRetriever(), ScriptedClient([bad, "όχι json"])).answer("Γιατί χρειάζομαι σίδηρο;")
    assert res.kind == "answer" and res.parts == [S1, CURIOUS_NOTE]


def test_deep_question_gets_a_simple_answer_and_the_encouragement():
    c = ScriptedClient([GOOD])
    res = RagQA(FakeRetriever(), c).answer("Γιατί χρειάζομαι ακριβώς σίδηρο;")
    assert res.kind == "answer" and res.parts[-1] == CURIOUS_NOTE and res.audit["deep"] is True
    assert "ακριβώς" not in c.calls[0][1]["content"]                       # το μοντέλο παίρνει την ερώτηση χωρίς αυτό
