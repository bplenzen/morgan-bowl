"""Find every season of a league, in both directions.

Sleeper issues a new league_id each season. Each league links back to the one it was
renewed from (``previous_league_id``), but nothing links forward. To find a renewal we
look through the members' leagues for the next season and pick the one that points back.
That means ``leagues.yml`` only needs one league_id per league: it keeps working after
every renewal without edits.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from morgan_bowl.sleeper import Sleeper

log = logging.getLogger(__name__)

# How many members to ask before giving up on finding a renewal. The commissioner is
# asked first, and almost always has it.
MAX_MEMBERS_TO_ASK = 4


def find_renewal(api: Sleeper, league: dict[str, Any]) -> dict[str, Any] | None:
    next_season = str(int(league["season"]) + 1)
    users = api.users(league["league_id"])
    users.sort(key=lambda u: not u.get("is_owner"))
    for user in users[:MAX_MEMBERS_TO_ASK]:
        for candidate in api.user_leagues(user["user_id"], next_season):
            if candidate.get("previous_league_id") == league["league_id"]:
                return candidate
    return None


def league_history(
    api: Sleeper,
    league_id: str,
    latest_season: str,
    archived: Mapping[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Return every season of the league as Sleeper league objects, oldest first.

    ``latest_season`` caps the forward search (Sleeper's ``league_create_season``).
    ``archived`` maps league_id to a stand-in league object for seasons kept in the repo
    archive: those are never looked up on Sleeper, so the chain survives a deleted league.
    """
    archived = archived or {}

    def lookup(lid: str) -> dict[str, Any]:
        return archived[lid] if lid in archived else api.league(lid)

    start = lookup(league_id)
    chain = [start]

    previous = start.get("previous_league_id")
    seen = {start["league_id"]}
    while previous and previous not in seen and previous != "0":
        seen.add(previous)
        try:
            older = lookup(previous)
        except Exception:  # an old league can be deleted; stop the chain there
            log.warning("could not load previous league %s", previous)
            break
        if not older:
            break
        chain.insert(0, older)
        previous = older.get("previous_league_id")

    newest = chain[-1]
    while int(newest["season"]) < int(latest_season):
        renewal = find_renewal(api, newest)
        if renewal is None:
            break
        log.info("found %s renewal: %s", renewal["season"], renewal["league_id"])
        chain.append(renewal)
        newest = renewal

    return chain
