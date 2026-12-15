from __future__ import annotations

import json
from typing import Any, ClassVar

import httpx
import pytest

from morgan_bowl.discover import league_history
from morgan_bowl.fetch import load_config, manager_records, weeks_to_fetch
from morgan_bowl.sleeper import Sleeper


def fake_sleeper(routes: dict[str, Any]) -> Sleeper:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/v1")
        calls.append(path)
        if path not in routes:
            return httpx.Response(404, json=None)
        return httpx.Response(200, json=routes[path])

    api = Sleeper(transport=httpx.MockTransport(handler))
    api.calls = calls  # type: ignore[attr-defined]
    return api


class TestWeeksToFetch:
    state: ClassVar[dict[str, Any]] = {"season": "2026", "week": 15, "season_type": "regular"}

    def test_in_season_includes_live_week(self) -> None:
        league = {"season": "2026", "status": "in_season", "settings": {"last_scored_leg": 14}}
        assert weeks_to_fetch(league, self.state) == (14, 15)

    def test_finished_season_has_no_live_week(self) -> None:
        league = {"season": "2025", "status": "complete", "settings": {"last_scored_leg": 17}}
        assert weeks_to_fetch(league, self.state) == (17, None)

    def test_missing_last_scored_week(self) -> None:
        league = {"season": "2025", "status": "complete", "settings": {}}
        assert weeks_to_fetch(league, self.state) == (18, None)
        league = {"season": "2026", "status": "in_season", "settings": {}}
        assert weeks_to_fetch(league, self.state) == (14, 15)

    def test_offseason_state(self) -> None:
        league = {"season": "2026", "status": "complete", "settings": {"last_scored_leg": 17}}
        offseason = {"season": "2026", "week": 0, "season_type": "off"}
        assert weeks_to_fetch(league, offseason) == (17, None)


def test_manager_records_names_and_points() -> None:
    users = [
        {"user_id": "u1", "display_name": "ben", "metadata": {"team_name": "  Luckless  "}},
        {"user_id": "u2", "display_name": "sam", "metadata": {}},
    ]
    rosters = [
        {
            "roster_id": 1,
            "owner_id": "u1",
            "settings": {
                "wins": 9,
                "losses": 5,
                "fpts": 1551,
                "fpts_decimal": 22,
                "ppts": 1655,
                "ppts_decimal": 10,
            },
        },
        {"roster_id": 2, "owner_id": "u2", "settings": {}},
        {"roster_id": 3, "owner_id": None, "settings": {}},  # orphaned team
    ]
    one, two, three = manager_records("L", users, rosters)
    assert one["team_name"] == "Luckless"
    assert one["official_points_for"] == 1551.22
    assert one["potential_points"] == 1655.1
    assert two["team_name"] == "sam"
    assert three["team_name"] == three["display_name"] == "Team 3"


def test_history_follows_links_both_ways() -> None:
    routes = {
        "/league/L2025": {"league_id": "L2025", "season": "2025", "previous_league_id": "L2024"},
        "/league/L2024": {"league_id": "L2024", "season": "2024", "previous_league_id": None},
        "/league/L2025/users": [
            {"user_id": "member", "is_owner": False},
            {"user_id": "commish", "is_owner": True},
        ],
        "/user/commish/leagues/nfl/2026": [
            {"league_id": "OTHER", "season": "2026", "previous_league_id": "X"},
            {"league_id": "L2026", "season": "2026", "previous_league_id": "L2025"},
        ],
        "/league/L2026/users": [{"user_id": "commish", "is_owner": True}],
        "/user/commish/leagues/nfl/2027": [],
    }
    api = fake_sleeper(routes)
    chain = league_history(api, "L2025", latest_season="2027")
    assert [league["league_id"] for league in chain] == ["L2024", "L2025", "L2026"]
    # The commissioner is asked first, so the other member is never looked up.
    assert "/user/member/leagues/nfl/2026" not in api.calls  # type: ignore[attr-defined]


def test_history_stops_at_deleted_league() -> None:
    routes = {"/league/L2": {"league_id": "L2", "season": "2026", "previous_league_id": "GONE"}}
    chain = league_history(fake_sleeper(routes), "L2", latest_season="2026")
    assert [league["league_id"] for league in chain] == ["L2"]


def test_server_errors_are_retried() -> None:
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        if attempts["n"] < 3:
            return httpx.Response(503)
        return httpx.Response(200, json={"week": 15})

    api = Sleeper(transport=httpx.MockTransport(handler))
    assert api.state() == {"week": 15}
    assert attempts["n"] == 3


def test_not_found_is_not_retried() -> None:
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        return httpx.Response(404)

    api = Sleeper(transport=httpx.MockTransport(handler))
    with pytest.raises(httpx.HTTPStatusError):
        api.league("nope")
    assert attempts["n"] == 1


def test_config_rejects_duplicate_slugs(tmp_path) -> None:
    path = tmp_path / "leagues.yml"
    path.write_text(
        json.dumps({"leagues": [{"slug": "a", "league_id": 1}, {"slug": "a", "league_id": 2}]})
    )
    with pytest.raises(ValueError, match="duplicate slug"):
        load_config(path)


def test_repo_config_loads() -> None:
    leagues = load_config()
    assert leagues and all(league.league_id.isdigit() for league in leagues)
