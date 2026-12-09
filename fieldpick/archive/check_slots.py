from frametools import load_frame
import pandas as pd

cFrame = load_frame('data/calendar.pkl')

# Check all divisions
for division in ['Rookie', 'Minors AA', 'Minors AAA', 'Majors']:
    div_slots = cFrame[cFrame['Intended_Division'] == division]
    print(f'{division} slots: {len(div_slots)}')

print()
print('Minors AAA needs: 10 teams × 12 games / 2 = 60 slots')
