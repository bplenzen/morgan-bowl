select
    m.league_id,
    l.season,
    m.week,
    m.roster_id,
    -- Sleeper leaves matchup_id empty for teams with no game that week (playoff byes and
    -- eliminated teams).
    nullif(m.matchup_id, 0) as matchup_id,
    m.points,
    m.is_final,
    m.week >= l.playoff_week_start as is_playoffs
from {{ source('sleeper', 'matchups') }} as m
inner join {{ ref('stg_leagues') }} as l
    on m.league_id = l.league_id
