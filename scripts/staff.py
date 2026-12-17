"""
Λογαριασμοί προσωπικού της κονσόλας (ΜΟΝΟ από εδώ· κανένα endpoint εγγραφής). Τα τρέχει άνθρωπος, στον server.

    python scripts/staff.py create --label pi --role pi          # make staff-create LABEL=pi ROLE=pi
    python scripts/staff.py reset-totp --label oncall-1          # make staff-reset-totp LABEL=oncall-1
    python scripts/staff.py disable --label oncall-1             # make staff-disable LABEL=oncall-1
    python scripts/staff.py list                                 # make staff-list

create: φτιάχνει κλειδί πρόσβασης (140 bit) και μυστικό TOTP, τα τυπώνει ΜΙΑ φορά στο stdout (κλειδί, otpauth:// URI
και QR στο τερματικό· ποτέ σε αρχείο ή log), και ζητά τον πρώτο 6ψήφιο κωδικό από την εφαρμογή επαλήθευσης. Ο
λογαριασμός γράφεται στη βάση ΜΟΝΟ αν ο κωδικός επαληθευτεί (ενεργός). reset-totp: ίδια ροή με νέο μυστικό (το κλειδί
μένει)· ξεκλειδώνει τον λογαριασμό. Δεν υπάρχουν κωδικοί ανάκτησης: χαμένη συσκευή = reset-totp.

Χρειάζεται DATABASE_URL, ACCESS_KEY_PEPPER, JWT_SECRET και STAFF_TOTP_KEY (κλειδί Fernet· docs/admin_console.md).
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select  # noqa: E402

from app.config import Settings  # noqa: E402
from app.core import audit  # noqa: E402
from app.core.clock import utcnow  # noqa: E402
from app.core.security import generate_staff_key, normalize_staff_key, staff_key_hmac  # noqa: E402
from app.db.models import Staff  # noqa: E402
from app.db.models.enums import StaffRole  # noqa: E402
from app.db.models.staff import MAX_LABEL_CHARS  # noqa: E402
from app.db.session import make_engine, make_sessionmaker  # noqa: E402
from app.services import staff_service  # noqa: E402

CODE_ATTEMPTS = 3


def parse_args(argv: Optional[list[str]]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Λογαριασμοί προσωπικού της κονσόλας (κλειδί + TOTP).")
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("create", help="νέος λογαριασμός: κλειδί + TOTP, ενεργός μόνο μετά τον πρώτο σωστό κωδικό")
    c.add_argument("--label", required=True)
    c.add_argument("--role", required=True, choices=[r.value for r in StaffRole])
    for name, text in (("reset-totp", "νέο μυστικό TOTP (ίδια ροή επιβεβαίωσης), ξεκλείδωμα"),
                       ("disable", "απενεργοποίηση: κανένα νέο login, τα tokens σταματούν στο επόμενο αίτημα")):
        s = sub.add_parser(name, help=text)
        s.add_argument("--label", required=True)
    sub.add_parser("list", help="label, ρόλος, ενεργός, κλειδωμένος (χωρίς μυστικά)")
    args = p.parse_args(argv)
    label = getattr(args, "label", None)
    if label is not None and not (0 < len(label) <= MAX_LABEL_CHARS and label.replace("-", "").replace("_", "").isalnum()
                                  and label.isascii()):
        p.error(f"--label: 1-{MAX_LABEL_CHARS} ASCII letters, digits, - or _ (a pseudonym, not a name)")
    return args


def _qr(uri: str) -> str:
    import io

    import segno
    buf = io.StringIO()
    segno.make(uri, error="m").terminal(out=buf, compact=True)
    return buf.getvalue()


def enrol(settings: Settings, label: str, out: Callable[[str], None], ask: Callable[[str], str],
          now: Callable[[], datetime]) -> Optional[tuple[str, int]]:
    """Νέο μυστικό: τυπώνει URI + QR, ζητά κωδικό έως CODE_ATTEMPTS φορές. (μυστικό, βήμα) ή None."""
    secret = staff_service.new_totp_secret()
    uri = staff_service.provisioning_uri(secret, label)
    out("Σκανάρετε τον κωδικό QR με την εφαρμογή επαλήθευσης (ή εισαγάγετε το URI). Εμφανίζεται μόνο τώρα.")
    out(uri)
    out(_qr(uri))
    for _ in range(CODE_ATTEMPTS):
        step = staff_service.matching_step(secret, ask("Κωδικός 6 ψηφίων από την εφαρμογή: "), now())
        if step is not None:
            return secret, step
        out("Ο κωδικός δεν επαληθεύτηκε.")
    return None


def main(argv: Optional[list[str]] = None, settings: Optional[Settings] = None,
         out: Callable[[str], None] = print, ask: Callable[[str], str] = input,
         now: Callable[[], datetime] = utcnow) -> int:
    args = parse_args(argv)
    settings = settings or Settings()
    if args.command in ("create", "reset-totp") and staff_service.fernet(settings) is None:
        print("STAFF_TOTP_KEY is missing or not a Fernet key (docs/admin_console.md)", file=sys.stderr)
        return 2
    engine = make_engine(settings.DATABASE_URL.get_secret_value())
    pepper = settings.ACCESS_KEY_PEPPER.get_secret_value()
    try:
        with make_sessionmaker(engine)() as db:
            if args.command == "list":
                t = now()
                out(f"{'label':<{MAX_LABEL_CHARS}}  {'role':<6}  active  locked")
                for s in db.scalars(select(Staff).order_by(Staff.label)):
                    out(f"{s.label:<{MAX_LABEL_CHARS}}  {s.role:<6}  {'yes' if s.active else 'no':<6}  "
                        f"{'yes' if staff_service.lock_remaining(s, t) else 'no'}")
                return 0

            existing = db.scalar(select(Staff).where(Staff.label == args.label))
            if args.command == "create":
                if existing is not None:
                    print(f"label already exists: {args.label}", file=sys.stderr)
                    return 1
                while True:
                    key = generate_staff_key()
                    digest = staff_key_hmac(normalize_staff_key(key), pepper)
                    if db.scalar(select(Staff.id).where(Staff.key_hmac == digest)) is None:
                        break
                out(f"label: {args.label}   role: {args.role}")
                out(f"access_key: {key}")
                out("Το κλειδί εμφανίζεται μόνο τώρα και δεν αποθηκεύεται πουθενά.")
                enrolled = enrol(settings, args.label, out, ask, now)
                if enrolled is None:
                    out("Ο λογαριασμός ΔΕΝ δημιουργήθηκε (καμία εγγραφή στη βάση). Ξανατρέξτε το create.")
                    return 1
                secret, step = enrolled
                staff = Staff(label=args.label, role=args.role, key_hmac=digest,
                              totp_secret_enc=staff_service.encrypt_secret(settings, secret), totp_last_step=step,
                              active=True, failed_attempts=0)
                db.add(staff)
                db.flush()
                audit.record(db, "staff_created", None, staff_id=str(staff.id), role=args.role)
                db.commit()
                out(f"Ο λογαριασμός {args.label} είναι ενεργός.")
                return 0

            if existing is None:
                print(f"no such label: {args.label}", file=sys.stderr)
                return 1
            if args.command == "disable":
                existing.active = False
                audit.record(db, "staff_disabled", None, staff_id=str(existing.id))
                db.commit()
                out(f"Ο λογαριασμός {args.label} απενεργοποιήθηκε.")
                return 0

            # reset-totp
            enrolled = enrol(settings, args.label, out, ask, now)
            if enrolled is None:
                out("Το μυστικό ΔΕΝ άλλαξε.")
                return 1
            secret, step = enrolled
            existing.totp_secret_enc = staff_service.encrypt_secret(settings, secret)
            existing.totp_last_step = step
            existing.failed_attempts = 0
            existing.locked_until = None
            audit.record(db, "staff_totp_reset", None, staff_id=str(existing.id))
            db.commit()
            out(f"Νέο μυστικό TOTP για τον {args.label}.")
            return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
