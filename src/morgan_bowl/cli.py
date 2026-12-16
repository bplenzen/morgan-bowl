"""morgan-bowl: fetch Sleeper data, build the luck models, export JSON for the site.

uv run morgan-bowl build        # everything below, in order
uv run morgan-bowl fetch        # Sleeper API -> data/raw/*.ndjson
uv run morgan-bowl load         # data/raw -> DuckDB raw schema
uv run morgan-bowl transform    # dbt build (models + tests)
uv run morgan-bowl export       # DuckDB marts -> site/src/data/*.json

Completed seasons are frozen in archive/ (see archive.py):

uv run morgan-bowl archive      # after fetch: archive seasons that just finished
uv run morgan-bowl snapshot     # after export: lock what the site shows for them
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from morgan_bowl import archive, paths
from morgan_bowl.export import export_site_data
from morgan_bowl.fetch import fetch_all, load_config
from morgan_bowl.load import load_raw

log = logging.getLogger("morgan_bowl")


def fetch() -> None:
    meta = fetch_all(load_config(paths.CONFIG), paths.RAW)
    log.info("fetched: %s", meta)


def load() -> None:
    log.info("loaded: %s", load_raw(paths.RAW, paths.WAREHOUSE))


def transform() -> None:
    from dbt.cli.main import dbtRunner

    os.environ["MORGAN_BOWL_WAREHOUSE"] = str(paths.WAREHOUSE)
    result = dbtRunner().invoke(
        [
            "build",
            "--project-dir",
            str(paths.DBT_PROJECT),
            "--profiles-dir",
            str(paths.DBT_PROJECT),
        ]
    )
    if not result.success:
        raise SystemExit("dbt build failed: see the output above")


def export() -> None:
    meta_path = paths.RAW / "meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    index = export_site_data(paths.WAREHOUSE, paths.SITE_DATA, meta)
    for league in index["leagues"]:
        log.info("exported %s: seasons %s", league["slug"], league["seasons"])

    problems = []
    for season in archive.load_index(paths.ARCHIVE).values():
        payload = json.loads(_season_file(season).read_text())
        problems += archive.compare_expected(season, payload)
    if problems:
        raise SystemExit(
            "Archived seasons changed:\n  "
            + "\n  ".join(problems)
            + "\nA completed season must not change. If the change is intended (a bug fix), "
            "run `uv run morgan-bowl snapshot --update` and commit the diff."
        )
    if paths.RAW.exists():
        for league_id in archive.completed_not_archived(paths.RAW, paths.ARCHIVE):
            log.warning(
                "season %s is complete but not archived: run `uv run morgan-bowl archive`",
                league_id,
            )


def _season_file(season: archive.ArchivedSeason) -> Path:
    return paths.SITE_DATA / "seasons" / f"{season.slug}-{season.season}.json"


def archive_step() -> None:
    for folder in archive.archive_completed(paths.RAW, paths.ARCHIVE):
        log.info("archived %s", folder.relative_to(paths.ROOT))


def snapshot_step(update: bool = False) -> None:
    for season in archive.load_index(paths.ARCHIVE).values():
        if (season.path / archive.EXPECTED).exists() and not update:
            continue
        path = archive.write_expected(season, json.loads(_season_file(season).read_text()))
        log.info("wrote %s", path.relative_to(paths.ROOT))


STEPS = {"fetch": fetch, "load": load, "transform": transform, "export": export}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="morgan-bowl", description=__doc__.splitlines()[0])
    parser.add_argument(
        "step", choices=[*STEPS, "build", "archive", "snapshot"], nargs="?", default="build"
    )
    parser.add_argument(
        "--update", action="store_true", help="snapshot: rewrite existing expected.json files"
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if args.step == "archive":
        return archive_step()
    if args.step == "snapshot":
        return snapshot_step(update=args.update)
    for name, step in STEPS.items():
        if args.step in (name, "build"):
            log.info("== %s", name)
            step()


if __name__ == "__main__":
    main()
