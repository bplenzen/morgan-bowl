import { ordinal } from './format';
import type { BracketGame, SeasonData, Team } from './types';

export function seasonStatus(data: SeasonData): { label: string; live: boolean } {
  const { league, bracket } = data;
  if (league.champion_team_name) return { label: 'Season complete', live: false };
  const liveGame = bracket.some((g) => g.status === 'live');
  if (league.live_week && league.live_week >= league.playoff_week_start) {
    return liveGame
      ? { label: `Playoffs live · week ${league.live_week}`, live: true }
      : { label: `Playoffs · week ${league.live_week}`, live: false };
  }
  if (league.live_week) return { label: `Week ${league.live_week}`, live: false };
  if (league.regular_season_complete) return { label: 'Playoffs', live: false };
  return { label: `Through week ${league.last_final_week ?? 0}`, live: false };
}

export function teamLookup(teams: Team[]): Map<number, Team> {
  return new Map(teams.map((t) => [t.roster_id, t]));
}

/** Human label for a bracket round. */
export function roundLabel(game: BracketGame, bracket: BracketGame[]): string {
  const sameBracket = bracket.filter((g) => g.bracket === game.bracket);
  const finalRound = Math.max(...sameBracket.map((g) => g.round));
  if (game.bracket === 'winners') {
    if (game.round === finalRound) return 'Finals';
    if (game.round === finalRound - 1) return 'Semifinals';
    return game.round === 1 ? 'First round' : `Round ${game.round}`;
  }
  return game.round === finalRound ? 'Consolation finals' : `Consolation round ${game.round}`;
}

export function placementLabel(game: BracketGame): string | null {
  if (!game.placement) return null;
  if (game.bracket === 'winners') {
    if (game.placement === 1) return 'Championship';
    return `${ordinal(game.placement)} place game`;
  }
  return game.placement === 1 ? 'Consolation final' : `Consolation · ${ordinal(game.placement)} place`;
}

/** "Winner of game 1" for a slot that waits on an earlier game. */
export function feederLabel(from: string | null): string {
  if (!from) return 'TBD';
  try {
    const parsed = JSON.parse(from) as { w?: number; l?: number };
    if (parsed.w) return `Winner of game ${parsed.w}`;
    if (parsed.l) return `Loser of game ${parsed.l}`;
  } catch {
    // fall through
  }
  return 'TBD';
}

export const AWARD_LABELS: Record<string, string> = {
  top_score: 'Top score',
  luckiest_win: 'Luckiest win',
  unluckiest_loss: 'Unluckiest loss',
  closest_game: 'Closest game',
  biggest_blowout: 'Biggest blowout',
  low_score: 'Lowest score',
};
