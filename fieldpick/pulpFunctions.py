from pulp import lpSum, LpSolveStatus, COIN_CMD
import pandas as pd
import os
import logging
import math

# CBC branch-and-bound is single-threaded by default. This box is otherwise idle during
# a solve, so parallel solves hand CBC most of the cores (leave a few for the OS + the
# Python driver); FALL_THREADS overrides.
#
# IMPORTANT: parallelism is opt-in per solve (parallel=True), used ONLY for the warm-
# started phase-2 optimization. Phase 1 must stay SINGLE-THREADED: CBC's deterministic
# parallel B&B is much worse at *finding a first feasible integer solution* (it explores
# breadth across threads instead of diving), and phase 1 has no warm start — a 10-thread
# phase 1 churned 360k nodes in 8 min on the UF+AAA group without ever finding one, while
# single-thread finds it in ~5 min. Phase 2 begins holding a feasible incumbent, so
# parallelism there only speeds optimization and can't break feasibility.
CBC_THREADS = int(os.environ.get("FALL_THREADS", "0")) or max(1, (os.cpu_count() or 8) - 4)


logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger()

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]


# Common constraints for all divisions
def common_constraints(prob, slots_vars, teams, slot_ids, working_slots, allow_weekend_backtoback=False, allowed_weeks=None):

    days_of_year = working_slots["Day_of_Year"].unique()

    # Basic constraints
    prob = one_game_per_slot(prob, slots_vars, teams, slot_ids)
    prob = cannot_play_yourself(prob, slots_vars, teams, slot_ids)

    # Limit consecutive games
    prob = no_back_to_back(prob, days_of_year, working_slots, slots_vars, teams, allow_weekend_backtoback=allow_weekend_backtoback, allowed_weeks=allowed_weeks)
    prob = limit_3_in_5(prob, days_of_year, working_slots, slots_vars, teams)
    prob = limit_3_in_6(prob, days_of_year, working_slots, slots_vars, teams)


    # Limit games per day
    prob = limit_games_per_day(prob, days_of_year, working_slots, slots_vars, teams, limit=1)

    # Limit games per week
    prob = limit_weekday_games_per_week(prob, teams, working_slots, slots_vars, limit=1)

    # Everyone plays in week 1
    prob =  everyone_plays_week1(prob, teams, working_slots, slots_vars, limit=1)

    return prob

def same_opponent(prob, slots_vars, teams, slot_ids):
    # Minimize games played against a single opponent
    for k in teams:
        for j in teams:
            if k != j:
                prob += lpSum([slots_vars[i, j, k] + slots_vars[i, k, j] for i in slot_ids]) <= 1, f"Max_faceoffs_{k}_vs_{j}"

    return prob

def one_game_per_slot(prob, slots_vars, teams, slot_ids):
    # 1 game per slot
    for i in slot_ids:
        prob += lpSum([slots_vars[i, j, k] for j in teams for k in teams]) <= 1, f"Only_one_game_per_slot_{i}"
    return prob

def cannot_play_yourself(prob, slots_vars, teams, slot_ids):
    # Cannot play self
    for i in slot_ids:
        prob += lpSum([slots_vars[i, j, j] for j in teams]) == 0, f"Cannot_play_self_{i}"
    return prob

def minimum_games_per_team(prob, teams, slots_vars, slot_ids, min_games=11):
    # Each team must play at least $min_games
    for j in teams:
        prob += (
            lpSum([slots_vars[i, j, k] for i in slot_ids for k in teams])
            + lpSum([slots_vars[i, k, j] for i in slot_ids for k in teams])
        ) >= min_games, f"min_games_per_team_{j}"
    return prob

def maximum_games_per_team(prob, teams, slots_vars, slot_ids, max_games=11):
    # Each team must play at least $min_games
    for j in teams:
        prob += (
            lpSum([slots_vars[i, j, k] for i in slot_ids for k in teams])
            + lpSum([slots_vars[i, k, j] for i in slot_ids for k in teams])
        ) <= max_games, f"max_games_per_team_{j}"
    return prob

def balance_home_away_lp(prob, teams, slot_ids, slots_vars, max_diff=1):
    for j in teams:
        home_games = lpSum([slots_vars[i, j, k] for i in slot_ids for k in teams])
        away_games = lpSum([slots_vars[i, k, j] for i in slot_ids for k in teams])
        prob += home_games - away_games <= max_diff, f"home_away_max_{j}"
        prob += away_games - home_games <= max_diff, f"away_home_max_{j}"
    return prob

def minimum_faceoffs(prob, slots_vars, teams, slot_ids, limit=1):
    # No team should play another team more than once
    for j in teams:
        for k in teams:
            if j != k:
                prob += (
                    lpSum([slots_vars[i, j, k] for i in slot_ids]) 
                    + lpSum([slots_vars[i, k, j] for i in slot_ids])
                ) >= limit, f"Min_games_between_team_{j}_and_{k}_atleast_{limit}"
    return prob

def limit_faceoffs(prob, slots_vars, teams, slot_ids, limit=1):
    # No team should play another team more than once
    for j in teams:
        for k in teams:
            if j != k:
                prob += (
                    lpSum([slots_vars[i, j, k] for i in slot_ids]) 
                    + lpSum([slots_vars[i, k, j] for i in slot_ids])
                ) <= limit, f"Total_games_between_team_{j}_and_{k}"
    return prob


def everyone_plays_week1(prob, teams, working_slots, slots_vars, limit=1):
    weeks = ["Week 1"]
    for week in weeks:
        thisweek = working_slots[working_slots["Week_Name"] == week].index

        # Skip if no Week 1 slots exist (e.g., opening day has limited slots)
        if len(thisweek) == 0:
            continue

        joined = thisweek
        for j in teams:
            prob += (
                (
                    lpSum([slots_vars[i, j, k] for i in joined] for k in teams)
                    + lpSum([slots_vars[i, k, j] for i in joined] for k in teams)
                )
                >= limit,
                f"Week_1_play_{limit}_games_team_{j}",
            )
    return prob


def limit_3_in_5(prob, days_of_year, working_slots, slots_vars, teams):
    # 3 games in 5 days
    for day in days_of_year:
        this_day = working_slots[working_slots["Day_of_Year"] == day].index
        next_day = working_slots[working_slots["Day_of_Year"] == str(int(day) + 1)].index
        third_day = working_slots[working_slots["Day_of_Year"] == str(int(day) + 2)].index
        fourth_day = working_slots[working_slots["Day_of_Year"] == str(int(day) + 3)].index
        fifth_day = working_slots[working_slots["Day_of_Year"] == str(int(day) + 4)].index
        for j in teams:
            prob += (
                (
                    lpSum([slots_vars[i, j, k] for i in this_day for k in teams])  # home team on day
                    + lpSum([slots_vars[i, k, j] for i in this_day for k in teams])  # away team on day
                    + lpSum([slots_vars[i, j, k] for i in next_day for k in teams])  # home team on day+1
                    + lpSum([slots_vars[i, k, j] for i in next_day for k in teams])  # away team on day+1
                    + lpSum([slots_vars[i, j, k] for i in third_day for k in teams])  # home team on day+2
                    + lpSum([slots_vars[i, k, j] for i in third_day for k in teams])  # away team on day+2
                    + lpSum([slots_vars[i, j, k] for i in fourth_day for k in teams])  # home team on day+3
                    + lpSum([slots_vars[i, k, j] for i in fourth_day for k in teams])  # away team on day+3
                    + lpSum([slots_vars[i, j, k] for i in fifth_day for k in teams])  # home team on day+4
                    + lpSum([slots_vars[i, k, j] for i in fifth_day for k in teams])  # home team on day+4
                )
                <= 2,
                f"Max_three_five_{day}_team_{j}",
        )
    return prob

def limit_3_in_6(prob, days_of_year, working_slots, slots_vars, teams):
    # 3 games in 6 days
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
                    lpSum([slots_vars[i, j, k] for i in this_day for k in teams])  # home team on day
                    + lpSum([slots_vars[i, k, j] for i in this_day for k in teams])  # away team on day
                    + lpSum([slots_vars[i, j, k] for i in next_day for k in teams])  # home team on day+1
                    + lpSum([slots_vars[i, k, j] for i in next_day for k in teams])  # away team on day+1
                    + lpSum([slots_vars[i, j, k] for i in third_day for k in teams])  # home team on day+2
                    + lpSum([slots_vars[i, k, j] for i in third_day for k in teams])  # away team on day+2
                    + lpSum([slots_vars[i, j, k] for i in fourth_day for k in teams])  # home team on day+3
                    + lpSum([slots_vars[i, k, j] for i in fourth_day for k in teams])  # away team on day+3
                    + lpSum([slots_vars[i, j, k] for i in fifth_day for k in teams])  # home team on day+4
                    + lpSum([slots_vars[i, k, j] for i in fifth_day for k in teams])  # home team on day+4
                    + lpSum([slots_vars[i, j, k] for i in sixth_day for k in teams])  # home team on day+4
                    + lpSum([slots_vars[i, k, j] for i in sixth_day for k in teams])  # home team on day+4
                )
                <= 2,
                f"Max_three_six_{day}_team_{j}",
        )
    return prob


def no_back_to_back(prob, days_of_year, working_slots, slots_vars, teams, allow_weekend_backtoback=False, allowed_weeks=None):
    # No team can play back to back games
    for day in days_of_year:
        this_day = working_slots[working_slots["Day_of_Year"] == day].index
        next_day = working_slots[working_slots["Day_of_Year"] == str(int(day) + 1)].index

        # Skip if we're allowing weekend back-to-back and this is Saturday-Sunday
        if allow_weekend_backtoback and len(this_day) > 0 and len(next_day) > 0:
            this_day_dow = working_slots.loc[this_day.tolist()[0], "Day_of_Week"]
            next_day_dow = working_slots.loc[next_day.tolist()[0], "Day_of_Week"]
            this_week = working_slots.loc[this_day.tolist()[0], "Week_Name"]

            # If Saturday-Sunday and either no allowed_weeks specified or this week is in allowed_weeks
            if this_day_dow == "Saturday" and next_day_dow == "Sunday":
                if allowed_weeks is None or this_week in allowed_weeks:
                    continue

        for j in teams:
            prob += (
                (
                    lpSum([slots_vars[i, j, k] for i in this_day for k in teams])  # home team on day
                    + lpSum([slots_vars[i, k, j] for i in this_day for k in teams])  # away team on day
                    + lpSum([slots_vars[i, j, k] for i in next_day for k in teams])  # home team on day+1
                    + lpSum([slots_vars[i, k, j] for i in next_day for k in teams])  # away team on day+1
                )
                <= 1,
                f"Max_backtoback_{day}_team_{j}",
            )
    return prob

def limit_games_per_day(prob, days_of_year, working_slots, slots_vars, teams, limit=1):
    # No team can play more than $limit game per day
    for day in days_of_year:
        this_day = working_slots[working_slots["Day_of_Year"] == day].index
        for j in teams:
            prob += (
                (
                    lpSum([slots_vars[i, j, k] for i in this_day for k in teams])
                    + lpSum([slots_vars[i, k, j] for i in this_day for k in teams])  # home team on day  # away team on day
                )
                <= limit,
                f"Max_{limit}_games_per_day_{day}_team_{j}",
            )
    return prob

def limit_games_per_week(prob, weeks, working_slots, slots_vars, teams, limit=2):
     # No team can play more than $limit games per week
    for week in weeks:
        slots_in_week = working_slots[working_slots["Week_Name"] == week].index
        for j in teams:
            prob += (
                (
                    lpSum([slots_vars[i, j, k] for i in slots_in_week] for k in teams)
                    + lpSum([slots_vars[i, k, j] for i in slots_in_week] for k in teams)
                )
                <= limit,
                f"Max_{limit}_games_per_week_{week}_team_{j}",
            )
    return prob

def limit_games_per_team(prob, teams, slots_vars, slot_ids, max_games_per_team=11):
    for j in teams:
        prob += (
            lpSum([slots_vars[i, j, k] for i in slot_ids for k in teams])
            + lpSum([slots_vars[i, k, j] for i in slot_ids for k in teams])
        ) >= max_games_per_team, f"max_games_per_team_{j}"
    return prob

def early_starts(prob, teams, slots_vars, early_slots, min=3, max=4):
    for j in teams:
        prob += (
            lpSum([slots_vars[i, j, k] for i in early_slots for k in teams])
            + lpSum([slots_vars[i, k, j] for i in early_slots for k in teams])
        ) >= min, f"min_early_games_for_team_{j}"

        prob += (
            lpSum([slots_vars[i, j, k] for i in early_slots for k in teams])
            + lpSum([slots_vars[i, k, j] for i in early_slots for k in teams])
        ) <= max, f"max_early_games_for_team_{j}"
    return prob

def min_weekends(prob, teams, working_slots, slots_vars, min=1):
    weekends = ["Saturday", "Sunday"]
    weekend_slots = working_slots[working_slots["Day_of_Week"].isin(weekends)].index
    for j in teams:
        prob += (
            (
                lpSum([slots_vars[i, j, k] for i in weekend_slots] for k in teams)  # home team on tepper weekend
                + lpSum([slots_vars[i, k, j] for i in weekend_slots] for k in teams) # away team on tepper weekend
            )
            >= min,
            f"get_weekends_team_{j}",
        )
    return prob

def min_weekday(prob, teams, working_slots, slots_vars, weekday="Monday", min=1):
    days = [weekday]
    weekend_slots = working_slots[working_slots["Day_of_Week"].isin(days)].index
    for j in teams:
        prob += (
            (
                lpSum([slots_vars[i, j, k] for i in weekend_slots] for k in teams)  # home team on tepper weekend
                + lpSum([slots_vars[i, k, j] for i in weekend_slots] for k in teams) # away team on tepper weekend
            )
            >= min,
            f"get_min_day_{weekday}_team_{j}",
        )
    return prob


def max_weekday(prob, teams, working_slots, slots_vars, weekday="Monday", max=1):
    days = [weekday]
    weekend_slots = working_slots[working_slots["Day_of_Week"].isin(days)].index
    for j in teams:
        prob += (
            (
                lpSum([slots_vars[i, j, k] for i in weekend_slots] for k in teams)  # home team on tepper weekend
                + lpSum([slots_vars[i, k, j] for i in weekend_slots] for k in teams) # away team on tepper weekend
            )
            <= max,
            f"get_max_day_{weekday}_team_{j}",
        )
    return prob


def limit_weekday_games_per_week(prob, teams, working_slots, slots_vars, limit=1):
    weeks = working_slots["Week_Name"].unique()

    for week in weeks:
        thisweek = working_slots[working_slots["Week_Name"] == week].index
        slots = working_slots[working_slots["Day_of_Week"].isin(WEEKDAYS)].index

        joined = thisweek.intersection(slots)
        for j in teams:
            prob += (
                (
                    lpSum([slots_vars[i, j, k] for i in joined] for k in teams)
                    + lpSum([slots_vars[i, k, j] for i in joined] for k in teams)
                )
                <= limit,
                f"Max_{limit}_games_per_week_in_{week}_team_{j}",
            )
    return prob


def field_limits(prob, teams, working_slots, slots_vars, field, min, max, variation=""):
    # set limits on field counts
    field_slots = working_slots[working_slots["Full_Field"].isin([field])].index

    for j in teams:
        prob += (
            lpSum([slots_vars[i, j, k] for i in field_slots for k in teams])
            + lpSum([slots_vars[i, k, j] for i in field_slots for k in teams])
        ) >= min, f"min_games_at_{field}_per_team_{j}_{variation}"

        prob += (
            lpSum([slots_vars[i, j, k] for i in field_slots for k in teams])
            + lpSum([slots_vars[i, k, j] for i in field_slots for k in teams])
        ) <= max, f"max_games_at_{field}_per_team_{j}_{variation}"
    return prob


def set_field_ratios(working_slots):
    fields = working_slots["Full_Field"].unique()
    field_ratios = {}
    for field in fields:
        field_mask = working_slots["Full_Field"] == field
        field_ratios[field] = len(working_slots[field_mask]) / len(working_slots)
    return field_ratios


def _slot_min_max(games_per_team, ratio, fudge):
    min_count = math.floor(ratio * games_per_team) - fudge
    max_count = math.ceil(ratio * games_per_team) + fudge
    return max(min_count, 0), max(max_count, 0)


def balance_field(prob, teams, games_per_team, working_slots, slots_vars, field, fudge=0, variation=""):
    field_slots = working_slots[working_slots["Full_Field"] == field].index
    if len(field_slots) == 0:
        return prob
    ratio = len(field_slots) / len(working_slots)
    min_count, max_count = _slot_min_max(games_per_team, ratio, fudge)
    return field_limits(prob, teams, working_slots, slots_vars, field, min_count, max_count, variation)


def balance_field_group(prob, teams, games_per_team, working_slots, slots_vars, fields, fudge=0, variation=""):
    group_slots = working_slots[working_slots["Full_Field"].isin(fields)].index
    if len(group_slots) == 0:
        return prob
    ratio = len(group_slots) / len(working_slots)
    min_count, max_count = _slot_min_max(games_per_team, ratio, fudge)
    for j in teams:
        prob += (
            lpSum([slots_vars[i, j, k] for i in group_slots for k in teams])
            + lpSum([slots_vars[i, k, j] for i in group_slots for k in teams])
        ) >= min_count, f"min_games_group_{variation}_{j}"
        prob += (
            lpSum([slots_vars[i, j, k] for i in group_slots for k in teams])
            + lpSum([slots_vars[i, k, j] for i in group_slots for k in teams])
        ) <= max_count, f"max_games_group_{variation}_{j}"
    return prob


def balance_slot_group(prob, teams, games_per_team, working_slots, slots_vars, slot_ids, fudge=0, variation="", all_teams=None):
    if len(slot_ids) == 0:
        return prob
    if all_teams is None:
        all_teams = teams
    ratio = len(slot_ids) / len(working_slots)
    min_count, max_count = _slot_min_max(games_per_team, ratio, fudge)
    for j in teams:
        prob += (
            lpSum([slots_vars[i, j, k] for i in slot_ids for k in all_teams])
            + lpSum([slots_vars[i, k, j] for i in slot_ids for k in all_teams])
        ) >= min_count, f"min_games_slots_{variation}_{j}"
        prob += (
            lpSum([slots_vars[i, j, k] for i in slot_ids for k in all_teams])
            + lpSum([slots_vars[i, k, j] for i in slot_ids for k in all_teams])
        ) <= max_count, f"max_games_slots_{variation}_{j}"
    return prob


def play_every_weekend(prob, teams, working_slots, slots_vars):
    weekends = ["Saturday", "Sunday"]
    # Exclude Week 1 (opening day weekend) from the requirement
    # Note: Week_Number is stored as string, so check against "1"
    filtered_slots = working_slots[working_slots["Week_Number"] != "1"]
    weeks = filtered_slots["Week_Name"].unique()
    for week in weeks:
        weekend_slots = filtered_slots[
            (filtered_slots["Week_Name"] == week)
            & (filtered_slots["Day_of_Week"].isin(weekends))
        ].index
        if len(weekend_slots) == 0:
            continue
        for j in teams:
            prob += (
                (
                    lpSum([slots_vars[i, j, k] for i in weekend_slots] for k in teams)
                    + lpSum([slots_vars[i, k, j] for i in weekend_slots] for k in teams)
                )
                >= 1,
                f"play_weekend_{week}_team_{j}",
            )
    return prob


def limit_back_to_back_weekends(prob, teams, working_slots, slots_vars, max_weeks=1):
    """
    Limit the number of weeks where a team plays both Saturday and Sunday.

    For each team, ensure they play back-to-back weekend games (both Saturday and Sunday
    in the same week) at most max_weeks times in the season.
    """
    # Exclude Week 1 (opening day)
    filtered_slots = working_slots[working_slots["Week_Number"] != "1"]
    weeks = filtered_slots["Week_Name"].unique()

    # Create auxiliary binary variables to track if a team plays both days in a week
    back_to_back_vars = prob.add_variable_dicts(
        "BackToBack",
        [(team, week) for team in teams for week in weeks],
        cat="Binary"
    )

    # Track which weeks have both Saturday and Sunday slots
    valid_weeks_for_team = {}

    for team in teams:
        valid_weeks_for_team[team] = []

        for week in weeks:
            # Get Saturday and Sunday slots for this week
            saturday_slots = filtered_slots[
                (filtered_slots["Week_Name"] == week) &
                (filtered_slots["Day_of_Week"] == "Saturday")
            ].index
            sunday_slots = filtered_slots[
                (filtered_slots["Week_Name"] == week) &
                (filtered_slots["Day_of_Week"] == "Sunday")
            ].index

            # Skip weeks with no Saturday or Sunday slots
            if len(saturday_slots) == 0 or len(sunday_slots) == 0:
                continue

            # Track this as a valid week
            valid_weeks_for_team[team].append(week)

            # Count games on Saturday for this team
            sat_games = lpSum([slots_vars[i, team, k] for i in saturday_slots for k in teams]) + \
                       lpSum([slots_vars[i, k, team] for i in saturday_slots for k in teams])

            # Count games on Sunday for this team
            sun_games = lpSum([slots_vars[i, team, k] for i in sunday_slots for k in teams]) + \
                       lpSum([slots_vars[i, k, team] for i in sunday_slots for k in teams])

            # If back_to_back is 1, both sat_games and sun_games must be >= 1
            # back_to_back >= sat_games + sun_games - 1 (forces it to 1 if both are 1)
            prob += back_to_back_vars[team, week] >= sat_games + sun_games - 1, \
                   f"BackToBack_lower_{team}_{week}"
            # back_to_back <= sat_games (forces it to 0 if no Saturday game)
            prob += back_to_back_vars[team, week] <= sat_games, \
                   f"BackToBack_sat_{team}_{week}"
            # back_to_back <= sun_games (forces it to 0 if no Sunday game)
            prob += back_to_back_vars[team, week] <= sun_games, \
                   f"BackToBack_sun_{team}_{week}"

        # Limit total back-to-back weekends per team
        if len(valid_weeks_for_team[team]) > 0:
            prob += lpSum([back_to_back_vars[team, week] for week in valid_weeks_for_team[team]]) <= max_weeks, \
                   f"Max_BackToBack_Weekends_{team}"

    return prob


def balance_fields(prob, teams, games_per_team, working_slots, slots_vars, fudge=0):
    field_ratios = set_field_ratios(working_slots)
    for field in field_ratios:
        min_count, max_count = _slot_min_max(games_per_team, field_ratios[field], fudge)
        prob = field_limits(prob, teams, working_slots, slots_vars, field, min_count, max_count)
    return prob


def avoid_team_conflicts(prob, teams, working_slots, slots_vars, cFrame, conflict_pairs, label="COACH"):
    scheduled = cFrame[cFrame["Division"].notna()].copy()
    for team, other_team in conflict_pairs:
        if team not in teams:
            continue
        other_games = scheduled[
            (scheduled["Home_Team"] == other_team) | (scheduled["Away_Team"] == other_team)
        ]
        if other_games.empty:
            continue
        # Build start/end timestamps for other team's games
        other_starts = pd.to_datetime(other_games["Date"] + " " + other_games["Start"])
        other_ends = pd.to_datetime(other_games["Date"] + " " + other_games["End"])
        # Build start/end timestamps for candidate slots
        slot_starts = pd.to_datetime(working_slots["Date"] + " " + working_slots["Start"])
        slot_ends = pd.to_datetime(working_slots["Date"] + " " + working_slots["End"])
        # Find slots that overlap with any of the other team's games
        conflict_slot_ids = set()
        for g_start, g_end in zip(other_starts, other_ends):
            overlapping = (slot_starts < g_end) & (slot_ends > g_start)
            conflict_slot_ids.update(working_slots[overlapping].index)
        conflict_slots = list(conflict_slot_ids)
        if len(conflict_slots) == 0:
            continue
        safe_label = f"{label}_{team}_{other_team}".replace(" ", "_")
        prob += (
            (
                lpSum([slots_vars[i, team, k] for i in conflict_slots for k in teams])
                + lpSum([slots_vars[i, k, team] for i in conflict_slots for k in teams])
            )
            == 0,
            f"avoid_conflict_{safe_label}",
        )
    return prob

class NoFeasibleSolution(RuntimeError):
    """CBC returned no usable integer solution; never export its relaxation."""


def solveMe(prob, working_slots, msg=False, time_limit=None, warm=False, parallel=False):

    # Solve (quietly). warm=True feeds CBC the vars' setInitialValue()s as a starting
    # point (used for the two-phase feasibility-then-optimize solve in pulpFall).
    # parallel=True uses CBC_THREADS — ONLY safe for the warm-started phase 2 (see the
    # CBC_THREADS note); feasibility-finding solves must stay single-threaded.
    logger.info("Solver starting...")
    kwargs = {"path": os.environ.get("CBC_PATH", "cbc"), "msg": msg, "warmStart": warm}
    # Only PASS -threads for the parallel (warm-started phase-2) path. Passing -threads 1
    # is NOT the same as omitting it: -threads N (even N=1) puts CBC on its deterministic
    # PARALLEL branch-and-bound path, which carries overhead and weaker feasibility diving.
    # Omitting the flag keeps CBC on its faster serial path (what feasibility-finding needs).
    if parallel:
        kwargs["threads"] = CBC_THREADS
    if time_limit is not None:
        kwargs["timeLimit"] = time_limit
    stats = prob.solve(COIN_CMD(**kwargs))
    logger.info("Solver finished: %s", stats.status_str)
    # Time-limited incumbents are useful, but an LP relaxation is not a schedule.
    if not stats.has_solution or not prob.valid(1e-5):
        raise NoFeasibleSolution(f"CBC returned no valid integer solution ({stats.status_str})")
    if stats.status == LpSolveStatus.Optimal:
        logger.info("An optimal solution has been found")
    return prob
