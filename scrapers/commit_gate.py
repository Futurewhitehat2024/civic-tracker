"""Decide whether a scrape run has anything worth committing.

Every run rewrites feed `updated` timestamps, status rows, and the cursor
`window`. Those diffs are not published records. A commit still happens when
federal items change, or when other cursor state has to be saved so
the next run can resume.
"""

import json
import subprocess
from pathlib import Path

FEED_PATHS = frozenset(
    {
        "docs/data/federal.json",
        "docs/data/federal-notices.json",
        "docs/data/counties.json",
        "docs/data/spending.json",
        "docs/data/awards.json",
        "docs/data/rates.json",
        "docs/data/enforcement.json",
        "docs/data/complaints.json",
        "docs/data/consumer-law.json",
    }
)
STATUS_PATH = "docs/data/status.json"
REGISTRY_PATH = "scrapers/registry.json"
# Rewritten every run with a new clock even when the records are unchanged.
CLOCK_PATHS = frozenset(
    {
        "docs/data/deadlines.json",
        "docs/data/hooks/deadlines.json",
        "docs/data/manifest.json",
        "docs/data/county-coverage.json",
    }
)
CLOCK_PREFIXES = (
    "docs/data/shards/",
    "docs/data/feeds/",
    "docs/data/v1/",
)


def should_commit(changes: list[tuple[str, object, object]]) -> bool:
    for path, before, after in changes:
        normalized = path.replace("\\", "/")
        if normalized in FEED_PATHS:
            if _records(before) != _records(after):
                return True
            continue
        if normalized == STATUS_PATH:
            continue
        if normalized == REGISTRY_PATH:
            if _registry_core(before) != _registry_core(after):
                return True
            continue
        if normalized == "docs/data/coverage.json":
            if _coverage_core(before) != _coverage_core(after):
                return True
            continue
        if normalized in CLOCK_PATHS or normalized.startswith(CLOCK_PREFIXES):
            if _without_clock(before) != _without_clock(after):
                return True
            continue
        if normalized.startswith("state/"):
            if _state_core(before) != _state_core(after):
                return True
            continue
        if before != after:
            return True
    return False


def staged_changes(repo: Path | None = None) -> list[tuple[str, object, object]]:
    root = repo or Path.cwd()
    raw = _git(root, ["diff", "--cached", "--name-only", "-z"])
    paths = [part for part in raw.decode().split("\0") if part]
    return [(path, _show(root, f"HEAD:{path}"), _show(root, f":{path}")) for path in paths]


def main() -> int:
    if should_commit(staged_changes()):
        return 0
    return 1


def _records(payload: object) -> object:
    if isinstance(payload, dict) and isinstance(payload.get("items"), list):
        return payload["items"]
    return payload


def _coverage_core(payload: object) -> object:
    """Coverage content without the rewrite clock or per-run timestamps."""
    if not isinstance(payload, dict):
        return payload
    sources = []
    for source in payload.get("sources") or []:
        if isinstance(source, dict):
            sources.append(
                {
                    key: value
                    for key, value in source.items()
                    if key not in {"lastRun", "lastUpdated"}
                }
            )
        else:
            sources.append(source)
    return {"sources": sources}


def _without_clock(payload: object) -> object:
    """Derived feed content, ignoring the rewrite clock."""
    if not isinstance(payload, dict):
        return payload
    body = {key: value for key, value in payload.items() if key != "updated"}
    source = body.get("source")
    if isinstance(source, dict):
        body["source"] = {key: value for key, value in source.items() if key != "asOf"}
    datasets = body.get("datasets")
    if isinstance(datasets, list):
        body["datasets"] = [
            {key: value for key, value in row.items() if key != "lastUpdated"}
            if isinstance(row, dict)
            else row
            for row in datasets
        ]
    return body


def _registry_core(payload: object) -> object:
    """Registry content without the per-run lastUpdated stamp."""
    if not isinstance(payload, dict):
        return payload
    sources = []
    for source in payload.get("sources") or []:
        if isinstance(source, dict):
            sources.append({key: value for key, value in source.items() if key != "lastUpdated"})
        else:
            sources.append(source)
    return {"sources": sources}


def _state_core(payload: object) -> object:
    """Cursor progress, without the derived date window."""
    if not isinstance(payload, dict):
        return payload
    return {key: value for key, value in payload.items() if key != "window"}


def _show(repo: Path, spec: str) -> object:
    try:
        raw = _git(repo, ["show", spec])
    except subprocess.CalledProcessError as exc:
        if exc.returncode == 128:
            return None
        raise
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw.decode("utf-8", "replace")


def _git(repo: Path, args: list[str]) -> bytes:
    return subprocess.check_output(["git", *args], cwd=repo, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    raise SystemExit(main())
