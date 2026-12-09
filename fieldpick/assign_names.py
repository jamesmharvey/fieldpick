"""Re-map the Home/Away_Team_Name columns in data/calendar.pkl from the
code-keyed team_names table in inputs.py. Local fix step only — run
fieldpick/publish.py afterwards to push the result to the Google Sheet."""

import pandas as pd
import logging
from frametools import apply_team_names, save_frame
from inputs import team_names


logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger()


# Load calendar
logger.info("Loading calendar data")
save_file = "data/calendar.pkl"
cFrame = pd.read_pickle(save_file)
print(f"Loaded {len(cFrame)} slots")



# Challenger goes through the normal lookup — team_names maps its codes to
# themselves. (The old hard-overwrite to the literal "Challenger" destroyed
# the Challenger_NN matchups in the calendar.) The guarded mapping loop lives
# in frametools.apply_team_names, shared with swap.py's teams subcommand.
apply_team_names(cFrame, team_names)


save_frame(cFrame, "calendar.pkl")
