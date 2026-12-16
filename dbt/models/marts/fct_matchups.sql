-- One row per team per week, for every week fetched (final and live).
-- Adds the opponent, the result, and how the score ranked against the whole league that
-- week ("all-play": your record if you had played every team).

with matchups as (
    select * from {{ ref('stg_matchups') }}
),

managers as (
    select * from {{ ref('stg_managers') }}
),

with_opponent as (
    select
        m.*,
        opp.roster_id as opponent_roster_id,
        opp.points as opponent_points
    from matchups as m
    left join matchups as opp
        on
            m.league_id = opp.league_id
            and m.week = opp.week
            and m.matchup_id = opp.matchup_id
            and m.roster_id <> opp.roster_id
),

ranked as (
    select
        *,
        count(*) over w_week as teams_this_week,
        rank() over (partition by league_id, week order by points desc) as score_rank,
        -- Teams that scored less / more than this team this week.
        rank() over (partition by league_id, week order by points asc) - 1 as all_play_wins,
        rank() over (partition by league_id, week order by points desc) - 1 as all_play_losses,
        median(points) over w_week as league_median_points,
        avg(points) over w_week as league_avg_points
    from with_opponent
    window w_week as (partition by league_id, week)
),

-- Each team's regular-season scoring average, to judge whether an opponent played above
-- or below their usual level against you. Points are DECIMAL, so sums are exact and the
-- results don't depend on the order DuckDB's threads add them up in.
season_avg as (
    select
        league_id,
        roster_id,
        cast(avg(points) as decimal(12, 4)) as avg_points
    from matchups
    where is_final and not is_playoffs
    group by all
)

select
    r.league_id || '-' || r.week || '-' || r.roster_id as matchup_key,
    r.league_id,
    r.season,
    r.week,
    r.is_final,
    r.is_playoffs,
    r.matchup_id,
    r.roster_id,
    mgr.team_name,
    mgr.display_name,
    r.points,
    r.opponent_roster_id,
    opp_mgr.team_name as opponent_team_name,
    r.opponent_points,
    r.points - r.opponent_points as margin,
    case
        when r.opponent_roster_id is null then null
        when r.points > r.opponent_points then 'W'
        when r.points < r.opponent_points then 'L'
        else 'T'
    end as result,
    abs(r.points - r.opponent_points) < {{ var('close_game_margin') }} as is_close,
    r.teams_this_week,
    r.score_rank,
    r.all_play_wins,
    r.all_play_losses,
    r.teams_this_week - 1 - r.all_play_wins - r.all_play_losses as all_play_ties,
    r.points > r.league_median_points as above_median,
    round(r.league_median_points, 2) as league_median_points,
    round(r.league_avg_points, 2) as league_avg_points,
    cast(round(r.opponent_points - opp_avg.avg_points, 2) as decimal(10, 2)) as opponent_vs_their_avg
from ranked as r
inner join managers as mgr
    on r.league_id = mgr.league_id and r.roster_id = mgr.roster_id
left join managers as opp_mgr
    on r.league_id = opp_mgr.league_id and r.opponent_roster_id = opp_mgr.roster_id
left join season_avg as opp_avg
    on r.league_id = opp_avg.league_id and r.opponent_roster_id = opp_avg.roster_id
