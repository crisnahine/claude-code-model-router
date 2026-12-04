"""A bench results file, one JSON row per run: writing and reading it, and which of its rows count."""
from __future__ import annotations

import json
from pathlib import Path

SCHEMA = 3  # a row's schema says which harness wrote it; a reader that checks refuses a row below this


class RowError(ValueError):
    """A line that isn't a row this harness can read, named by file and line."""


def append(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")


def read(path: Path, *, check_schema: bool) -> list[dict]:
    """The rows of one file. With `check_schema`, a row an older harness wrote is refused: its fields can't be read
    the same way."""
    rows = []
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError as exc:
            raise RowError(f"{path}:{number}: not a JSON line ({exc})") from None
        if check_schema:
            schema = row.get("schema") if isinstance(row, dict) else None
            if not isinstance(schema, int) or schema < SCHEMA:
                raise RowError(f"{path}:{number}: row schema {schema if schema is not None else 'missing'}, below "
                               f"{SCHEMA}: written by an older harness, which this one can't read")
        rows.append(row)
    return rows


def split(rows: list[dict], tasks: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """The rows that count, then the rows on an earlier revision of their task in `tasks`, which aren't comparable with
    later runs of it, then the rows whose pass check broke or that the bench stopped before their check finished,
    which were neither solved nor failed. A row or task with no revision is on revision 1."""
    revisions = {t["id"]: t.get("revision", 1) for t in tasks}
    counted, stale, aside = [], [], []
    for r in rows:
        if r.get("task_revision", 1) < revisions.get(r["task"], 1):
            stale.append(r)
        elif (r.get("grade") or {}).get("verdict") in ("broken", "stopped"):
            aside.append(r)
        else:
            counted.append(r)
    return counted, stale, aside
