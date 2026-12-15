"""Export the dbt marts as JSON for the static site (site/src/data)."""

from __future__ import annotations

import json
import shutil
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb

# What each season page gets: mart name -> (columns, order by).
SEASON_TABLES: dict[str, tuple[str, str]] = {
    "teams": (
        """roster_id, team_name, display_name, avatar, games, wins, losses, ties,
        points_for, points_against, avg_points, points_stddev, high_score, low_score,
        all_play_wins, all_play_losses, all_play_ties, all_play_pct, expected_wins,
        wins_over_expected, median_wins, median_losses, close_wins, close_losses,
        opponent_vs_their_avg, top_half_losses, bottom_half_wins, avg_wins_other_schedules,
        better_schedules, potential_points, lineup_efficiency, standing, expected_standing,
        points_against_rank, luck_label""",
        "fct_luck",
    ),
    "weeks": (
        """week, is_final, is_playoffs, matchup_id, roster_id, points, opponent_roster_id,
        opponent_points, margin, result, is_close, score_rank, teams_this_week,
        all_play_wins, all_play_losses, all_play_ties, above_median, league_median_points,
        opponent_vs_their_avg""",
        "fct_matchups",
    ),
    "swap": ("roster_id, schedule_of_roster_id, wins, losses, ties", "fct_schedule_swap"),
    "bracket": (
        """bracket, match_id, round, final_round, placement, week_start, week_end,
        team1_roster_id, team1_name, team1_seed, team1_points, team1_score_rank,
        team2_roster_id, team2_name, team2_seed, team2_points, team2_score_rank,
        teams_in_league, winner_roster_id, loser_roster_id, team1_from, team2_from, status""",
        "fct_bracket",
    ),
    "awards": (
        """week, is_playoffs, award, roster_id, team_name, points, opponent_roster_id,
        opponent_team_name, opponent_points, score_rank, teams_this_week""",
        "fct_weekly_awards",
    ),
}

ORDER = {
    "teams": "standing, roster_id",
    "weeks": "week, roster_id",
    "swap": "roster_id, schedule_of_roster_id",
    "bracket": "bracket desc, round, match_id",
    "awards": "week, award",
}


def _clean(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, float):
        return round(value, 4)
    return value


def _rows(con: duckdb.DuckDBPyConnection, sql: str, params: list[Any] | None = None) -> list[dict]:
    cursor = con.execute(sql, params or [])
    names = [d[0] for d in cursor.description]
    return [dict(zip(names, map(_clean, row), strict=True)) for row in cursor.fetchall()]


def export_site_data(warehouse: Path, out_dir: Path, meta: dict[str, Any]) -> dict[str, Any]:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    (out_dir / "seasons").mkdir(parents=True)

    # Not read_only: dbt-duckdb may still hold a read-write connection in this process,
    # and DuckDB refuses a second connection to one file with different settings.
    with duckdb.connect(str(warehouse)) as con:
        seasons = _rows(con, "select * from main.dim_league_seasons order by slug, season desc")
        for season in seasons:
            payload: dict[str, Any] = {"league": season}
            for key, (columns, table) in SEASON_TABLES.items():
                payload[key] = _rows(
                    con,
                    f"select {columns} from main.{table} where league_id = ? order by {ORDER[key]}",
                    [season["league_id"]],
                )
            path = out_dir / "seasons" / f"{season['slug']}-{season['season']}.json"
            path.write_text(json.dumps(payload, separators=(",", ":")))

    leagues: dict[str, dict[str, Any]] = {}
    for season in seasons:  # newest season first within each slug
        entry = leagues.setdefault(
            season["slug"],
            {
                "slug": season["slug"],
                "name": season["name"],
                "latest_season": season["season"],
                "seasons": [],
            },
        )
        entry["seasons"].append(season["season"])

    index = {"meta": meta, "leagues": list(leagues.values())}
    (out_dir / "index.json").write_text(json.dumps(index, indent=2))
    return index
