"""What the router kept of a headless session in the session's own config folder: its counts by day, which the mod writes to
the plugin's store, and the conversation's book, which it writes to the transcript. The bench and the live tools read both."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

STORE = "plugins/store/model-router*.json"  # the plugin's own $.store, one file for each place it was loaded from
COUNTS = "usage:"  # its keys that hold one day of counts (hooks/core/usage.ts)


def _dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def rows(text: str) -> list[dict]:
    """The objects of a file with one JSON value on a line. The last line can be cut short, where the session was ended."""
    found = []
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            found.append(row)
    return found


def usage(config: Path) -> dict | None:
    """The calls the router saw, over every day it counted: `agents` with each agent's `calls`, `changed` and `levels`, and
    `redos`, how many went out above the run they redo. None when the router counted nothing or its store can't be read."""
    days = []
    for path in sorted(config.glob(STORE)):
        try:
            kept = _dict(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return None
        days += [_dict(day) for key, day in sorted(kept.items()) if key.startswith(COUNTS)]
    if not days:
        return None
    agents: dict[str, dict] = {}
    for day in days:
        for name, counts in _dict(day.get("agents")).items():
            mine = agents.setdefault(name, {"calls": 0, "changed": 0, "levels": Counter()})
            mine["calls"] += counts.get("calls") or 0
            mine["changed"] += counts.get("changed") or 0
            mine["levels"].update(_dict(counts.get("levels")))
    return {"agents": {name: {**counts, "levels": dict(counts["levels"])} for name, counts in agents.items()},
            "redos": sum(sum(_dict(day.get("redos")).values()) for day in days)}


def books(config: Path) -> list[dict]:
    """The conversation's record at each time the mod wrote it, oldest first, from the session's transcript."""
    kept = []
    for path in sorted(config.glob("projects/*/*.jsonl")):
        for row in rows(path.read_text(encoding="utf-8", errors="replace")):
            row = _dict(row.get("pluginRow"))
            data = _dict(row.get("data"))
            if row.get("plugin") == "model-router" and data.get("key") == "book":
                kept.append(_dict(data.get("value")))
    return kept


def told(kept: list[dict]) -> list[str]:
    """What the conversation was told, by its last book: the hand-off `note`, and that nothing had checked an agent's `work`."""
    last = kept[-1] if kept else {}
    return (["note"] if last.get("isNoted") is True else []) + (["work"] if _dict(last.get("work")).get("warned") else [])
