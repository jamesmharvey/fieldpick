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
    limit_games_per_week,
    balance_field,
    balance_field_group,
    balance_slot_group,
    play_every_weekend,
    balance_fields,
    minimum_games_per_team,
    maximum_games_per_team,
    min_weekday,
    balance_home_away_lp,
    avoid_team_conflicts,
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
### PULP STUFF

division = "Rookie"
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
prob += lpSum([slots_vars]), "Number of games played"

# Common constraints
prob = common_constraints(prob, slots_vars, teams, slot_ids, working_slots)

# Division Specific
prob = limit_faceoffs(prob, slots_vars, teams, slot_ids, limit=1)
prob = limit_games_per_week(prob, weeks, working_slots, slots_vars, teams, limit=2)
prob = play_every_weekend(prob, teams, working_slots, slots_vars)
prob = balance_home_away_lp(prob, teams, slot_ids, slots_vars, max_diff=2)
prob = minimum_games_per_team(prob, teams, slots_vars, slot_ids, min_games=10)
prob = maximum_games_per_team(prob, teams, slots_vars, slot_ids, max_games=10)

# Every AL team must play every NL team at least once
al_teams = ["Rookie_01", "Rookie_03", "Rookie_04", "Rookie_06", "Rookie_10", "Rookie_11"]
nl_teams = ["Rookie_02", "Rookie_05", "Rookie_07", "Rookie_08", "Rookie_09", "Rookie_12"]
for al in al_teams:
    for nl in nl_teams:
        prob += (
            lpSum([slots_vars[i, al, nl] for i in slot_ids])
            + lpSum([slots_vars[i, nl, al] for i in slot_ids])
            >= 1,
            f"cross_league_{al}_{nl}",
        )

good_fields = ["Tepper - Field 1", "West Sunset - Field 3", "Kimbell - Diamond 1"]
bad_fields = ["Fort Scott - North Diamond", "Fort Scott - South Diamond"]

prob = balance_field_group(
    prob, teams, games_per_team, working_slots, slots_vars, good_fields, fudge=2, variation="GOOD_FIELDS"
)
prob = balance_field_group(
    prob, teams, games_per_team, working_slots, slots_vars, bad_fields, fudge=2, variation="BAD_FIELDS"
)
for field in good_fields:
    prob = balance_field(prob, teams, games_per_team, working_slots, slots_vars, field, fudge=1, variation="GOOD_FIELD")
for field in bad_fields:
    prob = balance_field(prob, teams, games_per_team, working_slots, slots_vars, field, fudge=1, variation="BAD_FIELD")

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
    fudge=1,
    variation="TEPPER_WEEKEND",
)

prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, early_slots, fudge=1, variation="EARLY"
)

saturday_slots = working_slots[working_slots["Day_of_Week"] == "Saturday"].index
sunday_slots = working_slots[working_slots["Day_of_Week"] == "Sunday"].index
tuesday_slots = working_slots[working_slots["Day_of_Week"] == "Tuesday"].index
wednesday_slots = working_slots[working_slots["Day_of_Week"] == "Wednesday"].index
thursday_slots = working_slots[working_slots["Day_of_Week"] == "Thursday"].index
friday_slots = working_slots[working_slots["Day_of_Week"] == "Friday"].index
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, saturday_slots, fudge=2, variation="SATURDAY"
)
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, sunday_slots, fudge=2, variation="SUNDAY"
)
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, tuesday_slots, fudge=1, variation="TUESDAY"
)
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, wednesday_slots, fudge=1, variation="WEDNESDAY"
)
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, thursday_slots, fudge=1, variation="THURSDAY"
)
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, friday_slots, fudge=1, variation="FRIDAY"
)
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in wednesday_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in wednesday_slots for k in teams])
    ) <= 3, f"RK_max_wednesday_{team}"

# Specific field balance
kimbell_d2 = "Kimbell - Diamond 2"
prob = balance_field(prob, teams, games_per_team, working_slots, slots_vars, kimbell_d2, fudge=2, variation="KIMBELL_D2")
prob = balance_field(prob, teams, games_per_team, working_slots, slots_vars, "Rossi - Field 1", fudge=1, variation="ROSSI")
rossi_slots = working_slots[working_slots["Full_Field"] == "Rossi - Field 1"].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in rossi_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in rossi_slots for k in teams])
    ) <= 3, f"RK_max_rossi_{team}"
prob = balance_field(prob, teams, games_per_team, working_slots, slots_vars, "Aptos - Field 1", fudge=1, variation="APTOS")
aptos_slots = working_slots[working_slots["Full_Field"] == "Aptos - Field 1"].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in aptos_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in aptos_slots for k in teams])
    ) <= 4, f"RK_max_aptos_{team}"

kimbell_d3 = "Kimbell - Diamond 3"
kimbell_d2_slots = working_slots[working_slots["Full_Field"] == kimbell_d2].index
kimbell_d3_slots = working_slots[working_slots["Full_Field"] == kimbell_d3].index
kimbell_combined = kimbell_d2_slots.union(kimbell_d3_slots)
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in kimbell_combined for k in teams])
        + lpSum([slots_vars[i, k, team] for i in kimbell_combined for k in teams])
    ) <= 3, f"RK_max_kimbell_d2d3_{team}"

for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in kimbell_combined for k in teams])
        + lpSum([slots_vars[i, k, team] for i in kimbell_combined for k in teams])
    ) >= 2, f"RK_min_kimbell_d2d3_{team}"

balboa_slots = working_slots[working_slots["Full_Field"] == "Balboa - D2"].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in balboa_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in balboa_slots for k in teams])
    ) <= 1, f"RK_max_balboa_{team}"

prob = balance_fields(prob, teams, games_per_team, working_slots, slots_vars, fudge=2)

# Every team gets at least 1 Tepper game
tepper_field_slots = working_slots[working_slots["Full_Field"] == "Tepper - Field 1"].index
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in tepper_field_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in tepper_field_slots for k in teams])
        >= 1, f"min_tepper_{team}"
    )

# Tepper home/away balance: each team's Tepper home vs away games differ by at most 1
for team in teams:
    tepper_home = lpSum([slots_vars[i, team, k] for i in tepper_field_slots for k in teams])
    tepper_away = lpSum([slots_vars[i, k, team] for i in tepper_field_slots for k in teams])
    prob += tepper_home - tepper_away <= 1, f"tepper_ha_balance_pos_{team}"
    prob += tepper_away - tepper_home <= 1, f"tepper_ha_balance_neg_{team}"

# Shared-coach deconflicts with already-scheduled divisions.
coach_conflicts = [
    ("Rookie_10", "LowerFarm_07"),
    ("Rookie_02", "UpperFarm_04"),
]
prob = avoid_team_conflicts(prob, teams, working_slots, slots_vars, cFrame, coach_conflicts)

# prob = min_weekday(prob, teams, working_slots, slots_vars, weekday="Friday", min=1)
# prob = max_weekday(prob, teams, working_slots, slots_vars, weekday="Friday", max=1)


# # Prefer tepper on weekends
# tepper = ["Tepper - Field 1", "Ketcham - Field 1"]
# tepper_slots = working_slots[working_slots["Full_Field"].isin(tepper)].index
# tepper_weekend_slots = tepper_slots
# for j in teams:
#     prob += (
#         (
#             lpSum([slots_vars[i, j, k] for i in tepper_weekend_slots] for k in teams)  # home team on tepper weekend
#             + lpSum([slots_vars[i, k, j] for i in tepper_weekend_slots] for k in teams) # away team on tepper weekend
#         )
#         >= 3,
#         f"get_tepper_min_team_{j}",
#     )


prob = solveMe(prob, working_slots)
clear_division(cFrame, division)

check_count = Counter()
for v in prob.variables():
    if v.varValue > 0:
        # gross text parsing
        d = v.name.replace("Slot_", "").replace(",_", ",").replace("'", "").replace("(", "").replace(")", "")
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
        d = v.name.replace("Slot_", "").replace(",_", ",").replace("'", "").replace("(", "").replace(")", "")
        (id, home, away) = d.split(",")
        id = int(id)
        assign_row(cFrame, id, division, home, away, safe=False)


# Balance hack
for i in range(100):
    balance_home_away(cFrame)


save_frame(cFrame, "calendar.pkl")
