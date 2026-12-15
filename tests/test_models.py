"""Run the dbt project on a tiny hand-checked league and compare against worked answers.

Four teams (A=1, B=2, C=3, D=4), three final regular-season weeks, playoffs from week 4
(fetched but not kicked off yet):

    week 1   A 100 - B  90    C  80 - D  70
    week 2   A  60 - C 110    B  95 - D  50
    week 3   A  85 - D 120    B  75 - C  65

Records: A 1-2, B 2-1, C 2-1, D 1-2.
All-play: A 6-3, B 5-4, C 4-5, D 3-6, so expected wins are 2.00, 1.67, 1.33, 1.00 and
wins over expected are -1.00, +0.33, +0.67, 0.00.
"""

from __future__ import annotations

import os
from pathlib import Path

import duckdb
import pytest

from morgan_bowl import paths
from morgan_bowl.fetch import write_ndjson
from morgan_bowl.load import load_raw

LEAGUE = "L1"
SCORES = {  # week: [(roster, points, matchup_id), ...]
    1: [(1, 100, 1), (2, 90, 1), (3, 80, 2), (4, 70, 2)],
    2: [(1, 60, 1), (3, 110, 1), (2, 95, 2), (4, 50, 2)],
    3: [(1, 85, 1), (4, 120, 1), (2, 75, 2), (3, 65, 2)],
}
OFFICIAL = {1: (1, 2, 245.0), 2: (2, 1, 260.0), 3: (2, 1, 255.0), 4: (1, 2, 240.0)}


def _fixture_tables() -> dict[str, list[dict]]:
    league = {
        "league_id": LEAGUE,
        "slug": "test-league",
        "name": "Test League",
        "season": 2026,
        "status": "in_season",
        "total_rosters": 4,
        "playoff_week_start": 4,
        "playoff_teams": 4,
        "playoff_round_type": 0,
        "last_scored_week": 3,
        "median_game": False,
        "league_type": "redraft",
        "previous_league_id": None,
        "avatar": None,
    }
    managers = [
        {
            "league_id": LEAGUE,
            "roster_id": rid,
            "owner_id": f"u{rid}",
            "display_name": name,
            "team_name": f"Team {name}",
            "avatar": None,
            "official_wins": w,
            "official_losses": losses,
            "official_ties": 0,
            "official_points_for": pf,
            "official_points_against": 0.0,
            "potential_points": pf + 20,
        }
        for (rid, (w, losses, pf)), name in zip(OFFICIAL.items(), "ABCD", strict=True)
    ]
    matchups = [
        {
            "league_id": LEAGUE,
            "week": week,
            "roster_id": rid,
            "matchup_id": mid,
            "points": pts,
            "is_final": True,
        }
        for week, rows in SCORES.items()
        for rid, pts, mid in rows
    ]
    # Week 4 (first playoff round) is fetched but has not kicked off: zeros, not final.
    matchups += [
        {
            "league_id": LEAGUE,
            "week": 4,
            "roster_id": rid,
            "matchup_id": mid,
            "points": 0.0,
            "is_final": False,
        }
        for rid, mid in [(2, 1), (1, 1), (3, 2), (4, 2)]
    ]
    brackets = [
        {
            "league_id": LEAGUE,
            "bracket": "winners",
            "match_id": 1,
            "round": 1,
            "team1_roster_id": 2,
            "team2_roster_id": 1,
            "winner_roster_id": None,
            "loser_roster_id": None,
            "placement": None,
            "team1_from": None,
            "team2_from": None,
        },
        {
            "league_id": LEAGUE,
            "bracket": "winners",
            "match_id": 2,
            "round": 1,
            "team1_roster_id": 3,
            "team2_roster_id": 4,
            "winner_roster_id": None,
            "loser_roster_id": None,
            "placement": None,
            "team1_from": None,
            "team2_from": None,
        },
    ]
    return {"leagues": [league], "managers": managers, "matchups": matchups, "brackets": brackets}


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory: pytest.TempPathFactory) -> Path:
    from dbt.cli.main import dbtRunner

    tmp = tmp_path_factory.mktemp("dbt")
    raw = tmp / "raw"
    for table, rows in _fixture_tables().items():
        write_ndjson(raw / f"{table}.ndjson", rows)
    db = tmp / "warehouse.duckdb"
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
            str(tmp / "target"),
            "--log-path",
            str(tmp / "logs"),
            "--quiet",
        ]
    )
    assert result.success, "dbt build (models + data tests) failed on the fixture league"
    return db


def query(db: Path, sql: str) -> list[tuple]:
    with duckdb.connect(str(db)) as con:
        return con.execute(sql).fetchall()


def test_records_and_expected_wins(warehouse: Path) -> None:
    rows = query(
        warehouse,
        """select roster_id, wins, losses, all_play_wins, all_play_losses,
                  expected_wins, wins_over_expected
           from main.fct_luck order by roster_id""",
    )
    assert rows == [
        (1, 1, 2, 6, 3, 2.0, -1.0),
        (2, 2, 1, 5, 4, 1.67, 0.33),
        (3, 2, 1, 4, 5, 1.33, 0.67),
        (4, 1, 2, 3, 6, 1.0, 0.0),
    ]


def test_live_week_is_ignored_by_luck(warehouse: Path) -> None:
    (games,) = query(warehouse, "select distinct games from main.fct_luck")
    assert games == (3,)


def test_standings_break_ties_on_points_for(warehouse: Path) -> None:
    rows = query(warehouse, "select roster_id, standing from main.fct_luck order by standing")
    assert rows == [(2, 1), (3, 2), (1, 3), (4, 4)]


def test_schedule_swap(warehouse: Path) -> None:
    # A playing B's schedule: B's week-1 game was against A, so A faces B (100-90 W),
    # then D (60-50 W), then C (85-65 W).
    (row,) = query(
        warehouse,
        """select wins, losses from main.fct_schedule_swap
           where roster_id = 1 and schedule_of_roster_id = 2""",
    )
    assert row == (3, 0)
    (better,) = query(warehouse, "select better_schedules from main.fct_luck where roster_id = 1")
    # C's schedule gives A 2-1 (better), D's gives 1-2 (same as actual).
    assert better == (2,)


def test_weekly_awards(warehouse: Path) -> None:
    awards = dict(
        ((week, award), (roster, points))
        for week, award, roster, points in query(
            warehouse, "select week, award, roster_id, points from main.fct_weekly_awards"
        )
    )
    assert awards[(1, "top_score")] == (1, 100.0)
    assert awards[(1, "unluckiest_loss")] == (2, 90.0)
    assert awards[(3, "luckiest_win")] == (2, 75.0)
    assert awards[(2, "biggest_blowout")] == (3, 110.0)  # C by 50 beats B by 45
    assert not [key for key in awards if key[0] == 4], "unplayed week must not get awards"


def test_bracket_not_started(warehouse: Path) -> None:
    rows = query(
        warehouse,
        """select match_id, team1_seed, team2_seed, status, week_start
           from main.fct_bracket order by match_id""",
    )
    assert rows == [(1, 1, 3, "upcoming", 4), (2, 2, 4, "upcoming", 4)]


def test_season_summary(warehouse: Path) -> None:
    (row,) = query(
        warehouse,
        """select last_final_week, live_week, final_regular_weeks, regular_season_complete,
                  is_latest_season
           from main.dim_league_seasons""",
    )
    assert row == (3, 4, 3, True, True)
