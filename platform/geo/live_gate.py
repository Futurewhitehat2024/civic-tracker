"""Hold a county feed until it has seven clean days in a row.

A clean day is one calendar day whose scrape finished without an error.
Running twice on the same day does not add a second day. Any failed day
resets the streak, and the feed stays unpublished until the streak reaches
seven again.
"""

from __future__ import annotations

REQUIRED_CLEAN_DAYS = 7


def record_run(state: dict, *, day: str, ok: bool) -> dict:
    streak = int(state.get("cleanStreak") or 0)
    last_day = state.get("lastCleanDay")
    if not ok:
        streak = 0
        last_day = None
    elif last_day != day:
        streak += 1
        last_day = day
    updated = dict(state)
    updated["cleanStreak"] = streak
    updated["lastCleanDay"] = last_day
    updated["lastResult"] = "ok" if ok else "error"
    updated["live"] = bool(ok and streak >= REQUIRED_CLEAN_DAYS)
    return updated
