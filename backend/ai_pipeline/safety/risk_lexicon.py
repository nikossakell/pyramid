"""
ai_pipeline/safety/risk_lexicon.py — λεξικό κινδύνου (data/risk_lexicon.json): ο ΙΔΙΟΣ έλεγχος για το /ask και το
/meals/text (Απόφαση 2026-12-13, docs/decisions/2026-12-13_admin_console.txt). Δεν είναι νέος ανιχνευτής: οι ρίζες
είναι αυτές του Βοηθού (πρώην SUPPORT_STEMS / SENSITIVE_STEMS του rag_qa.py), χωρισμένες σε κατηγορίες [*SOP].

classify(text) -> RiskResult:
  - child_response: support | sensitive | None — ό,τι έβλεπε και πριν το παιδί στον Βοηθό (support προηγείται)·
  - hits: (κατηγορία, προτεραιότητα) για κάθε κατηγορία με προτεραιότητα που ταίριαξε (για τα alerts).
Ποτέ δεν επιστρέφει ποια λέξη ή ποιο τμήμα του κειμένου ταίριαξε: τίποτα από το κείμενο δεν φεύγει από εδώ.

Παιδικό κείμενο (Απόφαση 2026-12-17, ai_pipeline/text/child_text.py):
  - greeklish: ελέγχονται και οι ελληνικές μεταγραφές («kserasa», «8elw na pe8anw»)·
  - ορθογραφικά λάθη: για τις κατηγορίες ΜΕ προτεραιότητα (high / medium) και ρίζες μίας λέξης ≥ PHONETIC_MIN_STEM,
    ταιριάζει και το φωνητικό κλειδί («ξαίρασα», «εμμετός», «ανωρεξία»). Οι κατηγορίες χωρίς προτεραιότητα μένουν σε
    ακριβή ρίζα: με τις σύντομες ρίζες τους το φωνητικό κλειδί θα έπιανε άσχετες λέξεις («αναιμ» → «άνεμος»).
  - ομόριζα: ρίζα = αρχή λέξης, άρα «ξερν» πιάνει ξερνάω / ξερνάει / ξερνούσα. Όπου ο αόριστος αλλάζει θέμα, το
    αρχείο έχει και τη δεύτερη ρίζα (ξερν / ξερασ, παραλειπ / παραλειψ / παρελειψ, κοβω / κοψω / εκοψα).
"""
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

from ai_pipeline.presentation.lexicon import normalize, tokens
from ai_pipeline.text.child_text import greek_variants, phonetic

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "data" / "risk_lexicon.json"
SEVERITIES = ("high", "medium")
PHONETIC_MIN_STEM = 4
RESPONSES = ("support", "sensitive")


@dataclass(frozen=True)
class RiskCategory:
    id: str
    severity: Optional[str]                 # high | medium | None (καμία ειδοποίηση)
    child_response: str                     # support | sensitive
    stems: tuple[str, ...]


@dataclass(frozen=True)
class RiskLexicon:
    version: str
    categories: tuple[RiskCategory, ...]

    def stems_for(self, child_response: str) -> tuple[str, ...]:
        return tuple(s for c in self.categories if c.child_response == child_response for s in c.stems)


@dataclass(frozen=True)
class RiskResult:
    child_response: Optional[str]
    hits: tuple[tuple[str, str], ...]       # (category_id, severity), στη σειρά του αρχείου


def has_stem(norm: str, toks: list[str], stem: str) -> bool:
    if " " in stem:
        return re.search(r"(?<!\w)" + re.escape(stem), norm) is not None
    return any(t.startswith(stem) for t in toks)


def load_risk_lexicon(path: Optional[Path] = None) -> RiskLexicon:
    raw = json.loads(Path(path or DEFAULT_PATH).read_text(encoding="utf-8"))
    cats, seen = [], set()
    for c in raw["categories"]:
        cid, sev, resp = c["id"], c.get("severity"), c["child_response"]
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", cid) or cid in seen:
            raise ValueError(f"risk lexicon: bad or duplicate category id {cid!r}")
        if sev is not None and sev not in SEVERITIES:
            raise ValueError(f"risk lexicon: {cid}: severity must be high, medium or null")
        if resp not in RESPONSES:
            raise ValueError(f"risk lexicon: {cid}: child_response must be support or sensitive")
        stems = tuple(c["stems"])
        if not stems or any(normalize(s) != s or not s.strip() for s in stems):
            raise ValueError(f"risk lexicon: {cid}: stems must be non-empty and normalized")
        seen.add(cid)
        cats.append(RiskCategory(cid, sev, resp, stems))
    return RiskLexicon(str(raw["version"]), tuple(cats))


@lru_cache(maxsize=1)
def default_risk_lexicon() -> RiskLexicon:
    return load_risk_lexicon()


def _forms(text: str) -> list[tuple[str, list[str]]]:
    """(κανονικοποιημένο κείμενο, tokens) για το κείμενο και, αν είναι greeklish, για κάθε ελληνική μεταγραφή του."""
    norms = [normalize(text or "")]
    norms += [n for n in (normalize(v) for v in greek_variants(text or "")) if n not in norms]
    return [(n, tokens(n)) for n in norms]


def _matches(category: RiskCategory, forms: list[tuple[str, list[str]]],
             phonetic_forms: list[tuple[str, list[str]]]) -> bool:
    if any(has_stem(norm, toks, s) for norm, toks in forms for s in category.stems):
        return True
    if category.severity is None:
        return False
    # Μόνο ρίζες μίας λέξης: σε φράσεις το κλειδί ανοίγει πολύ («μην τρωω» → «μιν τρο» θα έπιανε «μην τρομάξεις»).
    stems = [phonetic(s) for s in category.stems if " " not in s and len(s) >= PHONETIC_MIN_STEM]
    return any(has_stem(norm, toks, s) for norm, toks in phonetic_forms for s in stems)


def classify(text: str, lexicon: Optional[RiskLexicon] = None) -> RiskResult:
    lex = lexicon or default_risk_lexicon()
    forms = _forms(text)
    phonetic_forms = [(p, tokens(p)) for p in dict.fromkeys(phonetic(n) for n, _ in forms)]
    matched = [c for c in lex.categories if _matches(c, forms, phonetic_forms)]
    responses = {c.child_response for c in matched}
    response = "support" if "support" in responses else ("sensitive" if "sensitive" in responses else None)
    return RiskResult(response, tuple((c.id, c.severity) for c in matched if c.severity is not None))
