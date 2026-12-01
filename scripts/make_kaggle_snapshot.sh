#!/usr/bin/env bash
# Φτιάχνει zip με ό,τι υπάρχει στο τελευταίο commit (HEAD), μαζί με COMMIT.txt, για PRIVATE dataset στο Kaggle.
# Αρνείται να τρέξει αν υπάρχουν αλλαγές χωρίς commit (και νέα αρχεία), ώστε το commit στα αποτελέσματα να λέει
# ακριβώς ποιος κώδικας έτρεξε. Δεν αλλάζει τίποτα στο git.
#
#   bash scripts/make_kaggle_snapshot.sh            -> dist/pyramid_snapshot_<commit>.zip (το dist/ είναι στο .gitignore)
#   bash scripts/make_kaggle_snapshot.sh ~/Desktop  -> σε άλλον φάκελο
set -euo pipefail

root="$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)"
out_dir="$(realpath -m "${1:-$root/dist}")"
cd "$root"

changes="$(git status --porcelain --untracked-files=all)"
if [[ -n "$changes" ]]; then
  echo "ΣΤΑΜΑΤΗΣΑ: υπάρχουν αλλαγές χωρίς commit. Κάνε πρώτα commit και ξανατρέξε το script." >&2
  echo "$changes" >&2
  exit 1
fi

commit="$(git rev-parse HEAD)"
zip="$out_dir/pyramid_snapshot_${commit:0:12}.zip"
mkdir -p "$out_dir"
git archive --format=zip --prefix=pyramid/ --add-virtual-file="pyramid/COMMIT.txt:$commit" -o "$zip" "$commit"

echo "Έτοιμο: $zip"
echo "Για το EXPECTED_COMMIT του notebook: $commit"
