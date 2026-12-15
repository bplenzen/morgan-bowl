-- "What if you had their schedule?" For every pair of teams in a league season, the
-- record team would have had playing schedule_of's opponents, week by week, over the
-- final regular-season weeks. When schedule_of faced team, team faces schedule_of instead.
-- The diagonal (team = schedule_of) is the actual record.

with games as (
    select league_id, week, roster_id, opponent_roster_id, points
    from {{ ref('fct_matchups') }}
    where is_final and not is_playoffs and opponent_roster_id is not null
),

teams as (
    select distinct league_id, roster_id from games
),

pairs as (
    select
        a.league_id,
        a.roster_id as roster_id,
        b.roster_id as schedule_of_roster_id
    from teams as a
    inner join teams as b on a.league_id = b.league_id
),

simulated as (
    select
        p.league_id,
        p.roster_id,
        p.schedule_of_roster_id,
        g.week,
        case
            when g.opponent_roster_id = p.roster_id then p.schedule_of_roster_id
            else g.opponent_roster_id
        end as opponent_roster_id
    from pairs as p
    inner join games as g
        on p.league_id = g.league_id and p.schedule_of_roster_id = g.roster_id
),

scored as (
    select
        s.*,
        mine.points,
        theirs.points as opponent_points
    from simulated as s
    inner join games as mine
        on s.league_id = mine.league_id and s.week = mine.week and s.roster_id = mine.roster_id
    inner join games as theirs
        on
            s.league_id = theirs.league_id
            and s.week = theirs.week
            and s.opponent_roster_id = theirs.roster_id
)

select
    league_id || '-' || roster_id || '-' || schedule_of_roster_id as swap_key,
    league_id,
    roster_id,
    schedule_of_roster_id,
    roster_id = schedule_of_roster_id as is_actual,
    count_if(points > opponent_points) as wins,
    count_if(points < opponent_points) as losses,
    count_if(points = opponent_points) as ties
from scored
group by all
