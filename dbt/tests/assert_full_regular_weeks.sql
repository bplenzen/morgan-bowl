-- Every final regular-season week has a row for every team in the league.
select m.league_id, m.week, count(*) as teams, any_value(l.total_rosters) as expected
from {{ ref('fct_matchups') }} as m
inner join {{ ref('stg_leagues') }} as l on m.league_id = l.league_id
where m.is_final and not m.is_playoffs
group by all
having count(*) <> any_value(l.total_rosters)
