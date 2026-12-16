"""Download every configured league from Sleeper into newline-delimited JSON files.

Completed seasons that have been archived (see archive.py) come from the repo instead.
Everything else is fetched from scratch on each run. A full season is about 25 small requests per
league, so there is no incremental state to keep, cache, or commit back. dbt reads
these files directly as sources (see dbt/models/staging/_sources.yml).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from morgan_bowl import archive, paths
from morgan_bowl.discover import league_history
from morgan_bowl.sleeper import Sleeper

log = logging.getLogger(__name__)

MAX_WEEK = 18
NO_GAMES_YET = {"pre_draft", "drafting"}
LEAGUE_TYPES = {0: "redraft", 1: "keeper", 2: "dynasty"}


@dataclass(frozen=True)
class LeagueConfig:
    slug: str
    league_id: str


def load_config(path: Path = paths.CONFIG) -> list[LeagueConfig]:
    raw = yaml.safe_load(path.read_text())
    leagues = [
        LeagueConfig(slug=item["slug"], league_id=str(item["league_id"])) for item in raw["leagues"]
    ]
    slugs = [league.slug for league in leagues]
    if len(slugs) != len(set(slugs)):
        raise ValueError(f"duplicate slug in {path}")
    return leagues


def _points(settings: dict[str, Any], key: str) -> float:
    return settings.get(key, 0) + settings.get(f"{key}_decimal", 0) / 100


def league_record(league: dict[str, Any], slug: str) -> dict[str, Any]:
    settings = league.get("settings") or {}
    return {
        "league_id": league["league_id"],
        "slug": slug,
        "name": league.get("name") or slug,
        "season": int(league["season"]),
        "status": league.get("status"),
        "total_rosters": league.get("total_rosters") or settings.get("num_teams"),
        "playoff_week_start": settings.get("playoff_week_start") or 15,
        "playoff_teams": settings.get("playoff_teams") or 6,
        "playoff_round_type": settings.get("playoff_round_type") or 0,
        "last_scored_week": settings.get("last_scored_leg"),
        "median_game": bool(settings.get("league_average_match")),
        "league_type": LEAGUE_TYPES.get(settings.get("type"), "redraft"),
        "previous_league_id": league.get("previous_league_id"),
        "avatar": league.get("avatar"),
    }


def manager_records(
    league_id: str, users: list[dict[str, Any]], rosters: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    users_by_id = {u["user_id"]: u for u in users}
    records = []
    for roster in rosters:
        user = users_by_id.get(roster.get("owner_id")) or {}
        metadata = user.get("metadata") or {}
        settings = roster.get("settings") or {}
        display_name = user.get("display_name") or f"Team {roster['roster_id']}"
        records.append(
            {
                "league_id": league_id,
                "roster_id": roster["roster_id"],
                "owner_id": roster.get("owner_id"),
                "display_name": display_name,
                "team_name": (metadata.get("team_name") or "").strip() or display_name,
                "avatar": user.get("avatar"),
                "official_wins": settings.get("wins", 0),
                "official_losses": settings.get("losses", 0),
                "official_ties": settings.get("ties", 0),
                "official_points_for": round(_points(settings, "fpts"), 2),
                "official_points_against": round(_points(settings, "fpts_against"), 2),
                "potential_points": round(_points(settings, "ppts"), 2),
            }
        )
    return records


def weeks_to_fetch(league: dict[str, Any], state: dict[str, Any]) -> tuple[int, int | None]:
    """Return (last final week, live week or None) for a league season."""
    settings = league.get("settings") or {}
    last_scored = settings.get("last_scored_leg")
    live = None
    is_current = str(state.get("season")) == str(league["season"])
    if (
        is_current
        and league.get("status") in {"in_season", "post_season"}
        and state.get("season_type") in {"regular", "post"}
    ):
        week = int(state.get("week") or 0)
        if last_scored is None or week > last_scored:
            live = min(week, MAX_WEEK)
    if last_scored is None:
        last_scored = MAX_WEEK if league.get("status") == "complete" else (live or 1) - 1
    return int(last_scored), live


def fetch_league_season(
    api: Sleeper, league: dict[str, Any], slug: str, state: dict[str, Any]
) -> dict[str, list[dict[str, Any]]]:
    league_id = league["league_id"]
    last_final, live = weeks_to_fetch(league, state)
    out: dict[str, list[dict[str, Any]]] = {
        "leagues": [league_record(league, slug)],
        "managers": manager_records(league_id, api.users(league_id), api.rosters(league_id)),
        "matchups": [],
        "brackets": [],
    }
    for week in range(1, max(last_final, live or 0) + 1):
        rows = api.matchups(league_id, week)
        # Probing weeks past the end of a finished season returns zeros: skip them.
        if not any((row.get("points") or 0) for row in rows) and week != live:
            continue
        for row in rows:
            out["matchups"].append(
                {
                    "league_id": league_id,
                    "week": week,
                    "roster_id": row["roster_id"],
                    "matchup_id": row.get("matchup_id"),
                    "points": round(row.get("points") or 0.0, 2),
                    "is_final": week <= last_final,
                }
            )
    for kind in ("winners", "losers"):
        for game in api.bracket(league_id, kind):
            out["brackets"].append(
                {
                    "league_id": league_id,
                    "bracket": kind,
                    "match_id": game.get("m"),
                    "round": game.get("r"),
                    "team1_roster_id": game.get("t1"),
                    "team2_roster_id": game.get("t2"),
                    "winner_roster_id": game.get("w"),
                    "loser_roster_id": game.get("l"),
                    "placement": game.get("p"),
                    "team1_from": json.dumps(game.get("t1_from")) if game.get("t1_from") else None,
                    "team2_from": json.dumps(game.get("t2_from")) if game.get("t2_from") else None,
                }
            )
    return out


def write_ndjson(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def fetch_all(
    leagues: list[LeagueConfig],
    raw_dir: Path = paths.RAW,
    api: Sleeper | None = None,
    archive_dir: Path = paths.ARCHIVE,
) -> dict[str, Any]:
    """Write every season of every league to ``raw_dir``.

    Archived (completed) seasons are read from ``archive_dir`` and never fetched again.
    """
    archived = archive.load_index(archive_dir)
    stand_ins = {lid: season.as_sleeper_league() for lid, season in archived.items()}
    owns_client = api is None
    api = api or Sleeper()
    try:
        state = api.state()
        tables: dict[str, list[dict[str, Any]]] = {
            "leagues": [],
            "managers": [],
            "matchups": [],
            "brackets": [],
        }
        latest = str(state.get("league_create_season") or state["season"])
        for config in leagues:
            for season in league_history(api, config.league_id, latest, stand_ins):
                if season["league_id"] in archived:
                    frozen = archived[season["league_id"]]
                    if frozen.slug != config.slug:
                        raise archive.ArchiveError(
                            f"{frozen.path} is archived as {frozen.slug!r}, "
                            f"but leagues.yml calls it {config.slug!r}"
                        )
                    log.info("using archived %s %s", config.slug, season["season"])
                    for table, rows in archive.read_season(frozen).items():
                        tables[table].extend(rows)
                    continue
                if season.get("status") in NO_GAMES_YET:
                    log.info("%s %s has no games yet; skipping", config.slug, season["season"])
                    continue
                log.info("fetching %s %s (%s)", config.slug, season["season"], season["league_id"])
                for table, rows in fetch_league_season(api, season, config.slug, state).items():
                    tables[table].extend(rows)
    finally:
        if owns_client:
            api.__exit__()

    for table, rows in tables.items():
        write_ndjson(raw_dir / f"{table}.ndjson", rows)
    meta = {
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "nfl_season": state.get("season"),
        "nfl_week": state.get("week"),
        "season_type": state.get("season_type"),
    }
    (raw_dir / "meta.json").write_text(json.dumps(meta, indent=2))
    return meta
