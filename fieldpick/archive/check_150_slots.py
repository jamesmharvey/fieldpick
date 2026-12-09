import pandas as pd
from frametools import load_frame

cFrame = load_frame('data/calendar.pkl')
cleanFrame = cFrame[cFrame['Week_Number'] != 'UNKNOWN'].copy()

# Check all 150-minute slots
slots_150 = cleanFrame[cleanFrame['Time_Length'] == '150']

print(f'Total 150-minute slots: {len(slots_150)}')
print()
print('Intended_Division breakdown for all 150-minute slots:')
print(slots_150['Intended_Division'].value_counts())
print()
print('Division (actual assignment) for 150-minute slots:')
print(slots_150['Division'].value_counts())
print()
print('\n=== Currently Assigned AAA Games ===')
aaa_assigned = cleanFrame[cleanFrame['Division'] == 'Minors AAA']
print(f'Total AAA games: {len(aaa_assigned)}')
print('\nIntended_Division for currently assigned AAA games:')
print(aaa_assigned['Intended_Division'].value_counts())
