import pandas as pd
from frametools import load_frame

cFrame = load_frame('data/calendar.pkl')
cleanFrame = cFrame[cFrame['Week_Number'] != 'UNKNOWN'].copy()

# Check all 105-minute slots
slots_105 = cleanFrame[cleanFrame['Time_Length'] == '105']

print(f'Total 105-minute slots: {len(slots_105)}')
print()
print('Intended_Division breakdown for all 105-minute slots:')
print(slots_105['Intended_Division'].value_counts())
print()
print('Division (actual assignment) for 105-minute slots:')
print(slots_105['Division'].value_counts())
