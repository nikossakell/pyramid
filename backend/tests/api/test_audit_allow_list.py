"""Ποιος διαβάζει το audit_log (Απόφαση 2026-12-13, σημείο 3· docs/dpia.md, docs/database.md).

- Κανένα module του app/api (ούτε τα scripts) δεν αγγίζει απευθείας το AuditLog· ένα endpoint διαβάζει ΜΟΝΟ μέσω του
  audit.latest_for_endpoint() και ΜΟΝΟ γεγονότα του ENDPOINT_READABLE_EVENTS (ρητό όνομα, όχι μεταβλητή).
- Τα γεγονότα εξόδου μοντέλου / φίλτρου (NEVER_ENDPOINT_EVENTS) δεν είναι στο allow-list.
- Οι εσωτερικές αναγνώσεις των services είναι ακριβώς οι INTERNAL_READERS (ίδια λίστα με το docs/database.md).
"""
import ast
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.core import audit
from app.core.audit import ENDPOINT_READABLE_EVENTS, INTERNAL_READERS, NEVER_ENDPOINT_EVENTS, AuditReadNotAllowed

from .conftest import SECRETS
from .test_cards_admin import ADMIN_CALLS

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent
ADMIN = {"X-Admin-Token": SECRETS["ADMIN_TOKEN"]}


def _module(path: Path) -> str:
    return ".".join(path.relative_to(BACKEND).with_suffix("").parts)


def _tree(path: Path) -> ast.AST:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _names(tree: ast.AST) -> set[str]:
    out = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    out |= {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    return out


def _reads_audit(tree: ast.AST) -> bool:
    """Χρησιμοποιεί στήλη του AuditLog σε query (AuditLog.event / .participant_id / .payload / .ts)."""
    return any(isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "AuditLog"
               and n.attr in {"event", "participant_id", "payload", "ts"} for n in ast.walk(tree))


def _string_constants(node: ast.AST) -> set[str]:
    return {n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)}


API_FILES = sorted((BACKEND / "app" / "api").glob("*.py"))
SCRIPT_FILES = sorted((ROOT / "scripts").glob("*.py"))


def test_allow_list_never_contains_model_output_or_screening():
    assert ENDPOINT_READABLE_EVENTS == {"photo_suspended", "consent_withdrawn"}
    assert NEVER_ENDPOINT_EVENTS == {"photo_processed", "text_processed", "suggestion_outcome", "photo_rejected",
                                     "screening_rejected"}
    assert not ENDPOINT_READABLE_EVENTS & NEVER_ENDPOINT_EVENTS


@pytest.mark.parametrize("path", API_FILES + SCRIPT_FILES, ids=lambda p: p.name)
def test_endpoints_and_scripts_never_touch_audit_log_directly(path):
    tree = _tree(path)
    assert "AuditLog" not in _names(tree), f"{path.name} uses AuditLog: read through audit.latest_for_endpoint()"
    assert not _reads_audit(tree)


@pytest.mark.parametrize("path", API_FILES, ids=lambda p: p.name)
def test_endpoint_reads_name_only_allowed_events(path):
    for node in ast.walk(_tree(path)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "latest_for_endpoint":
            event = node.args[1] if len(node.args) > 1 else next(k.value for k in node.keywords if k.arg == "event")
            assert isinstance(event, ast.Constant), f"{path.name}: the event must be a literal"
            assert event.value in ENDPOINT_READABLE_EVENTS, f"{path.name} reads {event.value!r}"


@pytest.mark.parametrize("event", sorted(NEVER_ENDPOINT_EVENTS | {"ask", "feedback_generation", "login_failed"}))
def test_helper_refuses_every_other_event(db, event):
    with pytest.raises(AuditReadNotAllowed):
        audit.latest_for_endpoint(db, event, None)


def test_internal_readers_are_exactly_the_documented_ones():
    readers = {}
    for path in sorted((BACKEND / "app").rglob("*.py")):
        module = _module(path)
        if module in {"app.core.audit"} or module.startswith("app.db."):
            continue
        tree = _tree(path)
        if _reads_audit(tree):
            readers[module] = _string_constants(tree)
    assert set(readers) == set(INTERNAL_READERS)
    for module, events in INTERNAL_READERS.items():          # το module αναφέρει τα γεγονότα που δηλώνει
        source = (BACKEND / Path(*module.split("."))).with_suffix(".py").read_text(encoding="utf-8")
        consts = {n.value for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Constant)}
        assert events <= consts, module
        assert not module.startswith("app.api")


def test_internal_readers_are_listed_in_docs():
    doc = (ROOT / "docs" / "database.md").read_text(encoding="utf-8")
    for module, events in INTERNAL_READERS.items():
        assert module.rsplit(".", 1)[1] in doc, module
        for e in events:
            assert f"`{e}`" in doc, e


def test_admin_get_endpoints_read_no_forbidden_event(app, client, child, db):
    """Εκτέλεση: όσο απαντούν τα GET του admin, κανένα SELECT στο audit_log με γεγονός εκτός allow-list."""
    from sqlalchemy import event as sa_event

    from app.services.analysis_audit import record_analysis
    import uuid
    p, _, _ = child
    record_analysis(db, "text_processed", uuid.uuid4(), model_id="t", resolved_food_ids=[], pipeline="x", shown=[])
    audit.record(db, "photo_rejected", p.id, reason="content", stored_bytes=0)
    audit.record(db, "photo_suspended", p.id, n_rejections=5, until="2999-01-01T00:00:00+00:00")
    db.get(type(p), p.id).photo_suspended_until = datetime(2999, 1, 1, tzinfo=timezone.utc)
    db.commit()
    seen: list[tuple[str, object]] = []

    def capture(_conn, _cursor, statement, parameters, _context, _many):
        if "audit_log" in statement.lower():
            seen.append((statement, parameters))

    engine = app.state.engine
    sa_event.listen(engine, "before_cursor_execute", capture)
    try:
        for method, url, _ in ADMIN_CALLS:
            if method == "get":
                client.get(url, headers=ADMIN)
    finally:
        sa_event.remove(engine, "before_cursor_execute", capture)
    params = " ".join(str(prm) for _, prm in seen)
    assert "photo_suspended" in params                          # η καταγραφή δουλεύει: το endpoint διάβασε το allow-list
    for forbidden in NEVER_ENDPOINT_EVENTS | {"ask", "feedback_generation"}:
        assert forbidden not in params
