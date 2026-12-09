# Season details

from datetime import timedelta, datetime

# Duplicate of helpers.py (circumvent circular import??)


def date_string_to_datetime(date):
    # print(f"Converting {date} to datetime")
    return datetime.strptime(date, "%m/%d/%Y")


season_name = "Spring 2026"

start_date = date_string_to_datetime("3/7/2026")

week_split_data = {}
for week in range(1, 20):
    week_split_data[f"Week {week}"] = start_date + timedelta(7) * (week - 1)
    # print(f"Week {week} - {week_split_data[f'Week {week}']}")


blackout_dates = [
    "4/4/2026",  # Giants Saturday
    "4/5/2026",  # Easter Sunday
]
# Datetime conversion for blackouts
blackout_days = [date_string_to_datetime(item) for item in blackout_dates]

division_info = {
    "Tee Ball": {
        "teams": 12,
        "games": 9,
        "time_length": "90",
        "random_seed": 1737,
        "max_loops": 10,

    },
    "Lower Farm": {
        "teams": 14,
        "games": 10,
        "time_length": "120",
        "random_seed": 1582,
        "max_loops": 10,
    },
    "Upper Farm": {
        "teams": 12,
        "games": 10,
        "time_length": "120",
        "random_seed": 1879,
        "max_loops": 10,
    },
    "Rookie": {
        "teams": 12,  # 1  2  3  4  TI E  7  8  9  10 11 12 13
        "games": 10,
        "time_length": "150",
        "random_seed": 3127,  # 1.729 with seed 1936
        "max_loops": 10,
    },
    "Minors AA": {
        "games": 11,
        "teams": 10,
        "time_length": "150",
        # "random_seed": 10511,

        "random_seed": 10511,
        "max_loops": 200,
        "denied_fields": ["Kimbell D3 SW"],
    },
    "Minors AAA": {
        "games": 12,
        "teams": 10,
        "time_length": "150",
        "random_seed": 1975,  # 1.040 with seed 567
        "max_loops": 200,
        "denied_fields": ["Kimbell D3 SW", "Ft. Scott - South"],
    },
    "Majors": {
        "games": 15,
        "teams": 10,
        "time_length": "150",
        "random_seed": 292,  # 1.579 with seed 292
        "max_loops": 200,
        "denied_fields": ["Kimbell D3 SW", "Ft. Scott - South", "Rossi Park #1"],
    },
    "Juniors": {
        # The PADRES withdrew on the eve of the 2026 season and Juniors was
        # re-solved standalone with 7 teams (this config; a last-minute fix
        # never meant to integrate with the rest of the repo). The tracked
        # sportsConnect.csv still holds the ORIGINAL 8-team Juniors schedule
        # (codes Juniors_01..08, Padres' never-played games included) — stale
        # for Juniors. The re-solve likely renumbered team codes: its pickle
        # contains a Juniors_03 although Padres (the table's _03) withdrew.
        # Historical team-code mapping is unresolved; verify before reusing.
        "teams": 7,
        # Juniors plays a range, not an exact count: games is the minimum (and
        # the balance target in pulpAAA_Juniors), max_games the cap. checks.py
        # reads the same two keys, so solver and gate can't drift.
        "games": 13,
        "max_games": 14,
        "skip_weeks": ["11", "12", "13"],
        "time_length": "180",
        "denied_fields": ["Riordan"],
        "playoffs": None,
    },
    "Challenger": {
        "teams": 4,
        "games": 8,
        "time_length": "120",
    }
}

# https://sfrecpark.org/525/Individual-Field-Maps
field_info = {
    "Christopher - Field 1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Crocker Amazon D3": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Crocker Amazon D4": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Crocker Amazon D5": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Crocker Amazon - D2": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Eureka": {"Region": "SF", "Size": "46/60", "Type": "grass", "Infield":  "dirt"},
    "Fort Scott - North Diamond": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Fort Scott - South Diamond": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Generic SFRPD Field": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Holly Park - Field 1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Ketcham - Field 1": {"Region": "TI", "Size": "46/60", "Type": "grass", "Infield":  "dirt"},
    "Kimbell - Diamond 1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "turf",
        "Infield":  "turf",
    },
    "Kimbell - Diamond 2": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "turf",
        "Infield":  "turf",
    },
    "Kimbell - Diamond 3": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "turf",
        "Infield":  "turf",
    },
    "Lang D1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "turf",
        "Infield":  "turf",
    },
    "Larsen - Field 1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Laurel Hill - Field 1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Louis Sutter  D1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Louis Sutter  D2": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "McCoppin": {
        "Region": "SF",
        "Size": "60/90",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Moscone D1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Moscone - D2": {
        "Region": "SF",
        "Size": "60/90",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Moscone D3": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Moscone - D4": {
        "Region": "SF",
        "Size": "60/90",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Palega D2": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Paul Goode - Main": {
        "Region": "SF",
        "Size": "60/90",
        "Type": "turf",
        "Infield":  "turf",
    },
    "Paul Goode - Practice": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "turf",
        "Infield":  "turf",
    },
    "Potrero D2": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Riordan - Field 1": {
        "Region": "SF",
        "Size": "60/90",
        "Type": "turf",
        "Infield":  "turf",
    },
    "Rossi - Field 1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Rossi - Field 2": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "South Sunset - Diamond 1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "turf",
        "Infield":  "turf",
    },
    "South Sunset - Diamond 2": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "turf",
        "Infield":  "turf",
    },
    "Silver Terrace D1": {
        "Region": "SF",
        "Size": "60/90",
        "Type": "turf",
        "Infield":  "turf",
    },
    "Silver Terrace D2": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "turf",
        "Infield":  "turf",
    },
    "Sunset Rec": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Balboa - Sweeney": {"Region": "SF", "Size": "60/90", "Type": "grass", "Infield":  "grass"},
    "Balboa - D1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Balboa - D2": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Tepper - Field 1": {"Region": "TI", "Size": "46/60", "Type": "grass", "Infield":  "grass"},
    "Riordan": {"Region": "SF", "Size": "60/90", "Type": "turf", "Infield":  "turf"},
    "West Sunset - Field 3": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "West Sunset - Field 1": {
        "Region": "SF",
        "Size": "60/90",
        "Type": "grass",
        "Infield":  "grass",
    },
    "West Sunset - D2": {
        "Region": "SF",
        "Size": "60/90",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Sunset Rec - Diamond": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Aptos - Field 1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Upper Noe - Field 1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Jackson Park - Diamond 2": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "dirt",
    },
    "Big Rec - Graham": {
        "Region": "SF",
        "Size": "60/90",
        "Type": "grass",
        "Infield":  "grass",
    },
    "Big Rec - Nealon": {
        "Region": "SF",
        "Size": "60/90",
        "Type": "grass",
        "Infield":  "grass",
    },
    "McCoppin - Field 1": {
        "Region": "SF",
        "Size": "60/90",
        "Type": "grass",
        "Infield":  "grass",
    },
    "TBD - Field 1": {
        "Region": "SF",
        "Size": "46/60",
        "Type": "grass",
        "Infield":  "grass",
    },
}


# Spring 2026 team names keyed by calendar team codes.
# Derived from "coach rosters/" CSVs + prepare_sportsconnect mappings and
# cross-checked against the published sportsConnect.csv <-> sportsConnect_Regular.csv
# pair, joined on SortOrder: all 972 shared team appearances match (Challenger's 16
# games exist only in the codes file). Note the published pair uses bare "01".."10"
# codes for Minors AAA and division-prefixed full names ("AA Red Sox"), so the
# comparison goes through prepare_sportsconnect's mapping, not this table directly.
# Challenger rosters are missing, so codes map to themselves, matching what was
# published.
team_names = {
    "Challenger": {
        "Challenger_01": "Challenger_01",
        "Challenger_02": "Challenger_02",
        "Challenger_03": "Challenger_03",
        "Challenger_04": "Challenger_04",
    },
    "Juniors": {
        "Juniors_01": "Red Sox",
        "Juniors_02": "Angels",
        "Juniors_03": "Padres",
        "Juniors_04": "Mariners",
        "Juniors_05": "Giants",
        "Juniors_06": "Diamondbacks",
        "Juniors_07": "Phillies",
        "Juniors_08": "Athletics",  # original 8-team numbering (matches the record); Padres (Juniors_03) withdrew eve-of-season
    },
    "Lower Farm": {
        "LowerFarm_01": "Nationals",
        "LowerFarm_02": "Padres",
        "LowerFarm_03": "Giants",
        "LowerFarm_04": "Rays",
        "LowerFarm_05": "Phillies",
        "LowerFarm_06": "Angels",
        "LowerFarm_07": "Red Sox",
        "LowerFarm_08": "Cubs",
        "LowerFarm_09": "Brewers",
        "LowerFarm_10": "Diamondbacks",
        "LowerFarm_11": "Twins",
        "LowerFarm_12": "Rangers",
        "LowerFarm_13": "Mariners",
        "LowerFarm_14": "Tigers",
    },
    "Majors": {
        "Majors_01": "Orioles",
        "Majors_02": "Red Sox",
        "Majors_03": "Angels",
        "Majors_04": "Athletics",
        "Majors_05": "Tigers",
        "Majors_06": "Giants",
        "Majors_07": "Phillies",
        "Majors_08": "Mets",
        "Majors_09": "Reds",
        "Majors_10": "Diamondbacks",
    },
    "Minors AA": {
        "AA_01": "Red Sox",
        "AA_02": "Reds",
        "AA_03": "Mets",
        "AA_04": "Tigers",
        "AA_05": "Angels",
        "AA_06": "Athletics",
        "AA_07": "Phillies",
        "AA_08": "Orioles",
        "AA_09": "Diamondbacks",
        "AA_10": "Giants",
    },
    "Minors AAA": {
        "AAA_01": "Phillies",
        "AAA_02": "Reds",
        "AAA_03": "Diamondbacks",
        "AAA_04": "Athletics",
        "AAA_05": "Red Sox",
        "AAA_06": "Mets",
        "AAA_07": "Orioles",
        "AAA_08": "Tigers",
        "AAA_09": "Angels",
        "AAA_10": "Giants",
    },
    "Rookie": {
        "Rookie_01": "Tigers",
        "Rookie_02": "Cubs",
        "Rookie_03": "Royals",
        "Rookie_04": "Red Sox",
        "Rookie_05": "Phillies",
        "Rookie_06": "Angels",
        "Rookie_07": "Mets",
        "Rookie_08": "Giants",
        "Rookie_09": "Reds",
        "Rookie_10": "Athletics",
        "Rookie_11": "Orioles",
        "Rookie_12": "Diamondbacks",
    },
    "Tee Ball": {
        "TeeBall_01": "Padres",
        "TeeBall_02": "Diamondbacks",
        "TeeBall_03": "Giants",
        "TeeBall_04": "Brewers",
        "TeeBall_05": "Phillies",
        "TeeBall_06": "Red Sox",
        "TeeBall_07": "Rays",
        "TeeBall_08": "Angels",
        "TeeBall_09": "Mariners",
        "TeeBall_10": "Cubs",
        "TeeBall_11": "Tigers",
        "TeeBall_12": "Twins",
    },
    "Upper Farm": {
        "UpperFarm_01": "Twins",
        "UpperFarm_02": "Cubs",
        "UpperFarm_03": "Giants",
        "UpperFarm_04": "Mariners",
        "UpperFarm_05": "Red Sox",
        "UpperFarm_06": "Rays",
        "UpperFarm_07": "Tigers",
        "UpperFarm_08": "Phillies",
        "UpperFarm_09": "Angels",
        "UpperFarm_10": "Brewers",
        "UpperFarm_11": "Diamondbacks",
        "UpperFarm_12": "Padres",
    },
}
