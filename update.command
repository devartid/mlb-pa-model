#!/bin/bash
# Mac launcher: double-click to run `python -m mlbmodel update`.
# A thin wrapper; all logic lives in the mlbmodel package (see SPEC.md).
# Extra arguments are passed through, e.g. ./update.command --force-retrain
set -uo pipefail

cd "$(dirname "$0")" || exit 1

pause() {
  echo
  read -r -n 1 -s -p "Press any key to close this window..."
  echo
}

fail() {
  echo
  echo "ERROR: $1"
  pause
  exit 1
}

find_python() {
  local candidate
  for candidate in python3.12 /opt/homebrew/bin/python3.12 /usr/local/bin/python3.12 python3; do
    if command -v "$candidate" >/dev/null 2>&1 &&
       "$candidate" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' 2>/dev/null; then
      echo "$candidate"
      return 0
    fi
  done
  return 1
}

# Create .venv only if it does not exist; otherwise use it as is (no upgrades).
if [ ! -x ".venv/bin/python" ]; then
  PY="$(find_python)" || fail "Python 3.12 was not found. Install it (for example: brew install python@3.12) and run again."
  echo "First run: creating .venv with $PY and installing requirements.txt (this takes a few minutes)..."
  if ! "$PY" -m venv .venv || ! .venv/bin/python -m pip install -r requirements.txt; then
    rm -rf .venv
    fail "Setting up .venv failed (see the messages above). It was removed so the next run starts clean."
  fi
fi

.venv/bin/python -m mlbmodel update "$@"
STATUS=$?

last_run_field() {
  .venv/bin/python -c 'import json, sys; print(json.load(open(sys.argv[1])).get(sys.argv[2], ""))' \
    logs/last_run.json "$1" 2>/dev/null
}

echo
if [ "$STATUS" -eq 0 ]; then
  REPORT="$(last_run_field report_html)"
  if [ -n "$REPORT" ] && [ -f "$REPORT" ]; then
    echo "Update finished. Opening $REPORT"
    open "$REPORT"
  else
    echo "Update finished. No report was written."
  fi
else
  echo "ERROR: update failed with exit code $STATUS. See the message above."
  LOG_FILE="$(last_run_field log_file)"
  if [ -n "$LOG_FILE" ]; then
    echo "Log file: $LOG_FILE"
  fi
fi

pause
exit "$STATUS"
