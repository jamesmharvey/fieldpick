import pandas as pd
import logging
import warnings

# pandas 2.2's refcount-based chained-assignment detector misfires under
# Python 3.14 — it warns even on textbook df[[...]].copy() + column assignment.
# Everything below assigns to explicit copies. This filter is the sole
# suppression; publish_juniors.py and prepare_sportsconnect.py hit the same
# false positive.
warnings.filterwarnings("ignore", message="ChainedAssignmentError")


logging.getLogger("weasyprint").setLevel(logging.ERROR)

from frametools import generate_team_schedules

from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML
import os
import datetime
from functools import partial
from inputs import team_names, season_name

season_file = season_name.replace(" ", "_")  # e.g. "Spring_2026" for filenames

base_url = os.path.dirname(os.path.realpath(__file__))

now=datetime.datetime.now()


logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.ERROR,
)
logger = logging.getLogger()


def team_display_name(division, value):
    # Accept a calendar team code (map it) or an already-assigned display name
    # (pass through). Fail loudly on anything else: a silent fallback here once
    # shipped PDFs with 2023 team names.
    names = team_names.get(division)
    if names is None:
        raise SystemExit(f"Division {division} missing from team_names in inputs.py")
    if pd.isna(value) or value in names.values():
        return value
    if value in names:
        return names[value]
    raise SystemExit(f"Unknown team '{value}' in {division} — stale calendar.pkl or team_names in inputs.py")


# Load calendar
logger.info("Loading calendar data")
save_file = "data/calendar.pkl"
cFrame = pd.read_pickle(save_file)
print(f"Loaded {len(cFrame)} slots")


# Jinja Template
env = Environment(loader=FileSystemLoader("."))
template = env.get_template("fieldpick/reports/html_schedule.j2")


divisionFrames = generate_team_schedules(cFrame)
if not divisionFrames:
    raise SystemExit("No divisions with assigned games in data/calendar.pkl — run the solvers first")
print(f"Rendering {len(divisionFrames)} division(s): {', '.join(divisionFrames)}")

for division in divisionFrames.keys():

    # if division != "Juniors":
    #     continue
    #if division != "Challenger": continue

    code_to_name = partial(team_display_name, division)

    rendered_docs = []

    for team in divisionFrames[division].keys():
        print (f"Generating schedule for {division} {team}")
        team_frame = divisionFrames[division][team]

        # Keep-list of the columns families see, in display order. A new calendar
        # column can't silently leak into the PDF, and a missing one fails loudly.
        # Location is deliberately kept — Field alone ("D2", "Main") is ambiguous
        # without the park name.
        keep_columns = [
            "Week_Name",
            "Day_of_Week",
            "Date",
            "Start",
            "End",
            "Location",
            "Field",
            "Home_Team_Name",
            "Away_Team_Name",
        ]
        missing = [c for c in keep_columns if c not in team_frame.columns]
        if missing:
            raise SystemExit(f"data/calendar.pkl is missing expected columns: {missing}")
        # The *_Team_Name columns hold raw codes when name assignment hasn't run upstream
        team_frame = team_frame[keep_columns].assign(
            Home_Team_Name=team_frame["Home_Team_Name"].map(code_to_name),
            Away_Team_Name=team_frame["Away_Team_Name"].map(code_to_name),
        )

        rename_columns = {
            "Week_Name": "Week",
            "Day_of_Week": "Day",
            "Home_Team_Name": "Home",
            "Away_Team_Name": "Away",
            "Start": "Field Start",
        }
        team_frame.rename(rename_columns, axis=1, inplace=True)

        team_name = code_to_name(team)

        template_vars = {
            "title": f"{division} Schedule",
            "team_name": f"{team_name}",
            "team_number": f"{team}",
            "division_name": f"{division}",
            "division_data": team_frame.to_html(index=False),
            "now": now,
        }
        html_out = template.render(template_vars)

        # Render once; the combined division PDF below reuses the same document —
        # rendering dominates this script's runtime.
        doc = HTML(string=html_out, base_url=base_url).render(
            stylesheets=[os.path.join(base_url, "reports", "style.css")]
        )

        if not os.path.exists(division):
            os.makedirs(division)
        doc.write_pdf(f"{division}/{division}_{team_name}_SFLL_{season_file}_Schedule.pdf")

        rendered_docs.append(doc)


    page_one = rendered_docs[0]
    for doc in rendered_docs[1:]:
        page_one.pages.extend(doc.pages)

    page_one.write_pdf(f"SFLL_{season_file}_Schedule_{division}.pdf")
