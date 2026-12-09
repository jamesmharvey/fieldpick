#!/bin/bash
# Run the full solver pipeline (teams -> calendar -> all solvers -> checks)
# in a scratch directory: no publish steps, and the repo's data/ is untouched.
# This is the safe way to verify changes end-to-end — bare ./run.sh stops
# after checks and promotes a validated calendar; its --publish modes
# push to the live Google Sheet.
#
# Usage: ./test_pipeline.sh [venv_path] [work_dir]
# Defaults: the repo's .venv and a fresh temp directory.
# Fall solves can take 1–2.5 hours; FALL_P1_LIMIT / FALL_P2_LIMIT override budgets.
#
# Run the active fall solver, matching run.sh; spring entry points are not part of this pipeline.
set -euo pipefail

if [ -z "${CAFFEINATED:-}" ] && command -v caffeinate >/dev/null 2>&1; then
  export CAFFEINATED=1
  exec caffeinate -i "$0" "$@"
fi
REPO="$(cd "$(dirname "$0")" && pwd)"
VENV="${1:-$REPO/.venv}"
WORK="${2:-$(mktemp -d /tmp/fieldpick-pipeline-test.XXXXXX)}"
PY="$VENV/bin/python"

mkdir -p "$WORK"
cd "$WORK"
echo "### work dir: $WORK"
echo "### python: $($PY --version) | pandas: $($PY -c 'import pandas; print(pandas.__version__)')"

echo "### create-teams"
"$PY" "$REPO/fieldpick/create-teams.py"
echo "### create-calendar"
"$PY" "$REPO/fieldpick/create-calendar.py"

echo "### solver: pulpFall ($(date +%H:%M:%S))"
"$PY" "$REPO/fieldpick/pulpFall.py"

echo "### checks ($(date +%H:%M:%S))"
"$PY" "$REPO/fieldpick/checks.py"

echo "### summary"
"$PY" - <<'EOF'
import pandas as pd
cf = pd.read_pickle("data/calendar.pkl")
assigned = cf[cf["Home_Team"].notna() & (cf["Home_Team"] != "")]
print(f"total slots: {len(cf)}, assigned: {len(assigned)}")
print(assigned.groupby("Division").size().to_string())
EOF
echo "### PIPELINE OK (scratch dir: $WORK)"
