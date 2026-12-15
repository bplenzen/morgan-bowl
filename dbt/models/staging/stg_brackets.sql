-- Sleeper bracket games, with the week(s) each round is played in.
-- playoff_round_type: 0 = one week per round, 1 = two-week championship,
-- 2 = two weeks per round.
with games as (
    select
        b.*,
        l.playoff_week_start,
        l.playoff_round_type,
        max(b.round) over (partition by b.league_id, b.bracket) as final_round
    from {{ source('sleeper', 'brackets') }} as b
    inner join {{ ref('stg_leagues') }} as l
        on b.league_id = l.league_id
),

weeks as (
    select
        *,
        playoff_week_start
            + (round - 1) * (case when playoff_round_type = 2 then 2 else 1 end) as week_start
    from games
)

select
    league_id,
    bracket,
    match_id,
    round,
    final_round,
    placement,
    week_start,
    week_start
        + case
            when playoff_round_type = 2 then 1
            when playoff_round_type = 1 and round = final_round then 1
            else 0
        end as week_end,
    team1_roster_id,
    team2_roster_id,
    winner_roster_id,
    loser_roster_id,
    team1_from,
    team2_from
from weeks
