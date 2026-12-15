"""Thin client for Sleeper's public, read-only API (https://docs.sleeper.com)."""

from __future__ import annotations

from typing import Any

import httpx
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

BASE_URL = "https://api.sleeper.app/v1"


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code == 429 or exc.response.status_code >= 500
    return isinstance(exc, httpx.TransportError)


class Sleeper:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self._http = httpx.Client(
            base_url=BASE_URL,
            timeout=20,
            transport=transport,
            headers={"User-Agent": "morgan-bowl (fantasy luck analytics)"},
        )

    def __enter__(self) -> Sleeper:
        return self

    def __exit__(self, *exc: object) -> None:
        self._http.close()

    @retry(
        retry=retry_if_exception(_is_retryable),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=0.5, max=8),
        reraise=True,
    )
    def get(self, path: str) -> Any:
        response = self._http.get(path)
        response.raise_for_status()
        return response.json()

    def state(self) -> dict[str, Any]:
        return self.get("/state/nfl")

    def league(self, league_id: str) -> dict[str, Any]:
        return self.get(f"/league/{league_id}")

    def users(self, league_id: str) -> list[dict[str, Any]]:
        return self.get(f"/league/{league_id}/users") or []

    def rosters(self, league_id: str) -> list[dict[str, Any]]:
        return self.get(f"/league/{league_id}/rosters") or []

    def matchups(self, league_id: str, week: int) -> list[dict[str, Any]]:
        return self.get(f"/league/{league_id}/matchups/{week}") or []

    def bracket(self, league_id: str, kind: str) -> list[dict[str, Any]]:
        return self.get(f"/league/{league_id}/{kind}_bracket") or []

    def user_leagues(self, user_id: str, season: str) -> list[dict[str, Any]]:
        return self.get(f"/user/{user_id}/leagues/nfl/{season}") or []
