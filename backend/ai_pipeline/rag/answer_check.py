"""Έλεγχος κάθε απάντησης που γράφει το μοντέλο από κάρτα, πριν τη δει το παιδί. Αποτυχία: μία νέα προσπάθεια που λέει
ποιος κανόνας έσπασε (retry_text), μετά η έτοιμη απάντηση της κάρτας. Οι κωδικοί γράφονται στο audit, το κείμενο ποτέ.

  A-SCHEMA   όχι το ζητούμενο JSON                      A-TOPIC    δεν ονομάζει το φαγητό ή το θρεπτικό που ρωτήθηκε
  A-GROUND   φαγητό, θρεπτικό ή όφελος έξω από την κάρτα A-MACHINE  μιλά για αποσπάσματα, κείμενα, δεδομένα
  A-SCIENCE  επιστημονικός όρος για ενήλικες            A-TEENS    «οι έφηβοι» χωρίς «τα παιδιά»
  V-*        κοινοί κανόνες (safety_validator.validate_open_text, text/child_language.py)
"""
import re
from typing import Optional

from ai_pipeline.presentation.lexicon import Lexicon, default_lexicon, normalize
from ai_pipeline.presentation.safety_validator import food_groups_in, validate_open_text
from ai_pipeline.text.child_language import language_failures
from ai_pipeline.text.child_text import words
from ai_pipeline.text.patterns import find

from .cards import Card, CardSet, Topic, _most_specific

ANSWER_CHECK_VERSION = "0.1"
MAX_CHARS, MAX_SENTENCES = 480, 4               # ΠΡΟΣΧΕΔΙΟ: 2 έως 4 σύντομες προτάσεις

_MACHINE = re.compile(r"(?<!\w)(?:αποσπασμα\w*|κειμεν(?:ο|α|ου|ων)|δεδομεν\w*|στοιχεια(?!\s+(?:για\s+να|που\s+χρειαζ))|πηγεσ\s+μου|"
                      r"συμφωνα\s+με\s+(?:τα|τισ|οσα)|(?:δεν\s+)?αναφερ(?:εται|ονται)|μου\s+δοθηκ\w+|καρτα\w*|json)(?!\w)")
_SCIENCE = re.compile(
    r"(?<!\w)(?:κυτταρ\w*|ιστ(?:οι|ων|ουσ|οσ|ου)|ερυθρ\w*|αιμοσφαιρ\w*|ανοσοποιητικ\w*|ανοσολογικ\w*|κορεσμ\w*|οστικ\w*|προβιταμιν\w*|"
    r"καροτενοειδ\w*|καροτεν\w*|αιμικ\w*|λευκιν\w*|αζωτ\w*|πλασμα\w*|αντισωμα\w*|θηλα[σζ]\w*|μητρικ\w*\s+γαλα\w*|αμινοξε\w*|αμινοξυ|"
    r"αντιοξειδωτικ\w*|απορροφηση\w*|νευρικο\s+συστημα)(?!\w)")
# Τι κάνει κάτι στο σώμα: κάθε έννοια της απάντησης πρέπει να υπάρχει και στην κάρτα («βοηθά τα μάτια» μόνο αν το λέει).
_EFFECTS = {
    "μάτια": r"ματια|ορασ\w*", "κόκαλα": r"κοκκ?αλ\w*|οστα|οστων", "δόντια": r"δοντι\w*", "μύες": r"μυσ|μυεσ|μυων|μυικ\w*",
    "αίμα": r"αιμα\w*", "οξυγόνο": r"οξυγονο\w*", "κοιλιά": r"κοιλια\w*|εντερ\w*|στομαχι\w*|πεψη|χωνε\w*|ευπεπτ\w*",
    "δέρμα": r"δερμα\w*", "καρδιά": r"καρδια\w*", "νεύρα": r"νευρ\w*", "μυαλό": r"μυαλο\w*|εγκεφαλ\w*|μνημη\w*|συγκεντρω\w*",
    "μαλλιά": r"μαλλια|μαλλιων|νυχια", "άμυνα": r"αμυν\w*|μικροβι\w*|ιωσ\w*|κρυωμα\w*|αρρωσ\w*|λοιμωξ\w*", "πληγές": r"πληγ\w*",
    "ενέργεια": r"ενεργεια\w*", "ανάπτυξη": r"αναπτυ\w*|μεγαλων\w*|ψηλων\w*", "κούραση": r"κουρασ\w*|κοπωσ\w*",
    "ύπνος": r"υπν\w*|νυστα\w*", "πίεση": r"πιεση\w*", "γιατρός": r"γιατρ\w*|παιδιατρ\w*|διαιτολογ\w*",
    "λιγότερο / με μέτρο": r"λιγοτερ\w*|μετρο|αποφυγ\w*|αποφευγ\w*|περιορι\w*|σπανια|σπανιοτερ\w*",
}
_EFFECT_RX = {k: re.compile(rf"(?<!\w)(?:{v})(?!\w)") for k, v in _EFFECTS.items()}
_TEENS = re.compile(r"(?<!\w)εφηβ(?!εια)\w*")
_NEGATED = re.compile(r"(?<!\w)(?:δεν|δε|ουτε|χωρισ|λιγ(?:ο|η|εσ|α))(?!\w)")

# Τι σημαίνει κάθε κωδικός, για το μοντέλο (νέα προσπάθεια). Ό,τι δεν είναι εδώ παίρνει τη γενική οδηγία.
RULES_EL = {
    "A-SCHEMA": 'Επιστρέφεις ΜΟΝΟ JSON: {"answer": "..."}.',
    "A-TOPIC": "Η πρώτη πρόταση πρέπει να ονομάζει αυτό που ρώτησε το παιδί: {topic}.",
    "A-GROUND": "Ανέφερες κάτι που δεν υπάρχει στα ΣΤΟΙΧΕΙΑ ({found}). Γράψε μόνο όσα υπάρχουν εκεί.",
    "A-MACHINE": "Μη μιλάς για κείμενα, στοιχεία ή δεδομένα. Απάντησε κατευθείαν στο παιδί.",
    "A-SCIENCE": "Έγραψες επιστημονικό όρο ({found}). Γράψε «το σώμα», «το αίμα» ή «η άμυνα του σώματος απέναντι στα μικρόβια».",
    "A-TEENS": "Γράψε «τα παιδιά και οι έφηβοι», όχι μόνο «οι έφηβοι».",
    "V-LEN": "Γράψε το πολύ τέσσερις σύντομες προτάσεις.",
    "V-NUM": "Κανένας αριθμός.", "V-NUMW": "Κανένας αριθμός, ούτε με λέξεις.", "V-UNIT": "Καμία ποσότητα ή μονάδα.",
    "V-PLURAL": "Μίλα στον ενικό, σε ένα παιδί: όχι «εμείς», όχι «εσείς» ({found}).",
    "V-GENDER": "Μη γράφεις επίθετο με γένος για το παιδί ({found}).",
    "V-PROMISE": "Μην υπόσχεσαι στο παιδί τι θα γίνει ({found}).",
    "V-JUDGE": "Κανένα φαγητό δεν είναι καλό, κακό, υγιεινό ή ανθυγιεινό.",
    "V-GRAMMAR": "Διόρθωσε το γένος: «ο φώσφορος», «η Φυσική».",
}
RETRY_DEFAULT = "Γράψε μόνο με όσα λένε τα ΣΤΟΙΧΕΙΑ, με απλές λέξεις."

# ---------------------------------------------------------------- ποια θρεπτικά και φαγητά αναφέρει ένα κείμενο

_NUTRIENTS = {
    "iron": r"σιδηρ\w*", "calcium": r"ασβεστι\w*", "fibre": r"(?:φυτικ|διαιτητικ)\w*\s+ιν\w+|ινεσ", "protein": r"πρωτειν\w*",
    "folate": r"(?:φυλλικ|φολικ)\w*", "salt": r"αλατι\w*|νατρι\w*", "caffeine": r"καφειν\w*", "sugar": r"ζαχαρ\w*|σακχαρ\w*",
    "magnesium": r"μαγνησι\w*", "phosphorus": r"φωσφορ\w*", "zinc": r"ψευδαργυρ\w*", "potassium": r"καλιο|καλιου",
    "iodine": r"ιωδι\w*", "omega": r"ωμεγα", "carbs": r"υδατανθρακ\w*", "fat": r"λιπαρ\w*(?!\s+ψαρ)(?!\w)|λιπη|λιποσ",
    "selenium": r"σεληνι\w*",
}
_NUTRIENT_RX = {k: re.compile(rf"(?<!\w)(?:{v})(?!\w)") for k, v in _NUTRIENTS.items()}
_VITAMINS = re.compile(r"(?<!\w)βιταμιν\w*((?:[\s,·]+(?:και\s+|η\s+|την?\s+)?[a-eκkαβδε]-?\d{0,2}(?!\w))*)")
_CODE = re.compile(r"(?<!\w)([a-eκkαβδε])-?(\d{0,2})(?!\w)")
_LATIN = {"α": "a", "β": "b", "δ": "d", "ε": "e", "κ": "k"}


def nutrients_in(text: str) -> set[str]:
    norm = normalize(text)
    out = {k for k, rx in _NUTRIENT_RX.items() if rx.search(norm)}
    for m in _VITAMINS.finditer(norm):
        codes = {f"vitamin_{_LATIN.get(c, c)}{n}" for c, n in _CODE.findall(re.sub(r"(?<!\w)η(?!\w)", " ", m.group(1)))}
        out |= codes or {"vitamins"}
    return out


def foods_in(text: str, cards: CardSet) -> set[str]:
    """Τα φαγητά με κάρτα που ονομάζει ένα κείμενο."""
    ws = words(text)
    hits = [(c, [s for p in c.aliases for s in find(p, ws)]) for c in cards.cards if c.kind == "food"]
    return {c.id for c in _most_specific([(c, s) for c, s in hits if s])}


def effects_in(text: str) -> set[str]:
    norm = normalize(text)
    return {k for k, rx in _EFFECT_RX.items() if rx.search(norm)}


def _card_nutrient(card: Card) -> Optional[str]:
    return "salt" if card.id == "nutrient_salt" else card.nutrient if card.kind == "nutrient" else None


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"[.!;;?…]+", text) if s.strip()]


def check_answer(answer: str, topic: Topic, cards: CardSet, lexicon: Optional[Lexicon] = None) -> list[tuple[str, str]]:
    """[(κωδικός, τι βρέθηκε)], κενό όταν η απάντηση μπορεί να φτάσει στο παιδί."""
    lex = lexicon or default_lexicon()
    fails = [(f.code, f.detail) for f in validate_open_text(answer, lex, max_chars=MAX_CHARS,
                                                            max_sentences=MAX_SENTENCES).failures]
    fails += language_failures(answer)
    norm = normalize(answer)
    for code, pattern in (("A-MACHINE", _MACHINE), ("A-SCIENCE", _SCIENCE)):
        if found := [m.group(0) for m in pattern.finditer(norm)]:
            fails.append((code, ", ".join(found)))
    if _TEENS.search(norm) and "παιδι" not in norm:
        fails.append(("A-TEENS", "έφηβοι"))

    said_n, said_f = nutrients_in(answer), foods_in(answer, cards)
    # σωστό θέμα: όλα όσα ρωτήθηκαν
    missing = [c.title for c in topic.cards if (n := _card_nutrient(c)) and n not in said_n]
    ws = words(answer)
    missing += [c.title for c in topic.cards if c.kind == "food" and not any(find(p, ws) for p in c.aliases)]
    if missing:
        fails.append(("A-TOPIC", ", ".join(missing)))
    # τεκμηρίωση: μόνο όσα γράφουν οι κάρτες
    source = " ".join([*topic.facts, topic.reply, *(c.title for c in topic.cards)])
    known_n = nutrients_in(source) | {n for c in topic.cards if (n := _card_nutrient(c))}
    if any(n.startswith("vitamin_") for n in known_n):
        known_n.add("vitamins")
    outside = sorted(said_n - known_n) + sorted(said_f - foods_in(source, cards) - {c.id for c in topic.cards})
    outside += sorted(food_groups_in(answer, lex) - food_groups_in(source, lex))
    outside += sorted(effects_in(answer) - effects_in(source))
    outside += _wrong_pairs(answer, topic, cards)
    if outside:
        fails.append(("A-GROUND", ", ".join(dict.fromkeys(outside))))
    return fails


def _wrong_pairs(answer: str, topic: Topic, cards: CardSet) -> list[str]:
    """«Το γάλα έχει σίδηρο»: και τα δύο είναι στις κάρτες, η σχέση όμως όχι. Πρόταση με ένα μόνο φαγητό της ερώτησης."""
    foods = {c.id: c for c in topic.cards if c.kind == "food"}
    out = []
    for sentence in _sentences(answer):
        named = foods_in(sentence, cards)
        if len(named) != 1 or not (food := foods.get(next(iter(named)))):
            continue
        listed = nutrients_in(" ".join([*food.facts, food.reply, food.short]))
        negated = bool(_NEGATED.search(normalize(sentence)))
        for n in nutrients_in(sentence) - {"vitamins"}:
            if (n not in listed) != negated:
                out.append(f"{food.id}+{n}")
    return out


def retry_text(fails: list[tuple[str, str]], topic: Topic) -> str:
    """Η οδηγία της νέας προσπάθειας: ποιοι κανόνες έσπασαν, με τις λέξεις που τους έσπασαν."""
    names = ", ".join(c.title for c in topic.cards)
    lines = dict.fromkeys(RULES_EL.get(code, RETRY_DEFAULT).replace("{topic}", names).replace("{found}", found)
                          for code, found in fails)
    return ("Η απάντησή σου δεν ακολούθησε τους κανόνες:\n" + "\n".join(f"- {x}" for x in lines)
            + '\nΓράψ\' την ξανά, από την αρχή. Επιστρέφεις ΜΟΝΟ JSON: {"answer": "..."}')
