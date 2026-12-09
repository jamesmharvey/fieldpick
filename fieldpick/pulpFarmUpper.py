import pandas as pd
import logging
from frametools import (load_frame, save_frame,
    balance_home_away,
    list_teams_for_division,
    assign_row,
    clear_division,
)
from inputs import division_info
from pulp import LpProblem, LpMaximize, lpSum
from collections import Counter
import sys

from pulpFunctions import (
    one_game_per_slot, 
    cannot_play_yourself, 
    limit_faceoffs, 
    no_back_to_back, 
    limit_3_in_5, 
    limit_games_per_day, 
    limit_games_per_week,
    balance_field,
    balance_field_group,
    balance_slot_group,
    play_every_weekend,
    balance_fields,
    minimum_games_per_team,
    avoid_team_conflicts,
    balance_home_away_lp,
    solveMe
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

pd.set_option('display.max_rows', None)


############################################################################################################
### PULP STUFF

division = "Upper Farm"
teams = list_teams_for_division(division, tFrame)

duration = division_info[division]["time_length"]
games_per_team = division_info[division]["games"]
#game_total = 14 * games_per_team / 2

# Data cleanup
cleanFrame = cFrame[cFrame["Week_Number"] != "UNKNOWN"].copy()

# Build filters based on slot criteria
duration_correct = cleanFrame["Time_Length"] == duration
valid_week_number = (pd.isna(cleanFrame["Week_Number"]) == False)
correct_time = duration_correct & valid_week_number

division_same = cleanFrame["Division"] == division
division_not_set = (pd.isna(cleanFrame["Division"]) == True)
slot_good_for_division = division_same | division_not_set

# Prescribed slots
prescribed_fields = cleanFrame["Intended_Division"] == division
print(f"Prescribed Slots: {prescribed_fields.sum()}")
prescribed = prescribed_fields

# Combined filters
slot_mask = correct_time & slot_good_for_division & prescribed
working_slots = cleanFrame[slot_mask]

print(f"Working slots: {len(working_slots)}")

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

# Basic constraints
prob = one_game_per_slot(prob, slots_vars, teams, slot_ids)
prob = cannot_play_yourself(prob, slots_vars, teams, slot_ids)

# Same vs Same
prob = limit_faceoffs(prob, slots_vars, teams, slot_ids)

# Limit consecutive games
prob = no_back_to_back(prob, days_of_year, working_slots, slots_vars, teams)
prob = limit_3_in_5(prob, days_of_year, working_slots, slots_vars, teams)

# Limit games per day and per week
prob = limit_games_per_day(prob, days_of_year, working_slots, slots_vars, teams, limit=1)
prob = limit_games_per_week(prob, weeks, working_slots, slots_vars, teams, limit=2)
prob = play_every_weekend(prob, teams, working_slots, slots_vars)
prob = balance_home_away_lp(prob, teams, slot_ids, slots_vars, max_diff=1)


prob = minimum_games_per_team(prob, teams, slots_vars, slot_ids, min_games=10)

good_fields = ["Tepper - Field 1", "West Sunset - Field 3", "Kimbell - Diamond 1"]
bad_fields = ["Fort Scott - North Diamond", "Fort Scott - South Diamond"]

prob = balance_field_group(
    prob, teams, games_per_team, working_slots, slots_vars, good_fields, fudge=1, variation="GOOD_FIELDS"
)
prob = balance_field_group(
    prob, teams, games_per_team, working_slots, slots_vars, bad_fields, fudge=1, variation="BAD_FIELDS"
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
    prob, teams, games_per_team, working_slots, slots_vars, early_slots, fudge=0, variation="EARLY"
)

# Balance fields
prob = balance_fields(prob, teams, games_per_team, working_slots, slots_vars, fudge=0)

# Shared-coach deconflicts with already-scheduled divisions. The AAA partner
# appears under both spellings: current solves write AAA_07 (matching
# teams.pkl), calendars from before the pulpAAA_Juniors decode fix carry bare
# "07" — a partner with no scheduled games is skipped, so only one binds.
coach_conflicts = [
    ("UpperFarm_01", "AAA_07"),
    ("UpperFarm_01", "07"),
    ("UpperFarm_02", "TeeBall_01"),
]
prob = avoid_team_conflicts(prob, teams, working_slots, slots_vars, cFrame, coach_conflicts)


# Solve (quietly)
prob = solveMe(prob, working_slots)
clear_division(cFrame, division)

check_count = Counter()
for v in prob.variables():
    if v.varValue:
        if v.varValue > 0:
            # gross text parsing
            d = v.name.replace("Slot_", "").replace(",_", ",").replace("'", "").replace("(", "").replace(")", "")
            (id, home, away) = d.split(",")
            id = int(id)
            # Apply change
            #print(f"Slot {id} Home: {home} Away: {away}")
            assign_row(cFrame, id, division, home, away, safe=False)

            check_count[home] += 1
            check_count[away] += 1
            check_count["Total Games"] += 1


for foo in sorted(check_count.keys(), ):
    print(f"Checking: {foo}: {check_count[foo]}")


# Balance hack
for i in range(100):
    balance_home_away(cFrame)


save_frame(cFrame, "calendar.pkl")
