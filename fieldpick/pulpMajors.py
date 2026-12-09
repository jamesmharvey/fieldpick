import pandas as pd
import logging
from frametools import (
    balance_home_away,
    list_teams_for_division,
    assign_row,
    clear_division,
)
from inputs import division_info

from pulp import LpProblem, LpMaximize, lpSum
from collections import Counter
import sys

from frametools import (
    load_frame,
    save_frame,
)

from pulpFunctions import (
    common_constraints,
    limit_faceoffs,
    minimum_faceoffs,
    limit_games_per_week,
    balance_field,
    balance_field_group,
    balance_slot_group,
    play_every_weekend,
    balance_fields,
    minimum_games_per_team,
    maximum_games_per_team,
    avoid_team_conflicts,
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


############################################################################################################
# PULP STUFF

division = "Majors"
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
divisions = [division]

prescribed_fields = cleanFrame["Intended_Division"].isin(divisions)
print(f"Prescribed Slots2: {prescribed_fields.sum()}")
prescribed = prescribed_fields


# Combined filters
slot_mask = correct_time & slot_good_for_division & prescribed
working_slots = cleanFrame[slot_mask]

if len(working_slots) < 1:
    print(f"No slots found for {division}")
    print(cleanFrame)
    sys.exit(1)

# Extract series we need from working_slots
days_of_week = working_slots["Day_of_Week"].unique()
days_of_year = working_slots["Day_of_Year"].unique()
weeks = working_slots["Week_Name"].unique()

early_times = ["08:00", "08:30", "09:00", "09:30"]
early_slots = working_slots[working_slots["Start"].isin(early_times)].index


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

good_field_names = ["Tepper - Field 1", "West Sunset - Field 3",
                    "Kimbell - Diamond 1", "Jackson Park - Diamond 2"]
bad_field_names = ["Fort Scott - North Diamond", "Fort Scott - South Diamond"]
good_slots = working_slots[working_slots["Full_Field"].isin(
    good_field_names)].index
bad_slots = working_slots[working_slots["Full_Field"].isin(
    bad_field_names)].index

# Objective: maximize games played, prefer good fields, avoid bad fields
prob += (
    lpSum([slots_vars])
    + lpSum([slots_vars[i, h, a]
            for i in good_slots for h in teams for a in teams])
    - lpSum([slots_vars[i, h, a]
            for i in bad_slots for h in teams for a in teams]),
    "Max games prefer good fields",
)


# Common constraints
prob = common_constraints(prob, slots_vars, teams, slot_ids, working_slots)

# Division Specific
prob = minimum_faceoffs(prob, slots_vars, teams, slot_ids, limit=1)
prob = limit_faceoffs(prob, slots_vars, teams, slot_ids, limit=2)
prob = limit_games_per_week(
    prob, weeks, working_slots, slots_vars, teams, limit=2)
prob = play_every_weekend(prob, teams, working_slots, slots_vars)
prob = balance_home_away_lp(prob, teams, slot_ids, slots_vars, max_diff=1)

prob = minimum_games_per_team(prob, teams, slots_vars, slot_ids, min_games=15)
prob = maximum_games_per_team(prob, teams, slots_vars, slot_ids, max_games=15)

good_fields = ["Tepper - Field 1", "West Sunset - Field 3",
               "Kimbell - Diamond 1", "Jackson Park - Diamond 2"]
bad_fields = ["Fort Scott - North Diamond", "Fort Scott - South Diamond"]

prob = balance_field_group(
    prob, teams, games_per_team, working_slots, slots_vars, good_fields, fudge=3, variation="GOOD_FIELDS"
)
prob = balance_field_group(
    prob, teams, games_per_team, working_slots, slots_vars, bad_fields, fudge=3, variation="BAD_FIELDS"
)
for field in good_fields:
    prob = balance_field(prob, teams, games_per_team, working_slots,
                         slots_vars, field, fudge=3, variation="GOOD_FIELD")
for field in bad_fields:
    prob = balance_field(prob, teams, games_per_team, working_slots,
                         slots_vars, field, fudge=3, variation="BAD_FIELD")

tepper_weekend_slots = working_slots[
    (working_slots["Full_Field"] == "Tepper - Field 1")
    & (working_slots["Day_of_Week"].isin(["Saturday", "Sunday"]))
].index
prob = balance_slot_group(
    prob,
    teams,
    games_per_team,
    working_slots,
    slots_vars,
    tepper_weekend_slots,
    fudge=3,
    variation="TEPPER_WEEKEND",
)

prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, early_slots, fudge=3, variation="EARLY"
)

saturday_slots = working_slots[working_slots["Day_of_Week"]
                               == "Saturday"].index
sunday_slots = working_slots[working_slots["Day_of_Week"] == "Sunday"].index
wednesday_slots = working_slots[working_slots["Day_of_Week"]
                                == "Wednesday"].index
thursday_slots = working_slots[working_slots["Day_of_Week"]
                               == "Thursday"].index
friday_slots = working_slots[working_slots["Day_of_Week"] == "Friday"].index
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, saturday_slots, fudge=3, variation="SATURDAY"
)
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, sunday_slots, fudge=3, variation="SUNDAY"
)
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, wednesday_slots, fudge=0, variation="WEDNESDAY"
)
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, thursday_slots, fudge=0, variation="THURSDAY"
)
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, friday_slots, fudge=0, variation="FRIDAY"
)

# Majors_07 max 3 Thursday games (coach conflict flexibility)
prob += (
    lpSum([slots_vars[i, "Majors_07", k] for i in thursday_slots for k in teams])
    + lpSum([slots_vars[i, k, "Majors_07"] for i in thursday_slots for k in teams])
    <= 3,
    "Majors_07_max_thursday",
)

# Balance fields
christopher = "Christopher - Field 1"
prob = balance_field(prob, teams, games_per_team, working_slots,
                     slots_vars, christopher, fudge=3, variation="CHRISTOPHER")
prob = balance_field(prob, teams, games_per_team, working_slots,
                     slots_vars, "Rossi - Field 2", fudge=1, variation="ROSSI")
prob = balance_fields(prob, teams, games_per_team,
                      working_slots, slots_vars, fudge=3)

coach_conflicts = [
    ("Majors_07", "AA_07"),
    ("Majors_09", "UpperFarm_07"),
]
conflict_teams = ["Majors_07", "Majors_09"]

# Every non-conflict team plays at least 1 Kimbell D1 game
kimbell_slots = working_slots[working_slots["Full_Field"]
                              == "Kimbell - Diamond 1"].index
for team in teams:
    if team in conflict_teams:
        continue
    prob += (
        lpSum([slots_vars[i, team, k] for i in kimbell_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in kimbell_slots for k in teams])
        >= 2,  # 2 appearances = 1 game
        f"min_kimbell_{team}",
    )
prob = avoid_team_conflicts(
    prob, teams, working_slots, slots_vars, cFrame, coach_conflicts)

# Tighter Tepper balance for non-conflict teams
tepper_field_slots = working_slots[working_slots["Full_Field"]
                                   == "Tepper - Field 1"].index
for team in teams:
    if team not in conflict_teams:
        tepper_appearances = (
            lpSum([slots_vars[i, team, k]
                  for i in tepper_field_slots for k in teams])
            + lpSum([slots_vars[i, k, team]
                    for i in tepper_field_slots for k in teams])
        )
        prob += tepper_appearances >= 7, f"min_tepper_{team}"
        prob += tepper_appearances <= 8, f"max_tepper_{team}"

# Tepper home/away balance: each team's Tepper home vs away games differ by at most 1
for team in teams:
    tepper_home = lpSum([slots_vars[i, team, k]
                        for i in tepper_field_slots for k in teams])
    tepper_away = lpSum([slots_vars[i, k, team]
                        for i in tepper_field_slots for k in teams])
    prob += tepper_home - tepper_away <= 1, f"tepper_ha_balance_pos_{team}"
    prob += tepper_away - tepper_home <= 1, f"tepper_ha_balance_neg_{team}"

# Ensure every team plays at least 2 TI games (fixes regional imbalance)
ti_slots = working_slots[working_slots["Region"] == "TI"].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in ti_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in ti_slots for k in teams])
        >= 4,  # At least 2 TI games
        f"min_ti_{team}",
    )

# Ensure every team plays at least 1 Saturday and 1 Sunday (fixes Majors_01 with 0 Saturdays)
saturday_slots = working_slots[working_slots["Day_of_Week"]
                               == "Saturday"].index
sunday_slots = working_slots[working_slots["Day_of_Week"] == "Sunday"].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in saturday_slots for k in teams])
        + lpSum([slots_vars[i, k, team]
                for i in saturday_slots for k in teams])
        >= 2,
        f"min_saturday_{team}",
    )
    prob += (
        lpSum([slots_vars[i, team, k] for i in sunday_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in sunday_slots for k in teams])
        >= 2,
        f"min_sunday_{team}",
    )

# Ensure reasonable good/bad field balance
good_field_slots = working_slots[working_slots["Full_Field"].isin(
    good_fields)].index
bad_field_slots = working_slots[working_slots["Full_Field"].isin(
    bad_fields)].index
for team in teams:
    # At least 4 good field games (out of 15)
    prob += (
        lpSum([slots_vars[i, team, k]
              for i in good_field_slots for k in teams])
        + lpSum([slots_vars[i, k, team]
                for i in good_field_slots for k in teams])
        >= 8,  # 8 appearances = 4 games
        f"min_good_fields_{team}",
    )
    # At most 2 bad field games
    prob += (
        lpSum([slots_vars[i, team, k] for i in bad_field_slots for k in teams])
        + lpSum([slots_vars[i, k, team]
                for i in bad_field_slots for k in teams])
        <= 4,  # 4 appearances = 2 games
        f"max_bad_fields_{team}",
    )

# Limit TI weeknight games to max 4 per team (fixes TI weeknight burden)
ti_weeknight_slots = working_slots[
    (working_slots["Region"] == "TI")
    & (working_slots["Day_of_Week"].isin(["Tuesday", "Wednesday", "Thursday", "Friday"]))
].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k]
              for i in ti_weeknight_slots for k in teams])
        + lpSum([slots_vars[i, k, team]
                for i in ti_weeknight_slots for k in teams])
        <= 8,  # Max 4 games
        f"max_ti_weeknight_{team}",
    )

# # Use all of your prescribed slots
# for i in slot_ids:
#     for j in teams:
#         prob += (
#             lpSum([slots_vars[i, j, k] for k in teams]) + lpSum([slots_vars[i, k, j] for k in teams]) >= 1,
#             f"get_prescribed_slot_{i}_team_{j}",
#         )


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


# Balance hack
for i in range(100):
    balance_home_away(cFrame)


save_frame(cFrame, "calendar.pkl")
