import pandas as pd
import logging
from frametools import (
    load_frame,
    filter_by_division,
    extract_teams,
    rows_with_team,
    rows_unused,
    extract_field_names,
    analyze_columns,
    generate_schedules,
)
from gsheets import publish_df_to_gsheet
from inputs import team_names

logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger()

import os
spreadsheet_key = os.environ.get("FIELDPICK_JUNIORS_SPREADSHEET_ID", "")

# Team name mapping, derived from the verified season table in inputs.py.
# (An earlier hardcoded 7-team map here was a verbatim 2023-table leftover
# — Mets/Cubs are not 2026 JUNIORS teams — replaced by the shared season table.
# NOTE: that table uses the record's original 8-team numbering, so its name
# labels are unreliable for the likely-renumbered re-solve pickle; see the
# renumbering note in inputs.py.)
short_names = team_names["Juniors"]  # code -> bare name, e.g. "Juniors_01" -> "Red Sox"
team_name_map = {code: f"Juniors {name}" for code, name in short_names.items()}


def replace_team_codes(df, columns):
    """Replace Juniors_XX codes with actual team names in specified columns."""
    df = df.copy()
    for col in columns:
        if col in df.columns:
            df[col] = df[col].replace(team_name_map)
    return df


# Load calendar
cFrame = load_frame("data/calendar.pkl")

############################################################################################################
# TAB 1: Analysis (Juniors only)
############################################################################################################
logger.info("Generating Juniors analysis")
aFrame = analyze_columns(cFrame)

# Filter to Juniors rows only
aFrame = aFrame[aFrame["Division"] == "Juniors"].copy()

# Replace team codes with names
aFrame["Team"] = aFrame["Team"].replace(team_name_map)

# Keep only Juniors-relevant columns
# Drop "Vs" columns for teams not in the season table (Vs 09-12). Vs 08
# survives only because the table has a Juniors_08 entry — against the
# 7-team pickle it is an all-zero column, kept as harmless noise.
# Also drop TI/SF region columns, Tepper columns, and fields not used by
# Juniors
drop_cols = []
for col in aFrame.columns:
    # Drop versus columns for teams not in this season's table
    if col.startswith("Vs ") and f"Juniors_{col.split()[-1]}" not in team_names["Juniors"]:
        drop_cols.append(col)
    # Drop TI-related columns (no TI fields for Juniors)
    if col in ("TI", "TI WeekEND", "TI WeekDAY", "SF", "SF WeekEND", "SF WeekDAY"):
        drop_cols.append(col)
    # Drop Tepper columns
    if "Tepper" in col:
        drop_cols.append(col)

# Drop fields that aren't used by Juniors
juniors_fields = set()
juniors_slots = cFrame[cFrame["Intended_Division"] == "Juniors"]
if len(juniors_slots) > 0:
    juniors_fields = set(juniors_slots["Full_Field"].unique())

for col in aFrame.columns:
    if col in extract_field_names(cFrame) and col not in juniors_fields:
        drop_cols.append(col)

# Also drop fields with all zeros in the Juniors data
for col in aFrame.columns:
    if col in juniors_fields:
        if (aFrame[col] == 0).all():
            drop_cols.append(col)

aFrame = aFrame.drop(columns=[c for c in set(drop_cols) if c in aFrame.columns])

# Rename "Vs" columns to use team names (short_names defined above from inputs.py)
vs_rename = {}
for col in aFrame.columns:
    if col.startswith("Vs "):
        num = col.split()[-1]
        code = f"Juniors_{num}"
        if code in short_names:
            vs_rename[col] = f"Vs {short_names[code]}"
aFrame = aFrame.rename(columns=vs_rename)

publish_df_to_gsheet(
    aFrame,
    spreadsheet_key=spreadsheet_key,
    worksheet_name="Analysis",
    clean=True,
)
logger.info("Published Analysis tab")

############################################################################################################
# TAB 2: Unassigned Juniors slots
############################################################################################################
logger.info("Generating unassigned Juniors slots")
uFrame = cFrame[
    (cFrame["Division"].isna()) & (cFrame["Intended_Division"] == "Juniors")
].copy()

# Keep useful columns
keep_cols = [
    "Week_Name",
    "Week_Number",
    "Day_of_Week",
    "Date",
    "Start",
    "End",
    "Location",
    "Field",
    "Full_Field",
]
uFrame = uFrame[[c for c in keep_cols if c in uFrame.columns]]

publish_df_to_gsheet(
    uFrame,
    spreadsheet_key=spreadsheet_key,
    worksheet_name="Unassigned",
    clean=True,
)
logger.info("Published Unassigned tab")

############################################################################################################
# TAB 3: Juniors schedule
############################################################################################################
logger.info("Generating Juniors schedule")
divisionFrames = generate_schedules(cFrame)
jFrame = divisionFrames.get("Juniors", pd.DataFrame())

if len(jFrame) == 0:
    logger.warning("No Juniors games found in schedule!")
else:
    # Replace team codes with names
    jFrame = replace_team_codes(jFrame, ["Home_Team", "Home_Team_Name", "Away_Team", "Away_Team_Name"])

    drop_columns = [
        "Week_Number",
        "Time_Length",
        "Intended_Division",
        "Day_of_Year",
        "Division",
        "Datestamp",
        "Notes",
        "Location",
        "Field",
        "Size",
        "Type",
        "Infield",
        "Sunset",
        "Region",
    ]
    for col in drop_columns:
        if col in jFrame.columns:
            jFrame = jFrame.drop(columns=col)

    publish_df_to_gsheet(
        jFrame,
        spreadsheet_key=spreadsheet_key,
        worksheet_name="Juniors",
        clean=True,
    )
    logger.info("Published Juniors tab")

logger.info("Done publishing to Juniors Google Sheet")
