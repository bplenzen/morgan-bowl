"""Completed seasons are frozen: their data comes from archive/, and what the site shows
for them must match archive/<slug>/<season>/expected.json exactly."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from morgan_bowl import archive, paths
from morgan_bowl.export import export_site_data
from morgan_bowl.fetch import LeagueConfig, fetch_all, write_ndjson
from morgan_bowl.load import load_raw
from tests.test_fetch import fake_sleeper

# --- The real archive in the repo -----------------------------------------------------


def test_repo_archive_is_intact() -> None:
    index = archive.load_index(paths.ARCHIVE)  # raises if any checksum is off
    assert {(s.slug, s.season) for s in index.values()} >= {
        ("morgan-bowl", 2025),
        ("uptown-letdowns", 2025),
    }
    for season in index.values():
        archive.check_complete(archive.read_season(season))
        assert (season.path / archive.EXPECTED).exists(), f"{season.path} has no snapshot"


def test_archived_seasons_rebuild_to_their_snapshots(tmp_path: Path) -> None:
    """Offline regression: rebuild every archived season from the archive alone, through
    the current loader, dbt models and export, and compare with the locked snapshot."""
    from dbt.cli.main import dbtRunner

    index = archive.load_index(paths.ARCHIVE)
    raw = tmp_path / "raw"
    tables: dict[str, list[dict]] = {t: [] for t in archive.TABLES}
    for season in index.values():
        for table, rows in archive.read_season(season).items():
            tables[table] += rows
    for table, rows in tables.items():
        write_ndjson(raw / f"{table}.ndjson", rows)
    db = tmp_path / "warehouse.duckdb"
    load_raw(raw, db)

    os.environ["MORGAN_BOWL_WAREHOUSE"] = str(db)
    result = dbtRunner().invoke(
        [
            "build",
            "--project-dir",
            str(paths.DBT_PROJECT),
            "--profiles-dir",
            str(paths.DBT_PROJECT),
            "--target-path",
            str(tmp_path / "target"),
            "--log-path",
            str(tmp_path / "logs"),
            "--quiet",
        ]
    )
    assert result.success, "dbt build failed on the archived seasons"

    out = tmp_path / "site"
    export_site_data(db, out, meta={})
    problems = []
    for season in index.values():
        payload = json.loads((out / "seasons" / f"{season.slug}-{season.season}.json").read_text())
        problems += archive.compare_expected(season, payload)
    assert not problems, "\n".join(problems)


# --- Archive mechanics on a small made-up season --------------------------------------


def _season(league_id: str = "L2025", status: str = "complete") -> dict[str, list[dict]]:
    return {
        "leagues": [
            {
                "league_id": league_id,
                "slug": "test",
                "name": "Test",
                "season": 2025,
                "status": status,
                "previous_league_id": None,
            }
        ],
        "managers": [{"league_id": league_id, "roster_id": 1, "team_name": "A"}],
        "matchups": [
            {"league_id": league_id, "week": 1, "roster_id": 1, "points": 99.5, "is_final": True}
        ],
        "brackets": [
            {
                "league_id": league_id,
                "bracket": "winners",
                "placement": 1,
                "winner_roster_id": 1,
            }
        ],
    }


def test_only_finished_seasons_can_be_archived(tmp_path: Path) -> None:
    with pytest.raises(archive.ArchiveError, match="not complete"):
        archive.write_season(_season(status="in_season"), tmp_path)
    unfinished = _season()
    unfinished["brackets"][0]["winner_roster_id"] = None
    with pytest.raises(archive.ArchiveError, match="no champion"):
        archive.write_season(unfinished, tmp_path)


def test_archive_is_write_once(tmp_path: Path) -> None:
    archive.write_season(_season(), tmp_path)
    with pytest.raises(archive.ArchiveError, match="already archived"):
        archive.write_season(_season(), tmp_path)


def test_edited_archive_file_is_rejected(tmp_path: Path) -> None:
    folder = archive.write_season(_season(), tmp_path)
    path = folder / "matchups.ndjson"
    path.write_text(path.read_text().replace("99.5", "120.0"))
    with pytest.raises(archive.ArchiveError, match="changed since it was archived"):
        archive.load_index(tmp_path)


def test_deleted_archive_file_is_rejected(tmp_path: Path) -> None:
    folder = archive.write_season(_season(), tmp_path)
    (folder / "brackets.ndjson").unlink()
    with pytest.raises(archive.ArchiveError, match="missing"):
        archive.load_index(tmp_path)


def test_snapshot_catches_any_change(tmp_path: Path) -> None:
    archive.write_season(_season(), tmp_path)
    (season,) = archive.load_index(tmp_path).values()
    payload = {
        "league": {"name": "Test", "champion": "A", "is_latest_season": True},
        "teams": [{"roster_id": 1, "team_name": "A", "wins_over_expected": 1.5}],
    }
    archive.write_expected(season, payload)
    assert archive.compare_expected(season, payload) == []

    # Becoming an older season is not a change to the season itself.
    payload["league"]["is_latest_season"] = False
    assert archive.compare_expected(season, payload) == []

    payload["teams"][0]["team_name"] = "Renamed"
    (problem,) = archive.compare_expected(season, payload)
    assert problem.startswith("test 2025: 'teams' differs")


def test_fetch_reads_archived_seasons_without_calling_sleeper(tmp_path: Path) -> None:
    """The 2025 league can be deleted on Sleeper: it comes from the archive."""
    archive_dir = tmp_path / "archive"
    archive.write_season(_season("L2025"), archive_dir)
    api = fake_sleeper(
        {
            "/state/nfl": {"season": "2026", "week": 1, "season_type": "pre"},
            "/league/L2026": {
                "league_id": "L2026",
                "season": "2026",
                "status": "pre_draft",
                "previous_league_id": "L2025",
            },
        }
    )
    fetch_all([LeagueConfig("test", "L2026")], tmp_path / "raw", api, archive_dir)

    assert not [call for call in api.calls if "L2025" in call]  # type: ignore[attr-defined]
    rows = (tmp_path / "raw" / "matchups.ndjson").read_text().splitlines()
    assert [json.loads(r)["points"] for r in rows] == [99.5]


def test_archived_slug_must_match_config(tmp_path: Path) -> None:
    archive_dir = tmp_path / "archive"
    archive.write_season(_season("L2025"), archive_dir)
    api = fake_sleeper({"/state/nfl": {"season": "2025", "week": 1, "season_type": "post"}})
    with pytest.raises(archive.ArchiveError, match=r"leagues\.yml calls it 'other'"):
        fetch_all([LeagueConfig("other", "L2025")], tmp_path / "raw", api, archive_dir)


def test_completed_seasons_are_flagged_until_archived(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    for table, rows in _season().items():
        write_ndjson(raw / f"{table}.ndjson", rows)
    root = tmp_path / "archive"
    root.mkdir()
    assert archive.completed_not_archived(raw, root) == ["L2025"]
    archive.archive_completed(raw, root)
    assert archive.completed_not_archived(raw, root) == []
    shutil.rmtree(root)
