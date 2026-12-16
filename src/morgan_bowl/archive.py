"""Frozen copies of completed seasons, committed to the repo under ``archive/``.

A season is archived once it is over: its raw Sleeper data is written to
``archive/<slug>/<season>/`` with a manifest of SHA-256 checksums, and from then on every
build reads it from there instead of from Sleeper. A later change on Sleeper (a renamed
team, a deleted league, a re-scored week) can no longer alter that season.

Each archived season also has ``expected.json``: exactly what the site shows for it. The
build fails if the exported season differs, so a code change cannot silently change a
finished season either. Regenerate it deliberately with ``morgan-bowl snapshot``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from morgan_bowl import paths

TABLES = ("leagues", "managers", "matchups", "brackets")
MANIFEST = "manifest.json"
EXPECTED = "expected.json"
# Fields of the exported season that depend on other seasons, not on the season itself.
NOT_SNAPSHOTTED = {("league", "is_latest_season")}


class ArchiveError(RuntimeError):
    pass


@dataclass(frozen=True)
class ArchivedSeason:
    slug: str
    season: int
    league_id: str
    path: Path
    league: dict[str, Any]  # the archived row from leagues.ndjson

    def as_sleeper_league(self) -> dict[str, Any]:
        """The few Sleeper league fields that league discovery needs."""
        return {
            "league_id": self.league_id,
            "season": str(self.season),
            "previous_league_id": self.league.get("previous_league_id"),
            "status": "complete",
            "archived": True,
        }


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_ndjson(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def season_dir(slug: str, season: int, root: Path = paths.ARCHIVE) -> Path:
    return root / slug / str(season)


def load_index(root: Path = paths.ARCHIVE) -> dict[str, ArchivedSeason]:
    """All archived seasons, keyed by league_id. Verifies every checksum."""
    index: dict[str, ArchivedSeason] = {}
    for manifest_path in sorted(root.glob(f"*/*/{MANIFEST}")):
        folder = manifest_path.parent
        verify(folder)
        manifest = json.loads(manifest_path.read_text())
        (league,) = _read_ndjson(folder / "leagues.ndjson")
        index[manifest["league_id"]] = ArchivedSeason(
            slug=manifest["slug"],
            season=int(manifest["season"]),
            league_id=manifest["league_id"],
            path=folder,
            league=league,
        )
    return index


def verify(folder: Path) -> None:
    """Raise if any archived file is missing or no longer matches its checksum."""
    manifest = json.loads((folder / MANIFEST).read_text())
    for name, expected in manifest["sha256"].items():
        path = folder / name
        if not path.exists():
            raise ArchiveError(f"{path} is missing from the archive")
        if _sha256(path) != expected:
            raise ArchiveError(
                f"{path} has changed since it was archived. Archived seasons are read-only; "
                "restore it from git."
            )


def read_season(archived: ArchivedSeason) -> dict[str, list[dict[str, Any]]]:
    return {table: _read_ndjson(archived.path / f"{table}.ndjson") for table in TABLES}


def check_complete(tables: dict[str, list[dict[str, Any]]]) -> None:
    """Only a finished season may be archived."""
    (league,) = tables["leagues"]
    name = f"{league['slug']} {league['season']}"
    if league["status"] != "complete":
        raise ArchiveError(f"{name} is {league['status']!r}, not complete")
    if not tables["matchups"] or not all(row["is_final"] for row in tables["matchups"]):
        raise ArchiveError(f"{name} has weeks that are not final")
    champion = [
        g
        for g in tables["brackets"]
        if g["bracket"] == "winners" and g["placement"] == 1 and g["winner_roster_id"]
    ]
    if not champion:
        raise ArchiveError(f"{name} has no champion yet")


def write_season(tables: dict[str, list[dict[str, Any]]], root: Path = paths.ARCHIVE) -> Path:
    check_complete(tables)
    (league,) = tables["leagues"]
    folder = season_dir(league["slug"], league["season"], root)
    if (folder / MANIFEST).exists():
        raise ArchiveError(f"{folder} is already archived")
    folder.mkdir(parents=True, exist_ok=True)
    checksums = {}
    for table in TABLES:
        path = folder / f"{table}.ndjson"
        path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in tables[table]))
        checksums[path.name] = _sha256(path)
    manifest = {
        "slug": league["slug"],
        "season": league["season"],
        "league_id": league["league_id"],
        "name": league["name"],
        "archived_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": "Sleeper API (https://api.sleeper.app/v1)",
        "rows": {table: len(rows) for table, rows in tables.items()},
        "sha256": checksums,
    }
    (folder / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n")
    return folder


def snapshot_view(payload: dict[str, Any]) -> dict[str, Any]:
    """The exported season minus fields that depend on other seasons."""
    view = json.loads(json.dumps(payload))
    for section, key in NOT_SNAPSHOTTED:
        view.get(section, {}).pop(key, None)
    return view


def write_expected(archived: ArchivedSeason, payload: dict[str, Any]) -> Path:
    path = archived.path / EXPECTED
    path.write_text(json.dumps(snapshot_view(payload), indent=1, sort_keys=True) + "\n")
    return path


def compare_expected(archived: ArchivedSeason, payload: dict[str, Any]) -> list[str]:
    """Differences between an exported season and its locked expected.json."""
    path = archived.path / EXPECTED
    name = f"{archived.slug} {archived.season}"
    if not path.exists():
        return [f"{name}: no {EXPECTED}; run `uv run morgan-bowl snapshot`"]
    expected = json.loads(path.read_text())
    actual = snapshot_view(payload)
    problems = []
    for section in sorted(set(expected) | set(actual)):
        if expected.get(section) != actual.get(section):
            shown = path.relative_to(paths.ROOT) if path.is_relative_to(paths.ROOT) else path
            problems.append(f"{name}: '{section}' differs from {shown}")
    return problems


def split_raw(raw_dir: Path) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """The fetched raw tables, split per league season (keyed by league_id)."""
    seasons: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for table in TABLES:
        for row in _read_ndjson(raw_dir / f"{table}.ndjson"):
            seasons.setdefault(row["league_id"], {t: [] for t in TABLES})[table].append(row)
    return seasons


def completed_not_archived(raw_dir: Path, root: Path = paths.ARCHIVE) -> list[str]:
    """league_ids of fetched seasons that are complete but not yet archived."""
    index = load_index(root)
    out = []
    for league_id, tables in split_raw(raw_dir).items():
        if league_id in index:
            continue
        try:
            check_complete(tables)
        except ArchiveError:
            continue
        out.append(league_id)
    return out


def archive_completed(raw_dir: Path, root: Path = paths.ARCHIVE) -> list[Path]:
    """Archive every fetched season that is complete and not archived yet."""
    seasons = split_raw(raw_dir)
    return [write_season(seasons[lid], root) for lid in completed_not_archived(raw_dir, root)]
