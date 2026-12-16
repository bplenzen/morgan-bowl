from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("MORGAN_BOWL_ROOT", Path(__file__).resolve().parents[2]))
CONFIG = ROOT / "leagues.yml"
ARCHIVE = Path(os.environ.get("MORGAN_BOWL_ARCHIVE", ROOT / "archive"))
DATA = Path(os.environ.get("MORGAN_BOWL_DATA", ROOT / "data"))
RAW = DATA / "raw"
WAREHOUSE = DATA / "warehouse.duckdb"
DBT_PROJECT = ROOT / "dbt"
SITE_DATA = Path(os.environ.get("MORGAN_BOWL_SITE_DATA", ROOT / "site" / "src" / "data"))
