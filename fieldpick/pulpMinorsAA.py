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

division = "Minors AA"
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
divisions = [division, "Rookie"]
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
prob += lpSum([slots_vars]), "Number of games played"

# Common constraints
prob = common_constraints(prob, slots_vars, teams, slot_ids, working_slots)

# Division Specific
prob = minimum_faceoffs(prob, slots_vars, teams, slot_ids, limit=1)
prob = limit_faceoffs(prob, slots_vars, teams, slot_ids, limit=2)
prob = limit_games_per_week(prob, weeks, working_slots, slots_vars, teams, limit=2)
prob = play_every_weekend(prob, teams, working_slots, slots_vars)
prob = balance_home_away_lp(prob, teams, slot_ids, slots_vars, max_diff=1)

# Tighten spacing: no 3 games in any 6-day window (no exceptions).
for day in days_of_year:
    this_day = working_slots[working_slots["Day_of_Year"] == day].index
    next_day = working_slots[working_slots["Day_of_Year"] == str(int(day) + 1)].index
    third_day = working_slots[working_slots["Day_of_Year"] == str(int(day) + 2)].index
    fourth_day = working_slots[working_slots["Day_of_Year"] == str(int(day) + 3)].index
    fifth_day = working_slots[working_slots["Day_of_Year"] == str(int(day) + 4)].index
    sixth_day = working_slots[working_slots["Day_of_Year"] == str(int(day) + 5)].index
    for j in teams:
        prob += (
            (
                lpSum([slots_vars[i, j, k] for i in this_day for k in teams])
                + lpSum([slots_vars[i, k, j] for i in this_day for k in teams])
                + lpSum([slots_vars[i, j, k] for i in next_day for k in teams])
                + lpSum([slots_vars[i, k, j] for i in next_day for k in teams])
                + lpSum([slots_vars[i, j, k] for i in third_day for k in teams])
                + lpSum([slots_vars[i, k, j] for i in third_day for k in teams])
                + lpSum([slots_vars[i, j, k] for i in fourth_day for k in teams])
                + lpSum([slots_vars[i, k, j] for i in fourth_day for k in teams])
                + lpSum([slots_vars[i, j, k] for i in fifth_day for k in teams])
                + lpSum([slots_vars[i, k, j] for i in fifth_day for k in teams])
                + lpSum([slots_vars[i, j, k] for i in sixth_day for k in teams])
                + lpSum([slots_vars[i, k, j] for i in sixth_day for k in teams])
            )
            <= 2,
            f"Max_three_six_strict_{day}_team_{j}",
        )
prob = minimum_games_per_team(prob, teams, slots_vars, slot_ids, min_games=games_per_team)
prob = maximum_games_per_team(prob, teams, slots_vars, slot_ids, max_games=games_per_team)

good_fields = ["Tepper - Field 1", "West Sunset - Field 3", "Kimbell - Diamond 1"]
bad_fields = ["Fort Scott - North Diamond", "Fort Scott - South Diamond"]

prob = balance_field_group(
    prob, teams, games_per_team, working_slots, slots_vars, good_fields, fudge=2, variation="GOOD_FIELDS"
)
prob = balance_field_group(
    prob, teams, games_per_team, working_slots, slots_vars, bad_fields, fudge=2, variation="BAD_FIELDS"
)
for field in good_fields:
    prob = balance_field(prob, teams, games_per_team, working_slots, slots_vars, field, fudge=2, variation="GOOD_FIELD")
for field in bad_fields:
    prob = balance_field(prob, teams, games_per_team, working_slots, slots_vars, field, fudge=2, variation="BAD_FIELD")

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
    prob, teams, games_per_team, working_slots, slots_vars, early_slots, fudge=2, variation="EARLY"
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
    prob, teams, games_per_team, working_slots, slots_vars, wednesday_slots, fudge=2, variation="WEDNESDAY"
)
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, thursday_slots, fudge=2, variation="THURSDAY"
)
prob = balance_slot_group(
    prob, teams, games_per_team, working_slots, slots_vars, friday_slots, fudge=2, variation="FRIDAY"
)
for team in teams:
    prob += (
        lpSum([slots_vars[i, team, k] for i in friday_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in friday_slots for k in teams])
    ) >= 1, f"AA_min_friday_{team}"

# Balance specific fields
balboa_d2 = "Balboa - D2"
prob = balance_field(prob, teams, games_per_team, working_slots, slots_vars, balboa_d2, fudge=2, variation="BALBOA_D2")
prob = balance_field(prob, teams, games_per_team, working_slots, slots_vars, "Aptos - Field 1", fudge=1, variation="APTOS")
prob = balance_field(prob, teams, games_per_team, working_slots, slots_vars, "Fort Scott - North Diamond", fudge=1, variation="FSN")
prob = balance_field(prob, teams, games_per_team, working_slots, slots_vars, "Fort Scott - South Diamond", fudge=1, variation="FSS")
prob = balance_field(prob, teams, games_per_team, working_slots, slots_vars, "Upper Noe - Field 1", fudge=1, variation="UPPER_NOE")

# Balance fields
prob = balance_fields(prob, teams, games_per_team, working_slots, slots_vars, fudge=2)

prob = min_weekday(prob, teams, working_slots, slots_vars, weekday="Saturday", min=1)

# Tepper assignments: teams 1,5,6,10 get exactly 2; others get exactly 1
tepper_field_slots = working_slots[working_slots["Full_Field"] == "Tepper - Field 1"].index
two_tepper_teams = ["AA_01", "AA_05", "AA_06", "AA_10"]
for team in teams:
    tepper_appearances = (
        lpSum([slots_vars[i, team, k] for i in tepper_field_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in tepper_field_slots for k in teams])
    )
    if team in two_tepper_teams:
        prob += tepper_appearances >= 2, f"min_tepper_{team}"
        prob += tepper_appearances <= 2, f"max_tepper_{team}"
    else:
        prob += tepper_appearances >= 1, f"min_tepper_{team}"
        prob += tepper_appearances <= 1, f"max_tepper_{team}"

# Tepper home/away balance: each team's Tepper home vs away games differ by at most 1
for team in teams:
    tepper_home = lpSum([slots_vars[i, team, k] for i in tepper_field_slots for k in teams])
    tepper_away = lpSum([slots_vars[i, k, team] for i in tepper_field_slots for k in teams])
    prob += tepper_home - tepper_away <= 1, f"tepper_ha_balance_pos_{team}"
    prob += tepper_away - tepper_home <= 1, f"tepper_ha_balance_neg_{team}"

# Every team plays at least 1 game at each of these fields
min_one_fields = ["Aptos - Field 1", "Christopher - Field 1", "Sunset Rec - Diamond", "Upper Noe - Field 1"]
for field in min_one_fields:
    field_slots = working_slots[working_slots["Full_Field"] == field].index
    if len(field_slots) == 0:
        print(f"WARNING: no slots found for {field}")
        continue
    for team in teams:
        prob += (
            lpSum([slots_vars[i, team, k] for i in field_slots for k in teams])
            + lpSum([slots_vars[i, k, team] for i in field_slots for k in teams])
            >= 1,
            f"min_one_{field.replace(' ', '_').replace('-', '')}_{team}",
        )

# AA_07 blackout: no games 3/31-4/4
blackout_dates = ["2026-03-31", "2026-04-01", "2026-04-02", "2026-04-03", "2026-04-04"]
blackout_slots = working_slots[working_slots["Date"].isin(blackout_dates)].index
prob += (
    lpSum([slots_vars[i, "AA_07", k] for i in blackout_slots for k in teams])
    + lpSum([slots_vars[i, k, "AA_07"] for i in blackout_slots for k in teams])
    == 0,
    "AA_07_blackout_3_31_to_4_4",
)

coach_conflicts = [
    ("AA_07", "Majors_07"),
]
prob = avoid_team_conflicts(
    prob, teams, working_slots, slots_vars, cFrame, coach_conflicts)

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
