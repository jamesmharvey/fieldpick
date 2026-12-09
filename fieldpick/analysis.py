import pandas as pd
import logging

from frametools import analyze_columns, generate_schedules, load_frame
from gsheets import publish_df_to_gsheet


logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger()


# Load calendar
cFrame = load_frame("data/calendar.pkl")


# The sportsConnect.csv export used to live here; it's now the separate
# export_sportsconnect.py so an analysis refresh can't rewrite the season record.

aFrame = analyze_columns(cFrame)
publish_df_to_gsheet(aFrame, worksheet_name="Analysis", clean=True, row_names=False)
aFrame.to_csv("analysis.csv", index=False)

# Apply the spring-style visual formatting (frozen header + identity columns,
# narrow numeric columns, green gradient, gray-zero matchup cells).
from format_analysis import format_analysis_tab  # noqa: E402
format_analysis_tab(aFrame)

uFrame = cFrame.query("Division != Division")
publish_df_to_gsheet(uFrame, worksheet_name="Unassigned", clean=True)

divisionFrames = generate_schedules(cFrame)
for division, division_frame in divisionFrames.items():
    drop_columns = [
        'Week_Number', 'Time_Length', 'Intended_Division',
        'Day_of_Year', 'Division', "Datestamp",
        "Home_Team", "Away_Team",
        'Notes', 'Location',	'Field', 'Size',
        'Type',	'Infield', 'Sunset', 'Region'
    ]
    for col in drop_columns:
        if col in division_frame.columns:
            division_frame = division_frame.drop(columns=col)
    publish_df_to_gsheet(
        division_frame, worksheet_name=f"{division}", clean=True)
