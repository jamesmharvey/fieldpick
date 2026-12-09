"""Set the display-name columns to the raw team CODES (Home_Team_Name = Home_Team,
Away_Team_Name = Away_Team), matching how the live fall schedule is currently
published (numbered teams, e.g. Majors_08). Run after any solve/assign_names that
put generic or real names in, when we want codes. Writes data/calendar.pkl.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame  # noqa: E402

c = load_frame("data/calendar.pkl")
for side in ("Home", "Away"):
    c[side + "_Team_Name"] = c[side + "_Team"]
save_frame(c, "calendar.pkl")
print("names set to codes -> data/calendar.pkl")
