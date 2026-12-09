# Season details — Fall 2026
#
# Fall ball is SUNDAY-ONLY: 9 game-Sundays, Sep 13 – Nov 8, 2026. Every team
# plays exactly one game each Sunday (9 games), team counts are even (no byes),
# and there are no cross-day constraints — so all the spring one-offs (seed
# tuning, denied_fields, skip_weeks, playoffs, back-to-back-day hacks, the
# Padres-withdrawal patches) are intentionally gone. The field/time allocation
# per division comes from the field-schedule matrix (fall-2026-field-matrix.csv),
# replayed over the 9 Sundays by create-calendar.py.
#
# Spring 2026 config is archived at fieldpick/archive/spring_2026/ for reference.

from datetime import timedelta, datetime
import os


def date_string_to_datetime(date):
    return datetime.strptime(date, "%m/%d/%Y")


season_name = "Fall 2026"

# Google Sheet this season publishes to (gsheets.py / publish.py / analysis.py).
# A fresh sheet per season so publishing never clobbers a prior season's record.
spreadsheet_key = os.environ.get('FIELDPICK_SPREADSHEET_ID', '')

start_date = date_string_to_datetime("9/13/2026")

# 9 game-Sundays (Week 1 = Sep 13 … Week 9 = Nov 8)
week_split_data = {}
for week in range(1, 10):
    week_split_data[f"Week {week}"] = start_date + timedelta(7) * (week - 1)

blackout_dates = []  # none — 9 clean Sundays
blackout_days = [date_string_to_datetime(item) for item in blackout_dates]

# time_length from the matrix legend (Tee Ball 2h; all others 3h). Juniors and
# Seniors are separate divisions but SHARE the JR/SR field slots and are solved
# together (see create-calendar's "Juniors/Seniors" combined tag + the combined
# solver).
division_info = {
    "Tee Ball":   {"teams": 10, "games": 9, "time_length": "120", "random_seed": 1737},
    "Lower Farm": {"teams": 10, "games": 9, "time_length": "180", "random_seed": 1582},
    "Upper Farm": {"teams": 10, "games": 9, "time_length": "180", "random_seed": 1879},
    "Rookie":     {"teams": 10, "games": 9, "time_length": "180", "random_seed": 3127},
    "Minors AA":  {"teams": 12, "games": 9, "time_length": "180", "random_seed": 10511},
    "Minors AAA": {"teams": 12, "games": 9, "time_length": "180", "random_seed": 1975},
    "Majors":     {"teams": 10, "games": 9, "time_length": "180", "random_seed": 292},
    "Juniors":    {"teams": 4,  "games": 9, "time_length": "180", "random_seed": 111},
    "Seniors":    {"teams": 4,  "games": 9, "time_length": "180", "random_seed": 222},
}

# Only the 18 real fall fields (hidden matrix columns KET + PGM are excluded).
# Keys are "Location - Field" (what add_time_slots builds as Full_Field).
field_info = {
    "Tepper - Field 1":           {"Region": "TI", "Size": "46/60", "Type": "grass", "Infield": "grass"},
    "Aptos - Field 1":            {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "grass"},
    "Balboa - D1":                {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "grass"},
    "Balboa - D2":                {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "grass"},
    "Fort Scott - North Diamond": {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "grass"},
    "Fort Scott - South Diamond": {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "dirt"},
    "Jackson Park - Diamond 1":   {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "dirt"},
    "Junipero Serra - Field 1":   {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "dirt"},
    "Larsen - Field 1":           {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "grass"},
    "Laurel Hill - Field 1":      {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "grass"},
    "Parkside - Field 1":         {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "dirt"},
    "Potrero - D2":               {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "dirt"},
    "Rossi - Field 1":            {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "grass"},
    "Rossi - Field 2":            {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "grass"},
    "Sunset Rec - Diamond":       {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield": "dirt"},
    "West Sunset - Field 1":      {"Region": "SF", "Size": "60/90", "Type": "grass", "Infield": "grass"},
    "West Sunset - D2":           {"Region": "SF", "Size": "60/90", "Type": "grass", "Infield": "grass"},
    "West Sunset - Field 3":      {"Region": "SF", "Size": "60/90", "Type": "grass", "Infield": "grass"},
}

# Short labels for the Analysis-tab per-field columns. Those columns are narrow
# with VERTICAL (stacked) headers, so a full "Location - Field" name would force an
# absurdly tall header row (and near-identical names like the two West Sunset
# fields only differ in the last character). These stay <=10 chars and distinct.
analysis_field_labels = {
    "Tepper - Field 1": "Tepper",
    "Aptos - Field 1": "Aptos",
    "Balboa - D1": "Balboa D1",
    "Balboa - D2": "Balboa D2",
    "Fort Scott - North Diamond": "FtScott N",
    "Fort Scott - South Diamond": "FtScott S",
    "Jackson Park - Diamond 1": "Jackson",
    "Junipero Serra - Field 1": "JunSerra",
    "Larsen - Field 1": "Larsen",
    "Laurel Hill - Field 1": "LaurelHill",
    "Parkside - Field 1": "Parkside",
    "Potrero - D2": "Potrero",
    "Rossi - Field 1": "Rossi 1",
    "Rossi - Field 2": "Rossi 2",
    "Sunset Rec - Diamond": "SunsetRec",
    "West Sunset - Field 1": "WSunset 1",
    "West Sunset - D2": "WSunset D2",
    "West Sunset - Field 3": "WSunset 3",
}

# Placeholder team names (real fall names TBD — rosters use "Division Team N").
# Swap real names in here later; assign_names.py / publish read this map.
_sc_names = {
    "Tee Ball": "TeeBall", "Lower Farm": "LowerFarm", "Upper Farm": "UpperFarm",
    "Rookie": "Rookie", "Minors AA": "AA", "Minors AAA": "AAA", "Majors": "Majors",
    "Juniors": "Juniors", "Seniors": "Seniors",
}
team_names = {
    div: {f"{_sc_names[div]}_{i + 1:02d}": f"{div} Team {i + 1}" for i in range(info["teams"])}
    for div, info in division_info.items()
}

# Shared-coach team pairs from the (gitignored) multi_division_coaches.csv — team
# codes only, no PII. Lives here (not in pulpFall) so both the solver and the
# Analysis-tab "Shared Coach" column can read it without a circular import.
# Synced from the roster Sheet 2026-08-21 (Ver 8/21). Coach01 dropped off UF_04;
# Coach02 + Coach03 added. Coach04 + Coach05 ADDED 2026-08-31: their 2nd team is a Seniors
# team tagged "Select" on the roster, but those ARE scheduled (Seniors_03/Seniors_04),
# so the earlier exclusion was wrong (missed 9/9 and 7/9 weekly overlaps).
COACH_CONFLICTS = [
    ("AAA_05", "LowerFarm_08"),      # Coach02
    ("AAA_05", "TeeBall_04"),        # Coach06
    ("AA_08", "Majors_01"),          # Coach16  (Majors_01 = "Fort Myers Mighty Mussles")
    ("AA_04", "Seniors_03"),         # Coach04 (Seniors "Select" = Seniors Team 3)
    ("Juniors_03", "Majors_09"),     # Coach07  (Juniors handled by Jr/Sr solver)
    ("AA_11", "Majors_04"),          # Coach08
    ("AA_12", "Majors_01"),          # Coach09
    ("AA_06", "UpperFarm_04"),       # Coach10
    ("AAA_02", "UpperFarm_06"),      # Coach11
    ("LowerFarm_01", "Seniors_04"),  # Coach05 (Seniors "Select" = Seniors Team 4)
    ("AA_08", "TeeBall_03"),         # Coach12
    ("Rookie_08", "TeeBall_08"),     # Coach13
    ("AA_02", "TeeBall_05"),         # Coach14
    ("AA_12", "UpperFarm_06"),       # Coach03
    ("LowerFarm_01", "TeeBall_09"),  # Coach15
]

# Shared-coach BACK-TO-BACK rules. A coach's two teams can end up "back-to-back"
# (games within ~30 min); the coach then can't be at the end of one and the start of
# the other unless the fields are compatible. These field sets are the transitions
# that ARE fine (no penalty): same multi-diamond complex (walkable), or the two
# cross-region pairs drivable in ~30 min. Same field is trivially fine too.
B2B_OK_SETS = [
    {"Rossi - Field 1", "Rossi - Field 2"},
    {"West Sunset - Field 1", "West Sunset - D2", "West Sunset - Field 3"},
    {"Tepper - Field 1", "Jackson Park - Diamond 1"},
    {"Tepper - Field 1", "Potrero - D2"},
]

# Coach(es) whose (younger) teams are HARD-required to share one field each week — the
# diamonds that host Tee Ball at 9:00 then Lower Farm at 11:00, so the coach just stays
# put. team pair (TB team solved first, partner second) -> allowed fields. EMPTY since the
# Laurel Hill arrangement (2026-08-31): LF no longer has an 11:00 slot on these diamonds —
# LF_01 (Coach15) plays the weekly 14:00 slot, a 3h gap after TeeBall_09, any field. The
# Coach15 pair used to live here: ("TeeBall_09", "LowerFarm_01") on Laurel Hill/Junipero
# Serra. Restore that shape only if the slot order reverts. (The TB-UF coach Coach01 left
# the roster 2026-08-21; the 11:00 walk-over fields are now Larsen->Rookie, LaurelHill->UF.)
B2B_SAME_FIELD = {}

# Date/field PINS: hard constraints that force specific league requests into the
# solve, so a re-solve reproduces them by construction (no post-solve surgery). Each
# pin sums a team's `plays` over the matching slots and constrains it. Matchers:
#   date       -- restrict to that Sunday (YYYY-MM-DD); omit for season-wide
#   field      -- substring of Full_Field (e.g. "Tepper")
#   start      -- exact Start "HH:MM"; start_max -- game starts at/before "HH:MM"
#   op/n       -- "==","<=",">=" the count n
# The solver's COACH_CONFLICTS logic then works the shared-coach cascade around them.
PINS = [
    {"team": "Majors_09", "date": "2026-09-13", "start": "09:00", "op": "==", "n": 1,
     "why": "Majors_09 early game 9/13"},
    {"team": "AAA_06", "date": "2026-10-18", "field": "Tepper", "op": "==", "n": 1,
     "why": "AAA_06 keeps its Tepper game 10/18"},
    {"team": "AAA_06", "date": "2026-10-25", "field": "Tepper", "op": "==", "n": 0,
     "why": "AAA_06 off Tepper 10/25"},
    {"team": "AAA_05", "date": "2026-09-13", "field": "Tepper", "op": "==", "n": 1,
     "why": "AAA_05 -> 8:30 Tepper 9/13 (their only Tepper game; accepts coach overlaps)"},
    # AAA_02 Tepper via an EXPLICIT SEEDED CASCADE on 10/11 : pin all six
    # coach-chained teams to non-overlapping slots so CBC starts from the valid arrangement it
    # otherwise can't find. Coach11: AAA_02(8:30 Tepper) -> UF_06(12:00 Aptos). Coach03: AA_12(9:00)
    # -> UF_06(12:00). Coach09: AA_12(9:00) / MJ_01(14:30). Coach16: MJ_01(14:30) / AA_08(11:00).
    # Coach12: AA_08(11:00) / TB_03(9:00). Every adjacent pair is gap-separated, no overlap.
    {"team": "AAA_02", "date": "2026-10-11", "field": "Tepper", "start": "08:30", "op": "==", "n": 1,
     "why": "cascade seed: AAA_02 -> 8:30 Tepper 10/11 (its Tepper game)"},
    {"team": "UpperFarm_06", "date": "2026-10-11", "field": "Aptos", "start": "12:00", "op": "==", "n": 1,
     "why": "cascade seed: UF_06 -> 12:00 Aptos 10/11 (clears Coach11 for AAA_02)"},
    {"team": "AA_12", "date": "2026-10-11", "start": "09:00", "op": "==", "n": 1,
     "why": "cascade seed: AA_12 -> 9:00 10/11 (clears Coach03 vs UF_06)"},
    {"team": "Majors_01", "date": "2026-10-11", "start": "14:30", "op": "==", "n": 1,
     "why": "cascade seed: Majors_01 -> 14:30 10/11 (clears Coach09 vs AA_12)"},
    {"team": "AA_08", "date": "2026-10-11", "start": "11:00", "op": "==", "n": 1,
     "why": "cascade seed: AA_08 -> 11:00 10/11 (clears Coach16 vs MJ_01, Coach12 vs TB_03)"},
    {"team": "TeeBall_03", "date": "2026-10-11", "start": "09:00", "op": "==", "n": 1,
     "why": "cascade seed: TB_03 -> 9:00 10/11 (clears Coach12 vs AA_08)"},
    {"team": "AA_07", "date": "2026-10-18", "start_max": "11:30", "op": "==", "n": 1,
     "why": "AA_07 morning game (9 or 11) on 10/18"},
    {"team": "AA_07", "date": "2026-11-01", "start": "09:00", "op": "==", "n": 1,
     "why": "AA_07 9:00 on 11/1 (hard; drop to soft if it makes the model infeasible)"},
    {"team": "AA_05", "date": "2026-09-27", "start": "14:00", "op": "==", "n": 1,
     "why": "Coach17 (AA_05 / Minors AA Team 5) latest afternoon game 9/27 (14:00 is the latest AA start)"},
    # Coach04 (AA_04/Seniors_03): AA_04 off mid-day (11:00/11:30) season-wide so a Seniors
    # slot is free EVERY week for Seniors_03 to avoid it (the re-solve could otherwise drop
    # AA_04 into mid-day on any week). Feasible once Jr/Sr is cleared before the AA solve.
    {"team": "AA_04", "start": "11:00", "op": "==", "n": 0,
     "why": "Coach04: AA_04 off 11:00 all weeks (leave a Seniors slot free for Seniors_03)"},
    {"team": "AA_04", "start": "11:30", "op": "==", "n": 0,
     "why": "Coach04: AA_04 off 11:30 Tepper all weeks"},
    # LAUREL HILL ARRANGEMENT (live as of 2026-08-31, president-approved): the LF/Rookie
    # slots at Larsen + Laurel Hill were re-ordered to TB 9-11 / {Rookie|UF} 11-2 / LF 14-17,
    # giving LF_01 a weekly 14:00 game that clears BOTH TeeBall_09 (Coach15) and Seniors_04
    # (Coach05, pinned to 9:00). Venue split: LF's 14:00 slot is at LARSEN on 7 weeks (short
    # hop for Kevin Coach05 from West Sunset) and LAUREL HILL on wks 2+9 (keeps Coach10's
    # 0-min UF_04->AA_06 dash at Larsen). create-calendar.py applies this arrangement
    # and its wk2/9 venue exception after reading the original permit matrix.
    {"team": "LowerFarm_01", "start": "14:00", "op": "==", "n": 9,
     "why": "Coach05/Coach15 fix: LF_01 lives in the weekly 14:00 LF slot (Larsen x7, LH wks 2+9)"},
    {"team": "Seniors_04", "date": "2026-09-13", "start": "09:00", "op": "==", "n": 1,
     "why": "Coach05: Sr_04 -> 9:00 (clears LF_01's 14:00; the 12-3 slot would overlap)"},
    {"team": "Seniors_04", "date": "2026-09-20", "start": "09:00", "op": "==", "n": 1, "why": "Coach05: Sr_04 -> 9:00"},
    {"team": "Seniors_04", "date": "2026-09-27", "start": "09:00", "op": "==", "n": 1, "why": "Coach05: Sr_04 -> 9:00"},
    {"team": "Seniors_04", "date": "2026-10-04", "start": "09:00", "op": "==", "n": 1, "why": "Coach05: Sr_04 -> 9:00"},
    {"team": "Seniors_04", "date": "2026-10-11", "start": "09:00", "op": "==", "n": 1, "why": "Coach05: Sr_04 -> 9:00"},
    {"team": "Seniors_04", "date": "2026-10-18", "start": "09:00", "op": "==", "n": 1, "why": "Coach05: Sr_04 -> 9:00"},
    {"team": "Seniors_04", "date": "2026-10-25", "start": "09:00", "op": "==", "n": 1, "why": "Coach05: Sr_04 -> 9:00"},
    {"team": "Seniors_04", "date": "2026-11-01", "start": "09:00", "op": "==", "n": 1, "why": "Coach05: Sr_04 -> 9:00"},
    {"team": "Seniors_04", "date": "2026-11-08", "start": "09:00", "op": "==", "n": 1, "why": "Coach05: Sr_04 -> 9:00"},
    # The Coach07/Coach04/Coach05 9:00 squeeze: on weeks where Majors_09 forces Jr_03 to 9:00
    # AND AA_04's 14:00 forces Sr_03 to 9:00, only a Sr_03-v-Sr_04 head-to-head frees a 9:00
    # slot -- and only 3 exist. AA_04 -> 9:00 on wks 3,4,7 lands the head-to-heads on {2,5,9}.
    {"team": "AA_04", "date": "2026-09-27", "start": "09:00", "op": "==", "n": 1,
     "why": "squeeze fix: AA_04 -> 9:00 wk3 (frees Sr_03 to noon)"},
    {"team": "AA_04", "date": "2026-10-04", "start": "09:00", "op": "==", "n": 1,
     "why": "squeeze fix: AA_04 -> 9:00 wk4"},
    {"team": "AA_04", "date": "2026-10-25", "start": "09:00", "op": "==", "n": 1,
     "why": "squeeze fix: AA_04 -> 9:00 wk7"},
    # Coach02 (AAA_05/LF_08) is relaxed for the accepted wk1 Tepper overlap, so the solver
    # won't keep LF_08 clear of AAA_05 on its own: window pins do it. AAA_05 plays 12-3 on
    # wks 2,3,4,8 (LF_08 must be morning) and 11-2 on wk9 (LF_08 -> 8:00); LF_08 visits
    # LF_01's 14:00 slot only on wk1/wk9 (14-17 overlaps AAA_05 on wks 2-8).
    {"team": "LowerFarm_08", "date": "2026-09-20", "start": "11:00", "op": "==", "n": 0, "why": "Coach02: LF_08 morning wk2"},
    {"team": "LowerFarm_08", "date": "2026-09-27", "start": "11:00", "op": "==", "n": 0, "why": "Coach02: LF_08 morning wk3"},
    {"team": "LowerFarm_08", "date": "2026-10-04", "start": "11:00", "op": "==", "n": 0, "why": "Coach02: LF_08 morning wk4"},
    {"team": "LowerFarm_08", "date": "2026-11-01", "start": "11:00", "op": "==", "n": 0, "why": "Coach02: LF_08 morning wk8"},
    {"team": "LowerFarm_08", "date": "2026-11-08", "start": "08:00", "op": "==", "n": 1, "why": "Coach02: LF_08 -> 8:00 wk9"},
    {"team": "LowerFarm_08", "date": "2026-09-20", "start": "14:00", "op": "==", "n": 0, "why": "Coach02: LF_08 not in 14:00 slot wk2"},
    {"team": "LowerFarm_08", "date": "2026-09-27", "start": "14:00", "op": "==", "n": 0, "why": "Coach02: LF_08 not in 14:00 slot wk3"},
    {"team": "LowerFarm_08", "date": "2026-10-04", "start": "14:00", "op": "==", "n": 0, "why": "Coach02: LF_08 not in 14:00 slot wk4"},
    {"team": "LowerFarm_08", "date": "2026-10-11", "start": "14:00", "op": "==", "n": 0, "why": "Coach02: LF_08 not in 14:00 slot wk5"},
    {"team": "LowerFarm_08", "date": "2026-10-18", "start": "14:00", "op": "==", "n": 0, "why": "Coach02: LF_08 not in 14:00 slot wk6"},
    {"team": "LowerFarm_08", "date": "2026-10-25", "start": "14:00", "op": "==", "n": 0, "why": "Coach02: LF_08 not in 14:00 slot wk7"},
    {"team": "LowerFarm_08", "date": "2026-11-01", "start": "14:00", "op": "==", "n": 0, "why": "Coach02: LF_08 not in 14:00 slot wk8"},
]

# Coach-conflict pairs to RELAX for this solve (accepted overlaps). Required so the
# AAA_05 Tepper pin is feasible -- 8:30 Tepper 9/13 overlaps Coach02's LowerFarm_08 and
# Coach06's TeeBall_04; the configured exception permits those. Dropped from the hard no-overlap set.
# (The LF_08 window pins above keep Coach02 clean on wks 2-9 despite the relax; in the
# published schedule only the Coach06 wk1 overlap actually remains -- LF_08's wk1 visit
# to LF_01's 14:00 slot clears Coach02 even on Tepper morning.)
# Coach15 + Coach05 are HARD again since the Laurel Hill arrangement: LF_01's weekly 14:00
# game clears TeeBall_09 (9-11) and Seniors_04-at-9:00 outright -- no split needed.
RELAX_CONFLICTS = [
    ("AAA_05", "LowerFarm_08"),
    ("AAA_05", "TeeBall_04"),
]

# Short team-code prefixes for display (e.g. the Shared Coach column): AA_08 -> A2_08.
short_division_code = {
    "TeeBall": "TB", "LowerFarm": "LF", "UpperFarm": "UF", "Rookie": "RK",
    "AA": "A2", "AAA": "A3", "Majors": "MJ", "Juniors": "JR", "Seniors": "SR",
}
