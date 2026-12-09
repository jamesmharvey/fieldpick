# Fall 2026 schedule validator.
#
# Fall ball is Sunday-only, so every spring check about cross-day spacing
# (consecutive days, three-in-six, AAA Sunday blackouts, Friday 3/13) is moot and
# gone. What remains are the genuine HARD requirements the solver promises, plus a
# coach-conflict check (with the documented opening-day exceptions) and a field-spread report.
#
# Exits 1 on any HARD violation so run.sh (set -e) aborts before publishing.
# Field balance is SOFT — reported, never fatal.
#
# Spring's validator is archived at fieldpick/archive/spring_2026/checks.py.

import logging
import sys
from collections import Counter, defaultdict

import pandas as pd

from inputs import division_info, RELAX_CONFLICTS
from pulpFall import COACH_CONFLICTS
from validation import opponent_problems, field_problems

logging.basicConfig(format="%(asctime)s %(levelname)s\t%(message)s",
                    datefmt="%Y-%m-%d %H:%M:%S", level=logging.INFO)
logger = logging.getLogger()

cFrame = pd.read_pickle("data/calendar.pkl")
print(f"Loaded {len(cFrame)} slots")

games = cFrame[cFrame["Home_Team"].notna() & (cFrame["Home_Team"] != "")].copy()
failures = field_problems(games)
for problem in failures:
    print(f'  {problem}')


def _mins(t):
    h, m = (int(x) for x in t.split(":"))
    return h * 60 + m


def check_division(name, dframe, teams_expected, games_expected):
    """Hard requirements for one division's assigned games."""
    problems = []
    gp = Counter()                       # games per team
    ha = defaultdict(lambda: [0, 0])     # team -> [home, away]
    face = Counter()                     # unordered pair -> count
    perweek = defaultdict(Counter)       # week -> team -> games that week
    for _, r in dframe.iterrows():
        h, a = r["Home_Team"], r["Away_Team"]
        gp[h] += 1; gp[a] += 1
        ha[h][0] += 1; ha[a][1] += 1
        face[tuple(sorted((h, a)))] += 1
        perweek[r["Week_Name"]][h] += 1
        perweek[r["Week_Name"]][a] += 1

    if len(gp) != teams_expected:
        problems.append(f"{len(gp)} teams present, expected {teams_expected}")
    bad_counts = {t: n for t, n in gp.items() if n != games_expected}
    if bad_counts:
        problems.append(f"teams not at {games_expected} games: {bad_counts}")
    # exactly one game per team per week
    for wk, cnt in perweek.items():
        multi = {t: cnt[t] for t in gp if cnt[t] != 1}
        if multi:
            problems.append(f"{wk}: teams not playing exactly once: {multi}")
    # home/away within 1
    ha_bad = {t: (h, a) for t, (h, a) in ha.items() if abs(h - a) > 1}
    if ha_bad:
        problems.append(f"home/away diff >1: {ha_bad}")
    # Include unplayed pairings; repeated-only opponents must not look balanced.
    problems.extend(opponent_problems(dframe, teams_expected, games_expected))

    status = "OK" if not problems else "FAIL"
    print(f"  {name:<12} teams={len(gp)} games/team={games_expected} "
          f"H/A<=1 opp<=1  {status}")
    for p in problems:
        print(f"       - {p}")
        failures.append(f"{name}: {p}")


# --- the 7 standard divisions (keyed by Intended_Division) ---
STANDARD = ["Tee Ball", "Lower Farm", "Upper Farm", "Rookie",
            "Minors AAA", "Minors AA", "Majors"]
print("Hard requirements per division:")
for div in STANDARD:
    d = games[games["Intended_Division"] == div]
    check_division(div, d, division_info[div]["teams"], division_info[div]["games"])

# --- Juniors + Seniors: share the "Juniors/Seniors" slots; the real division is
#     in the Division column (each pair meets 3x, not once) ---
for div in ["Juniors", "Seniors"]:
    d = games[games["Division"] == div]
    check_division(div, d, division_info[div]["teams"], division_info[div]["games"])


# --- coach conflicts: ZERO overlapping game windows (hard) ---
def windows(team):
    w = {}
    g = games[(games["Home_Team"] == team) | (games["Away_Team"] == team)]
    for _, r in g.iterrows():
        w[r["Week_Name"]] = (_mins(r["Start"]), _mins(r["End"]))
    return w


print("\nCoach-conflict check (shared-coach teams must never overlap):")
overlaps = 0
accepted_overlaps = 0
opening_day_exceptions = {frozenset(pair) for pair in RELAX_CONFLICTS}
for a, b in COACH_CONFLICTS:
    wa, wb = windows(a), windows(b)
    for wk in set(wa) & set(wb):
        s1, e1 = wa[wk]; s2, e2 = wb[wk]
        if s1 < e2 and s2 < e1:
            # inputs.py documents approval only for AAA_05's opening-day Tepper
            # game. A relaxed solver pair is not permission for later overlaps.
            if wk == "Week 1" and frozenset((a, b)) in opening_day_exceptions:
                accepted_overlaps += 1
                print(f"  ACCEPTED opening-day overlap {a} / {b} in {wk}")
                continue
            overlaps += 1
            print(f"  OVERLAP {a} / {b} in {wk}")
            failures.append(f"coach overlap {a}/{b} {wk}")
print(f"  {overlaps} overlaps across {len(COACH_CONFLICTS)} shared-coach pairs")
print(f"  {accepted_overlaps} documented opening-day exceptions")


# --- field spread (SOFT — informational only) ---
print("\nField spread (worst = most games any team plays at one field, of 9):")
for div in STANDARD + ["Juniors", "Seniors"]:
    key = "Division" if div in ("Juniors", "Seniors") else "Intended_Division"
    d = games[games[key] == div]
    fld = defaultdict(Counter)
    for _, r in d.iterrows():
        fld[r["Home_Team"]][r["Full_Field"]] += 1
        fld[r["Away_Team"]][r["Full_Field"]] += 1
    if not fld:
        continue
    worst = max(max(cn.values()) for cn in fld.values())
    nfields = d["Full_Field"].nunique()
    print(f"  {div:<12} {nfields} fields, worst {worst}/9")


if failures:
    print(f"\n=== CHECKS FAILED ({len(failures)} hard violations) ===")
    sys.exit(1)
print("\n=== ALL HARD CHECKS PASS ===")
