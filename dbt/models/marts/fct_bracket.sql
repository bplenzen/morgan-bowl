-- Playoff and consolation bracket games with scores. A round can span two weeks
-- (see stg_brackets), so points are summed over the round's weeks. Each team's best
-- weekly scoring rank in the round shows whether a loss was bad luck.

with games as (
    select * from {{ ref('stg_brackets') }}
),

weekly as (
    select league_id, week, roster_id, points, score_rank, teams_this_week, is_final
    from {{ ref('fct_matchups') }}
),

team_round as (
    select
        g.league_id,
        g.bracket,
        g.match_id,
        t.slot,
        t.roster_id,
        round(sum(w.points), 2) as points,
        min(w.score_rank) as best_score_rank,
        max(w.teams_this_week) as teams_in_league,
        count(w.week) as weeks_played,
        bool_and(w.is_final) as all_final
    from games as g
    cross join lateral (
        select 1 as slot, g.team1_roster_id as roster_id
        union all
        select 2 as slot, g.team2_roster_id as roster_id
    ) as t
    left join weekly as w
        on
            g.league_id = w.league_id
            and t.roster_id = w.roster_id
            and w.week between g.week_start and g.week_end
    group by all
),

managers as (
    select * from {{ ref('stg_managers') }}
),

seeds as (
    select league_id, roster_id, standing as seed
    from {{ ref('fct_luck') }}
)

select
    g.league_id || '-' || g.bracket || '-' || g.match_id as bracket_key,
    g.league_id,
    g.bracket,
    g.match_id,
    g.round,
    g.final_round,
    g.placement,
    g.week_start,
    g.week_end,
    g.team1_roster_id,
    m1.team_name as team1_name,
    s1.seed as team1_seed,
    t1.points as team1_points,
    t1.best_score_rank as team1_score_rank,
    g.team2_roster_id,
    m2.team_name as team2_name,
    s2.seed as team2_seed,
    t2.points as team2_points,
    t2.best_score_rank as team2_score_rank,
    coalesce(t1.teams_in_league, t2.teams_in_league) as teams_in_league,
    g.winner_roster_id,
    g.loser_roster_id,
    g.team1_from,
    g.team2_from,
    case
        when g.winner_roster_id is not null then 'final'
        -- A fetched week that has not kicked off yet shows zero points.
        when coalesce(t1.points, 0) + coalesce(t2.points, 0) > 0 then 'live'
        else 'upcoming'
    end as status
from games as g
left join team_round as t1
    on g.league_id = t1.league_id and g.bracket = t1.bracket and g.match_id = t1.match_id
    and t1.slot = 1
left join team_round as t2
    on g.league_id = t2.league_id and g.bracket = t2.bracket and g.match_id = t2.match_id
    and t2.slot = 2
left join managers as m1
    on g.league_id = m1.league_id and g.team1_roster_id = m1.roster_id
left join managers as m2
    on g.league_id = m2.league_id and g.team2_roster_id = m2.roster_id
left join seeds as s1
    on g.league_id = s1.league_id and g.team1_roster_id = s1.roster_id
left join seeds as s2
    on g.league_id = s2.league_id and g.team2_roster_id = s2.roster_id
