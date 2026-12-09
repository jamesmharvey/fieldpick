import pandas as pd
from frametools import load_frame

cFrame = load_frame('data/calendar.pkl')

# Get all assigned games (where Division is not NA)
assigned = cFrame[pd.notna(cFrame['Division'])].copy()

print(f"Total assigned games: {len(assigned)}")
print()

# Check if Division matches Intended_Division
matches = assigned['Division'] == assigned['Intended_Division']
mismatches = assigned[~matches]

if len(mismatches) > 0:
    print(f"ERROR: {len(mismatches)} games assigned to wrong division!")
    print()
    print(mismatches[['Date', 'Day_of_Week', 'Start', 'Full_Field', 'Intended_Division', 'Division']])
else:
    print("SUCCESS: All games are assigned to their intended divisions!")
    print()
    print("Division assignment summary:")
    print(assigned.groupby(['Intended_Division', 'Division']).size().unstack(fill_value=0))
