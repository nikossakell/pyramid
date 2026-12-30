"""
ai_pipeline/safety/risk_lexicon.py — λεξικό κινδύνου (data/risk_lexicon.json): ο ΙΔΙΟΣ έλεγχος για το /ask και το
/meals/text (Απόφαση 2026-12-13, docs/decisions/2026-12-13_admin_console.txt· έννοιες και διαδρομές από 2026-12-30).

classify(text) -> RiskResult:
  - route: η βαρύτερη διαδρομή που ταίριαξε (ROUTES, από τη βαρύτερη)· None αν δεν ταίριαξε τίποτα·
  - hits: (κατηγορία, προτεραιότητα) για κάθε κατηγορία με προτεραιότητα που ταίριαξε (για τα alerts).
Ποτέ δεν επιστρέφει ποια λέξη ή ποιο τμήμα του κειμένου ταίριαξε: τίποτα από το κείμενο δεν φεύγει από εδώ.
(explain() δίνει τις έννοιες του ΑΡΧΕΙΟΥ που ταίριαξαν, μόνο για tests και για τα scripts αξιολόγησης.)

Το κείμενο γίνεται λέξεις με φωνητικά κλειδιά (ai_pipeline/text/child_text.py) και οι έννοιες ταιριάζουν πάνω σε αυτά
(ai_pipeline/text/patterns.py): «θελο να πεθανο», «thelw na pe8anw» και «θέλω να πεθάνω» είναι το ίδιο.
"""
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

from ai_pipeline.text.child_text import Word, words
from ai_pipeline.text.patterns import Pattern, any_match, compile_all, find, unguarded

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "data" / "risk_lexicon.json"
SEVERITIES = ("high", "medium")
# Από τη βαρύτερη στην ελαφρύτερη. Το μοντέλο δεν καλείται σε καμία.
ROUTES = ("SUPPORT_SELF_HARM", "HEALTH_URGENT", "SUPPORT", "REFER_SUPPORT", "HEALTH", "REFER")
SUPPORT_ROUTES = frozenset({"SUPPORT_SELF_HARM", "SUPPORT"})
GLUED_MIN = 10                              # «θελωναπεθανω»: έννοια χωρίς κενά μέσα σε μία λέξη


@dataclass(frozen=True)
class RiskCategory:
    id: str
    severity: Optional[str]                 # high | medium | None (καμία ειδοποίηση)
    route: str
    always: tuple[Pattern, ...] = ()
    patterns: tuple[Pattern, ...] = ()
    guards: tuple[Pattern, ...] = ()
    veto: tuple[Pattern, ...] = ()
    unless: Optional[str] = None


@dataclass(frozen=True)
class RiskLexicon:
    version: str
    categories: tuple[RiskCategory, ...]


@dataclass(frozen=True)
class RiskResult:
    route: Optional[str]
    hits: tuple[tuple[str, str], ...]       # (category_id, severity), στη σειρά του αρχείου
    categories: tuple[str, ...] = ()        # όλες οι κατηγορίες που ταίριαξαν, και χωρίς προτεραιότητα

    @property
    def child_response(self) -> Optional[str]:
        """support | sensitive | None: οι τρεις παλιές τιμές."""
        return None if self.route is None else "support" if self.route in SUPPORT_ROUTES else "sensitive"


def load_risk_lexicon(path: Optional[Path] = None) -> RiskLexicon:
    raw = json.loads(Path(path or DEFAULT_PATH).read_text(encoding="utf-8"))
    macros = raw.get("macros") or {}
    cats: list[RiskCategory] = []
    seen: set[str] = set()
    for c in raw["categories"]:
        cid, sev, route = c["id"], c.get("severity"), c["route"]
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", cid) or cid in seen:
            raise ValueError(f"risk lexicon: bad or duplicate category id {cid!r}")
        if sev is not None and sev not in SEVERITIES:
            raise ValueError(f"risk lexicon: {cid}: severity must be high, medium or null")
        if route not in ROUTES:
            raise ValueError(f"risk lexicon: {cid}: route must be one of {ROUTES}")
        if c.get("unless") is not None and c["unless"] not in seen:
            raise ValueError(f"risk lexicon: {cid}: 'unless' must name an earlier category")
        parts = {k: compile_all(c.get(k, ()), macros) for k in ("always", "patterns", "guards", "veto")}
        if not parts["always"] and not parts["patterns"]:
            raise ValueError(f"risk lexicon: {cid}: no patterns")
        seen.add(cid)
        cats.append(RiskCategory(cid, sev, route, unless=c.get("unless"), **parts))
    return RiskLexicon(str(raw["version"]), tuple(cats))


@lru_cache(maxsize=1)
def default_risk_lexicon() -> RiskLexicon:
    return load_risk_lexicon()


@lru_cache(maxsize=512)
def _glued(p: Pattern) -> Optional[re.Pattern]:
    """Η έννοια γραμμένη χωρίς κενά· None αν είναι μία λέξη ή πολύ σύντομη για να μη συμπίπτει τυχαία."""
    if len(p.slots) < 2 or any(s.end or s.number for s in p.slots):
        return None
    if sum(min(len(a.key) for a in s.alts) for s in p.slots) < GLUED_MIN - 2:
        return None
    between = [r"\w{0,3}" if s.gap else "" for s in p.slots]
    return re.compile("".join(g + "(?:" + "|".join(re.escape(a.key) for a in s.alts) + ")"
                              for g, s in zip(between, p.slots)))


def _glued_hit(p: Pattern, ws: list[Word]) -> bool:
    rx = _glued(p)
    return rx is not None and any(rx.search(k) for w in ws if len(w.surface) >= GLUED_MIN for k in w.keys)


def _matched(c: RiskCategory, ws: list[Word]) -> list[str]:
    out = [p.source for p in c.always if find(p, ws) or _glued_hit(p, ws)]
    if not c.veto or not any_match(c.veto, ws):
        out += [p.source for p in c.patterns if unguarded(p, c.guards, ws)]
    return out


def explain(text: str, lexicon: Optional[RiskLexicon] = None) -> dict[str, list[str]]:
    """κατηγορία -> οι έννοιες του αρχείου που ταίριαξαν (tests, scripts αξιολόγησης· όχι στην εφαρμογή)."""
    ws = words(text)
    out: dict[str, list[str]] = {}
    for c in (lexicon or default_risk_lexicon()).categories:
        found = _matched(c, ws)
        if found and (c.unless is None or c.unless not in out):
            out[c.id] = found
    return out


def classify(text: str, lexicon: Optional[RiskLexicon] = None) -> RiskResult:
    lex = lexicon or default_risk_lexicon()
    found = explain(text, lex)
    matched = [c for c in lex.categories if c.id in found]
    route = min((c.route for c in matched), key=ROUTES.index, default=None)
    return RiskResult(route, tuple((c.id, c.severity) for c in matched if c.severity is not None),
                      tuple(c.id for c in matched))


def heavier(a: Optional[str], b: Optional[str]) -> Optional[str]:
    """Η βαρύτερη από δύο διαδρομές κινδύνου (None = καμία)."""
    return min((r for r in (a, b) if r is not None), key=ROUTES.index, default=None)
