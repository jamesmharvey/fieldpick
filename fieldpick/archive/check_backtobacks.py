import pandas as pd
from frametools import load_frame, list_teams_for_division

cFrame = load_frame('data/calendar.pkl')
tFrame = load_frame('data/teams.pkl')

def check_backtobacks(division):
    print(f"\n{'='*60}")
    print(f"{division}")
    print(f"{'='*60}")

    teams = list_teams_for_division(division, tFrame)
    div_games = cFrame[cFrame['Division'] == division].copy()

    if len(div_games) == 0:
        print("No games scheduled")
        return

    weekend_btb = 0
    weekday_btb = 0
    all_btb = 0

    for team in teams:
        # Get all games for this team (home or away)
        team_games = div_games[
            (div_games['Home_Team'] == team) | (div_games['Away_Team'] == team)
        ].sort_values('Date').copy()

        # Check consecutive dates
        for i in range(len(team_games) - 1):
            game1 = team_games.iloc[i]
            game2 = team_games.iloc[i + 1]

            date1 = pd.to_datetime(game1['Date'])
            date2 = pd.to_datetime(game2['Date'])
            days_apart = (date2 - date1).days

            if days_apart == 1:
                all_btb += 1
                if game1['Day_of_Week'] == 'Saturday' and game2['Day_of_Week'] == 'Sunday':
                    weekend_btb += 1
                    print(f"  {team}: Sat {game1['Date']} -> Sun {game2['Date']}")
                else:
                    weekday_btb += 1
                    print(f"  {team}: {game1['Day_of_Week']} {game1['Date']} -> {game2['Day_of_Week']} {game2['Date']}")

    print(f"\nTotal back-to-backs: {all_btb}")
    print(f"  Weekend (Sat->Sun): {weekend_btb}")
    print(f"  Weekday: {weekday_btb}")

    return all_btb, weekend_btb

check_backtobacks('Majors')
check_backtobacks('Minors AAA')
check_backtobacks('Juniors')
