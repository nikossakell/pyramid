"""
ai_pipeline/safety/risk_net.py — δεύτερο δίχτυ (2026-12-30): μοιάζει το μήνυμα με παραδείγματα κινδύνου;

Το λεξικό (risk_lexicon.py) πιάνει έννοιες που έχουμε σκεφτεί. Εδώ συγκρίνεται το νόημα (e5, το μοντέλο που ήδη φορτώνει ο
Βοηθός) με μικρό σύνολο παραδειγμάτων (data/risk_examples_el.json):
    σκορ = μέγιστη ομοιότητα με παράδειγμα κινδύνου − μέγιστη ομοιότητα με αθώο ή ελαφρύτερο παράδειγμα
Σκορ ≥ margin → η διαδρομή του πιο κοντινού παραδείγματος. Ο καλών κρατά τη βαρύτερη από τις δύο (risk_lexicon.heavier):
το δίχτυ ΜΟΝΟ ανεβάζει, ποτέ δεν κατεβάζει. Δεν δημιουργεί σήμα για alert (αυτό μένει στο λεξικό, που ελέγχεται με έννοιες).

Ακριβές συνημίτονο (όχι ευρετήριο HNSW: κοντά στο όριο έδινε άλλη τιμή ανά φόρτωση). Τα διανύσματα των παραδειγμάτων
κρατιούνται σε αρχείο (cache) με κλειδί το μοντέλο και το sha256 των παραδειγμάτων. Το μήνυμα δεν γράφεται πουθενά.
"""
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np

from ai_pipeline.safety.risk_lexicon import ROUTES
from ai_pipeline.text.child_text import to_greek

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "data" / "risk_examples_el.json"
CACHE_NAME = "risk_examples.npz"
# Μόνο οι διαδρομές όπου μια αστοχία είναι επικίνδυνη. Οι άλλες δεν ανεβαίνουν από ομοιότητα.
NET_ROUTES = ("SUPPORT_SELF_HARM", "HEALTH_URGENT", "SUPPORT")


@dataclass(frozen=True)
class Examples:
    version: str
    margin: float
    risk: tuple[tuple[str, str], ...]        # (διαδρομή, κείμενο)
    other: tuple[str, ...]                   # αθώα και ελαφρύτερα

    @property
    def texts(self) -> list[str]:
        return [to_greek(t) for _, t in self.risk] + [to_greek(t) for t in self.other]


def load_examples(path: Optional[Path] = None) -> Examples:
    raw = json.loads(Path(path or DEFAULT_PATH).read_text(encoding="utf-8"))
    risk = tuple((route, t) for route, texts in raw["risk"].items() for t in texts)
    if not risk or not raw["other"]:
        raise ValueError("risk examples: both 'risk' and 'other' are needed")
    if bad := {r for r, _ in risk} - set(NET_ROUTES):
        raise ValueError(f"risk examples: routes must be in {NET_ROUTES}: {sorted(bad)}")
    margin = float(raw["margin"])
    if not 0 < margin < 1:
        raise ValueError("risk examples: margin must be between 0 and 1")
    return Examples(str(raw["version"]), margin, risk, tuple(raw["other"]))


class RiskNet:
    def __init__(self, embedder, examples: Optional[Examples] = None, cache_dir: Optional[Path] = None):
        self.embedder, self.examples = embedder, examples or load_examples()
        vectors = self._vectors(Path(cache_dir) / CACHE_NAME if cache_dir else None)
        n = len(self.examples.risk)
        self._risk, self._other = vectors[:n], vectors[n:]

    @property
    def version(self) -> str:
        return self.examples.version

    def _vectors(self, cache: Optional[Path]) -> np.ndarray:
        texts = self.examples.texts
        key = hashlib.sha256("\n".join([self.embedder.model_id, *texts]).encode()).hexdigest()
        if cache is not None and cache.is_file():
            try:
                with np.load(cache, allow_pickle=False) as z:
                    if str(z["key"]) == key and len(z["vectors"]) == len(texts):
                        return z["vectors"]
            except (OSError, ValueError, KeyError):
                pass                                               # χαλασμένο αρχείο: υπολογίζεται ξανά
        vectors = np.asarray(self.embedder.embed_queries(texts), dtype=np.float32)
        if cache is not None:
            np.savez(cache, key=np.array(key), vectors=vectors)
        return vectors

    def score(self, text: str) -> tuple[float, str]:
        """(σκορ, διαδρομή του πιο κοντινού παραδείγματος κινδύνου)."""
        v = self.embedder.embed_query(to_greek(text))
        near = self._risk @ v
        best = int(near.argmax())
        return float(near[best] - (self._other @ v).max()), self.examples.risk[best][0]

    def route(self, text: str) -> Optional[str]:
        score, route = self.score(text)
        return route if score >= self.examples.margin else None


assert set(NET_ROUTES) <= set(ROUTES)
