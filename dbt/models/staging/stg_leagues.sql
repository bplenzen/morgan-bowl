select
    league_id,
    slug,
    name,
    season,
    status,
    total_rosters,
    playoff_week_start,
    playoff_teams,
    playoff_round_type,
    coalesce(last_scored_week, 0) as last_scored_week,
    -- The last regular-season week that is final (scored and locked).
    least(coalesce(last_scored_week, 0), playoff_week_start - 1) as last_final_regular_week,
    coalesce(median_game, false) as median_game,
    league_type,
    previous_league_id,
    avatar
from {{ source('sleeper', 'leagues') }}
