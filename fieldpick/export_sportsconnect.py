"""Export the root sportsConnect.csv season record from data/calendar.pkl.

Output format (SportsConnect upload): SortOrder,RoundNo,HomeTeam,AwayTeam,
MatchDate,StartTime,EndTime,Location,Field.

sportsConnect.csv is the authoritative season record that
prepare_sportsconnect.py builds the upload files from; the export rewrites
it to exactly the pickle's assigned games.

Staleness guard: the export refuses if the existing record holds more games
than the pickle yields, or teams the pickle lacks — a pickle that can't
reproduce the record is usually stale, and the record should only ever
shrink deliberately. --force overwrites anyway; review with
`git diff sportsConnect.csv` afterwards. --check-only runs the guard and
writes nothing — run.sh uses it to refuse BEFORE publish.py touches the
live sheet (the real export runs after the publish, so the sheet and
record move together).

Team labels on both sides go through frametools.normalize_team, so the
legacy bare AAA codes in the 2026 sample record match current AAA_NN
calendars.

Known sample-data state (kept on purpose as guard-exercise data): the
tracked record's Juniors block is the ORIGINAL 8-team schedule — the Padres
withdrew on the eve of the 2026 season and Juniors was re-solved standalone
with 7 teams, but the record was never regenerated. A fresh-solve export
therefore refuses citing Juniors_08, which is the guard working as intended.
Do NOT "resolve" this with --force: the 2026 record is a historical
artifact no current pickle can reproduce (a fresh solve's other divisions
are a new, never-published LP solution), and nothing needs it regenerated.
--force exists for deliberate re-baselines, e.g. a season rollover.

Paths are cwd-relative BY DESIGN (pipeline stages stay scratch-testable —
see test_pipeline.sh), so run from the repo root. If the cwd has no record
to compare against (the usual wrong-cwd symptom) the export refuses unless
--force says a brand-new record is intended; a stray record copy in the
wrong cwd is the one wrong-cwd case this cannot catch.

This used to be a side effect of analysis.py; it was split out so refreshing
the Analysis tabs can't silently rewrite the season record.
"""

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

from frametools import load_frame, normalize_team

logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger()

# Calendar column -> SportsConnect upload column, in upload order.
COLUMN_MAP = {
    "Week_Number": "RoundNo",
    "Home_Team": "HomeTeam",
    "Away_Team": "AwayTeam",
    "Date": "MatchDate",
    "Start": "StartTime",
    "End": "EndTime",
    "Location": "Location",
    "Field": "Field",
}

OUTPUT = "sportsConnect.csv"


def teams_in(frame):
    """Normalized team codes appearing in a record-schema frame."""
    return set(frame["HomeTeam"].map(normalize_team)) | set(
        frame["AwayTeam"].map(normalize_team)
    )


def check_staleness(scFrame, old):
    """Exit 1 if the pickle looks stale vs the existing record."""
    lost_teams = teams_in(old) - teams_in(scFrame)
    if len(scFrame) < len(old) or lost_teams:
        parts = [
            f"Refusing to overwrite {OUTPUT}: it holds {len(old)} games but"
            f" data/calendar.pkl yields {len(scFrame)}"
        ]
        if lost_teams:
            parts.append(f", losing teams {', '.join(sorted(lost_teams))}")
        parts.append(
            " — the pickle looks stale. --force overwrites, but ONLY for a"
            " deliberate re-baseline (e.g. a season rollover); read this"
            " module's docstring first, and review with"
            " 'git diff sportsConnect.csv' afterwards."
        )
        logger.error("".join(parts))
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,  # "--f" must never mean --force
    )
    parser.add_argument("--check-only", action="store_true",
                        help="run the staleness guard and write nothing")
    parser.add_argument("--force", action="store_true",
                        help="skip the guard; rewrite the record to exactly this pickle")
    args = parser.parse_args()
    if args.check_only and args.force:
        parser.error("--check-only with --force would skip the very check it reports")

    existing = Path(OUTPUT)
    if not existing.exists() and not args.force:
        # The record always exists where this is meant to run; its absence
        # usually means the wrong cwd — refuse rather than silently skip the
        # guard and start a divergent record here.
        logger.error(
            f"No {OUTPUT} in the current directory ({Path.cwd()}) — wrong cwd? "
            "The season record lives at the repo root: run from there. If a "
            "brand-new record IS intended (fresh clone, season rollover), run "
            "the solvers first (data/calendar.pkl is not in git), then "
            "'python fieldpick/export_sportsconnect.py --force' once by hand."
        )
        sys.exit(1)

    try:
        cFrame = load_frame("data/calendar.pkl")
    except FileNotFoundError:
        logger.error(
            "No data/calendar.pkl here — it is not in git; run the solver "
            "pipeline first (./run.sh from the repo root writes it)."
        )
        sys.exit(1)
    scFrame = cFrame[list(COLUMN_MAP)].copy()
    scFrame.dropna(subset=["Home_Team"], inplace=True)
    scFrame = scFrame.rename(columns=COLUMN_MAP)
    scFrame.index.name = "SortOrder"

    if scFrame.empty:
        logger.error("data/calendar.pkl has no assigned games — nothing to export.")
        sys.exit(1)

    if existing.exists() and not args.force:
        check_staleness(scFrame, pd.read_csv(existing))

    if args.check_only:
        logger.info(
            f"{OUTPUT} staleness check passed ({len(scFrame)} games in data/calendar.pkl)"
        )
        return

    out = scFrame.reset_index()
    out.to_csv(OUTPUT, index=False)
    logger.info(f"Wrote {OUTPUT} ({len(out)} games)")


if __name__ == "__main__":
    main()
