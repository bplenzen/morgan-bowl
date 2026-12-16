-- One row per team per league season: the regular-season record next to the record the
-- team "deserved", with the pieces that explain the gap. Only final regular-season weeks
-- count. Playoff games are luck too, but they are covered by fct_bracket.

with games as (
    select *
    from {{ ref('fct_matchups') }}
    where is_final and not is_playoffs
),

managers as (
    select * from {{ ref('stg_managers') }}
),

season as (
    select
        league_id,
        roster_id,
        count(result) as games,
        count_if(result = 'W') as wins,
        count_if(result = 'L') as losses,
        count_if(result = 'T') as ties,
        round(sum(points), 2) as points_for,
        round(sum(opponent_points), 2) as points_against,
        round(avg(points), 2) as avg_points,
        -- Exact decimal sums instead of stddev_samp, whose floating-point result can
        -- vary in the last digit between runs.
        round(
            sqrt((sum(points * points) - sum(points) * sum(points) / count(*)) / (count(*) - 1)),
            2
        ) as points_stddev,
        max(points) as high_score,
        min(points) as low_score,
        sum(all_play_wins) as all_play_wins,
        sum(all_play_losses) as all_play_losses,
        sum(all_play_ties) as all_play_ties,
        count_if(above_median) as median_wins,
        count_if(not above_median) as median_losses,
        count_if(is_close and result = 'W') as close_wins,
        count_if(is_close and result = 'L') as close_losses,
        round(avg(opponent_vs_their_avg), 2) as opponent_vs_their_avg,
        count_if(result = 'L' and score_rank <= teams_this_week / 2) as top_half_losses,
        count_if(result = 'W' and score_rank > teams_this_week / 2) as bottom_half_wins
    from games
    group by all
),

-- Average record across everyone else's schedule, and how many of those schedules
-- would have produced a better record than the team's own.
swap as (
    select
        other.league_id,
        other.roster_id,
        round(avg(other.wins + 0.5 * other.ties), 2) as avg_wins_other_schedules,
        count_if(other.wins + 0.5 * other.ties > own.wins + 0.5 * own.ties) as better_schedules
    from {{ ref('fct_schedule_swap') }} as other
    inner join {{ ref('fct_schedule_swap') }} as own
        on other.league_id = own.league_id and other.roster_id = own.roster_id and own.is_actual
    where not other.is_actual
    group by all
),

calc as (
    select
        s.*,
        (s.all_play_wins + 0.5 * s.all_play_ties)
        / nullif(s.all_play_wins + s.all_play_losses + s.all_play_ties, 0) as all_play_pct
    from season as s
),

final as (
    select
        c.league_id || '-' || c.roster_id as luck_key,
        c.league_id,
        c.roster_id,
        m.team_name,
        m.display_name,
        m.avatar,
        c.games,
        c.wins,
        c.losses,
        c.ties,
        c.points_for,
        c.points_against,
        c.avg_points,
        c.points_stddev,
        c.high_score,
        c.low_score,
        c.all_play_wins,
        c.all_play_losses,
        c.all_play_ties,
        round(c.all_play_pct, 4) as all_play_pct,
        round(c.all_play_pct * c.games, 2) as expected_wins,
        -- Headline luck number: actual wins minus all-play expected wins.
        round(c.wins + 0.5 * c.ties - c.all_play_pct * c.games, 2) as wins_over_expected,
        c.median_wins,
        c.median_losses,
        c.close_wins,
        c.close_losses,
        c.opponent_vs_their_avg,
        c.top_half_losses,
        c.bottom_half_wins,
        sw.avg_wins_other_schedules,
        sw.better_schedules,
        m.official_wins,
        m.official_losses,
        m.official_ties,
        m.official_points_for,
        m.potential_points,
        round(m.official_points_for / nullif(m.potential_points, 0), 4) as lineup_efficiency
    from calc as c
    inner join managers as m
        on c.league_id = m.league_id and c.roster_id = m.roster_id
    left join swap as sw
        on c.league_id = sw.league_id and c.roster_id = sw.roster_id
)

select
    *,
    -- Regular-season finish (wins, then points for: Sleeper's default tiebreaker) next to
    -- where the team would finish ranked by expected wins.
    rank() over (
        partition by league_id order by wins + 0.5 * ties desc, points_for desc
    ) as standing,
    rank() over (
        partition by league_id order by expected_wins desc, points_for desc
    ) as expected_standing,
    rank() over (partition by league_id order by points_against desc) as points_against_rank,
    case
        when wins_over_expected >= 1.5 then 'Very lucky'
        when wins_over_expected >= 0.5 then 'Lucky'
        when wins_over_expected > -0.5 then 'Fair'
        when wins_over_expected > -1.5 then 'Unlucky'
        else 'Very unlucky'
    end as luck_label
from final
