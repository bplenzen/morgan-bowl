-- In any week, all-play wins across the league equal all-play losses.
select league_id, week, sum(all_play_wins) as wins, sum(all_play_losses) as losses
from {{ ref('fct_matchups') }}
group by all
having sum(all_play_wins) <> sum(all_play_losses)
