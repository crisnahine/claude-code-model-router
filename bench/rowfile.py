"""A bench results file, one JSON row per run: writing and reading it, and which of its rows count."""
from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path

SCHEMA = 3  # a row's schema says which harness wrote it; a reader that checks refuses a row below this

# What regrade.py adds to the reason of a run the harness stopped, which stays failed whatever its files hold.
STOPPED_PASSES = ", though its files pass the check"
KEY = re.compile(r"sk-ant-[A-Za-z0-9_-]+")


def redact(value):
    """`value` with every Anthropic key or token in it, in nested strings, bytes and keys too, written `[key]`."""
    if isinstance(value, str):
        return KEY.sub("[key]", value)
    if isinstance(value, bytes):
        return re.sub(KEY.pattern.encode(), b"[key]", value)
    if isinstance(value, dict):
        return {redact(k): redact(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    return value


def redact_files(folder: Path) -> None:
    """Blank every key in every file under `folder`, which the bench copied there to keep."""
    for root, _, names in os.walk(folder):
        for name in names:
            path = Path(root, name)
            # lstat, so a link is left as copied: following one can fail on a loop or a chain past the path limit.
            if not stat.S_ISREG(os.lstat(path).st_mode):
                continue
            data = path.read_bytes()
            if (clean := redact(data)) != data:
                path.chmod(path.stat().st_mode | stat.S_IWUSR)  # a run can leave a file read-only, as git does
                path.write_bytes(clean)


class RowError(ValueError):
    """A line that isn't a row this harness can read, named by file and line."""


def append(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torn = False
    if path.is_file() and path.stat().st_size:
        with path.open("rb") as fh:
            fh.seek(-1, os.SEEK_END)
            torn = fh.read(1) != b"\n"  # a run killed mid-write; the new row must not join its line
    with path.open("a", encoding="utf-8", newline="\n") as fh:  # LF on Windows too: other machines read these files
        fh.write("\n" * torn + json.dumps(redact(row), sort_keys=True) + "\n")


def read(path: Path, *, check_schema: bool) -> list[dict]:
    """The rows of one file. With `check_schema`, a row an older harness wrote is refused: its fields can't be read
    the same way."""
    data = Path(path).read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        line = exc.object.count(b"\n", 0, exc.start) + 1  # exc.start counts from after a byte order mark
        raise RowError(f"{path}:{line}: not UTF-8 text") from None
    rows = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError as exc:
            raise RowError(f"{path}:{number}: not a JSON line ({exc})") from None
        if not isinstance(row, dict):
            raise RowError(f"{path}:{number}: not a JSON object")
        if "task" in row and not isinstance(row["task"], str):
            raise RowError(f"{path}:{number}: task is not a string")
        if not row.get("task"):
            raise RowError(f"{path}:{number}: no task name")
        if type(row.get("task_revision", 1)) is not int:  # JSON true and false load as bools, which are ints
            raise RowError(f"{path}:{number}: task_revision {json.dumps(row['task_revision'])} is not an integer")
        if check_schema:
            schema = row.get("schema")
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
    counted, stale, unsettled = [], [], []
    for r in rows:
        if r.get("task_revision", 1) < revisions.get(r["task"], 1):
            stale.append(r)
        elif (r.get("grade") or {}).get("verdict") in ("broken", "stopped"):
            unsettled.append(r)
        else:
            counted.append(r)
    return counted, stale, unsettled


def credentials(rows: list[dict]) -> list[str]:
    """The credential kinds (`auth`) that paid for the rows, leaving out a row that records none. A login token and an
    API key price cache writes differently, so costs from two of them don't compare."""
    return sorted({str(r["auth"]) for r in rows if r.get("auth") is not None})
