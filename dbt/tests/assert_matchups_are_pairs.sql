-- Every game has exactly two teams. (Playoff byes have no matchup_id and are skipped.)
select league_id, week, matchup_id, count(*) as teams
from {{ ref('fct_matchups') }}
where matchup_id is not null
group by all
having count(*) <> 2
