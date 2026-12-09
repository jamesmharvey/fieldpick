# Fall 2026 calendar — built by replaying the field-schedule matrix
# (../fall-2026-field-matrix.csv) over the 9 game-Sundays.
#
# Fall ball is Sunday-only and the same field/time allocation repeats every week,
# so instead of spring's ~900 hand-written add_time_slots calls this reads the
# matrix (one row per division/time/field slot), groups a division's slots per
# field, and emits one add_time_slots call per (division, field) across
# 9/13/2026–11/8/2026. Hidden matrix columns (KET, PGM) are already excluded
# upstream. Juniors + Seniors share the JR/SR slots and are tagged with the
# combined "Juniors/Seniors" division for the combined solver to split.
#
# Spring's create-calendar.py is archived at fieldpick/archive/spring_2026/.

import csv
import logging
import os
from collections import defaultdict

import pandas as pd

from helpers import add_time_slots
from frametools import save_frame

logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger()
pd.set_option("display.max_rows", 500)

SEASON_START = "9/13/2026"
SEASON_END = "11/8/2026"

# matrix division code -> fieldpick division ("JR/SR" -> combined tag)
DIVISION = {
    "TB": "Tee Ball", "LF": "Lower Farm", "UF": "Upper Farm", "RK": "Rookie",
    "A2": "Minors AA", "A3": "Minors AAA", "MJ": "Majors", "JR/SR": "Juniors/Seniors",
}

# matrix field code -> (location, field) matching inputs.field_info keys
FIELD = {
    "TEP": ("Tepper", "Field 1"),
    "APT": ("Aptos", "Field 1"),
    "BBD1": ("Balboa", "D1"),
    "BBD2": ("Balboa", "D2"),
    "FSN": ("Fort Scott", "North Diamond"),
    "FSS": ("Fort Scott", "South Diamond"),
    "JKD1": ("Jackson Park", "Diamond 1"),
    "JS": ("Junipero Serra", "Field 1"),
    "LAR": ("Larsen", "Field 1"),
    "LH": ("Laurel Hill", "Field 1"),
    "PRK": ("Parkside", "Field 1"),
    "PTD2": ("Potrero", "D2"),
    "RSD1": ("Rossi", "Field 1"),
    "RSD2": ("Rossi", "Field 2"),
    "SR": ("Sunset Rec", "Diamond"),
    "WSD1": ("West Sunset", "Field 1"),
    "WSD2": ("West Sunset", "D2"),
    "WSD3": ("West Sunset", "Field 3"),
}

GAME_MINUTES = {"Tee Ball": 120}  # everything else 3 hours


def game_length(division):
    return GAME_MINUTES.get(division, 180)


def end_time(start, minutes):
    h, m = (int(x) for x in start.split(":"))
    total = h * 60 + m + minutes
    return f"{total // 60:02d}:{total % 60:02d}"


matrix_path = os.path.join(os.path.dirname(__file__), "..", "fall-2026-field-matrix.csv")

# group a division's (start, end) time windows per field
slots = defaultdict(set)  # (division, location, field) -> {(start, end)}
with open(matrix_path, encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        division = DIVISION[row["Division"]]
        location, field = FIELD[row["Field Code"]]
        h, m = (int(x) for x in row["Start Time"].split(":"))
        start = f"{h:02d}:{m:02d}"
        slots[(division, location, field)].add((start, end_time(start, game_length(division))))

cFrame = pd.DataFrame()
for (division, location, field), times in sorted(slots.items()):
    cFrame = add_time_slots(
        locations=[location],
        fields=[field],
        intended_division=division,
        days_of_week=["Sunday"],
        start_day=SEASON_START,
        end_day=SEASON_END,
        times=sorted(times),
        input=cFrame,
    )

# Reproduce the arrangement promoted on 2026-08-31 (6461e5c). The permit
# matrix predates the LF/Rookie time swap and the subsequent venue exchange.
# Keep rows tied to their physical field/time; only division ownership changes.
for idx, row in cFrame.iterrows():
    if row["Location"] not in ("Laurel Hill", "Larsen"):
        continue
    exception_week = row["Week_Name"] in ("Week 2", "Week 9")
    if row["Start"] == "11:00":
        upper_farm_field = "Larsen" if exception_week else "Laurel Hill"
        cFrame.at[idx, "Intended_Division"] = "Upper Farm" if row["Location"] == upper_farm_field else "Rookie"
    elif row["Start"] == "14:00":
        lower_farm_field = "Laurel Hill" if exception_week else "Larsen"
        cFrame.at[idx, "Intended_Division"] = "Lower Farm" if row["Location"] == lower_farm_field else "Rookie"

logger.info(f"Built {len(cFrame)} calendar slots across {cFrame['Date'].nunique()} Sundays "
            f"({len(slots)} division-field groups)")
per_div = cFrame.groupby("Intended_Division").size().to_dict()
logger.info(f"Slots per division per season: {per_div}")
save_frame(cFrame, "calendar.pkl")
