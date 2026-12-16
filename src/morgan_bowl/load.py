"""Load the fetched NDJSON files into DuckDB's ``raw`` schema with explicit column types.

Types are spelled out so that an empty file (for example, no bracket yet) still produces
a table with the right columns, and so a change in Sleeper's payload fails loudly here
rather than deep inside a dbt model.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

RAW_TABLES: dict[str, dict[str, str]] = {
    "leagues": {
        "league_id": "varchar",
        "slug": "varchar",
        "name": "varchar",
        "season": "integer",
        "status": "varchar",
        "total_rosters": "integer",
        "playoff_week_start": "integer",
        "playoff_teams": "integer",
        "playoff_round_type": "integer",
        "last_scored_week": "integer",
        "median_game": "boolean",
        "league_type": "varchar",
        "previous_league_id": "varchar",
        "avatar": "varchar",
    },
    "managers": {
        "league_id": "varchar",
        "roster_id": "integer",
        "owner_id": "varchar",
        "display_name": "varchar",
        "team_name": "varchar",
        "avatar": "varchar",
        "official_wins": "integer",
        "official_losses": "integer",
        "official_ties": "integer",
        "official_points_for": "decimal(10, 2)",
        "official_points_against": "decimal(10, 2)",
        "potential_points": "decimal(10, 2)",
    },
    "matchups": {
        "league_id": "varchar",
        "week": "integer",
        "roster_id": "integer",
        "matchup_id": "integer",
        "points": "decimal(10, 2)",
        "is_final": "boolean",
    },
    "brackets": {
        "league_id": "varchar",
        "bracket": "varchar",
        "match_id": "integer",
        "round": "integer",
        "team1_roster_id": "integer",
        "team2_roster_id": "integer",
        "winner_roster_id": "integer",
        "loser_roster_id": "integer",
        "placement": "integer",
        "team1_from": "varchar",
        "team2_from": "varchar",
    },
}


def load_raw(raw_dir: Path, warehouse: Path) -> dict[str, int]:
    warehouse.parent.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    with duckdb.connect(str(warehouse)) as con:
        con.execute("create schema if not exists raw")
        for table, columns in RAW_TABLES.items():
            column_defs = ", ".join(f"{name} {kind}" for name, kind in columns.items())
            con.execute(f"create or replace table raw.{table} ({column_defs})")
            path = raw_dir / f"{table}.ndjson"
            if path.exists() and path.stat().st_size > 0:
                struct = ", ".join(f"'{name}': '{kind}'" for name, kind in columns.items())
                con.execute(
                    f"insert into raw.{table} select * from read_json(?, "
                    f"format = 'newline_delimited', columns = {{{struct}}})",
                    [str(path)],
                )
            counts[table] = con.execute(f"select count(*) from raw.{table}").fetchone()[0]
    return counts
