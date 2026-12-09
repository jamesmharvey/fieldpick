import pandas as pd
import logging
from frametools import (
    balance_home_away,
    list_teams_for_division,
    assign_row,
    clear_division,
    load_frame,
    save_frame,
)
from inputs import division_info

from pulp import LpProblem, LpMaximize, lpSum
from collections import Counter
import sys

from pulpFunctions import (
    one_game_per_slot,
    cannot_play_yourself,
    no_back_to_back,
    limit_games_per_day,
    limit_weekday_games_per_week,
    everyone_plays_week1,
    limit_faceoffs,
    minimum_faceoffs,
    limit_games_per_week,
    balance_field,
    balance_field_group,
    balance_slot_group,
    balance_fields,
    minimum_games_per_team,
    maximum_games_per_team,
    min_weekends,
    balance_home_away_lp,
    solveMe,
)

logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger()

# Load data
cFrame = load_frame("data/calendar.pkl")
tFrame = load_frame("data/teams.pkl")

pd.set_option("display.max_rows", None)

cleanFrame = cFrame[cFrame["Week_Number"] != "UNKNOWN"].copy()

############################################################################################################
# AAA SETUP
############################################################################################################

aaa_division = "Minors AAA"
aaa_teams = list_teams_for_division(aaa_division, tFrame)
aaa_duration = division_info[aaa_division]["time_length"]
aaa_games_per_team = division_info[aaa_division]["games"]

aaa_duration_correct = cleanFrame["Time_Length"] == aaa_duration
aaa_valid_week = pd.isna(cleanFrame["Week_Number"]) == False
aaa_correct_time = aaa_duration_correct & aaa_valid_week

aaa_division_same = cleanFrame["Division"] == aaa_division
aaa_division_not_set = pd.isna(cleanFrame["Division"]) == True
aaa_slot_good = aaa_division_same | aaa_division_not_set

aaa_prescribed = cleanFrame["Intended_Division"].isin([aaa_division])
print(f"AAA Prescribed Slots: {aaa_prescribed.sum()}")

aaa_slot_mask = aaa_correct_time & aaa_slot_good & aaa_prescribed
aaa_working = cleanFrame[aaa_slot_mask]

if len(aaa_working) < 1:
    print(f"No slots found for {aaa_division}")
    sys.exit(1)

aaa_days_of_year = aaa_working["Day_of_Year"].unique()
aaa_weeks = aaa_working["Week_Name"].unique()
aaa_slot_ids = aaa_working.index
print(f"AAA Usable Slots: {len(aaa_working)}")

############################################################################################################
# JUNIORS SETUP
############################################################################################################

jun_division = "Juniors"
jun_teams = list_teams_for_division(jun_division, tFrame)
jun_duration = "180"
jun_min_games = division_info[jun_division]["games"]
jun_max_games = division_info[jun_division]["max_games"]

jun_duration_correct = cleanFrame["Time_Length"] == jun_duration
jun_valid_week = pd.isna(cleanFrame["Week_Number"]) == False
jun_correct_time = jun_duration_correct & jun_valid_week

jun_division_same = cleanFrame["Division"] == jun_division
jun_division_not_set = pd.isna(cleanFrame["Division"]) == True
jun_slot_good = jun_division_same | jun_division_not_set

jun_prescribed = cleanFrame["Intended_Division"] == jun_division
print(f"Juniors Prescribed Slots: {jun_prescribed.sum()}")

jun_slot_mask = jun_correct_time & jun_slot_good & jun_prescribed
jun_working = cleanFrame[jun_slot_mask]

if len(jun_working) < 1:
    print(f"No slots found for {jun_division}")
    sys.exit(1)

jun_days_of_year = jun_working["Day_of_Year"].unique()
jun_weeks = jun_working["Week_Name"].unique()
jun_slot_ids = jun_working.index
print(f"Juniors Usable Slots: {len(jun_working)}")

############################################################################################################
# LP PROBLEM + VARIABLES
############################################################################################################

aaa_combinations = [(s, h, a) for s in aaa_slot_ids for h in aaa_teams for a in aaa_teams]
prob = LpProblem("League_Scheduling_AAA_Juniors", LpMaximize)

aaa_vars = prob.add_variable_dicts("AAA", aaa_combinations, cat="Binary")

jun_combinations = [(s, h, a) for s in jun_slot_ids for h in jun_teams for a in jun_teams]
jun_vars = prob.add_variable_dicts("JUN", jun_combinations, cat="Binary")


# Objective: maximize both divisions' games, AAA prefers Tepper over Fort Scott
aaa_tepper_slots = aaa_working[aaa_working["Full_Field"] == "Tepper - Field 1"].index
aaa_fort_scott_slots = aaa_working[aaa_working["Full_Field"].str.contains("Fort Scott", na=False)].index
prob += (
    lpSum([aaa_vars])
    + lpSum([aaa_vars[i, h, a] for i in aaa_tepper_slots for h in aaa_teams for a in aaa_teams])
    - lpSum([aaa_vars[i, h, a] for i in aaa_fort_scott_slots for h in aaa_teams for a in aaa_teams])
    + lpSum([jun_vars]),
    "Max games both divisions",
)

############################################################################################################
# AAA CONSTRAINTS
############################################################################################################

prob = one_game_per_slot(prob, aaa_vars, aaa_teams, aaa_slot_ids)
prob = cannot_play_yourself(prob, aaa_vars, aaa_teams, aaa_slot_ids)
prob = no_back_to_back(prob, aaa_days_of_year, aaa_working, aaa_vars, aaa_teams, allow_weekend_backtoback=True)
prob = limit_games_per_day(prob, aaa_days_of_year, aaa_working, aaa_vars, aaa_teams, limit=1)
prob = limit_weekday_games_per_week(prob, aaa_teams, aaa_working, aaa_vars, limit=1)
prob = everyone_plays_week1(prob, aaa_teams, aaa_working, aaa_vars, limit=1)

# BackToBack auxiliary variables for AAA b2b weekend handling
aaa_filtered_b2b = aaa_working[aaa_working["Week_Number"] != "1"]
aaa_b2b_week_names = aaa_filtered_b2b["Week_Name"].unique()

b2b_vars = prob.add_variable_dicts(
    "BackToBack",
    [(team, week) for team in aaa_teams for week in aaa_b2b_week_names],
    cat="Binary",
)

valid_b2b_weeks = {}
for team in aaa_teams:
    valid_b2b_weeks[team] = []
    for week in aaa_b2b_week_names:
        sat_wk = aaa_filtered_b2b[
            (aaa_filtered_b2b["Week_Name"] == week)
            & (aaa_filtered_b2b["Day_of_Week"] == "Saturday")
        ].index
        sun_wk = aaa_filtered_b2b[
            (aaa_filtered_b2b["Week_Name"] == week)
            & (aaa_filtered_b2b["Day_of_Week"] == "Sunday")
        ].index
        if len(sat_wk) == 0 or len(sun_wk) == 0:
            continue
        valid_b2b_weeks[team].append(week)
        sat_games = (
            lpSum([aaa_vars[i, team, k] for i in sat_wk for k in aaa_teams])
            + lpSum([aaa_vars[i, k, team] for i in sat_wk for k in aaa_teams])
        )
        sun_games = (
            lpSum([aaa_vars[i, team, k] for i in sun_wk for k in aaa_teams])
            + lpSum([aaa_vars[i, k, team] for i in sun_wk for k in aaa_teams])
        )
        prob += b2b_vars[team, week] >= sat_games + sun_games - 1, f"BackToBack_lower_{team}_{week}"
        prob += b2b_vars[team, week] <= sat_games, f"BackToBack_sat_{team}_{week}"
        prob += b2b_vars[team, week] <= sun_games, f"BackToBack_sun_{team}_{week}"
    if valid_b2b_weeks[team]:
        prob += (
            lpSum([b2b_vars[team, week] for week in valid_b2b_weeks[team]]) <= 1,
            f"Max_BackToBack_Weekends_{team}",
        )

# No 3-in-4
for day in aaa_days_of_year:
    day_int = int(day)
    window_days = [str(day_int + offset) for offset in range(4)]
    window_slot_ids = aaa_working[aaa_working["Day_of_Year"].isin(window_days)].index
    if len(window_slot_ids) == 0:
        continue
    for j in aaa_teams:
        prob += (
            lpSum([aaa_vars[i, j, k] for i in window_slot_ids for k in aaa_teams])
            + lpSum([aaa_vars[i, k, j] for i in window_slot_ids for k in aaa_teams])
            <= 2,
            f"AAA_Max_three_four_{day}_team_{j}",
        )

# 3-in-6 with per-team b2b exemption
for day in aaa_days_of_year:
    day_int = int(day)
    window_days = [str(day_int + offset) for offset in range(6)]

    all_window_rows = pd.concat(
        [aaa_working[aaa_working["Day_of_Year"] == d] for d in window_days
         if not aaa_working[aaa_working["Day_of_Year"] == d].empty]
    )
    if all_window_rows.empty:
        continue

    b2b_weeks_in_window = []
    for wk in all_window_rows["Week_Name"].unique():
        wk_rows = all_window_rows[all_window_rows["Week_Name"] == wk]
        wk_days_set = set(wk_rows["Day_of_Week"].unique())
        if "Saturday" in wk_days_set and "Sunday" in wk_days_set:
            b2b_weeks_in_window.append(wk)

    window_slot_ids = all_window_rows.index

    for j in aaa_teams:
        games_in_window = (
            lpSum([aaa_vars[i, j, k] for i in window_slot_ids for k in aaa_teams])
            + lpSum([aaa_vars[i, k, j] for i in window_slot_ids for k in aaa_teams])
        )
        if b2b_weeks_in_window:
            applicable = [wk for wk in b2b_weeks_in_window if wk in valid_b2b_weeks.get(j, [])]
            if applicable:
                b2b_bonus = lpSum([b2b_vars[j, wk] for wk in applicable])
                prob += (
                    games_in_window <= 2 + b2b_bonus,
                    f"AAA_Max_three_six_b2b_{day}_team_{j}",
                )
            else:
                prob += games_in_window <= 2, f"AAA_Max_three_six_no_b2b_{day}_team_{j}"
        else:
            prob += games_in_window <= 2, f"AAA_Max_three_six_no_b2b_{day}_team_{j}"

# AAA division-specific
prob = minimum_faceoffs(prob, aaa_vars, aaa_teams, aaa_slot_ids, limit=1)
prob = limit_faceoffs(prob, aaa_vars, aaa_teams, aaa_slot_ids, limit=2)
prob = limit_games_per_week(prob, aaa_weeks, aaa_working, aaa_vars, aaa_teams, limit=2)
prob = balance_home_away_lp(prob, aaa_teams, aaa_slot_ids, aaa_vars, max_diff=1)
prob = minimum_games_per_team(prob, aaa_teams, aaa_vars, aaa_slot_ids, min_games=aaa_games_per_team)
prob = maximum_games_per_team(prob, aaa_teams, aaa_vars, aaa_slot_ids, max_games=aaa_games_per_team)

aaa_blackout_teams = ["AAA_07", "AAA_02"]

# AAA Tepper balance
aaa_tepper_field_slots = aaa_working[aaa_working["Full_Field"] == "Tepper - Field 1"].index
for team in aaa_teams:
    tepper_appearances = (
        lpSum([aaa_vars[i, team, k] for i in aaa_tepper_field_slots for k in aaa_teams])
        + lpSum([aaa_vars[i, k, team] for i in aaa_tepper_field_slots for k in aaa_teams])
    )
    if team not in aaa_blackout_teams:
        prob += tepper_appearances >= 4, f"AAA_min_tepper_{team}"
        prob += tepper_appearances <= 10, f"AAA_max_tepper_{team}"

prob += (
    lpSum([aaa_vars[i, "AAA_02", k] for i in aaa_tepper_field_slots for k in aaa_teams])
    + lpSum([aaa_vars[i, k, "AAA_02"] for i in aaa_tepper_field_slots for k in aaa_teams])
    - lpSum([aaa_vars[i, "AAA_07", k] for i in aaa_tepper_field_slots for k in aaa_teams])
    - lpSum([aaa_vars[i, k, "AAA_07"] for i in aaa_tepper_field_slots for k in aaa_teams])
    <= 4, "AAA_blackout_tepper_diff_1"
)
prob += (
    lpSum([aaa_vars[i, "AAA_07", k] for i in aaa_tepper_field_slots for k in aaa_teams])
    + lpSum([aaa_vars[i, k, "AAA_07"] for i in aaa_tepper_field_slots for k in aaa_teams])
    - lpSum([aaa_vars[i, "AAA_02", k] for i in aaa_tepper_field_slots for k in aaa_teams])
    - lpSum([aaa_vars[i, k, "AAA_02"] for i in aaa_tepper_field_slots for k in aaa_teams])
    <= 4, "AAA_blackout_tepper_diff_2"
)

# AAA Tepper home/away balance
for team in aaa_teams:
    tepper_home = lpSum([aaa_vars[i, team, k] for i in aaa_tepper_field_slots for k in aaa_teams])
    tepper_away = lpSum([aaa_vars[i, k, team] for i in aaa_tepper_field_slots for k in aaa_teams])
    prob += tepper_home - tepper_away <= 1, f"AAA_tepper_ha_balance_pos_{team}"
    prob += tepper_away - tepper_home <= 1, f"AAA_tepper_ha_balance_neg_{team}"

# AAA field balance
prob = balance_fields(prob, aaa_teams, aaa_games_per_team, aaa_working, aaa_vars, fudge=4)

prob = min_weekends(prob, aaa_teams, aaa_working, aaa_vars, min=7)

# AAA_07/UpperFarm_01 coach conflict handled by UpperFarm solver (runs after this)

# AAA blackout days
aaa_no_thursday = aaa_working[aaa_working["Day_of_Week"] == "Thursday"].index
aaa_friday_3_13 = aaa_working[aaa_working["Date"] == "2026-03-13"].index
aaa_early_sunday = aaa_working[
    (aaa_working["Day_of_Week"] == "Sunday") & (aaa_working["Start"] < "12:30")
].index
aaa_restricted = aaa_no_thursday.union(aaa_friday_3_13).union(aaa_early_sunday)
for team in aaa_blackout_teams:
    prob += (
        (
            lpSum([aaa_vars[i, team, k] for i in aaa_restricted for k in aaa_teams])
            + lpSum([aaa_vars[i, k, team] for i in aaa_restricted for k in aaa_teams])
        )
        == 0,
        f"AAA_blackout_{team}_days",
    )

############################################################################################################
# JUNIORS CONSTRAINTS
############################################################################################################

prob = one_game_per_slot(prob, jun_vars, jun_teams, jun_slot_ids)
prob = cannot_play_yourself(prob, jun_vars, jun_teams, jun_slot_ids)
prob = no_back_to_back(prob, jun_days_of_year, jun_working, jun_vars, jun_teams, allow_weekend_backtoback=False)
prob = limit_games_per_day(prob, jun_days_of_year, jun_working, jun_vars, jun_teams, limit=1)
prob = limit_weekday_games_per_week(prob, jun_teams, jun_working, jun_vars, limit=2)
prob = everyone_plays_week1(prob, jun_teams, jun_working, jun_vars, limit=1)

# Juniors division-specific (7 teams, 13-14 games each)
prob = minimum_faceoffs(prob, jun_vars, jun_teams, jun_slot_ids, limit=2)
prob = limit_faceoffs(prob, jun_vars, jun_teams, jun_slot_ids, limit=3)
prob = limit_games_per_week(prob, jun_weeks, jun_working, jun_vars, jun_teams, limit=2)
prob = minimum_games_per_team(prob, jun_teams, jun_vars, jun_slot_ids, min_games=jun_min_games)
prob = maximum_games_per_team(prob, jun_teams, jun_vars, jun_slot_ids, max_games=jun_max_games)
prob = balance_home_away_lp(prob, jun_teams, jun_slot_ids, jun_vars, max_diff=1)

# Juniors field balance — good fields are Paul Goode Main, West Sunset D1, West Sunset D2
jun_good_fields = ["Paul Goode - Main", "West Sunset - Field 1", "West Sunset - D2"]
prob = balance_field_group(
    prob, jun_teams, jun_min_games, jun_working, jun_vars, jun_good_fields, fudge=0, variation="JUN_GOOD_FIELDS"
)

# Day-of-week balance (Wednesday and Friday)
jun_wednesday_slots = jun_working[jun_working["Day_of_Week"] == "Wednesday"].index
jun_friday_slots = jun_working[jun_working["Day_of_Week"] == "Friday"].index
prob = balance_slot_group(
    prob, jun_teams, jun_min_games, jun_working, jun_vars, jun_wednesday_slots, fudge=1, variation="JUN_WEDNESDAY"
)
prob = balance_slot_group(
    prob, jun_teams, jun_min_games, jun_working, jun_vars, jun_friday_slots, fudge=0, variation="JUN_FRIDAY"
)

# Individual field balance
crocker = "Crocker Amazon - D2"
prob = balance_field(prob, jun_teams, jun_min_games, jun_working, jun_vars, crocker, fudge=1, variation="JUN_CROCKER")
crocker_slots = jun_working[jun_working["Full_Field"] == crocker].index
for team in jun_teams:
    prob += (
        lpSum([jun_vars[i, team, k] for i in crocker_slots for k in jun_teams])
        + lpSum([jun_vars[i, k, team] for i in crocker_slots for k in jun_teams])
    ) <= 2, f"JUN_max_crocker_{team}"

paul_goode = "Paul Goode - Main"
prob = balance_field(prob, jun_teams, jun_min_games, jun_working, jun_vars, paul_goode, fudge=0, variation="JUN_PAUL_GOODE")
west_sunset_d2 = "West Sunset - D2"
prob = balance_field(prob, jun_teams, jun_min_games, jun_working, jun_vars, west_sunset_d2, fudge=1, variation="JUN_WEST_SUNSET_D2")
mccoppin = "McCoppin - Field 1"
prob = balance_field(prob, jun_teams, jun_min_games, jun_working, jun_vars, mccoppin, fudge=2, variation="JUN_MCCOPPIN")

# Min 1 game at each West Sunset field per team
west_sunset_d1 = "West Sunset - Field 1"
ws_d1_slots = jun_working[jun_working["Full_Field"] == west_sunset_d1].index
ws_d2_slots = jun_working[jun_working["Full_Field"] == west_sunset_d2].index
for team in jun_teams:
    prob += (
        lpSum([jun_vars[i, team, k] for i in ws_d1_slots for k in jun_teams])
        + lpSum([jun_vars[i, k, team] for i in ws_d1_slots for k in jun_teams])
    ) >= 1, f"JUN_min_WSD1_{team}"
    prob += (
        lpSum([jun_vars[i, team, k] for i in ws_d2_slots for k in jun_teams])
        + lpSum([jun_vars[i, k, team] for i in ws_d2_slots for k in jun_teams])
    ) >= 1, f"JUN_min_WSD2_{team}"

# Max 1 game at Big Rec Graham per team
graham = "Big Rec - Graham"
graham_slots = jun_working[jun_working["Full_Field"] == graham].index
for team in jun_teams:
    prob += (
        lpSum([jun_vars[i, team, k] for i in graham_slots for k in jun_teams])
        + lpSum([jun_vars[i, k, team] for i in graham_slots for k in jun_teams])
    ) <= 1, f"JUN_max_graham_{team}"

# Max 1 game at Moscone per team
moscone = "Moscone - D4"
moscone_slots = jun_working[jun_working["Full_Field"] == moscone].index
for team in jun_teams:
    prob += (
        lpSum([jun_vars[i, team, k] for i in moscone_slots for k in jun_teams])
        + lpSum([jun_vars[i, k, team] for i in moscone_slots for k in jun_teams])
    ) <= 1, f"JUN_max_moscone_{team}"

prob = balance_fields(prob, jun_teams, jun_min_games, jun_working, jun_vars, fudge=4)

# Juniors 4/25 blackout. NOTE: these codes are the 7-team re-solve's own
# numbering, which likely differs from the record's original 8-team codes
# (see inputs.py) — do not equate this file's Juniors_NN with the record's.
jun_4_25_slots = jun_working[jun_working["Date"] == "2026-04-25"].index
jun_blackout_teams = ["Juniors_05", "Juniors_06", "Juniors_07"]
for team in jun_blackout_teams:
    prob += (
        (
            lpSum([jun_vars[i, team, k] for i in jun_4_25_slots for k in jun_teams])
            + lpSum([jun_vars[i, k, team] for i in jun_4_25_slots for k in jun_teams])
        )
        == 0,
        f"JUN_blackout_{team}_4_25",
    )

# No cross-division coach conflicts for Juniors (the Padres — Juniors_03 in
# the record's ORIGINAL 8-team numbering, not this file's — dropped out)

############################################################################################################
# SOLVE
############################################################################################################

# Combined solve — use the larger slot set for display
all_working = pd.concat([aaa_working, jun_working])
prob = solveMe(prob, all_working, time_limit=180)

############################################################################################################
# ASSIGN AAA RESULTS
############################################################################################################

clear_division(cFrame, aaa_division)

aaa_check = Counter()
for v in prob.variables():
    if v.varValue > 0 and v.name.startswith("AAA_"):
        # removeprefix, NOT replace: replace("AAA_","") also strips the prefix
        # from the AAA_NN team codes inside the name, mangling them to bare "NN"
        # (the published 2026 record inherited that bare-code scheme).
        d = v.name.removeprefix("AAA_").replace(",_", ",").replace("'", "").replace("(", "").replace(")", "")
        parts = d.split(",")
        if len(parts) != 3:
            continue
        (id, home, away) = parts
        try:
            id = int(id)
        except ValueError:
            continue
        aaa_check[home] += 1
        aaa_check[away] += 1
        aaa_check["total"] += 1

print(f"\n--- {aaa_division} ---")
for foo in aaa_check:
    print(f"{foo}: {aaa_check[foo]}")

for v in prob.variables():
    if v.varValue > 0 and v.name.startswith("AAA_"):
        # removeprefix, NOT replace: replace("AAA_","") also strips the prefix
        # from the AAA_NN team codes inside the name, mangling them to bare "NN"
        # (the published 2026 record inherited that bare-code scheme).
        d = v.name.removeprefix("AAA_").replace(",_", ",").replace("'", "").replace("(", "").replace(")", "")
        parts = d.split(",")
        if len(parts) != 3:
            continue
        (id, home, away) = parts
        try:
            id = int(id)
        except ValueError:
            continue
        assign_row(cFrame, id, aaa_division, home, away, safe=False)

############################################################################################################
# ASSIGN JUNIORS RESULTS
############################################################################################################

clear_division(cFrame, jun_division)

jun_check = Counter()
for v in prob.variables():
    if v.varValue > 0 and v.name.startswith("JUN_"):
        d = v.name.removeprefix("JUN_").replace(",_", ",").replace("'", "").replace("(", "").replace(")", "")
        parts = d.split(",")
        if len(parts) != 3:
            continue
        (id, home, away) = parts
        try:
            id = int(id)
        except ValueError:
            continue
        jun_check[home] += 1
        jun_check[away] += 1
        jun_check["total"] += 1

print(f"\n--- {jun_division} ---")
for foo in jun_check:
    print(f"{foo}: {jun_check[foo]}")

for v in prob.variables():
    if v.varValue > 0 and v.name.startswith("JUN_"):
        d = v.name.removeprefix("JUN_").replace(",_", ",").replace("'", "").replace("(", "").replace(")", "")
        parts = d.split(",")
        if len(parts) != 3:
            continue
        (id, home, away) = parts
        try:
            id = int(id)
        except ValueError:
            continue
        assign_row(cFrame, id, jun_division, home, away, safe=False)

# Balance hack
for i in range(100):
    balance_home_away(cFrame)

save_frame(cFrame, "calendar.pkl")
