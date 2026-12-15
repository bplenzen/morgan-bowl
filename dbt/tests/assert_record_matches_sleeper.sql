-- Our regular-season record and points for must equal Sleeper's official numbers.
-- Sleeper updates them only when a week is final, which is all fct_luck counts.
select league_id, team_name, wins, official_wins, losses, official_losses,
    ties, official_ties, points_for, official_points_for
from {{ ref('fct_luck') }}
where wins <> official_wins
    or losses <> official_losses
    or ties <> official_ties
    or abs(points_for - official_points_for) > 0.01
