from helpers import add_time_slots, fort_scott, tepper_ketcham, tuesday_thursday
import pandas as pd
import logging
from frametools import save_frame

logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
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


##################################################
# Tee Ball (starts 3/14 — opening weekend 3/7 given to Lower Farm)

cFrame = add_time_slots(
    locations=["Fort Scott"],
    fields=["North Diamond"],
    intended_division="Tee Ball",
    days_of_week=["Saturday"],
    start_day="3/14/2026",
    end_day=end_tee_farm,
    times=[
        ("09:30", "11:00"),
        ("11:00", "12:30"),
        ("12:30", "14:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Fort Scott"],
    fields=["South Diamond"],
    intended_division="Tee Ball",
    days_of_week=["Saturday"],
    start_day="3/14/2026",
    end_day=end_tee_farm,
    times=[
        ("09:30", "11:00"),
        ("11:00", "12:30"),
        ("12:30", "14:00")
    ],
    input=cFrame,
)


##################################################
# Lower Farm — opening weekend 3/7 at Fort Scott + TBD

cFrame = add_time_slots(
    locations=["Fort Scott"],
    fields=["South Diamond"],
    intended_division="Lower Farm",
    days_of_week=["Saturday"],
    only_days=["3/7/2026"],
    times=[
        ("08:00", "10:00"),
        ("10:00", "12:00"),
        ("12:00", "14:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Fort Scott"],
    fields=["North Diamond"],
    intended_division="Lower Farm",
    days_of_week=["Saturday"],
    only_days=["3/7/2026"],
    times=[
        ("08:00", "10:00"),
        ("10:00", "12:00"),
        ("12:00", "14:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["TBD"],
    fields=["Field 1"],
    intended_division="Lower Farm",
    days_of_week=["Saturday"],
    only_days=["3/7/2026"],
    times=[
        ("09:00", "11:00")
    ],
    input=cFrame,
)

##################################################
# Lower Farm

cFrame = add_time_slots(
    locations=["Holly Park"],
    fields=["Field 1"],
    intended_division="Lower Farm",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_tee_farm,
    times=[
        ("09:00", "11:00"),
        ("11:00", "13:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Larsen"],
    fields=["Field 1"],
    intended_division="Lower Farm",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_tee_farm,
    times=[
        ("09:00", "11:00"),
        ("11:00", "13:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Rossi"],
    fields=["Field 1"],
    intended_division="Lower Farm",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_tee_farm,
    times=[
        ("09:00", "11:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Sunset Rec"],
    fields=["Diamond"],
    intended_division="Lower Farm",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_tee_farm,
    times=[
        ("09:00", "11:00"),
        ("11:00", "13:00")
    ],
    input=cFrame,
)


##################################################
# Upper Farm

cFrame = add_time_slots(
    locations=["Holly Park"],
    fields=["Field 1"],
    intended_division="Upper Farm",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_tee_farm,
    times=[
        ("13:00", "15:00"),
        ("15:00", "17:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Larsen"],
    fields=["Field 1"],
    intended_division="Upper Farm",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_tee_farm,
    times=[
        ("13:00", "15:00"),
        ("15:00", "17:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Sunset Rec"],
    fields=["Diamond"],
    intended_division="Upper Farm",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_tee_farm,
    times=[
        ("13:00", "15:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Upper Noe"],
    fields=["Field 1"],
    intended_division="Upper Farm",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_tee_farm,
    times=[
        ("13:00", "15:00")
    ],
    input=cFrame,
)


##################################################
# Rookie

cFrame = add_time_slots(
    locations=["Aptos"],
    fields=["Field 1"],
    intended_division="Rookie",
    days_of_week=["Saturday"],
    start_day=regular_start,
    end_day=end_rookie,
    times=[
        ("09:00", "11:30"),
        ("11:30", "14:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Tepper"],
    fields=["Field 1"],
    intended_division="Rookie",
    days_of_week=["Saturday"],
    start_day=regular_start,
    end_day=end_rookie,
    times=[
        ("11:00", "13:30")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Rossi"],
    fields=["Field 1"],
    intended_division="Rookie",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_rookie,
    times=[
        ("11:00", "13:30"),
        ("13:30", "16:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Aptos"],
    fields=["Field 1"],
    intended_division="Rookie",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_rookie,
    times=[
        ("13:00", "15:30")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Kimbell"],
    fields=["Diamond 2"],
    intended_division="Rookie",
    days_of_week=["Wednesday"],
    start_day=regular_start,
    end_day=end_rookie,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Kimbell"],
    fields=["Diamond 3"],
    intended_division="Rookie",
    days_of_week=["Wednesday"],
    start_day=regular_start,
    end_day=end_rookie,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Balboa"],
    fields=["D2"],
    intended_division="Rookie",
    days_of_week=["Thursday"],
    start_day=regular_start,
    end_day=end_rookie,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)


##################################################
# Minors AA

cFrame = add_time_slots(
    locations=["Tepper"],
    fields=["Field 1"],
    intended_division="Minors AA",
    days_of_week=["Saturday"],
    start_day=regular_start,
    end_day=end_aa,
    times=[
        ("13:30", "16:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Aptos"],
    fields=["Field 1"],
    intended_division="Minors AA",
    days_of_week=["Saturday"],
    start_day=regular_start,
    end_day=end_aa,
    times=[
        ("14:00", "16:30")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Fort Scott"],
    fields=["North Diamond"],
    intended_division="Majors",
    days_of_week=["Saturday"],
    start_day=regular_start,
    end_day=end_majors,
    times=[
        ("17:00", "19:30")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Sunset Rec"],
    fields=["Diamond"],
    intended_division="Minors AA",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_aa,
    times=[
        ("15:00", "17:30")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Upper Noe"],
    fields=["Field 1"],
    intended_division="Minors AA",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_aa,
    times=[
        ("15:00", "17:30")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Fort Scott"],
    fields=["South Diamond"],
    intended_division="Minors AA",
    days_of_week=["Tuesday"],
    start_day=regular_start,
    end_day=end_aa,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Christopher"],
    fields=["Field 1"],
    intended_division="Minors AA",
    days_of_week=["Tuesday"],
    start_day=regular_start,
    end_day=end_aa,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Fort Scott"],
    fields=["South Diamond"],
    intended_division="Minors AA",
    days_of_week=["Friday"],
    start_day=regular_start,
    end_day=end_aa,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)


##################################################
# Minors AAA

cFrame = add_time_slots(
    locations=["Rossi"],
    fields=["Field 2"],
    intended_division="Minors AAA",
    days_of_week=["Saturday"],
    start_day=regular_start,
    end_day=end_aaa,
    times=[
        ("09:00", "11:30"),
        ("14:00", "16:30")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Tepper"],
    fields=["Field 1"],
    intended_division="Minors AAA",
    days_of_week=["Saturday"],
    start_day=regular_start,
    end_day=end_aaa,
    times=[
        ("16:00", "18:30")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Tepper"],
    fields=["Field 1"],
    intended_division="Minors AAA",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_aaa,
    times=[
        ("08:30", "11:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["West Sunset"],
    fields=["Field 3"],
    intended_division="Minors AAA",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_aaa,
    times=[
        ("09:00", "11:30")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Tepper"],
    fields=["Field 1"],
    intended_division="Minors AAA",
    days_of_week=["Tuesday"],
    start_day=regular_start,
    end_day=end_aaa,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Fort Scott"],
    fields=["North Diamond"],
    intended_division="Minors AAA",
    days_of_week=["Tuesday"],
    start_day=regular_start,
    end_day=end_aaa,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Fort Scott"],
    fields=["North Diamond"],
    intended_division="Minors AAA",
    days_of_week=["Friday"],
    start_day=regular_start,
    end_day=end_aaa,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)


##################################################
# Majors

cFrame = add_time_slots(
    locations=["Tepper"],
    fields=["Field 1"],
    intended_division="Majors",
    days_of_week=["Saturday"],
    start_day=regular_start,
    end_day=end_majors,
    times=[
        ("08:30", "11:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Rossi"],
    fields=["Field 2"],
    intended_division="Majors",
    days_of_week=["Saturday"],
    start_day=regular_start,
    end_day=end_majors,
    times=[
        ("11:30", "14:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Fort Scott"],
    fields=["South Diamond"],
    intended_division="Minors AA",
    days_of_week=["Saturday"],
    start_day=regular_start,
    end_day=end_aa,
    times=[
        ("17:00", "19:30")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Tepper"],
    fields=["Field 1"],
    intended_division="Majors",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_majors,
    times=[
        ("11:00", "13:30"),
        ("15:30", "18:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Jackson Park"],
    fields=["Diamond 2"],
    intended_division="Majors",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_majors,
    times=[
        ("15:00", "17:30")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Tepper"],
    fields=["Field 1"],
    intended_division="Majors",
    days_of_week=["Wednesday"],
    start_day=regular_start,
    end_day=end_majors,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Kimbell"],
    fields=["Diamond 1"],
    intended_division="Majors",
    days_of_week=["Wednesday"],
    start_day=regular_start,
    end_day=end_majors,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Tepper"],
    fields=["Field 1"],
    intended_division="Majors",
    days_of_week=["Thursday"],
    start_day=regular_start,
    end_day=end_majors,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["South Sunset"],
    fields=["Diamond 1"],
    intended_division="Majors",
    days_of_week=["Thursday"],
    start_day=regular_start,
    end_day=end_majors,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["South Sunset"],
    fields=["Diamond 1"],
    intended_division="Majors",
    days_of_week=["Friday"],
    start_day=regular_start,
    end_day=end_majors,
    times=[
        ("17:30", "20:00")
    ],
    input=cFrame,
)


##################################################
# Juniors

cFrame = add_time_slots(
    locations=["Jackson Park"],
    fields=["Diamond 2"],
    intended_division="Juniors",
    days_of_week=["Saturday"],
    start_day=regular_start,
    end_day=end_juniors,
    times=[
        ("12:00", "15:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Paul Goode"],
    fields=["Main"],
    intended_division="Juniors",
    days_of_week=["Saturday"],
    start_day=regular_start,
    end_day=end_juniors,
    times=[
        ("15:00", "18:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["West Sunset"],
    fields=["Field 1"],
    intended_division="Juniors",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_juniors,
    times=[
        ("09:00", "12:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["West Sunset"],
    fields=["D2"],
    intended_division="Juniors",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_juniors,
    times=[
        ("12:00", "15:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Crocker Amazon"],
    fields=["D2"],
    intended_division="Juniors",
    days_of_week=["Wednesday"],
    start_day=regular_start,
    end_day=end_juniors,
    times=[
        ("17:00", "20:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["McCoppin"],
    fields=["Field 1"],
    intended_division="Juniors",
    days_of_week=["Wednesday"],
    start_day=regular_start,
    end_day=end_juniors,
    times=[
        ("17:00", "20:00")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["McCoppin"],
    fields=["Field 1"],
    intended_division="Juniors",
    days_of_week=["Friday"],
    start_day=regular_start,
    end_day=end_juniors,
    times=[
        ("17:00", "20:00")
    ],
    input=cFrame,
)

# Big Rec Graham - specific Fridays
cFrame = add_time_slots(
    locations=["Big Rec"],
    fields=["Graham"],
    intended_division="Juniors",
    days_of_week=["Friday"],
    only_days=["3/27/2026", "4/3/2026", "4/24/2026"],
    times=[
        ("17:00", "20:00")
    ],
    input=cFrame,
)

# Big Rec Nealon - specific Fridays
cFrame = add_time_slots(
    locations=["Big Rec"],
    fields=["Nealon"],
    intended_division="Juniors",
    days_of_week=["Friday"],
    only_days=["4/17/2026"],
    times=[
        ("17:00", "20:00")
    ],
    input=cFrame,
)

# Moscone D4 (Hennessey) - specific Fridays
cFrame = add_time_slots(
    locations=["Moscone"],
    fields=["D4"],
    intended_division="Juniors",
    days_of_week=["Friday"],
    only_days=["3/13/2026", "3/20/2026"],
    times=[
        ("17:45", "20:45")
    ],
    input=cFrame,
)

# Moscone D2 (Garrigan) - specific Fridays
cFrame = add_time_slots(
    locations=["Moscone"],
    fields=["D2"],
    intended_division="Juniors",
    days_of_week=["Friday"],
    only_days=["4/10/2026"],
    times=[
        ("17:45", "20:45")
    ],
    input=cFrame,
)


##################################################
# Challenger

cFrame = add_time_slots(
    locations=["Tepper"],
    fields=["Field 1"],
    intended_division="Challenger",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_challenger,
    times=[
        ("13:30", "15:30")
    ],
    input=cFrame,
)

cFrame = add_time_slots(
    locations=["Riordan"],
    fields=["Field 1"],
    intended_division="Challenger",
    days_of_week=["Sunday"],
    start_day=regular_start,
    end_day=end_challenger,
    times=[
        ("13:30", "15:30")
    ],
    input=cFrame,
)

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

# Reassign Fort Scott North Saturday 17:00 slots from Majors to AAA
# (FSN is now Majors after the FSS/FSN swap)
cFrame.loc[
    (cFrame["Full_Field"] == "Fort Scott - North Diamond")
    & (cFrame["Day_of_Week"] == "Saturday")
    & (cFrame["Start"] == "17:00")
    & (cFrame["Intended_Division"] == "Majors")
    & (cFrame["Date"] == "2026-03-21"),
    "Intended_Division"
] = "Minors AAA"

cFrame.loc[
    (cFrame["Full_Field"] == "Fort Scott - North Diamond")
    & (cFrame["Day_of_Week"] == "Saturday")
    & (cFrame["Start"] == "17:00")
    & (cFrame["Intended_Division"] == "Majors")
    & (cFrame["Date"] == "2026-04-18"),
    "Intended_Division"
] = "Minors AAA"

cFrame.loc[
    (cFrame["Full_Field"] == "Fort Scott - North Diamond")
    & (cFrame["Day_of_Week"] == "Saturday")
    & (cFrame["Start"] == "17:00")
    & (cFrame["Intended_Division"] == "Majors")
    & (cFrame["Date"] == "2026-04-11"),
    "Intended_Division"
] = "Minors AAA"

cFrame.loc[
    (cFrame["Full_Field"] == "Fort Scott - North Diamond")
    & (cFrame["Day_of_Week"] == "Saturday")
    & (cFrame["Start"] == "17:00")
    & (cFrame["Intended_Division"] == "Majors")
    & (cFrame["Date"] == "2026-04-25"),
    "Intended_Division"
] = "Minors AAA"

cFrame.loc[
    (cFrame["Full_Field"] == "Fort Scott - North Diamond")
    & (cFrame["Day_of_Week"] == "Saturday")
    & (cFrame["Start"] == "17:00")
    & (cFrame["Intended_Division"] == "Majors")
    & (cFrame["Date"] == "2026-03-14"),
    "Intended_Division"
] = "Minors AAA"

cFrame.loc[
    (cFrame["Full_Field"] == "Fort Scott - North Diamond")
    & (cFrame["Day_of_Week"] == "Saturday")
    & (cFrame["Start"] == "17:00")
    & (cFrame["Intended_Division"] == "Majors")
    & (cFrame["Date"] == "2026-03-28"),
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
