import pandas as pd
from frametools import load_frame

cFrame = load_frame('data/calendar.pkl')
cleanFrame = cFrame[cFrame['Week_Number'] != 'UNKNOWN'].copy()

# Build filters for AAA
duration_correct = cleanFrame['Time_Length'] == '105'
valid_week_number = pd.isna(cleanFrame['Week_Number']) == False
correct_time = duration_correct & valid_week_number

division_same = cleanFrame['Division'] == 'Minors AAA'
division_not_set = pd.isna(cleanFrame['Division']) == True
slot_good_for_division = division_same | division_not_set

# Old prescribed filter (before fix)
divisions_old = ['Minors AAA', 'Minors AA', 'Rookie']
prescribed_old = cleanFrame['Intended_Division'].isin(divisions_old)

# New prescribed filter (after fix)
divisions_new = ['Minors AAA']
prescribed_new = cleanFrame['Intended_Division'].isin(divisions_new)

# Combined filters
old_mask = correct_time & slot_good_for_division & prescribed_old
new_mask = correct_time & slot_good_for_division & prescribed_new

old_slots = cleanFrame[old_mask]
new_slots = cleanFrame[new_mask]

print(f'Old filter (AAA, AA, Rookie): {len(old_slots)} slots')
print(f'New filter (AAA only): {len(new_slots)} slots')
print()
print('Intended_Division breakdown of old 60 slots:')
print(old_slots['Intended_Division'].value_counts())
