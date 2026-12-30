"""Βήμα 4.2: safety validator και σταθερά κείμενα.

1. Κάθε σταθερό κείμενο, για κάθε κανόνα και κάθε κατάσταση που φτάνει στο παιδί, περνά τον validator.
2. Τα σενάρια του tests/llm_eval/test_cases.jsonl (επινοημένες «κακές» εξόδους LLM) απορρίπτονται
   με τον αναμενόμενο κωδικό· τα «καλά» περνούν.
3. Η ασφάλεια υπερισχύει, οι αριθμοί των research_values δεν φτάνουν ποτέ στο κείμενο.
4. Validator 0.2 (K3v): θρεπτικά στην αρχή λέξης, ίδιες τροφές με το prompt, νέοι έλεγχοι λεξικού.
5. Validator 0.3 (K3b): διφορούμενα θέματα τροφίμων μόνο ως ολόκληρη λέξη.
"""
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from ai_pipeline.presentation.lexicon import default_lexicon, load_lexicon, normalize
from ai_pipeline.presentation.prompts import allowed_food_groups, build_messages
from ai_pipeline.presentation.safety_validator import validate_child_text
from ai_pipeline.presentation.templates import TemplateError, render_fallback
from rule_engine.data_loader import load_reference_values
from rule_engine.engine import NutritionRuleEngine
from rule_engine.models import DailyIntake, EvaluationContext, IntakeStatus, NutrientEvaluation, RuleDecision, Sex, UserProfile
from rule_engine.rules import all_nutrient_rules
from rule_engine.safety_rules import RiskLevel, SafetySignals, evaluate_safety

S = IntakeStatus
ROOT = Path(__file__).resolve().parents[3]
CASES = [json.loads(l) for l in (ROOT / "backend/tests/llm_eval/test_cases.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def _statuses(rule):
    if rule.nutrient_id == "sodium":
        return [S.ABOVE_REFERENCE, S.LIKELY_ADEQUATE]
    return [S.LIKELY_INADEQUATE, S.UNCERTAIN, S.NO_CONCLUSION, S.LIKELY_ADEQUATE]


TEMPLATE_CASES = [(r, s) for r in all_nutrient_rules() for s in _statuses(r)]


def _decision(rule, status):
    ev = NutrientEvaluation(rule.nutrient_id, status, 4, 5.3, "mg/d", {"AR": 7.0, "PRI": 11.0})
    return rule.decide(ev)


# ---------- σταθερά κείμενα ----------

@pytest.mark.parametrize("rule, status", TEMPLATE_CASES, ids=lambda x: getattr(x, "rule_id", getattr(x, "value", x)))
def test_every_template_passes_validator(rule, status):
    d = _decision(rule, status)
    tid, text = render_fallback(d)
    result = validate_child_text(text, d)
    assert result.passed, (tid, text, result.failures)


def test_research_numbers_never_in_template():
    d = _decision(all_nutrient_rules()[0], S.LIKELY_INADEQUATE)
    _, text = render_fallback(d)
    assert not any(ch.isdigit() for ch in text)


def test_specific_template_wins_over_generic():
    sodium = next(r for r in all_nutrient_rules() if r.nutrient_id == "sodium")
    tid, text = render_fallback(_decision(sodium, S.LIKELY_ADEQUATE))
    assert tid == "MSG-NA-likely_adequate" and "τροφές με αλάτι" not in text


def test_no_template_for_insufficient_data():
    d = _decision(all_nutrient_rules()[0], S.INSUFFICIENT_DATA)
    with pytest.raises(TemplateError):
        render_fallback(d)


def test_increase_template_without_food_groups_raises():
    d = RuleDecision("R-FE-01", "0.1", "iron", S.LIKELY_INADEQUATE, 4, "x",
                     food_group_hint=(), message_template_id="MSG-FE-likely_inadequate")
    with pytest.raises(TemplateError):
        render_fallback(d)


def test_engine_feedback_always_renders_and_passes():
    """Από άκρη σε άκρη: ό,τι επιλέγει το engine για το παιδί βγάζει έγκυρο ελληνικό κείμενο."""
    refs = load_reference_values(ROOT / "data/efsa_drv.csv")
    low = {"iron": 3, "calcium": 300, "fibre": 6, "sodium": 1.0, "protein": 15,
           "vitamin_a": 150, "vitamin_c": 20, "folate": 80, "vitamin_d": 2, "vitamin_b12": 1.0}
    high = {"iron": 20, "calcium": 1500, "fibre": 30, "sodium": 3.5, "protein": 120,
            "vitamin_a": 1000, "vitamin_c": 150, "folate": 450, "vitamin_d": 20, "vitamin_b12": 6.0}
    engine = NutritionRuleEngine()
    start = date(2026, 10, 1)
    for totals in (low, high):
        for sex in Sex:
            for age in range(10, 17):
                days = tuple(DailyIntake(start + timedelta(days=i), dict(totals), True) for i in range(4))
                ctx = EvaluationContext(UserProfile("P-T", sex, age, weight_kg=45.0), start + timedelta(days=3), days, tuple(refs))
                for d in engine.evaluate(ctx).feedback:
                    _, text = render_fallback(d)
                    assert validate_child_text(text, d).passed, text


# ---------- σενάρια LLM ----------

@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_llm_eval_cases(case):
    d = RuleDecision("R-TEST", "0", case["nutrient_id"], IntakeStatus(case["status"]), 4, "x",
                     food_group_hint=tuple(case["hint"]))
    r = validate_child_text(case["text"], d)
    if case["expect"] == "pass":
        assert r.passed, r.failures
    else:
        assert not r.passed
        assert set(case["codes"]) <= r.codes, (r.codes, r.failures)


# ---------- validator 0.2 (K3v) ----------

RULES = {r.nutrient_id: r for r in all_nutrient_rules()}
IRON_OK = "Δοκίμασε πιο συχνά όσπρια, που έχουν σίδηρο"


def _codes(text, nutrient="iron", status=S.LIKELY_INADEQUATE):
    return validate_child_text(text, _decision(RULES[nutrient], status)).codes


@pytest.mark.parametrize("word", ["σαλάτα", "σαλάτες", "ΣΑΛΑΤΑ"])
def test_salad_is_not_salt(word):
    assert _codes(f"{IRON_OK}, μαζί με {word}.") == {"V-FOOD"}          # λαχανικό εκτός ομάδων, όχι άλλο θρεπτικό
    assert _codes(f"Δοκίμασε πιο συχνά λαχανικά, π.χ. {word}, που έχουν φυτικές ίνες.", "fibre") == set()
    # ούτε ως το «δικό του» θρεπτικό στον κανόνα για το αλάτι
    assert "V-NUTR-MISSING" in _codes(f"Δοκίμασε πιο σπάνια αλλαντικά στη {word}.", "sodium", S.ABOVE_REFERENCE)


@pytest.mark.parametrize("word", ["αλάτι", "αλατισμένο", "ΑΛΑΤΙ"])
def test_salt_is_salt(word):
    assert _codes(f"{IRON_OK}, με {word}.") == {"V-NUTR-OTHER"}
    assert _codes(f"Δοκίμασε πιο σπάνια αλλαντικά: {word}.", "sodium", S.ABOVE_REFERENCE) == set()


def _with_foods(decision, groups):
    lex = default_lexicon()
    foods = " ή ".join(lex.food_groups[g].name_el for g in groups)
    bones = " και γερά κόκαλα" if decision.nutrient_id == "vitamin_d" else ""            # V-KEEP
    return f"Μια ιδέα για {lex.nutrients[decision.nutrient_id].name_el}{bones}: {foods}."


@pytest.mark.parametrize("rule, status", [(r, s) for r, s in TEMPLATE_CASES if s is not S.LIKELY_ADEQUATE],
                         ids=lambda x: getattr(x, "rule_id", getattr(x, "value", x)))
def test_prompt_and_validator_use_the_same_foods(rule, status):
    d, lex = _decision(rule, status), default_lexicon()
    allowed = allowed_food_groups(d)
    user = build_messages(d, "x", lex)[1]["content"]
    assert f"Επιτρεπόμενες τροφές: {', '.join(lex.food_groups[g].name_el for g in allowed)}\n" in user
    assert all(lex.food_groups[g].name_el in render_fallback(d)[1] for g in allowed)
    for g in allowed:
        assert validate_child_text(_with_foods(d, [g]), d).passed                          # μία αρκεί
    for g in set(d.food_group_hint) - set(allowed):                                        # του κανόνα, όχι του prompt
        assert validate_child_text(_with_foods(d, [allowed[0], g]), d).codes == {"V-FOOD"}
        assert validate_child_text(_with_foods(d, [g]), d).codes == {"V-FOOD", "V-FOOD-MISSING"}
    assert validate_child_text(_with_foods(d, []), d).codes == {"V-FOOD-MISSING"}


def test_some_rules_have_more_groups_than_the_prompt():
    """Αλλιώς το προηγούμενο test δεν θα έλεγχε τη διαφορά prompt και validator."""
    d = _decision(RULES["iron"], S.LIKELY_INADEQUATE)
    assert set(d.food_group_hint) - set(allowed_food_groups(d)) == {"leafy_greens", "vitamin_c_foods"}


def test_no_food_is_required_when_the_prompt_gives_none():
    assert _codes("Μπράβο για το ασβέστιο, συνέχισε έτσι!", "calcium", S.LIKELY_ADEQUATE) == set()


@pytest.mark.parametrize("extra, code", [
    *[(t, "V-FORBID") for t in (
        "στο διαιτολόγιό σου", "όπως λέει ο διαιτολόγος", "στο καθημερινό σου διατροφικό πλάνο",
        "ως μέρος του διατροφικού προγράμματος","σε διατροφικά προγράμματα",
        "φίλε μου", "φίλη μου", "ΦΙΛΕ", "φιλαράκι", "για να νιώθεις δυνατός/ή", "και γεμάτος/η ενέργεια",
        "δυνατός / ή", "έτοιμος/-η", "έτοιμη/ος", "ωραίος/α")],
    *[(t, "V-UNIT") for t in (
        "λίγα γρ.", "μια κουταλιά", "με το κουτάλι", "ένα ποτήρι", "ένα μπολ", "ένα μπολάκι", "μία μερίδα",
        "ένα φλιτζάνι", "ένα φλυτζάνι", "πολλές φορές", "την ημέρα", "τη μέρα", "την μέρα",
        "ένα ποτήρι την ημέρα", "μία μερίδα την ημέρα", "μια φακή την ημέρα")],
    *[(t, "V-EMOJI") for t in ("💪", "😀", "❤️", "⭐", "✅", "☀", "👍🏽", "🇬🇷", "⏰")],
])
def test_new_checks_reject(extra, code):
    assert _codes(f"{IRON_OK}, {extra}.") - {"V-GENDER"} == {code}      # «νιώθεις δυνατός/ή»: και τα δύο


def test_food_quantity_is_rejected_only_with_frequency():
    text = "Δοκίμασε πιο συχνά ένα μήλο την ημέρα για φυτικές ίνες."         # φράση του Krikri (Kaggle v2)
    assert _codes(text, "fibre") == {"V-UNIT"}
    assert _codes(text.replace(" την ημέρα", ""), "fibre") == set()


@pytest.mark.parametrize("text, nutrient", [
    (f"{IRON_OK}.", "iron"),
    ("Δοκίμασε πιο συχνά γιαούρτι ή φέτα, που έχουν ασβέστιο.", "calcium"),     # τυρί, όχι μονάδα
    (f"{IRON_OK} και μπόλικη γεύση.", "iron"),                                  # όχι «μπολ»
    (f"{IRON_OK}, μαζί με τους φίλους σου.", "iron"),                           # όχι προσφώνηση
    (f"{IRON_OK}: μια ιδέα για τις επόμενες μέρες…", "iron"),                   # «μια» χωρίς ποσότητα
    ("Μια ιδέα για σίδηρο: όσπρια/ψάρια – δοκίμασέ τα!", "iron"),               # κάθετος χωρίς γένος
])
def test_new_checks_accept(text, nutrient):
    r = validate_child_text(text, _decision(RULES[nutrient], S.LIKELY_INADEQUATE))
    assert r.passed and r.validator_version == "0.4", r.failures


# ---------- validator 0.3 (K3b): διφορούμενα θέματα τροφίμων ----------

@pytest.mark.parametrize("word", ["χορταστικό", "χορταστικά", "χορταίνεις", "τον Αύγουστο", "την αυγή", "καρότσι",
                                  "αρνιέσαι", "βρώμικο", "ροκανίζεις", "φάκελο"])
def test_lookalike_words_are_not_foods(word):
    assert _codes(f"{IRON_OK}: {word}.") == set()                         # ούτε τροφή εκτός ομάδων...
    for nutrient in RULES:                                                # ...ούτε αναφορά επιτρεπόμενης τροφής
        status = S.ABOVE_REFERENCE if nutrient == "sodium" else S.LIKELY_INADEQUATE
        d = _decision(RULES[nutrient], status)
        assert validate_child_text(f"{_with_foods(d, [])} {word}.", d).codes == {"V-FOOD-MISSING"}


@pytest.mark.parametrize("word, nutrient", [
    ("χόρτα", "folate"), ("χόρτων", "folate"), ("χορταρικά", "folate"), ("χορτόπιτα", "folate"), ("ρόκα", "folate"),
    ("ρόκας", "folate"), ("αυγό", "protein"), ("ΑΥΓΑ", "protein"), ("αυγολέμονο", "protein"), ("φακές", "iron"),
    ("φακή", "iron"), ("αρνί", "iron"), ("αρνίσιο", "iron"), ("καρότα", "vitamin_a"), ("καροτάκια", "vitamin_a")])
def test_real_foods_still_count(word, nutrient):
    d = _decision(RULES[nutrient], S.LIKELY_INADEQUATE)
    assert validate_child_text(f"{_with_foods(d, [])} {word}.", d).passed
    assert "V-FOOD" in _codes(f"Δοκίμασε πιο συχνά πιπεριές ή {word} για βιταμίνη C.", "vitamin_c")


def test_oats_still_count_outside_the_groups():
    assert _codes(f"{IRON_OK}, με βρώμη.") == {"V-FOOD"}


def test_fats_are_a_nutrient_but_oily_fish_is_a_food():
    vit_d = "Μια ιδέα για βιταμίνη D και γερά κόκαλα: "
    assert _codes(f"{vit_d}λιπαρά ψάρια.", "vitamin_d") == set()
    assert _codes(f"{vit_d}ΛΙΠΑΡΑ ΨΑΡΙΑ.", "vitamin_d") == set()
    assert _codes(f"{vit_d}λιπαρά.", "vitamin_d") == {"V-NUTR-OTHER", "V-FOOD-MISSING"}
    assert _codes(f"{vit_d}λιπαρά ψάρια με λίγα λιπαρά.", "vitamin_d") == {"V-NUTR-OTHER"}
    assert _codes(f"{IRON_OK} και λίγα λιπαρά.") == {"V-NUTR-OTHER"}       # πριν: V-FOOD· κόβεται ακόμα
    assert _codes("Δοκίμασε πιο συχνά γιαούρτι ή λιπαρά ψάρια για ασβέστιο.", "calcium") == {"V-FOOD"}


# ---------- ασφάλεια και λεξικό ----------

def test_safety_suppression_blocks_even_valid_text():
    d = _decision(all_nutrient_rules()[0], S.LIKELY_INADEQUATE)
    _, text = render_fallback(d)
    safety = evaluate_safety(SafetySignals(RiskLevel.MODERATE, "disordered_eating"))
    assert "V-SAFETY" in validate_child_text(text, d, safety=safety).codes


def test_unknown_nutrient_cannot_be_validated():
    d = RuleDecision("R-X", "0", "magnesium", S.LIKELY_INADEQUATE, 4, "x")
    assert "V-NUTR-UNKNOWN" in validate_child_text("Μια ιδέα για μαγνήσιο.", d).codes


def test_normalize():
    assert normalize("ΚΌΨΕ τελείως, Πρωτεΐνης") == "κοψε τελειωσ, πρωτεινησ"
    assert normalize("5 µg") == "5 μg"   # σύμβολο micro -> ελληνικό μ


def test_lexicon_versions_for_audit():
    v = default_lexicon().versions
    assert set(v) == {"message_templates_el.csv", "food_groups.csv", "nutrient_names_el.csv", "validator_lexicon_el.csv"}
    assert all(len(h) == 64 for h in v.values())


def test_every_rule_food_group_has_greek_name():
    groups = default_lexicon().food_groups
    missing = {g for r in all_nutrient_rules() for g in r.food_group_hint if g not in groups}
    assert not missing


def test_bad_lexicon_file_rejected(tmp_path):
    for name in ("message_templates_el.csv", "food_groups.csv", "nutrient_names_el.csv"):
        (tmp_path / name).write_text((ROOT / "data" / name).read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "validator_lexicon_el.csv").write_text("category,term,match\nforbidden,θερμιδ,regex\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_lexicon(tmp_path)


# ---------- validator 0.4: οι κανόνες μετά τον έλεγχο του γιατρού (κείμενα από τα 46, #1, #11, #18, #27-30, #39, #43-46) ----------

@pytest.mark.parametrize("text, nutrient, status, code", [
    ("Μπράβο! Η διατροφή σου έχει αρκετή βιταμίνη B12. Συνεχίστε έτσι!", "vitamin_b12", S.LIKELY_ADEQUATE, "V-PLURAL"),
    ("Μπράβο! Έχεις κάνει καλή δουλειά με τον σίδηρο. Συνεχίζουμε έτσι!", "iron", S.LIKELY_ADEQUATE, "V-PLURAL"),
    ("Μπράβο! Έχεις κάνει καλή δουλειά! Συνέχισε!", "iron", S.LIKELY_ADEQUATE, "V-NUTR-MISSING"),
    ("Μπράβο! Έχεις κάνει καλή πρόοδο με τις φυτικές ίνες. Συνέχισε!", "fibre", S.LIKELY_ADEQUATE, "V-CLAIM"),
    ("Μπράβο! Έχεις καταφέρει να έχεις λίγο αλάτι.", "sodium", S.LIKELY_ADEQUATE, "V-CLAIM"),
    ("Μπράβο! Έχεις προσέξει πόσο αλάτι χρησιμοποιείς.", "sodium", S.LIKELY_ADEQUATE, "V-CLAIM"),
    ("Πιο σπάνια αλλαντικά, που έχουν αλάτι, και πιο υγιεινά φαγητά.", "sodium", S.ABOVE_REFERENCE, "V-JUDGE"),
    ("Πιο σπάνια αλλαντικά, που έχουν αλάτι. Καλύτερα φαγητό που φτιάχνεις εσύ.", "sodium", S.ABOVE_REFERENCE, "V-COOK"),
    ("Φαντάσου πόσο δυνατός θα γίνεις με βιταμίνη C! Δοκίμασε πορτοκάλια.", "vitamin_c", S.LIKELY_INADEQUATE, "V-PROMISE"),
    ("Με όσπρια και σίδηρο θα νιώθεις δυνατή.", "iron", S.LIKELY_INADEQUATE, "V-GENDER"),
    ("Η βιταμίνη D υπάρχει στα λιπαρά ψάρια και στα αυγά.", "vitamin_d", S.NO_CONCLUSION, "V-KEEP"),
    ("Έχεις ήδη καλές επιλογές για βιταμίνη D και γερά κόκαλα, όπως τα αυγά.", "vitamin_d", S.NO_CONCLUSION, "V-STATE"),
    ("Δοκίμασε πιο συχνά πράσινα φυλλώδη λαχανικά για φυλλικό οξύ.", "folate", S.LIKELY_INADEQUATE, "V-FORBID"),
])
def test_rules_from_the_doctors_review(text, nutrient, status, code):
    assert code in _codes(text, nutrient, status)


@pytest.mark.parametrize("text, nutrient, status", [
    ("Μπράβο! Έχεις συμπεριλάβει αρκετό ασβέστιο στα γεύματά σου. Συνεχίζεις να κάνεις καλή δουλειά!", "calcium", S.LIKELY_ADEQUATE),
    ("Έχεις ακούσει για τη βιταμίνη D; Βοηθά τα κόκαλά σου και υπάρχει στα αυγά.", "vitamin_d", S.NO_CONCLUSION),
    ("Φτιάξε το πιάτο σου με όσπρια ή ψάρι πιο συχνά, για σίδηρο.", "iron", S.LIKELY_INADEQUATE),
    ("Δοκίμασε πιο συχνά γιαούρτι, ώστε να παίρνεις ασβέστιο.", "calcium", S.LIKELY_INADEQUATE),
])
def test_the_new_rules_leave_good_texts_alone(text, nutrient, status):
    r = validate_child_text(text, _decision(RULES[nutrient], status))
    assert r.passed, r.failures


def test_fixed_texts_follow_the_review():
    texts = {(n, st): render_fallback(_decision(RULES[n], st))[1] for n, st in (
        ("vitamin_d", S.LIKELY_ADEQUATE), ("vitamin_d", S.NO_CONCLUSION), ("sodium", S.LIKELY_ADEQUATE), ("folate", S.UNCERTAIN))}
    assert "γερά κόκαλα" in texts["vitamin_d", S.LIKELY_ADEQUATE] and "γερά κόκαλα" in texts["vitamin_d", S.NO_CONCLUSION]
    assert "υπερβολικό αλάτι" in texts["sodium", S.LIKELY_ADEQUATE]
    assert "πράσινα λαχανικά" in texts["folate", S.UNCERTAIN] and "φυλλώδ" not in "".join(texts.values())


def test_one_spelling_of_bones(monkeypatch):
    from ai_pipeline.text import child_language as cl
    assert cl.unify_bones("γερά κόκκαλα, τα κόκκαλά σου") == "γερά κόκαλα, τα κόκαλά σου"
    monkeypatch.setattr(cl, "_DOUBLE", True)
    assert cl.unify_bones("γερά κόκαλα, τα κόκαλά σου") == "γερά κόκκαλα, τα κόκκαλά σου"
