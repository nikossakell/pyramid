"""
Βήμα 4.1 → 7.1 (v3a): το Krikri ΜΕΣΑ ΑΠΟ ΤΗ ΡΟΗ ΤΗΣ ΕΦΑΡΜΟΓΗΣ, σε ΣΥΝΘΕΤΙΚΕΣ εισόδους και χωρίς βάση.

Κάθε κλήση περνά από το KrikriPresenter.present(), όπως στην εφαρμογή: ίδιος client, ίδιες ρυθμίσεις (0,3, seed 42,
όριο 20 s), clean_output, validator και σταθερό κείμενο αν κάτι αποτύχει. Δεν δοκιμάζονται η βάση, οι νέες προσπάθειες
(PRESENTER_MAX_ATTEMPTS) και ο έλεγχος alert.

Είσοδοι: ό,τι μπορεί να βγάλει η εφαρμογή, από το ίδιο το engine (βλ. app_inputs), όχι από σταθερή λίστα.
Κάθε είσοδος τρέχει 2 φορές, σε δύο περάσματα: πρώτα όλες οι είσοδοι, μετά όλες ξανά.

    LLM_BASE_URL=http://127.0.0.1:11434/v1 LLM_MODEL=pyramid-krikri python scripts/eval_krikri_presenter.py

Τα --base-url και --model υπερισχύουν του περιβάλλοντος. Κάθε εκτέλεση γράφει σε ΔΙΚΟ ΤΗΣ φάκελο, eval_out/<ώρα UTC>/,
ώστε να μη χαθεί ποτέ ένα CSV που έχει ήδη συμπληρώσει ο γιατρός:
    krikri_eval.jsonl   πρώτη γραμμή meta, μετά μία γραμμή ΑΜΕΣΩΣ μετά από κάθε κλήση (append)
    krikri_review.csv   για τον γιατρό, χωρίς κωδικούς validator και χωρίς το κείμενο που θα έβλεπε το παιδί
                        (θα έδειχνε ποια κείμενα απορρίφθηκαν)
    krikri_codes.csv    κείμενο που θα έβλεπε το παιδί, κωδικοί validator, λόγοι, χρόνοι, tokens, «ίδιο κείμενο;»
Τα CSV γράφονται στο τέλος, και με Ctrl+C. Αν η διεργασία τερματιστεί βίαια, μένει το jsonl.

ΠΡΟΣΟΧΗ: «πέρασε τον validator» σημαίνει ότι τηρεί τους κανόνες του 4.2, ΟΧΙ ότι είναι σωστό ή καλό κείμενο. Αυτό το
κρίνει άνθρωπος στο krikri_review.csv.
"""
import argparse
import csv
import json
import os
import statistics
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from ai_pipeline.presentation.krikri_presenter import (   # noqa: E402
    DEFAULT_PARAMS, PRESENTER_VERSION, KrikriPresenter, clean_output)
from ai_pipeline.presentation.prompts import PROMPT_VERSION, age_band                # noqa: E402
from ai_pipeline.presentation.safety_validator import VALIDATOR_VERSION, validate_child_text   # noqa: E402
from ai_pipeline.text.krikri_client import OpenAICompatibleClient                    # noqa: E402
from rule_engine.assessment import assess                                            # noqa: E402
from rule_engine.data_loader import load_reference_values                            # noqa: E402
from rule_engine.engine import NutritionRuleEngine                                   # noqa: E402
from rule_engine.models import (                                                     # noqa: E402
    MAX_AGE_YEARS, MIN_AGE_YEARS, DailyIntake, EvaluationContext, IntakeStatus as S, RuleDecision, Sex, UserProfile)
from rule_engine.rules import all_nutrient_rules                                     # noqa: E402

APP_TIMEOUT_S = 20.0      # ίδιο με το PRESENTER_TIMEOUT_SECONDS του app/config.py (το ελέγχει το test)
STATUS_EL = {
    S.LIKELY_INADEQUATE.value: "πιθανώς ανεπαρκής πρόσληψη",
    S.UNCERTAIN.value: "αβέβαιο",
    S.NO_CONCLUSION.value: "χωρίς συμπέρασμα",
    S.ABOVE_REFERENCE.value: "πάνω από την τιμή αναφοράς",
    S.LIKELY_ADEQUATE.value: "πιθανώς επαρκής πρόσληψη (επιβράβευση)",
}
REVIEW_COLUMNS = ["κανόνας", "κατάσταση", "ηλικία", "σταθερό κείμενο", "κείμενο Krikri",
                  "κρίση (αποδεκτό ως έχει / με μικρή αλλαγή / απαράδεκτο)",
                  "καλύτερο από το σταθερό; (ναι/όχι/ίδιο)", "σχόλιο"]
CODES_COLUMNS = ["κανόνας", "κατάσταση", "ηλικία", "επανάληψη", "κείμενο Krikri",
                 "κείμενο που θα έβλεπε το παιδί", "πηγή", "λόγος", "κωδικοί validator", "λεπτομέρειες",
                 "ίδιο κείμενο;", "finish_reason", "tokens prompt", "tokens απάντησης", "χρόνος (s)",
                 "σφάλμα"]


class RecordingClient(OpenAICompatibleClient):
    """Ο client της εφαρμογής χωρίς αλλαγή στη συμπεριφορά. Κρατά και την απάντηση του server, γιατί ο presenter δεν
    επιστρέφει κείμενο που κόπηκε (finish_reason) ή που απέρριψε ο validator. last: νέο dict σε κάθε κλήση, ώστε ένα
    thread που άργησε να μη γράψει στην επόμενη."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.last: dict = {}

    def _exchange(self, call, method, path, payload):
        record = self.last
        record["body"] = body = super()._exchange(call, method, path, payload)
        return body

    def generate(self, *args, **kwargs):
        self.last = record = {}
        t0 = time.monotonic()
        try:
            return super().generate(*args, **kwargs)
        finally:
            record["latency_s"] = time.monotonic() - t0


@dataclass(frozen=True)
class EvalInput:
    decision: RuleDecision
    age: int
    message_key: str

    @property
    def id(self) -> str:
        return f"{self.decision.rule_id}/{self.decision.status.value}/{age_band(self.age)}"


def app_inputs(presenter: KrikriPresenter, references) -> list[EvalInput]:
    """Κάθε διαφορετική είσοδος που μπορεί να βγάλει η εφαρμογή. Για κάθε ηλικία, φύλο και κανόνα, το engine τρέχει με
    πρόσληψη 0, ίση με κάθε τιμή αναφοράς και διπλάσια από τη μεγαλύτερη, δηλαδή σε κάθε διάστημα που δίνει διαφορετική
    κατάσταση. Τα άλλα θρεπτικά λείπουν, ώστε να φτάσει στο παιδί και η επιβράβευση κάθε κανόνα. Το βάρος είναι None,
    όπως στο feedback_service.build_context (γι' αυτό δεν βγαίνει ποτέ πρωτεΐνη).
    «Διαφορετική» = διαφορετικό message_key, όπως την ορίζει η ίδια η εφαρμογή."""
    engine, start = NutritionRuleEngine(), date(2026, 1, 1)
    found: dict[str, EvalInput] = {}
    for age in range(MIN_AGE_YEARS, MAX_AGE_YEARS + 1):
        for sex in Sex:
            profile = UserProfile("EVAL", sex, age, weight_kg=None)
            assessed = assess(profile, references).references
            for rule in all_nutrient_rules():
                values = [r.value for (nutrient, _), r in assessed.items()
                          if nutrient == rule.nutrient_id and r.value is not None]
                for intake in (0.0, *values, 2 * max(values, default=1000.0)):
                    days = tuple(DailyIntake(start + timedelta(days=k), {rule.nutrient_id: intake}, True)
                                 for k in range(EvaluationContext.min_complete_days))
                    result = engine.evaluate(EvaluationContext(profile, days[-1].day, days, references))
                    for m in presenter.prepare_all(result):
                        if m.message_key is None:
                            raise RuntimeError(f"{m.decision.rule_id}: no prompt ({m.reason})")
                        found.setdefault(m.message_key, EvalInput(m.decision, age, m.message_key))
    return sorted(found.values(), key=lambda i: i.id)


def git_state() -> tuple[str, Optional[bool]]:
    """(commit, υπάρχουν αλλαγές χωρίς commit;). Στο snapshot του Kaggle το commit είναι στο COMMIT.txt."""
    snapshot = ROOT / "COMMIT.txt"
    if snapshot.is_file():
        return snapshot.read_text(encoding="utf-8").strip(), None
    try:
        def git(*args: str) -> str:
            return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout
        return git("rev-parse", "HEAD").strip(), bool(git("status", "--porcelain").strip())
    except (OSError, subprocess.CalledProcessError):
        return "", None


def model_digest(base_url: str, model: str) -> str:
    """Το digest από το /api/tags του Ollama. Κενό αν ο server δεν απαντά ή δεν είναι Ollama."""
    url = urllib.parse.urlsplit(base_url)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"{url.scheme}://{url.netloc}/api/tags", timeout=5) as resp:
            models = json.loads(resp.read().decode("utf-8"))["models"]
        return next((m["digest"] for m in models if m["name"] in (model, f"{model}:latest")), "")
    except Exception:                # μόνο για το meta: ποτέ δεν σταματά το eval
        return ""


def _response(body) -> tuple[Optional[str], Optional[str], dict]:
    """(κείμενο, finish_reason, usage) από την απάντηση του server, και όταν ο client την απέρριψε."""
    try:
        choice = body["choices"][0]
        text = choice["message"]["content"]
        usage = body.get("usage")
        return (text if isinstance(text, str) and text.strip() else None, choice.get("finish_reason"),
                usage if isinstance(usage, dict) else {})
    except (KeyError, IndexError, TypeError, AttributeError):
        return None, None, {}


def run_call(presenter: KrikriPresenter, item: EvalInput, repeat: int) -> dict:
    client, d = presenter.client, item.decision
    ready = presenter.prepare(d, None, item.age)
    client.last = {}
    m = presenter.present(d, None, item.age)           # όπως στο feedback_service._generation_job
    latency = client.last.get("latency_s")
    raw, finish_reason, usage = _response(None if m.reason in ("busy", "timeout") else client.last.get("body"))
    text = clean_output(raw) if raw else None
    codes, details = None, None                        # None: ο validator δεν έτρεξε (σφάλμα, timeout, κομμένο κείμενο)
    if m.source == "llm":
        codes, details = [], []
    elif m.reason == "validator":
        codes = list(m.llm_failures[0])
        details = [f"{f.code}: {f.detail}" for f in validate_child_text(text, d, presenter.lexicon).failures]
    return {
        "input_id": item.id, "message_key": item.message_key, "repeat": repeat, "rule_id": d.rule_id,
        "nutrient": presenter.lexicon.nutrients[d.nutrient_id].name_el, "status": d.status.value,
        "age_band": age_band(item.age), "template_id": ready.template_id, "template": ready.text,
        "raw": raw, "llm_text": text, "finish_reason": finish_reason,
        "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
        "latency_s": round(latency, 3) if latency is not None else None,
        "validator_codes": codes, "validator_details": details,
        "source": m.source, "reason": m.reason, "llm_error": m.llm_error, "shown_text": m.text,
        "llm_prompt_hash": m.llm_prompt_hash,
    }


def append_jsonl(path: Path, obj: dict) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def same_text(texts: list[Optional[str]]) -> Optional[bool]:
    """None όταν δεν υπάρχει σύγκριση: λιγότερες από 2 επαναλήψεις, ή κάποια χωρίς κείμενο."""
    if len(texts) < 2 or any(t is None for t in texts):
        return None
    return len(set(texts)) == 1


def by_input(rows: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in rows:
        out.setdefault(r["input_id"], []).append(r)
    return out


def _write_csv(path: Path, columns: list[str], lines: list[list]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(columns)
        w.writerows(lines)


def write_reports(rows: list[dict], out: Path) -> None:
    review, codes = [], []
    for group in by_input(rows).values():
        head = [f"{group[0]['rule_id']} ({group[0]['nutrient']})", STATUS_EL[group[0]["status"]], group[0]["age_band"]]
        # Ο γιατρός βλέπει κάθε διαφορετικό κείμενο μία φορά. Επανάληψη χωρίς κείμενο μόνο αν δεν υπάρχει άλλη.
        texts = dict.fromkeys(r["llm_text"] for r in group if r["llm_text"])
        for llm in texts or [""]:
            review.append([*head, group[0]["template"], llm, "", "", ""])
        same = {True: "ναι", False: "όχι", None: ""}[same_text([r["llm_text"] for r in group])]
        for r in group:
            checked = "δεν έτρεξε" if r["validator_codes"] is None else "; ".join(r["validator_codes"])
            codes.append([*head, r["repeat"], r["llm_text"] or "", r["shown_text"] or "", r["source"],
                          r["reason"] or "", checked,
                          " | ".join(r["validator_details"] or []), same, r["finish_reason"] or "", r["prompt_tokens"],
                          r["completion_tokens"], r["latency_s"], r["llm_error"] or ""])
    _write_csv(out / "krikri_review.csv", REVIEW_COLUMNS, review)
    _write_csv(out / "krikri_codes.csv", CODES_COLUMNS, codes)


def print_summary(rows: list[dict]) -> None:
    n = len(rows)
    outcomes = Counter(r["reason"] or r["source"] for r in rows)
    print(f"\nΣύνολο: {n} κλήσεις. Στο παιδί θα πήγαινε κείμενο Krikri σε {outcomes['llm']} ({outcomes['llm'] / n:.0%}), "
          "αλλιώς το σταθερό.")
    print("Αποτέλεσμα ανά κλήση:", dict(outcomes.most_common()))
    print("Κωδικοί validator:", dict(Counter(c for r in rows for c in r["validator_codes"] or []).most_common()))
    print("finish_reason:", dict(Counter(str(r["finish_reason"]) for r in rows)))
    same = Counter(same_text([r["llm_text"] for r in g]) for g in by_input(rows).values())
    print(f"Ίδιο κείμενο στις επαναλήψεις: {same[True]} ναι, {same[False]} όχι, {same[None]} χωρίς σύγκριση.")
    latencies = [r["latency_s"] for r in rows if r["latency_s"] is not None]
    if len(latencies) >= 2:
        p95 = statistics.quantiles(latencies, n=20, method="inclusive")[18]
        print(f"Χρόνος ανά κλήση: διάμεσος {statistics.median(latencies):.1f} s, 95ο εκατοστημόριο {p95:.1f} s")


def main(argv: Optional[list[str]] = None) -> Path:
    p = argparse.ArgumentParser(description="Το Krikri μέσα από τη ροή της εφαρμογής, σε συνθετικές εισόδους.")
    p.add_argument("--base-url", default=os.environ.get("LLM_BASE_URL"), help="αλλιώς LLM_BASE_URL")
    p.add_argument("--model", default=os.environ.get("LLM_MODEL"), help="αλλιώς LLM_MODEL")
    p.add_argument("--repeats", type=int, default=2)
    p.add_argument("--temperature", type=float, default=DEFAULT_PARAMS["temperature"])
    p.add_argument("--timeout", type=float, default=APP_TIMEOUT_S)
    p.add_argument("--out", type=Path, default=ROOT / "eval_out")
    args = p.parse_args(argv)
    if not args.base_url or not args.model:
        p.error("όρισε LLM_BASE_URL και LLM_MODEL, ή --base-url και --model")
    if args.repeats < 1:
        p.error("--repeats τουλάχιστον 1")

    client = RecordingClient(args.base_url, args.model, timeout_s=args.timeout)
    presenter = KrikriPresenter(client, params={"temperature": args.temperature})
    inputs = app_inputs(presenter, load_reference_values(ROOT / "data" / "efsa_drv.csv"))
    started = datetime.now(timezone.utc)
    out = args.out / started.strftime("%Y%m%dT%H%M%S_%fZ")
    out.mkdir(parents=True)                            # σφάλμα αν υπάρχει: ποτέ πάνω σε παλιά αποτελέσματα
    commit, dirty = git_state()
    jsonl = out / "krikri_eval.jsonl"
    append_jsonl(jsonl, {"meta": {
        "started_at": started.isoformat(timespec="seconds"), "git_commit": commit, "git_uncommitted_changes": dirty,
        "base_url": args.base_url, "model": args.model, "model_digest": model_digest(args.base_url, args.model),
        "params": presenter.params, "timeout_s": args.timeout, "inputs": len(inputs), "repeats": args.repeats,
        "presenter_version": PRESENTER_VERSION, "prompt_version": PROMPT_VERSION,
        "validator_version": VALIDATOR_VERSION, "lexicon_versions": presenter.lexicon.versions}})
    print(f"Είσοδοι: {len(inputs)}, επαναλήψεις: {args.repeats}, κλήσεις: {len(inputs) * args.repeats}. Φάκελος: {out}")

    rows: list[dict] = []
    first: dict[str, Optional[str]] = {}
    try:
        for repeat in range(1, args.repeats + 1):
            for item in inputs:
                row = run_call(presenter, item, repeat)
                if repeat == 1:
                    first[item.id] = row["llm_text"]
                row["same_text_as_first"] = None if repeat == 1 else same_text([first[item.id], row["llm_text"]])
                append_jsonl(jsonl, row)
                rows.append(row)
                print(f"#{repeat} {item.id}: {row['reason'] or row['source']} {row['validator_codes'] or ''} "
                      f"{row['llm_text'] or row['llm_error'] or ''}")
    finally:
        if rows:
            write_reports(rows, out)
            print_summary(rows)
            print(f"Αρχεία: {out}")
    return out


if __name__ == "__main__":
    main()
