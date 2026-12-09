import logging
from collections import Counter
import sys

import pandas as pd
from pulp import LpProblem, LpMaximize, lpSum

from inputs import division_info
from frametools import (
    assign_row,
    clear_division,
    list_teams_for_division,
    load_frame,
    save_frame,
)

from pulpFunctions import (
    balance_field,
    balance_home_away_lp,
    cannot_play_yourself,
    limit_faceoffs,
    limit_games_per_week,
    maximum_games_per_team,
    minimum_games_per_team,
    one_game_per_slot,
    play_every_weekend,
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

############################################################################################################
# PULP STUFF

division = "Challenger"
teams = list_teams_for_division(division, tFrame)

duration = division_info[division]["time_length"]
games_per_team = division_info[division]["games"]

# Data cleanup
cleanFrame = cFrame[cFrame["Week_Number"] != "UNKNOWN"].copy()

# Build filters based on slot criteria
duration_correct = cleanFrame["Time_Length"] == duration
valid_week_number = pd.isna(cleanFrame["Week_Number"]) == False
correct_time = duration_correct & valid_week_number

division_same = cleanFrame["Division"] == division
division_not_set = pd.isna(cleanFrame["Division"]) == True
slot_good_for_division = division_same | division_not_set

# Prescribed slots
prescribed_fields = cleanFrame["Intended_Division"] == division
print(f"Prescribed Slots: {prescribed_fields.sum()}")
prescribed = prescribed_fields

# Combined filters
slot_mask = correct_time & slot_good_for_division & prescribed
working_slots = cleanFrame[slot_mask]

if len(working_slots) < 1:
    print(f"No slots found for {division}")
    print(cleanFrame)
    sys.exit(1)

# Extract series we need from working_slots
weeks = working_slots["Week_Name"].unique()

############################################################################################################

# Slot Variables
slot_ids = working_slots.index
print(f"Usable Slots: {len(working_slots)}")

# Create every combination of slot, home team, away team as a LPvariable dict
combinations = [(s, h, a) for s in slot_ids for h in teams for a in teams]
_division = division.replace(" ", "_")
prob = LpProblem(f"League_Scheduling_{_division}", LpMaximize)

slots_vars = prob.add_variable_dicts("Slot", combinations, cat="Binary")


# objective maximize number of slots used
prob += lpSum([slots_vars]), "Number of games played"

# Core constraints
prob = one_game_per_slot(prob, slots_vars, teams, slot_ids)
prob = cannot_play_yourself(prob, slots_vars, teams, slot_ids)

# Division Specific
prob = minimum_games_per_team(
    prob, teams, slots_vars, slot_ids, min_games=games_per_team)
prob = maximum_games_per_team(
    prob, teams, slots_vars, slot_ids, max_games=games_per_team)
# Opponent balance is #1 priority - ensure balanced faceoffs
prob = limit_faceoffs(prob, slots_vars, teams, slot_ids, limit=3)
prob = limit_games_per_week(
    prob, weeks, working_slots, slots_vars, teams, limit=1)
prob = play_every_weekend(prob, teams, working_slots, slots_vars)
prob = balance_home_away_lp(prob, teams, slot_ids, slots_vars, max_diff=1)

# Balance fields across Tepper and Riordan - relaxed to prioritize opponent balance
fields = ["Tepper - Field 1", "Riordan - Field 1"]
for field in fields:
    prob = balance_field(prob, teams, games_per_team,
                         working_slots, slots_vars, field, fudge=1)

# Tepper home/away balance
tepper_field_slots = working_slots[working_slots["Full_Field"]
                                   == "Tepper - Field 1"].index
for team in teams:
    tepper_home = lpSum([slots_vars[i, team, k]
                        for i in tepper_field_slots for k in teams])
    tepper_away = lpSum([slots_vars[i, k, team]
                        for i in tepper_field_slots for k in teams])
    prob += tepper_home - tepper_away <= 1, f"tepper_ha_balance_pos_{team}"
    prob += tepper_away - tepper_home <= 1, f"tepper_ha_balance_neg_{team}"

prob = solveMe(prob, working_slots)
clear_division(cFrame, division)

check_count = Counter()
for v in prob.variables():
    if v.varValue > 0:
        # gross text parsing
        d = v.name.replace("Slot_", "").replace(",_", ",").replace(
            "'", "").replace("(", "").replace(")", "")
        (id, home, away) = d.split(",")
        id = int(id)

        check_count[home] += 1
        check_count[away] += 1
        check_count["total"] += 1

for foo in check_count:
    print(f"{foo}: {check_count[foo]}")

for v in prob.variables():
    if v.varValue > 0:
        # gross text parsing
        d = v.name.replace("Slot_", "").replace(",_", ",").replace(
            "'", "").replace("(", "").replace(")", "")
        (id, home, away) = d.split(",")
        id = int(id)
        assign_row(cFrame, id, division, home, away, safe=False)

save_frame(cFrame, "calendar.pkl")
