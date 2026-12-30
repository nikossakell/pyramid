"""
ai_pipeline/presentation/approved.py — PRESENTER_MODE=approved: το παιδί βλέπει κείμενο Krikri μόνο αν το ενέκρινε άνθρωπος.

data/presenter_approved_el.json (φτιάχνεται από το scripts/build_presenter_approved.py). Κάθε εγγραφή δένεται με hash του
σταθερού κειμένου, του κανόνα, της κατάστασης, του εύρους ηλικίας, των τροφών και των εκδόσεων κειμένων και ελέγχου. Αν
αλλάξει οτιδήποτε από αυτά, ή αν λείπει το approved_by, η εγγραφή δεν ισχύει και εμφανίζεται το σταθερό κείμενο.
Καμία κλήση μοντέλου.
"""
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Optional

from rule_engine.models import RuleDecision

from .lexicon import DATA_DIR
from .prompts import age_band, allowed_food_groups
from .safety_validator import VALIDATOR_VERSION
from .templates import TEMPLATES_VERSION

APPROVED_PATH = DATA_DIR / "presenter_approved_el.json"


def approval_hash(decision: RuleDecision, fixed_text: str, age_years: Optional[int]) -> str:
    blob = json.dumps([fixed_text, decision.rule_id, decision.rule_version, decision.status.value, age_band(age_years),
                       list(allowed_food_groups(decision)), TEMPLATES_VERSION, VALIDATOR_VERSION],
                      ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def load_approved(path: Optional[Path] = None) -> dict[str, str]:
    """hash → κείμενο, μόνο για εγγραφές με approved_by και approved_date. Αρχείο που λείπει = καμία έγκριση."""
    p = Path(path or APPROVED_PATH)
    if not p.is_file():
        return {}
    return {e["hash"]: e["text"] for e in json.loads(p.read_text(encoding="utf-8"))["entries"]
            if e.get("approved_by", "").strip() and e.get("approved_date", "").strip() and e["text"].strip()}


@lru_cache(maxsize=1)
def default_approved() -> dict[str, str]:
    return load_approved()
