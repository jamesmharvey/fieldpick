import pandas as pd
from frametools import load_frame

cFrame = load_frame('data/calendar.pkl')
cleanFrame = cFrame[cFrame['Week_Number'] != 'UNKNOWN'].copy()

# All slots intended for AAA
intended_aaa = cleanFrame[cleanFrame['Intended_Division'] == 'Minors AAA']
print(f'Total slots with Intended_Division = "Minors AAA": {len(intended_aaa)}')
print()

# Apply each filter step by step
duration_correct = intended_aaa['Time_Length'] == '150'
print(f'After duration filter (150 minutes): {duration_correct.sum()}')
print(f'  Filtered out {len(intended_aaa) - duration_correct.sum()} slots')

if duration_correct.sum() < len(intended_aaa):
    print('  Filtered slots:')
    filtered = intended_aaa[~duration_correct][['Date', 'Day_of_Week', 'Start', 'Full_Field', 'Time_Length']]
    print(filtered.to_string())
    print()

# Continue with remaining filters
remaining = intended_aaa[duration_correct]

valid_week_number = pd.isna(remaining['Week_Number']) == False
print(f'After week_number filter (not NA): {valid_week_number.sum()}')
print(f'  Filtered out {len(remaining) - valid_week_number.sum()} slots')
print()

remaining = remaining[valid_week_number]

division_same = remaining['Division'] == 'Minors AAA'
division_not_set = pd.isna(remaining['Division']) == True
slot_good_for_division = division_same | division_not_set
print(f'After division filter (AAA or unassigned): {slot_good_for_division.sum()}')
print(f'  Filtered out {len(remaining) - slot_good_for_division.sum()} slots')

if slot_good_for_division.sum() < len(remaining):
    print('  Filtered slots (already assigned to other divisions):')
    filtered = remaining[~slot_good_for_division][['Date', 'Day_of_Week', 'Start', 'Full_Field', 'Division']]
    print(filtered.to_string())
    print()
    print('  Division breakdown of stolen AAA slots:')
    print(filtered['Division'].value_counts())
