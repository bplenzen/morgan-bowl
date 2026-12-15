"""morgan-bowl: fetch Sleeper data, build the luck models, export JSON for the site.

uv run morgan-bowl build        # everything below, in order
uv run morgan-bowl fetch        # Sleeper API -> data/raw/*.ndjson
uv run morgan-bowl load         # data/raw -> DuckDB raw schema
uv run morgan-bowl transform    # dbt build (models + tests)
uv run morgan-bowl export       # DuckDB marts -> site/src/data/*.json
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys

from morgan_bowl import paths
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


STEPS = {"fetch": fetch, "load": load, "transform": transform, "export": export}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="morgan-bowl", description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=[*STEPS, "build"], nargs="?", default="build")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    logging.getLogger("httpx").setLevel(logging.WARNING)

    for name, step in STEPS.items():
        if args.step in (name, "build"):
            log.info("== %s", name)
            step()


if __name__ == "__main__":
    main()
