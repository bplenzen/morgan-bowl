select
    league_id,
    roster_id,
    owner_id,
    display_name,
    team_name,
    avatar,
    official_wins,
    official_losses,
    official_ties,
    official_points_for,
    official_points_against,
    potential_points
from {{ source('sleeper', 'managers') }}
