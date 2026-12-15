-- One row per league season: what the site lists and links to.
with weeks as (
    select
        league_id,
        max(week) filter (where is_final) as last_final_week,
        max(week) filter (where not is_final) as live_week,
        count(distinct week) filter (where is_final and not is_playoffs) as final_regular_weeks
    from {{ ref('fct_matchups') }}
    group by all
),

champions as (
    select league_id, winner_roster_id
    from {{ ref('stg_brackets') }}
    where bracket = 'winners' and placement = 1 and winner_roster_id is not null
)

select
    l.league_id,
    l.slug,
    l.name,
    l.season,
    l.status,
    l.league_type,
    l.total_rosters,
    l.playoff_week_start,
    l.playoff_teams,
    l.median_game,
    l.previous_league_id,
    l.avatar,
    w.last_final_week,
    w.live_week,
    w.final_regular_weeks,
    coalesce(w.last_final_week, 0) >= l.playoff_week_start - 1 as regular_season_complete,
    c.winner_roster_id as champion_roster_id,
    m.team_name as champion_team_name,
    row_number() over (partition by l.slug order by l.season desc) = 1 as is_latest_season
from {{ ref('stg_leagues') }} as l
left join weeks as w on l.league_id = w.league_id
left join champions as c on l.league_id = c.league_id
left join {{ ref('stg_managers') }} as m
    on c.league_id = m.league_id and c.winner_roster_id = m.roster_id
