import pandas as pd
from frametools import load_frame
from collections import Counter, defaultdict

cFrame = load_frame('data/calendar.pkl')

divisions = ['Majors', 'Minors AAA', 'Juniors']

for division in divisions:
    print(f"\n{'='*60}")
    print(f"{division}")
    print(f"{'='*60}")

    div_games = cFrame[cFrame['Division'] == division].copy()
    if len(div_games) == 0:
        print("No games scheduled")
        continue

    print(f"Total games: {len(div_games)}")

    # Check weekend back-to-backs
    weekend_btb_count = 0
    btb_teams = []

    # Group by date to find consecutive weekend games
    div_games_sorted = div_games.sort_values('Date')

    # For simplicity, check Saturday->Sunday patterns in the data
    saturdays = div_games[div_games['Day_of_Week'] == 'Saturday']['Date'].unique()
    sundays = div_games[div_games['Day_of_Week'] == 'Sunday']['Date'].unique()

    for sat_date in saturdays:
        sat_date_dt = pd.to_datetime(sat_date)
        sun_date_dt = sat_date_dt + pd.Timedelta(days=1)
        sun_date_str = sun_date_dt.strftime('%Y-%m-%d')

        if sun_date_str in sundays:
            # Found a Sat-Sun weekend, could have back-to-backs
            sat_slots = div_games[div_games['Date'] == sat_date].index
            sun_slots = div_games[div_games['Date'] == sun_date_str].index

            if len(sat_slots) > 0 and len(sun_slots) > 0:
                weekend_btb_count += (len(sat_slots) + len(sun_slots) - div_games.loc[list(sat_slots) + list(sun_slots), 'Division'].count() / 2)

    # Simpler check - just count weekend slots
    saturday_games = len(div_games[div_games['Day_of_Week'] == 'Saturday'])
    sunday_games = len(div_games[div_games['Day_of_Week'] == 'Sunday'])

    print(f"\nDay of week distribution:")
    print(div_games['Day_of_Week'].value_counts().sort_index())

    print(f"\nWeek distribution:")
    print(div_games['Week_Name'].value_counts().sort_index())

    # Field distribution
    print(f"\nField distribution:")
    field_counts = div_games['Full_Field'].value_counts()
    print(field_counts)

    # Check field balance spread
    if len(field_counts) > 0:
        max_field = field_counts.max()
        min_field = field_counts.min()
        spread = max_field - min_field
        print(f"  Field balance spread: {spread} (max={max_field}, min={min_field})")

    # Good/bad field analysis
    good_fields = ["Tepper - Field 1", "West Sunset - Field 3", "Kimbell - Diamond 1"]
    bad_fields = ["Fort Scott - North Diamond", "Fort Scott - South Diamond"]

    good_games = div_games[div_games['Full_Field'].isin(good_fields)]
    bad_games = div_games[div_games['Full_Field'].isin(bad_fields)]

    print(f"\nGood fields: {len(good_games)} games")
    if len(good_games) > 0:
        print(good_games['Full_Field'].value_counts())

    print(f"\nBad fields: {len(bad_games)} games")
    if len(bad_games) > 0:
        print(bad_games['Full_Field'].value_counts())
