#!/usr/bin/env bash
# Runs every test file, several at a time. Prints one line per file and the full output of any failure.
cd "$(dirname "$0")/.." || exit 1
out=$(mktemp -d); trap 'rm -rf "$out"' EXIT
jobs=$(( $(nproc) - 1 )); (( jobs < 1 )) && jobs=1; (( jobs > 8 )) && jobs=8
ls -S tests/test_*.py | xargs -P "$jobs" -I{} sh -c \
  '"${PYTHON:-.venv/bin/python}" -m pytest -q -p no:cacheprovider "$1" >"$2/$(basename "$1").log" 2>&1; echo $? >"$2/$(basename "$1").code"' _ {} "$out"
fail=0
for f in tests/test_*.py; do
  b=$(basename "$f"); code=$(cat "$out/$b.code" 2>/dev/null || echo missing)
  printf '%-28s %s\n' "$b" "$(tail -1 "$out/$b.log")"
  [ "$code" = 0 ] || { fail=1; cat "$out/$b.log"; }
done
exit $fail
