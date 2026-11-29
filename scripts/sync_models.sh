#!/usr/bin/env bash
# scripts/sync_models.sh — αντιγράφει το food gate του browser στο frontend/public/models/food_gate/ (εκτός git).
# Ελέγχει: metadata ίδιο με το αντίγραφο του git, sha256 του .onnx ίδιο με το metadata, πριν ΚΑΙ μετά την αντιγραφή.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT/models/food_gate_browser"
DST="$ROOT/frontend/public/models/food_gate"
REF="$ROOT/docs/results/food_gate_v2/food_gate_metadata.json"
META=food_gate_metadata.json

fail() { echo "ΣΦΑΛΜΑ: $*" >&2; exit 1; }

[ -f "$SRC/$META" ] || fail "λείπει το $SRC/$META"
cmp -s "$SRC/$META" "$REF" || fail "το $META διαφέρει από το $REF"
read -r FILE SHA < <(python3 -I -c 'import json, sys
b = json.load(open(sys.argv[1], encoding="utf-8"))["browser"]
print(b["file"], b["sha256"])' "$SRC/$META")
[[ "$FILE" =~ ^[A-Za-z0-9_.-]+\.onnx$ ]] || fail "μη έγκυρο όνομα μοντέλου στο metadata"

check() { echo "$SHA  $1/$FILE" | sha256sum --check --status || fail "sha256: $1/$FILE"; }

check "$SRC"
mkdir -p "$DST"
cp "$SRC/$FILE" "$SRC/$META" "$DST/"
check "$DST"
cmp -s "$DST/$META" "$REF" || fail "το αντιγραμμένο $META διαφέρει"
echo "ΟΚ: $FILE ($SHA) και $META → $DST"
