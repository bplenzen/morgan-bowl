-- Superlatives for every final week, regular season and playoffs: one row per award.
with games as (
    select *
    from {{ ref('fct_matchups') }}
    where is_final
),

candidates as (
    -- award, sort value (lowest wins the award), and the row it describes
    select 'top_score' as award, -points as sort_value, * from games
    union all
    select 'low_score', points, * from games
    union all
    -- Won with the lowest score of any winner.
    select 'luckiest_win', points, * from games where result = 'W'
    union all
    -- Lost with the highest score of any loser.
    select 'unluckiest_loss', -points, * from games where result = 'L'
    union all
    select 'closest_game', abs(margin), * from games where result = 'W'
    union all
    select 'biggest_blowout', -margin, * from games where result = 'W'
)

select
    league_id || '-' || week || '-' || award as award_key,
    league_id,
    week,
    is_playoffs,
    award,
    roster_id,
    team_name,
    points,
    opponent_roster_id,
    opponent_team_name,
    opponent_points,
    score_rank,
    teams_this_week
from candidates
qualify row_number() over (
    partition by league_id, week, award order by sort_value, roster_id
) = 1
