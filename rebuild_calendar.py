"""
Helper script to rebuild create-calendar.py with new time slots
"""

# Read the header (lines 1-28)
header = '''from helpers import add_time_slots, fort_scott, tepper_ketcham, tuesday_thursday
import pandas as pd
import logging
from frametools import save_frame

logging.basicConfig(
    format="%(asctime)s %(levelname)s\\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger()


# Override pandas display settings
pd.set_option("display.max_rows", 500)

# initialize calendar
cFrame = pd.DataFrame()

# Define date ranges
regular_start = "3/7/2026"
end_tee_farm = "5/17/2026"
end_rookie = "4/26/2026"
end_aa = "4/26/2026"
end_aaa = "5/1/2026"
end_majors = "5/1/2026"
end_juniors = "4/25/2026"
end_challenger = end_tee_farm

'''

# Read generated time slots
with open('generated_calendar_slots.py', 'r') as f:
    time_slots = f.read()

# Footer with Challenger Mother's Day exclusion and cleanup
footer = '''
# Challenger does not play on Mother's Day.
cFrame = cFrame[
    ~(
        (cFrame["Date"] == "2026-05-10")
        & (cFrame["Intended_Division"] == "Challenger")
    )
]

# Opening day ceremony on 3/8 - no games before noon
cFrame = cFrame[
    ~(
        (cFrame["Date"] == "2026-03-08")
        & (cFrame["Start"] < "12:00")
    )
]

# No Juniors games on Sunday 3/8 (opening day)
cFrame = cFrame[
    ~(
        (cFrame["Date"] == "2026-03-08")
        & (cFrame["Intended_Division"] == "Juniors")
    )
]

# Reassign one BBD2 Thursday from Rookie to AA (3/19)
cFrame.loc[
    (cFrame["Full_Field"] == "Balboa - D2")
    & (cFrame["Day_of_Week"] == "Thursday")
    & (cFrame["Date"] == "2026-03-19"),
    "Intended_Division"
] = "Minors AA"

# Reassign one BBD2 Thursday from Rookie to AAA (4/16)
cFrame.loc[
    (cFrame["Full_Field"] == "Balboa - D2")
    & (cFrame["Day_of_Week"] == "Thursday")
    & (cFrame["Date"] == "2026-04-16"),
    "Intended_Division"
] = "Minors AAA"

# Reassign one Fort Scott South Saturday 17:00 slot from Majors to AAA (3/21)
cFrame.loc[
    (cFrame["Full_Field"] == "Fort Scott - South Diamond")
    & (cFrame["Day_of_Week"] == "Saturday")
    & (cFrame["Start"] == "17:00")
    & (cFrame["Intended_Division"] == "Majors")
    & (cFrame["Date"] == "2026-03-21"),
    "Intended_Division"
] = "Minors AAA"

# Reassign one Fort Scott South Saturday 17:00 slot from Majors to AAA (4/18)
cFrame.loc[
    (cFrame["Full_Field"] == "Fort Scott - South Diamond")
    & (cFrame["Day_of_Week"] == "Saturday")
    & (cFrame["Start"] == "17:00")
    & (cFrame["Intended_Division"] == "Majors")
    & (cFrame["Date"] == "2026-04-18"),
    "Intended_Division"
] = "Minors AAA"

# Reassign one Fort Scott South Saturday 17:00 slot from Majors to AAA (4/11)
cFrame.loc[
    (cFrame["Full_Field"] == "Fort Scott - South Diamond")
    & (cFrame["Day_of_Week"] == "Saturday")
    & (cFrame["Start"] == "17:00")
    & (cFrame["Intended_Division"] == "Majors")
    & (cFrame["Date"] == "2026-04-11"),
    "Intended_Division"
] = "Minors AAA"

# Reassign one Fort Scott South Saturday 17:00 slot from Majors to AAA (4/25)
cFrame.loc[
    (cFrame["Full_Field"] == "Fort Scott - South Diamond")
    & (cFrame["Day_of_Week"] == "Saturday")
    & (cFrame["Start"] == "17:00")
    & (cFrame["Intended_Division"] == "Majors")
    & (cFrame["Date"] == "2026-04-25"),
    "Intended_Division"
] = "Minors AAA"

# Remove AAA game at Fort Scott North on Tuesday 4/28
cFrame = cFrame[
    ~(
        (cFrame["Full_Field"] == "Fort Scott - North Diamond")
        & (cFrame["Day_of_Week"] == "Tuesday")
        & (cFrame["Intended_Division"] == "Minors AAA")
        & (cFrame["Date"] == "2026-04-28")
    )
]

# Remove AAA game at Fort Scott North on Friday 5/1 (if it exists, though should be filtered by end date)
cFrame = cFrame[
    ~(
        (cFrame["Full_Field"] == "Fort Scott - North Diamond")
        & (cFrame["Day_of_Week"] == "Friday")
        & (cFrame["Intended_Division"] == "Minors AAA")
        & (cFrame["Date"] == "2026-05-01")
    )
]

# ##################################################
# # Cleanup
cFrame.sort_values(by=["Datestamp"], inplace=True, ignore_index=True)


save_frame(cFrame, "calendar.pkl")
# publish_df_to_gsheet(cFrame)
'''

# Combine all parts
full_content = header + time_slots + footer

# Write to new create-calendar.py
with open('fieldpick/create-calendar.py', 'w') as f:
    f.write(full_content)

print("Successfully rebuilt create-calendar.py")
print(f"Total lines: {len(full_content.splitlines())}")
