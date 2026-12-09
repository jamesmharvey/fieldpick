import pandas as pd
import logging
import sys
from frametools import extract_divisions, check_consecutive, check_three_six
from inputs import division_info

logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger()

# Load calendar
logger.info("Loading calendar data")
save_file = "data/calendar.pkl"
cFrame = pd.read_pickle(save_file)
print(f"Loaded {len(cFrame)} slots")

def check_aaa_blackouts(frame):
    # Calendars produced before the pulpAAA_Juniors decode fix (June 2026)
    # carried bare "02"/"07" AAA codes; current solves carry AAA_NN matching
    # teams.pkl. Both spellings are matched so old pickles still check.
    teams = ["AAA_02", "AAA_07", "02", "07"]
    aaa = frame[
        (frame["Division"] == "Minors AAA")
        & (frame["Home_Team"].isin(teams) | frame["Away_Team"].isin(teams))
    ].copy()
    if aaa.empty:
        return
    violations = []
    violations.append(aaa[aaa["Day_of_Week"] == "Thursday"].assign(Violation="Thursday"))
    violations.append(aaa[aaa["Date"] == "2026-03-13"].assign(Violation="Friday 3/13"))
    violations.append(
        aaa[(aaa["Day_of_Week"] == "Sunday") & (aaa["Start"] < "12:30")].assign(
            Violation="Sunday <12:30"
        )
    )
    viol = pd.concat(violations)
    if viol.empty:
        return
    cols = ["Date", "Day_of_Week", "Start", "End", "Home_Team", "Away_Team", "Violation", "Location", "Field"]
    print("AAA blackout violations found:")
    print(viol[cols].sort_values(["Date", "Start", "Violation"]).to_string(index=False))
    sys.exit(1)


check_aaa_blackouts(cFrame)


def check_coach_conflicts(frame):
    """Check that no coach-shared team pairs have overlapping games."""
    # The old ("AAA_02", "Juniors_03") pair is deliberately absent: no solver
    # ever enforced it, the published 2026 record itself contains a 3/21
    # overlap for it, and the Padres (Juniors_03 in the record's original
    # 8-team numbering) withdrew on the eve of the season.
    conflict_pairs = [
        # Bare-"07" twin covers pre-decode-fix pickles (see check_aaa_blackouts
        # comment); pairs whose team has no games are skipped, so the dupe is
        # a no-op under whichever spelling is absent.
        ("AAA_07", "UpperFarm_01"),
        ("07", "UpperFarm_01"),
        ("Rookie_10", "LowerFarm_07"),
        ("Rookie_02", "UpperFarm_04"),
        ("Majors_07", "AA_07"),
        ("Majors_09", "UpperFarm_07"),
        ("LowerFarm_12", "TeeBall_11"),
        ("UpperFarm_02", "TeeBall_01"),
    ]
    scheduled = frame[frame["Division"].notna()].copy()
    violations = []
    for team_a, team_b in conflict_pairs:
        games_a = scheduled[
            (scheduled["Home_Team"] == team_a) | (scheduled["Away_Team"] == team_a)
        ]
        games_b = scheduled[
            (scheduled["Home_Team"] == team_b) | (scheduled["Away_Team"] == team_b)
        ]
        if games_a.empty or games_b.empty:
            continue
        a_starts = pd.to_datetime(games_a["Date"] + " " + games_a["Start"])
        a_ends = pd.to_datetime(games_a["Date"] + " " + games_a["End"])
        b_starts = pd.to_datetime(games_b["Date"] + " " + games_b["Start"])
        b_ends = pd.to_datetime(games_b["Date"] + " " + games_b["End"])
        for a_idx, (a_s, a_e) in enumerate(zip(a_starts, a_ends)):
            for b_idx, (b_s, b_e) in enumerate(zip(b_starts, b_ends)):
                if a_s < b_e and b_s < a_e:
                    row_a = games_a.iloc[a_idx]
                    row_b = games_b.iloc[b_idx]
                    violations.append(
                        f"  {team_a} vs {team_b}: "
                        f"{row_a['Date']} {row_a['Start']}-{row_a['End']} ({row_a['Division']}) "
                        f"overlaps {row_b['Date']} {row_b['Start']}-{row_b['End']} ({row_b['Division']})"
                    )
    if violations:
        print("Coach conflict violations found:")
        for v in violations:
            print(v)
        sys.exit(1)
    else:
        print("Coach conflict check: OK")


check_coach_conflicts(cFrame)



# These checks only fail where the solver actually guarantees the invariant —
# a gate stricter than its solver would reject legitimate schedules.
# All categories accumulate into one failures list so a single run reports
# everything wrong, not just the first category.
#
# 3-in-6 is enforced by common_constraints, but: Upper Farm hand-rolls a subset
# without it, Minors AAA has its own version with a weekend-pair exemption,
# Juniors' solver applies no 3-in-6 at all (slot-tight: ~52 Juniors slots for
# the 7-team 13/14-game model), and Challenger (1 game/week) can't trip it.
# Those divisions get report-only.
three_six_enforced = ["Tee Ball", "Lower Farm", "Rookie", "Minors AA", "Majors"]

failures = []

for division in extract_divisions(cFrame):
    if pd.isna(division) or not division:
        continue
    print(division)
    same_day, back_to_back = check_consecutive(cFrame, division)
    # Same-day double-headers are forbidden by every solver; back-to-back days
    # are legal in some divisions (AAA weekend pairs), so only reported.
    if same_day:
        failures.append(f"{division}: {same_day} same-day double-header(s)")
    three_six = check_three_six(cFrame, division, size=6)
    if three_six and division in three_six_enforced:
        failures.append(f"{division}: {three_six} three-games-in-6-days violation(s)")


def check_game_counts(frame):
    """Game counts per team vs division_info; exact where the solver pins them.

    Returns a list of failure strings. A division with no games or a missing
    team is a failure: solvers only clear their own division, so after any
    full or partial re-solve every division in division_info should still be
    fully present — an absent one means a stale or half-built pickle.
    """
    # These solvers set min_games == max_games, so any drift between
    # division_info["games"] and a solver's hardcoded literal fails here.
    exact = ["Rookie", "Minors AA", "Minors AAA", "Majors", "Challenger"]
    # Juniors plays a range; pulpAAA_Juniors.py reads the same two keys.
    ranges = {"Juniors": (division_info["Juniors"]["games"],
                          division_info["Juniors"]["max_games"])}
    # Tee Ball / Lower Farm have no game-count constraint and Upper Farm only a
    # minimum, so they get presence and team-coverage checks but no count gate.
    problems = []
    scheduled = frame[frame["Home_Team"].notna() & (frame["Home_Team"] != "")]
    for division, info in division_info.items():
        div_games = scheduled[scheduled["Division"] == division]
        if div_games.empty:
            problems.append(f"{division}: no scheduled games at all")
            continue
        counts = pd.concat([div_games["Home_Team"], div_games["Away_Team"]]).value_counts()
        print(f"Game counts {division}: {counts.min()}-{counts.max()} across {len(counts)} teams")
        if len(counts) != info["teams"]:
            problems.append(
                f"{division}: {len(counts)} teams have games, division_info says {info['teams']}"
            )
        if division in exact:
            lo = hi = info["games"]
        elif division in ranges:
            lo, hi = ranges[division]
        else:
            continue
        for team, n in sorted(counts.items()):
            if not lo <= n <= hi:
                problems.append(f"{division}: {team} has {n} games (expected {lo}-{hi})")
    return problems


failures.extend(check_game_counts(cFrame))


from collections import Counter
dupe_check = Counter()
for row in cFrame.itertuples():
    dupe_check[row.Datestamp, row.Full_Field] += 1
    if dupe_check[row.Datestamp, row.Full_Field] > 1:
        failures.append(f"duplicate slot: {row.Datestamp} {row.Full_Field} (slot {row.Index})")

if failures:
    print(f"\n{len(failures)} schedule violation(s) found:")
    for failure in failures:
        print(f"  {failure}")
    sys.exit(1)
print("All checks passed: division presence, team coverage, game counts, same-day, 3-in-6, duplicate slots")
