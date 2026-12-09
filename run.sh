#!/bin/bash

set -e
set -o pipefail

# Keep the Mac awake for the (long) solve: re-exec once under caffeinate so idle-sleep
# can't freeze CBC mid-run. Guarded so it can't loop, and skipped where caffeinate is
# absent (Linux/CI). caffeinate -i blocks SYSTEM sleep for this run's lifetime only —
# the display still sleeps and the global sleep setting is untouched.
if [ -z "${CAFFEINATED:-}" ] && command -v caffeinate >/dev/null 2>&1; then
  export CAFFEINATED=1
  exec caffeinate -i "$0" "$@"
fi

# --quiet silences CBC's solver progress (verbose by default). Strip it out of the
# positional args and hand it to pulpFall.py via env, so MODE parsing stays simple.
ARGS=()
for a in "$@"; do
  if [ "$a" = "--quiet" ]; then export FALL_QUIET=1; else ARGS+=("$a"); fi
done
set -- "${ARGS[@]}"

# Usage:
#   ./run.sh                 solve + checks, then stop (rewrites data/, publishes nothing)
#   ./run.sh --publish       solve + checks, then publish. NOTE: this is a fresh
#                            re-solve — what gets published is this run's solution,
#                            not whatever data/calendar.pkl held beforehand.
#   ./run.sh --publish-only  no solve: check and publish the CURRENT data/calendar.pkl
#                            (the path for hand-tweaked schedules).
#   --quiet                  (with any mode) silence CBC's solver progress, which is
#                            verbose by default. Equivalent to FALL_QUIET=1.
MODE="${1:-}"
if [ -n "$MODE" ] && [ "$MODE" != "--publish" ] && [ "$MODE" != "--publish-only" ]; then
  echo "Unknown argument: $MODE (expected --publish or --publish-only)" >&2
  exit 1
fi

VENV_PYTHON="./.venv/bin/python"
if [ ! -x "$VENV_PYTHON" ]; then
  echo "Virtualenv not found at .venv; create it first." >&2
  exit 1
fi

if [ "$MODE" != "--publish-only" ]; then
  WORK="$(mktemp -d /tmp/fieldpick-solve.XXXXXX)"
  echo "Solving in $WORK; current local schedule is preserved until checks pass."
  ./test_pipeline.sh "$PWD/.venv" "$WORK"
  # Promote only validated results. save_frame preserves previous bytes and replaces
  # each file atomically; an unsuccessful solve never touches the current schedule.
  "$VENV_PYTHON" - "$WORK" <<'PYTHON'
import sys
from pathlib import Path
sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame
for name in ("teams.pkl", "calendar.pkl"):
    save_frame(load_frame(Path(sys.argv[1]) / "data" / name), name)
PYTHON
fi

echo "############################################################################################"
$VENV_PYTHON fieldpick/checks.py

# Publishing overwrites the live in-season Google Sheet and the sportsConnect.csv
# season record, so it has to be asked for explicitly.
if [ -z "$MODE" ]; then
  echo "############################################################################################"
  echo "Solve + checks complete. Re-run as './run.sh --publish' to re-solve and publish, or"
  echo "'./run.sh --publish-only' to publish the current data/calendar.pkl without re-solving."
  exit 0
fi

# Staleness gate BEFORE the live sheet is touched: if data/calendar.pkl can't
# reproduce the season record (fewer games / missing teams), stop here rather
# than after publish.py has already overwritten the sheet. NOTE: against the
# 2026 sample record a fresh solve is EXPECTED to refuse citing Juniors —
# the record holds the original 8-team schedule (Padres withdrew, Juniors was
# re-solved with 7 teams) — that refusal is the guard working as intended.
echo "############################################################################################"
$VENV_PYTHON fieldpick/export_sportsconnect.py --check-only

echo "############################################################################################"
$VENV_PYTHON fieldpick/publish.py

# The season record is rewritten immediately after the schedule publish, before
# analysis.py's many per-tab calls, so a mid-analysis failure can't leave the
# live sheet and sportsConnect.csv divergent.
echo "############################################################################################"
$VENV_PYTHON fieldpick/export_sportsconnect.py

echo "############################################################################################"
$VENV_PYTHON fieldpick/analysis.py
