import pandas as pd
import logging
from frametools import (
    balance_home_away,
    list_teams_for_division,
    assign_row,
    clear_division,
)
from inputs import division_info

from pulp import LpProblem, LpVariable, LpMaximize, lpSum
from collections import Counter
import sys

from frametools import (
    load_frame,
    save_frame,
)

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
    play_every_weekend,
    balance_fields,
    minimum_games_per_team,
    maximum_games_per_team,
    min_weekends,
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
### PULP STUFF

division = "Minors AAA"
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
slots_vars = LpVariable.dicts("Slot", combinations, cat="Binary")

_division = division.replace(" ", "_")
prob = LpProblem(f"League_Scheduling_{_division}", LpMaximize)

# objective maximize number of slots used, prefer Tepper over Fort Scott
tepper_slots = working_slots[working_slots["Full_Field"] == "Tepper - Field 1"].index
fort_scott_slots = working_slots[working_slots["Full_Field"].str.contains("Fort Scott", na=False)].index
prob += (
    lpSum([slots_vars])
    + lpSum([slots_vars[i, h, a] for i in tepper_slots for h in teams for a in teams])
    - lpSum([slots_vars[i, h, a] for i in fort_scott_slots for h in teams for a in teams]),
    "Max games prefer Tepper",
)

# Common constraints (without 3-in-5 / 3-in-6 — replaced with b2b-aware version below)
prob = one_game_per_slot(prob, slots_vars, teams, slot_ids)
prob = cannot_play_yourself(prob, slots_vars, teams, slot_ids)
prob = no_back_to_back(prob, days_of_year, working_slots, slots_vars, teams, allow_weekend_backtoback=True)
prob = limit_games_per_day(prob, days_of_year, working_slots, slots_vars, teams, limit=1)
prob = limit_weekday_games_per_week(prob, teams, working_slots, slots_vars, limit=1)
prob = everyone_plays_week1(prob, teams, working_slots, slots_vars, limit=1)

# BackToBack auxiliary variables — inline so we can reference them in the 3-in-6 rule
filtered_for_b2b = working_slots[working_slots["Week_Number"] != "1"]
b2b_week_names = filtered_for_b2b["Week_Name"].unique()

b2b_vars = LpVariable.dicts(
    "BackToBack",
    [(team, week) for team in teams for week in b2b_week_names],
    cat="Binary",
)

valid_b2b_weeks = {}
for team in teams:
    valid_b2b_weeks[team] = []
    for week in b2b_week_names:
        sat_wk = filtered_for_b2b[
            (filtered_for_b2b["Week_Name"] == week)
            & (filtered_for_b2b["Day_of_Week"] == "Saturday")
        ].index
        sun_wk = filtered_for_b2b[
            (filtered_for_b2b["Week_Name"] == week)
            & (filtered_for_b2b["Day_of_Week"] == "Sunday")
        ].index
        if len(sat_wk) == 0 or len(sun_wk) == 0:
            continue
        valid_b2b_weeks[team].append(week)
        sat_games = (
            lpSum([slots_vars[i, team, k] for i in sat_wk for k in teams])
            + lpSum([slots_vars[i, k, team] for i in sat_wk for k in teams])
        )
        sun_games = (
            lpSum([slots_vars[i, team, k] for i in sun_wk for k in teams])
            + lpSum([slots_vars[i, k, team] for i in sun_wk for k in teams])
        )
        prob += b2b_vars[team, week] >= sat_games + sun_games - 1, f"BackToBack_lower_{team}_{week}"
        prob += b2b_vars[team, week] <= sat_games, f"BackToBack_sat_{team}_{week}"
        prob += b2b_vars[team, week] <= sun_games, f"BackToBack_sun_{team}_{week}"
    if valid_b2b_weeks[team]:
        prob += (
            lpSum([b2b_vars[team, week] for week in valid_b2b_weeks[team]]) <= 1,
            f"Max_BackToBack_Weekends_{team}",
        )

# No 3-in-4: no team plays 3 games in any 4-day window (applies universally, even with b2b)
for day in days_of_year:
    day_int = int(day)
    window_days = [str(day_int + offset) for offset in range(4)]
    window_slot_ids = working_slots[working_slots["Day_of_Year"].isin(window_days)].index
    if len(window_slot_ids) == 0:
        continue
    for j in teams:
        prob += (
            lpSum([slots_vars[i, j, k] for i in window_slot_ids for k in teams])
            + lpSum([slots_vars[i, k, j] for i in window_slot_ids for k in teams])
            <= 2,
            f"Max_three_four_{day}_team_{j}",
        )

# 3-in-6 rule with per-team b2b exemption:
# Teams playing both Sat+Sun in a week get limit 3 for windows covering that weekend;
# all other teams still get limit 2.
for day in days_of_year:
    day_int = int(day)
    window_days = [str(day_int + offset) for offset in range(6)]

    all_window_rows = pd.concat(
        [working_slots[working_slots["Day_of_Year"] == d] for d in window_days
         if not working_slots[working_slots["Day_of_Year"] == d].empty]
    )
    if all_window_rows.empty:
        continue

    # Find weeks in this window that have both Saturday and Sunday slots
    b2b_weeks_in_window = []
    for wk in all_window_rows["Week_Name"].unique():
        wk_rows = all_window_rows[all_window_rows["Week_Name"] == wk]
        wk_days_set = set(wk_rows["Day_of_Week"].unique())
        if "Saturday" in wk_days_set and "Sunday" in wk_days_set:
            b2b_weeks_in_window.append(wk)

    window_slot_ids = all_window_rows.index

    for j in teams:
        games_in_window = (
            lpSum([slots_vars[i, j, k] for i in window_slot_ids for k in teams])
            + lpSum([slots_vars[i, k, j] for i in window_slot_ids for k in teams])
        )
        if b2b_weeks_in_window:
            # Only exempt THIS team if they actually play b2b that weekend
            applicable = [wk for wk in b2b_weeks_in_window if wk in valid_b2b_weeks.get(j, [])]
            if applicable:
                b2b_bonus = lpSum([b2b_vars[j, wk] for wk in applicable])
                prob += (
                    games_in_window <= 2 + b2b_bonus,
                    f"Max_three_six_b2b_{day}_team_{j}",
                )
            else:
                prob += games_in_window <= 2, f"Max_three_six_no_b2b_{day}_team_{j}"
        else:
            prob += games_in_window <= 2, f"Max_three_six_no_b2b_{day}_team_{j}"

# Division Specific
prob = minimum_faceoffs(prob, slots_vars, teams, slot_ids, limit=1)
prob = limit_faceoffs(prob, slots_vars, teams, slot_ids, limit=2)
prob = limit_games_per_week(prob, weeks, working_slots, slots_vars, teams, limit=2)
prob = balance_home_away_lp(prob, teams, slot_ids, slots_vars, max_diff=1)

prob = minimum_games_per_team(prob, teams, slots_vars, slot_ids, min_games=games_per_team)
prob = maximum_games_per_team(prob, teams, slots_vars, slot_ids, max_games=games_per_team)

blackout_teams = ["AAA_07", "AAA_02"]

# Tepper balance: hard min/max per team
tepper_field_slots = working_slots[working_slots["Full_Field"] == "Tepper - Field 1"].index
for team in teams:
    tepper_appearances = (
        lpSum([slots_vars[i, team, k] for i in tepper_field_slots for k in teams])
        + lpSum([slots_vars[i, k, team] for i in tepper_field_slots for k in teams])
    )
    if team not in blackout_teams:
        prob += tepper_appearances >= 4, f"min_tepper_{team}"
        prob += tepper_appearances <= 10, f"max_tepper_{team}"
# Blackout teams: ensure AAA_02 and AAA_07 Tepper counts are within 4 games of each other
prob += (
    lpSum([slots_vars[i, "AAA_02", k] for i in tepper_field_slots for k in teams])
    + lpSum([slots_vars[i, k, "AAA_02"] for i in tepper_field_slots for k in teams])
    - lpSum([slots_vars[i, "AAA_07", k] for i in tepper_field_slots for k in teams])
    - lpSum([slots_vars[i, k, "AAA_07"] for i in tepper_field_slots for k in teams])
    <= 4, "blackout_tepper_diff_1"
)
prob += (
    lpSum([slots_vars[i, "AAA_07", k] for i in tepper_field_slots for k in teams])
    + lpSum([slots_vars[i, k, "AAA_07"] for i in tepper_field_slots for k in teams])
    - lpSum([slots_vars[i, "AAA_02", k] for i in tepper_field_slots for k in teams])
    - lpSum([slots_vars[i, k, "AAA_02"] for i in tepper_field_slots for k in teams])
    <= 4, "blackout_tepper_diff_2"
)

# # Tepper home/away balance: each team's Tepper home vs away games differ by at most 1
# for team in teams:
#     tepper_home = lpSum([slots_vars[i, team, k] for i in tepper_field_slots for k in teams])
#     tepper_away = lpSum([slots_vars[i, k, team] for i in tepper_field_slots for k in teams])
#     prob += tepper_home - tepper_away <= 1, f"tepper_ha_balance_pos_{team}"
#     prob += tepper_away - tepper_home <= 1, f"tepper_ha_balance_neg_{team}"

# Overall field balance (relaxed)
prob = balance_fields(prob, teams, games_per_team, working_slots, slots_vars, fudge=4)

# # Day-of-week balance (disabled — causes timeout with Tepper h/a balance + 3-in-4)
# saturday_slots = working_slots[working_slots["Day_of_Week"] == "Saturday"].index
# sunday_slots = working_slots[working_slots["Day_of_Week"] == "Sunday"].index
# thursday_slots = working_slots[working_slots["Day_of_Week"] == "Thursday"].index
# tuesday_slots = working_slots[working_slots["Day_of_Week"] == "Tuesday"].index
# friday_slots = working_slots[working_slots["Day_of_Week"] == "Friday"].index
# prob = balance_slot_group(
#     prob, teams, games_per_team, working_slots, slots_vars, saturday_slots, fudge=2, variation="SATURDAY"
# )
# prob = balance_slot_group(
#     prob, teams, games_per_team, working_slots, slots_vars, sunday_slots, fudge=2, variation="SUNDAY"
# )
# prob = balance_slot_group(
#     prob, teams, games_per_team, working_slots, slots_vars, thursday_slots, fudge=2, variation="THURSDAY"
# )
# prob = balance_slot_group(
#     prob, teams, games_per_team, working_slots, slots_vars, tuesday_slots, fudge=2, variation="TUESDAY"
# )
# prob = balance_slot_group(
#     prob, teams, games_per_team, working_slots, slots_vars, friday_slots, fudge=2, variation="FRIDAY"
# )

prob = min_weekends(prob, teams, working_slots, slots_vars, min=7)

coach_conflicts = [
    ("AAA_07", "UpperFarm_01"),
    ("AAA_02", "Juniors_03"),
]
prob = avoid_team_conflicts(prob, teams, working_slots, slots_vars, cFrame, coach_conflicts)

no_thursday_slots = working_slots[working_slots["Day_of_Week"] == "Thursday"].index
friday_3_13_slots = working_slots[working_slots["Date"] == "2026-03-13"].index
early_sunday_slots = working_slots[
    (working_slots["Day_of_Week"] == "Sunday") & (working_slots["Start"] < "12:30")
].index
restricted_slots = no_thursday_slots.union(friday_3_13_slots).union(early_sunday_slots)
for team in blackout_teams:
    prob += (
        (
            lpSum([slots_vars[i, team, k] for i in restricted_slots for k in teams])
            + lpSum([slots_vars[i, k, team] for i in restricted_slots for k in teams])
        )
        == 0,
        f"blackout_{team}_days",
    )


prob = solveMe(prob, working_slots, time_limit=150)
clear_division(cFrame, division)

check_count = Counter()
for v in prob.variables():
    if v.varValue > 0 and v.name.startswith("Slot_"):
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
    if v.varValue > 0 and v.name.startswith("Slot_"):
        # gross text parsing
        d = v.name.replace("Slot_", "").replace(",_", ",").replace("'", "").replace("(", "").replace(")", "")
        (id, home, away) = d.split(",")
        id = int(id)
        assign_row(cFrame, id, division, home, away, safe=False)


# Balance hack
for i in range(100):
    balance_home_away(cFrame)


save_frame(cFrame, "calendar.pkl")
