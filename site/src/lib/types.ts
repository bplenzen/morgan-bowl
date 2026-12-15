// Shapes of the JSON written by `morgan-bowl export` (src/morgan_bowl/export.py).

export interface LeagueSeason {
  league_id: string;
  slug: string;
  name: string;
  season: number;
  status: string;
  league_type: string;
  total_rosters: number;
  playoff_week_start: number;
  playoff_teams: number;
  median_game: boolean;
  last_final_week: number | null;
  live_week: number | null;
  final_regular_weeks: number;
  regular_season_complete: boolean;
  champion_roster_id: number | null;
  champion_team_name: string | null;
  is_latest_season: boolean;
}

export interface Team {
  roster_id: number;
  team_name: string;
  display_name: string;
  avatar: string | null;
  games: number;
  wins: number;
  losses: number;
  ties: number;
  points_for: number;
  points_against: number;
  avg_points: number;
  points_stddev: number;
  high_score: number;
  low_score: number;
  all_play_wins: number;
  all_play_losses: number;
  all_play_ties: number;
  all_play_pct: number;
  expected_wins: number;
  wins_over_expected: number;
  median_wins: number;
  median_losses: number;
  close_wins: number;
  close_losses: number;
  opponent_vs_their_avg: number;
  top_half_losses: number;
  bottom_half_wins: number;
  avg_wins_other_schedules: number;
  better_schedules: number;
  potential_points: number;
  lineup_efficiency: number | null;
  standing: number;
  expected_standing: number;
  points_against_rank: number;
  luck_label: string;
}

export interface WeekRow {
  week: number;
  is_final: boolean;
  is_playoffs: boolean;
  matchup_id: number | null;
  roster_id: number;
  points: number;
  opponent_roster_id: number | null;
  opponent_points: number | null;
  margin: number | null;
  result: 'W' | 'L' | 'T' | null;
  is_close: boolean | null;
  score_rank: number;
  teams_this_week: number;
  all_play_wins: number;
  all_play_losses: number;
  all_play_ties: number;
  above_median: boolean;
  league_median_points: number;
  opponent_vs_their_avg: number | null;
}

export interface SwapRow {
  roster_id: number;
  schedule_of_roster_id: number;
  wins: number;
  losses: number;
  ties: number;
}

export interface BracketGame {
  bracket: 'winners' | 'losers';
  match_id: number;
  round: number;
  final_round: number;
  placement: number | null;
  week_start: number;
  week_end: number;
  team1_roster_id: number | null;
  team1_name: string | null;
  team1_seed: number | null;
  team1_points: number | null;
  team1_score_rank: number | null;
  team2_roster_id: number | null;
  team2_name: string | null;
  team2_seed: number | null;
  team2_points: number | null;
  team2_score_rank: number | null;
  teams_in_league: number | null;
  winner_roster_id: number | null;
  loser_roster_id: number | null;
  team1_from: string | null;
  team2_from: string | null;
  status: 'final' | 'live' | 'upcoming';
}

export interface Award {
  week: number;
  is_playoffs: boolean;
  award: string;
  roster_id: number;
  team_name: string;
  points: number;
  opponent_roster_id: number | null;
  opponent_team_name: string | null;
  opponent_points: number | null;
  score_rank: number;
  teams_this_week: number;
}

export interface SeasonData {
  league: LeagueSeason;
  teams: Team[];
  weeks: WeekRow[];
  swap: SwapRow[];
  bracket: BracketGame[];
  awards: Award[];
}

export interface SiteIndex {
  meta: { fetched_at?: string; nfl_season?: string; nfl_week?: number; season_type?: string };
  leagues: { slug: string; name: string; latest_season: number; seasons: number[] }[];
}
