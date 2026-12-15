-- Across a league, expected wins add up to actual wins: luck is zero-sum.
select league_id, sum(expected_wins) as expected, sum(wins + 0.5 * ties) as actual
from {{ ref('fct_luck') }}
group by all
having abs(sum(expected_wins) - sum(wins + 0.5 * ties)) > 0.05
