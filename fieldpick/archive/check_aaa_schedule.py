import pandas as pd
from frametools import load_frame
from collections import Counter

cFrame = load_frame('data/calendar.pkl')

# Get AAA games
aaa = cFrame[cFrame['Division'] == 'Minors AAA'].copy()
aaa = aaa.sort_values(['Date', 'Start'])

print(f"Total AAA games: {len(aaa)}")
print()

# Check all AAA games use intended slots
print("Intended_Division check:")
print(aaa['Intended_Division'].value_counts())
print()

# Count weekend back-to-backs
weekend_btb = 0
for team_col in ['Home', 'Away']:
    teams = aaa[team_col].unique()
    for team in teams:
        team_games = aaa[(aaa['Home'] == team) | (aaa['Away'] == team)].sort_values('Date')

        for i in range(len(team_games) - 1):
            game1 = team_games.iloc[i]
            game2 = team_games.iloc[i + 1]

            # Check if Saturday-Sunday back-to-back
            if game1['Day_of_Week'] == 'Saturday' and game2['Day_of_Week'] == 'Sunday':
                date1 = pd.to_datetime(game1['Date'])
                date2 = pd.to_datetime(game2['Date'])
                if (date2 - date1).days == 1:
                    weekend_btb += 1
                    print(f"{team}: {game1['Date']} (Sat) -> {game2['Date']} (Sun)")

print(f"\nTotal weekend back-to-backs: {weekend_btb}")
print()

# Games per team
home_counts = Counter(aaa['Home'])
away_counts = Counter(aaa['Away'])
total_counts = Counter()
for team in home_counts.keys():
    total_counts[team] = home_counts[team] + away_counts[team]

print("Games per team:")
for team in sorted(total_counts.keys()):
    print(f"  {team}: {total_counts[team]} ({home_counts[team]}H, {away_counts[team]}A)")
