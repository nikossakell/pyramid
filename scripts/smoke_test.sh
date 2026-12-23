#!/usr/bin/env bash
# scripts/smoke_test.sh — end-to-end check against PostgreSQL with the real food data (`make smoke`).
#
# Self-contained and isolated: creates a temporary database pyramid_smoke_<timestamp>_<pid> on the development
# PostgreSQL server (make db-up), migrates it, loads the food tables (scripts/seed_database.py), starts its own backend on
# SMOKE_PORT with throw-away secrets, creates one test participant and one throw-away console account (generated key and
# TOTP secret, never printed), runs the checks, then stops the backend and DROPS the
# database, also on failure or Ctrl-C. It never connects to the development database `pyramid`.
#
# Path: health -> login -> /me -> /food-groups -> /foods/search?q=ψωμί -> /meals/text («φακές με ψωμί και φέτα»)
# -> /meals/photo (503 here) -> /meals/confirm (and the same body again: idempotent) -> /days -> /feedback/today
# -> console login (staff key -> mfa_token -> TOTP code) -> /admin/system-status -> negative checks (wrong key, wrong
# code, child token on /admin, no token: nothing written) -> exactly one meal -> DELETE /meals/{id}/items/{item_id}
# (today only) -> consent withdrawal from the console (POST /admin/participants/{id}/withdraw: 200, again 409, token and
# key refused afterwards; decision 2026-12-22) -> /admin/withdrawals -> scripts/apply_withdrawals.py (nothing left).
# Exits non-zero on any unexpected HTTP status or content. Needs curl, the project venv and the dev PostgreSQL.
#
# Settings (environment):
#   SMOKE_PORT            backend port (default 8765)
#   SMOKE_PHOTO_FILTER    PHOTO_CONTENT_FILTER of the backend (default real: the models in models/; none also works)
#   SMOKE_PHOTO_STATUS    expected status of POST /meals/photo (default 503: no recognizer on this machine; "skip")
#   PYRAMID_DEV_DB_PASSWORD / PYRAMID_DEV_DB_PORT   as in the Makefile (defaults pyramid_dev / 5432)
#   PY                    python of the venv (default <repo>/venv/bin/python)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${PY:-$ROOT/venv/bin/python}"
[ "${ENVIRONMENT:-}" = "production" ] && { echo "refusing: smoke_test.sh is for development only" >&2; exit 2; }
PG_USER=pyramid
PG_PASS="${PYRAMID_DEV_DB_PASSWORD:-pyramid_dev}"
PG_HOSTPORT="127.0.0.1:${PYRAMID_DEV_DB_PORT:-5432}"
SMOKE_DB="pyramid_smoke_$(date +%Y%m%d%H%M%S)_$$"
ADMIN_URL="postgresql://$PG_USER:$PG_PASS@$PG_HOSTPORT/postgres"
export DATABASE_URL="postgresql+psycopg://$PG_USER:$PG_PASS@$PG_HOSTPORT/$SMOKE_DB"
PORT="${SMOKE_PORT:-8765}"
BASE="http://127.0.0.1:$PORT/api/v1"
TODAY="$(TZ="${APP_TIMEZONE:-Europe/Athens}" date +%F)"
WORK="$(mktemp -d)"
BODY="$WORK/body"
BACKEND_PID=""

# sql STATEMENT — runs one statement on the server's maintenance database (never on `pyramid`)
sql() { "$PY" -I -c 'import sys, psycopg
with psycopg.connect(sys.argv[1], autocommit=True) as c:
    c.execute(sys.argv[2])' "$ADMIN_URL" "$1"; }

cleanup() {
    local status=$?
    if [ -n "$BACKEND_PID" ]; then kill "$BACKEND_PID" 2>/dev/null || true; wait "$BACKEND_PID" 2>/dev/null || true; fi
    if sql "DROP DATABASE IF EXISTS $SMOKE_DB WITH (FORCE)"; then echo "dropped database $SMOKE_DB"
    else echo "WARNING: could not drop database $SMOKE_DB" >&2; fi
    if [ $status -ne 0 ] && [ -f "$WORK/backend.log" ]; then
        echo "--- backend log (last 20 lines)" >&2; tail -20 "$WORK/backend.log" >&2
    fi
    rm -rf -- "$WORK"
    exit $status
}
trap cleanup EXIT
trap 'exit 130' INT TERM

fail() { echo "FAIL: $*" >&2; exit 1; }

# ---------------------------------------------------------------- isolated database and backend
[[ "$SMOKE_DB" =~ ^pyramid_smoke_[0-9_]+$ ]] || fail "bad database name"
sql "CREATE DATABASE $SMOKE_DB" || fail "cannot create $SMOKE_DB (is the dev PostgreSQL up? make db-up)"
echo "created database $SMOKE_DB"
(cd "$ROOT/backend" && "$PY" -m alembic upgrade head > "$WORK/migrate.log" 2>&1) \
    || fail "migration failed: $(tail -5 "$WORK/migrate.log")"
"$PY" "$ROOT/scripts/seed_database.py" > "$WORK/seed.log" 2>&1 || fail "seed failed: $(tail -5 "$WORK/seed.log")"
echo "migrated and seeded: $(grep -o '[0-9]* loggable foods' "$WORK/seed.log")"

eval "$("$PY" -I -c 'import secrets
for k in ("JWT_SECRET", "ACCESS_KEY_PEPPER"): print(f"export {k}={secrets.token_urlsafe(36)}")
from base64 import urlsafe_b64encode
print("export STAFF_TOTP_KEY=" + urlsafe_b64encode(secrets.token_bytes(32)).decode())')"
export ENVIRONMENT=development PHOTO_CONTENT_FILTER="${SMOKE_PHOTO_FILTER:-real}" PHOTO_RECOGNIZER=none DIAGNOSTICS=false \
       ADMIN_ALLOWED_CIDRS=127.0.0.1/32,::1/128   # not from a local .env
(cd "$ROOT/backend" && exec "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT" --no-access-log) \
    > "$WORK/backend.log" 2>&1 &
BACKEND_PID=$!
for _ in $(seq 1 180); do
    curl -fsS -o /dev/null "$BASE/health" 2>/dev/null && break
    kill -0 "$BACKEND_PID" 2>/dev/null || fail "backend exited"
    sleep 1
done
curl -fsS -o /dev/null "$BASE/health" || fail "backend not ready after 180 s"

KEY="$("$PY" "$ROOT/scripts/create_participant.py" --sex F --age-years 12 --arm intervention 2>/dev/null \
       | sed -n 's/^access_key: *//p')"
[ -n "$KEY" ] || fail "create_participant.py printed no key"
# Throw-away console account (role pi): key and TOTP secret only in $WORK, removed with it.
"$PY" -I - "$ROOT" "$WORK/staff" <<'PY' || fail "cannot create the smoke console account"
import sys
sys.path.insert(0, sys.argv[1] + "/backend")
from app.config import Settings
from app.core.security import generate_staff_key, normalize_staff_key, staff_key_hmac
from app.db.models import Staff
from app.db.session import make_engine, make_sessionmaker
from app.services import staff_service
s = Settings()
key, secret = generate_staff_key(), staff_service.new_totp_secret()
engine = make_engine(s.DATABASE_URL.get_secret_value())
with make_sessionmaker(engine)() as db:
    db.add(Staff(label="smoke", role="pi", active=True, failed_attempts=0,
                 key_hmac=staff_key_hmac(normalize_staff_key(key), s.ACCESS_KEY_PEPPER.get_secret_value()),
                 totp_secret_enc=staff_service.encrypt_secret(s, secret)))
    db.commit()
engine.dispose()
open(sys.argv[2], "w").write(f"{key}\n{secret}\n")
PY
STAFF_KEY="$(sed -n 1p "$WORK/staff")"
echo "backend on port $PORT (PHOTO_CONTENT_FILTER=$PHOTO_CONTENT_FILTER, PHOTO_RECOGNIZER=none), test participant and console account created"

# ---------------------------------------------------------------- helpers
# call METHOD PATH EXPECTED_STATUS [JSON_BODY] [extra curl arguments...]
call() {
    local method=$1 path=$2 want=$3 data=${4:-}
    shift 3; [ $# -gt 0 ] && shift
    local args=(-sS -o "$BODY" -w '%{http_code}' -X "$method" "$@")
    [ -n "$data" ] && args+=(-H 'Content-Type: application/json' --data-binary "$data")
    local code
    code="$(curl "${args[@]}" "$BASE$path")" || fail "$method $path: no response"
    [ "$code" = "$want" ] || fail "$method $path: HTTP $code, expected $want: $(head -c 300 "$BODY")"
    printf 'ok   %-6s %-44s %s\n' "$method" "$path" "$code"
}
# py 'EXPRESSION' — evaluates a fixed Python expression over the last body (d)
py() { "$PY" -I -c 'import json, sys; d = json.load(open(sys.argv[1], encoding="utf-8")); print(eval(sys.argv[2]))' "$BODY" "$1"; }
check() { [ "$(py "$1")" = "True" ] || fail "$2 (body: $(head -c 300 "$BODY"))"; }
login_body() { "$PY" -I -c 'import json, sys; print(json.dumps({"access_key": sys.argv[1]}))' "$1"; }

# ---------------------------------------------------------------- the path
echo "smoke test against $BASE (today $TODAY)"

call GET /health 200
check 'd["status"] == "ok" and isinstance(d["foods"], int) and d["foods"] > 0' "health: foods must be a positive count"
echo "     foods loggable: $(py 'd["foods"]')"

call POST /auth/login 200 "$(login_body "$KEY")"
AUTH=(-H "Authorization: Bearer $(py 'd["access_token"]')")

call GET /me 200 "" "${AUTH[@]}"
check '"arm" in d and "photo_status" in d' "/me: arm and photo_status expected"

call GET /food-groups 200 "" "${AUTH[@]}"
check 'len(d) >= 11 and any(g["shown"] for g in d) and all(set(g) == {"code", "label_el", "shown", "sort"} for g in d)' \
    "/food-groups: the display groups expected"
echo "     groups: $(py 'len(d)') ($(py 'sum(1 for g in d if g["shown"])') shown)"

call GET "/foods/search?q=%CF%88%CF%89%CE%BC%CE%AF" 200 "" "${AUTH[@]}"          # q=ψωμί
check 'len(d) > 0 and all(set(f) == {"food_id", "name_el", "food_group"} for f in d)' "/foods/search: results expected"
echo "     ψωμί: $(py '", ".join(f["food_id"] for f in d[:5])')"

call POST /meals/text 200 '{"text": "φακές με ψωμί και φέτα"}' "${AUTH[@]}"
check 'sum(1 for s in d["suggestions"] if s["food_id"]) >= 3' "/meals/text: three foods expected"
echo "     suggestions: $(py '", ".join(str(s["food_id"]) for s in d["suggestions"])')"
MEAL="$("$PY" -I - "$BODY" "$TODAY" <<'PY'
import json, sys, uuid
d = json.load(open(sys.argv[1], encoding="utf-8"))
items = [{"food_id": s["food_id"], "portion": "medium", "ai_suggested": True} for s in d["suggestions"] if s["food_id"]]
print(json.dumps({"client_meal_id": str(uuid.uuid4()), "eaten_on": sys.argv[2], "meal_slot": "lunch", "source": "text",
                  "items": items, "analysis_id": d["analysis_id"]}))
PY
)"

PHOTO_WANT="${SMOKE_PHOTO_STATUS:-503}"
if [ "$PHOTO_WANT" != "skip" ]; then
    # Not a real photo: with the photo path unavailable the body is never read (503, not a rejection).
    code="$(curl -sS -o "$BODY" -w '%{http_code}' -X POST -H "Content-Type: image/jpeg" "${AUTH[@]}" \
            --data-binary $'\xff\xd8\xff\xe0' "$BASE/meals/photo")" || fail "POST /meals/photo: no response"
    [ "$code" = "$PHOTO_WANT" ] || fail "POST /meals/photo: HTTP $code, expected $PHOTO_WANT: $(head -c 300 "$BODY")"
    printf 'ok   %-6s %-44s %s %s\n' POST /meals/photo "$code" "$(head -c 60 "$BODY")"
fi

call POST /meals/confirm 201 "$MEAL" "${AUTH[@]}"
check 'd["created"] is True and d["eaten_on"] == "'"$TODAY"'"' "/meals/confirm: a new meal expected"
echo "     food groups: $(py '", ".join(d["food_groups"])')"
call POST /meals/confirm 200 "$MEAL" "${AUTH[@]}"
check 'd["created"] is False' "/meals/confirm again: idempotent replay expected"

call GET "/days?from=$TODAY&to=$TODAY" 200 "" "${AUTH[@]}"
check 'any(x["day"] == "'"$TODAY"'" for x in d)' "/days: today expected"

call GET /feedback/today 200 "" "${AUTH[@]}"
check 'set(d) == {"messages", "food_groups_today"} and len(d["food_groups_today"]) > 0' "/feedback/today: food groups expected"
echo "     messages: $(py 'len(d["messages"])') (needs 3 complete days), groups today: $(py '", ".join(d["food_groups_today"])')"

# ---------------------------------------------------------------- console login: key -> mfa_token -> TOTP (decision 2026-12-13)
call POST /auth/login 200 "$(login_body "$STAFF_KEY")"
check 'd["mfa_required"] is True and set(d) == {"mfa_required", "mfa_token", "expires_in"}' "staff key: mfa step expected"
MFA="$(py 'd["mfa_token"]')"
totp_body() { "$PY" -I -c 'import json, sys, pyotp
code = sys.argv[3] if len(sys.argv) > 3 else pyotp.TOTP(open(sys.argv[2]).read().split()[1]).now()
print(json.dumps({"mfa_token": sys.argv[1], "code": code}))' "$MFA" "$WORK/staff" "$@"; }
call POST /auth/staff/totp 401 "$(totp_body 000000)"
check 'd == {"detail": "invalid_code"}' "wrong TOTP code: invalid_code expected"
call POST /auth/staff/totp 200 "$(totp_body)"
check 'd["role"] == "pi" and d["token_type"] == "bearer"' "TOTP: console token with role pi expected"
ADMIN_AUTH=(-H "Authorization: Bearer $(py 'd["access_token"]')")
call GET /admin/alerts 401 "" "${AUTH[@]}"                        # the child token is not a console token
call GET /me 401 "" "${ADMIN_AUTH[@]}"                           # and the console token is not a child token

call GET /admin/system-status 200 "" "${ADMIN_AUTH[@]}"
check 'd["services"]["db"] == "ok" and d["foods"]["rows"] > 0 and d["foods"]["loggable"] > 0' "system-status: db ok and foods"
check 'len(d["dataset_versions"]) == 7 and all(v["sha256"] for v in d["dataset_versions"])' "system-status: 7 dataset_versions"
echo "     foods: $(py 'd["foods"]')"
echo "     dataset_versions: $(py '", ".join(f"{v["table_name"]}={v["rows"]}" for v in d["dataset_versions"])')"
echo "     photo: $(py 'd["services"]["photo_pipeline"]') $(py 'd["photo_components"]')"

# ---------------------------------------------------------------- negative checks (read-only requests)
call POST /auth/login 401 "$(login_body "WRNG-WRNG-WRNG")"
call GET /admin/system-status 401 ""
call GET /admin/system-status 401 "" -H "Authorization: Bearer wrong-admin-token"
call GET "/meals?from=$TODAY&to=$TODAY" 200 "" "${AUTH[@]}"
check 'len(d) == 1' "exactly one meal expected (replay and negative checks write nothing)"
echo "     meals today: $(py 'len(d)')"

# ---------------------------------------------------------------- deletion of one food, today only (decision 2026-12-10)
MEAL_ID="$(py 'd[0]["meal_id"]')"; ITEM_ID="$(py 'd[0]["items"][0]["item_id"]')"; N_ITEMS="$(py 'len(d[0]["items"])')"
call DELETE "/meals/$MEAL_ID/items/$ITEM_ID" 200 "" "${AUTH[@]}"
check 'd == {"meal_deleted": False}' "DELETE item: the meal keeps its other foods"
call DELETE "/meals/$MEAL_ID/items/$ITEM_ID" 404 "" "${AUTH[@]}"
call GET "/meals?from=$TODAY&to=$TODAY" 200 "" "${AUTH[@]}"
check 'len(d) == 1 and len(d[0]["items"]) == '"$((N_ITEMS - 1))" "the deleted food is left out of /meals"

# ---------------------------------------------------------------- consent withdrawal = account deletion, console only
# (decisions 2026-12-13 and 2026-12-22): the Principal Investigator deletes the code; the app has no withdrawal.
call GET /admin/participants 200 "" "${ADMIN_AUTH[@]}"
check 'len(d) == 1' "admin participants: the one test participant"
PARTICIPANT_ID="$(py 'd[0]["participant_id"]')"
call POST "/admin/participants/$PARTICIPANT_ID/withdraw" 200 "" "${ADMIN_AUTH[@]}"
check 'set(d) == {"participant_id", "withdrawn_at"}' "admin withdraw: pseudonym and date"
call POST "/admin/participants/$PARTICIPANT_ID/withdraw" 409 "" "${ADMIN_AUTH[@]}"
call GET /me 401 "" "${AUTH[@]}"
call POST /auth/login 401 "$(login_body "$KEY")"
call GET /admin/withdrawals 200 "" "${ADMIN_AUTH[@]}"
check 'len(d) == 1 and set(d[0]) == {"participant_id", "withdrawn_at"}' "admin withdrawals: one row, pseudonym and date"
"$PY" "$ROOT/scripts/apply_withdrawals.py" > "$WORK/apply.log" 2>&1 || fail "apply_withdrawals failed: $(tail -3 "$WORK/apply.log")"
grep -q "0 row(s) deleted" "$WORK/apply.log" || fail "apply_withdrawals: nothing should be left to delete: $(cat "$WORK/apply.log")"
echo "ok   apply_withdrawals.py: $(tail -1 "$WORK/apply.log")"

echo "SMOKE TEST PASSED"
