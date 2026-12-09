import pandas as pd
from frametools import load_frame

cFrame = load_frame('data/calendar.pkl')

# Get AAA games
aaa = cFrame[cFrame['Division'] == 'Minors AAA'].copy()

print(f"Total AAA games: {len(aaa)}")
print()

# Check all AAA games use intended slots
print("Intended_Division check:")
print(aaa['Intended_Division'].value_counts())
print()

# Show some AAA games
print("Sample AAA games:")
print(aaa[['Date', 'Day_of_Week', 'Start', 'Full_Field', 'Intended_Division']].head(20))
print()

# Check day of week distribution
print("Day of week distribution:")
print(aaa['Day_of_Week'].value_counts())
print()

# Check weeks
print("Week distribution:")
print(aaa['Week_Name'].value_counts().sort_index())
