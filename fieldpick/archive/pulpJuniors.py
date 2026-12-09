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

from pulp import LpProblem, LpVariable, LpMaximize, lpSum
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
# JUNIORS SETUP
############################################################################################################

division = "Juniors"
teams = list_teams_for_division(division, tFrame)
duration = "180"
min_games = 13
max_games = 14

duration_correct = cleanFrame["Time_Length"] == duration
valid_week_number = pd.isna(cleanFrame["Week_Number"]) == False
correct_time = duration_correct & valid_week_number

division_same = cleanFrame["Division"] == division
division_not_set = pd.isna(cleanFrame["Division"]) == True
slot_good_for_division = division_same | division_not_set

prescribed = cleanFrame["Intended_Division"] == division
print(f"Juniors Prescribed Slots: {prescribed.sum()}")

slot_mask = correct_time & slot_good_for_division & prescribed
working_slots = cleanFrame[slot_mask]

if len(working_slots) < 1:
    print(f"No slots found for {division}")
    sys.exit(1)

days_of_year = working_slots["Day_of_Year"].unique()
weeks = working_slots["Week_Name"].unique()
slot_ids = working_slots.index
print(f"Juniors Usable Slots: {len(working_slots)}")

############################################################################################################
# LP PROBLEM + VARIABLES
############################################################################################################

combinations = [(s, h, a) for s in slot_ids for h in teams for a in teams]
slots_vars = LpVariable.dicts("Slot", combinations, cat="Binary")

prob = LpProblem("League_Scheduling_Juniors", LpMaximize)

# Objective: maximize number of games played
prob += lpSum([slots_vars]), "Number of games played"

############################################################################################################
# JUNIORS CONSTRAINTS
############################################################################################################

prob = one_game_per_slot(prob, slots_vars, teams, slot_ids)
prob = cannot_play_yourself(prob, slots_vars, teams, slot_ids)
prob = no_back_to_back(prob, days_of_year, working_slots,
                       slots_vars, teams, allow_weekend_backtoback=False)
prob = limit_games_per_day(
    prob, days_of_year, working_slots, slots_vars, teams, limit=1)
prob = limit_weekday_games_per_week(
    prob, teams, working_slots, slots_vars, limit=2)
prob = everyone_plays_week1(prob, teams, working_slots, slots_vars, limit=1)

# Division-specific (7 teams, 13-14 games each)
prob = minimum_faceoffs(prob, slots_vars, teams, slot_ids, limit=2)
prob = limit_faceoffs(prob, slots_vars, teams, slot_ids, limit=3)
prob = limit_games_per_week(
    prob, weeks, working_slots, slots_vars, teams, limit=2)
prob = minimum_games_per_team(
    prob, teams, slots_vars, slot_ids, min_games=min_games)
prob = maximum_games_per_team(
    prob, teams, slots_vars, slot_ids, max_games=max_games)
prob = balance_home_away_lp(prob, teams, slot_ids, slots_vars, max_diff=1)

# Paul Goode: every team plays exactly 2 games
paul_goode = "Paul Goode - Main"
pg_slots = working_slots[working_slots["Full_Field"] == paul_goode].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in pg_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in pg_slots for k in teams])
    ) == 2, f"JUN_exact_paul_goode_{team}"

# McCoppin: every team plays 3-4 games
mccoppin = "McCoppin - Field 1"
mc_slots = working_slots[working_slots["Full_Field"] == mccoppin].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in mc_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in mc_slots for k in teams])
    ) >= 3, f"JUN_min_mccoppin_{team}"
    prob += (
        lpSum([slots_vars[i, team, k] for i in mc_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in mc_slots for k in teams])
    ) <= 4, f"JUN_max_mccoppin_{team}"

# Good fields: 4-5 games per team
good_fields = ["Paul Goode - Main", "West Sunset - Field 1", "West Sunset - D2"]
gf_slots = working_slots[working_slots["Full_Field"].isin(good_fields)].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in gf_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in gf_slots for k in teams])
    ) >= 4, f"JUN_min_good_fields_{team}"
    prob += (
        lpSum([slots_vars[i, team, k] for i in gf_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in gf_slots for k in teams])
    ) <= 5, f"JUN_max_good_fields_{team}"

# Crocker Amazon: at most 2 games per team
crocker = "Crocker Amazon - D2"
cr_slots = working_slots[working_slots["Full_Field"] == crocker].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in cr_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in cr_slots for k in teams])
    ) <= 2, f"JUN_max_crocker_{team}"

# Min 1 game at each West Sunset field per team
ws_d1_slots = working_slots[working_slots["Full_Field"] == "West Sunset - Field 1"].index
ws_d2_slots = working_slots[working_slots["Full_Field"] == "West Sunset - D2"].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in ws_d1_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in ws_d1_slots for k in teams])
    ) >= 1, f"JUN_min_WSD1_{team}"
    prob += (
        lpSum([slots_vars[i, team, k] for i in ws_d2_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in ws_d2_slots for k in teams])
    ) >= 1, f"JUN_min_WSD2_{team}"

# Big Rec Graham: at most 1 game per team
graham_slots = working_slots[working_slots["Full_Field"] == "Big Rec - Graham"].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in graham_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in graham_slots for k in teams])
    ) <= 1, f"JUN_max_graham_{team}"

# Big Rec (Graham + Nealon): at least 1 game per team
br_slots = working_slots[working_slots["Full_Field"].str.startswith("Big Rec")].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in br_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in br_slots for k in teams])
    ) >= 1, f"JUN_min_bigrec_{team}"

# Moscone: at most 1 game per team
moscone_slots = working_slots[working_slots["Full_Field"].str.startswith("Moscone")].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in moscone_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in moscone_slots for k in teams])
    ) <= 1, f"JUN_max_moscone_{team}"

# 4/25 blackout
blackout_4_25_slots = working_slots[working_slots["Date"]
                                    == "2026-04-25"].index
blackout_teams = ["Juniors_03", "Juniors_07"]
for team in blackout_teams:
    prob += (
        (
            lpSum([slots_vars[i, team, k]
                  for i in blackout_4_25_slots for k in teams])
            + lpSum([slots_vars[i, k, team]
                    for i in blackout_4_25_slots for k in teams])
        )
        == 0,
        f"JUN_blackout_{team}_4_25",
    )

############################################################################################################
# SOLVE
############################################################################################################

prob = solveMe(prob, working_slots)
clear_division(cFrame, division)

check_count = Counter()
for v in prob.variables():
    if v.varValue > 0:
        d = v.name.replace("Slot_", "").replace(",_", ",").replace(
            "'", "").replace("(", "").replace(")", "")
        parts = d.split(",")
        if len(parts) != 3:
            continue
        (id, home, away) = parts
        try:
            id = int(id)
        except ValueError:
            continue
        check_count[home] += 1
        check_count[away] += 1
        check_count["total"] += 1

print(f"\n--- {division} ---")
for foo in check_count:
    print(f"{foo}: {check_count[foo]}")

for v in prob.variables():
    if v.varValue > 0:
        d = v.name.replace("Slot_", "").replace(",_", ",").replace(
            "'", "").replace("(", "").replace(")", "")
        parts = d.split(",")
        if len(parts) != 3:
            continue
        (id, home, away) = parts
        try:
            id = int(id)
        except ValueError:
            continue
        assign_row(cFrame, id, division, home, away, safe=False)

# Balance hack
for i in range(100):
    balance_home_away(cFrame)

save_frame(cFrame, "calendar.pkl")
