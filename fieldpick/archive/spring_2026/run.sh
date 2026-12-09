#!/bin/bash

set -e
set -o pipefail

# Usage:
#   ./run.sh                 solve + checks, then stop (rewrites data/, publishes nothing)
#   ./run.sh --publish       solve + checks, then publish. NOTE: this is a fresh
#                            re-solve — what gets published is this run's solution,
#                            not whatever data/calendar.pkl held beforehand.
#   ./run.sh --publish-only  no solve: check and publish the CURRENT data/calendar.pkl
#                            (the path for hand-tweaked schedules).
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
  echo "############################################################################################"
  echo "Running teams"
  $VENV_PYTHON fieldpick/create-teams.py

  echo "############################################################################################"
  echo "Running calendar"
  $VENV_PYTHON fieldpick/create-calendar.py


  echo "Running picks"
  echo "############################################################################################"
  $VENV_PYTHON fieldpick/pulpAAA_Juniors.py

  echo "############################################################################################"
  $VENV_PYTHON fieldpick/pulpTeeBall.py

  echo "############################################################################################"
  $VENV_PYTHON fieldpick/pulpFarmLower.py

  echo "############################################################################################"
  $VENV_PYTHON fieldpick/pulpFarmUpper.py

  echo "############################################################################################"
  $VENV_PYTHON fieldpick/pulpRookie.py

  echo "############################################################################################"
  $VENV_PYTHON fieldpick/pulpMinorsAA.py

  echo "############################################################################################"
  $VENV_PYTHON fieldpick/pulpMajors.py

  echo "############################################################################################"
  $VENV_PYTHON fieldpick/pulpChallenger.py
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
