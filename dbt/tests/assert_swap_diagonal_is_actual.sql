-- Playing your own schedule gives your actual record.
select s.league_id, s.roster_id, s.wins, l.wins as actual_wins
from {{ ref('fct_schedule_swap') }} as s
inner join {{ ref('fct_luck') }} as l
    on s.league_id = l.league_id and s.roster_id = l.roster_id
where s.is_actual and (s.wins <> l.wins or s.losses <> l.losses or s.ties <> l.ties)
