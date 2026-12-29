"""A bench results file, one JSON row per run: writing and reading it, and which of its rows count."""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import IO

SCHEMA = 4  # a row says which row format it has, and a row of another one is refused

# What regrade.py adds to the reason of a run the harness stopped, which stays failed whatever its files hold.
STOPPED_PASSES = ", though its files pass the check"
KEY = r"sk-ant-[A-Za-z0-9_-]+"
SECRET_NAMES = ("TOKEN", "KEY", "SECRET", "PASSWORD", "PASSWD", "PASSPHRASE", "AUTH", "CREDENTIAL", "WEBHOOK", "COOKIE")
SECRET_WORDS = {"PAT", "PASS", "DSN", "JWT"}
PASSWORD_IN_URL = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^/\s:@]*:[^/\s@]+@")  # scheme://user:password@host


def is_secret(name: str, value: str = "") -> bool:
    """Whether an environment variable marks a credential, by its name or a password inside its URL value; PAT, PASS,
        DSN and JWT count only as whole words so PATH and PASSENGER_* stay, and a _PWD ending counts except for the
        shell's own PWD and OLDPWD."""
    upper = name.upper()
    return (any(w in upper for w in SECRET_NAMES) or upper.endswith("DATABASE_URL")
            or bool(SECRET_WORDS & set(re.split(r"[^A-Z0-9]+", upper)))
            or upper.endswith("PWD") and upper not in ("PWD", "OLDPWD")
            or upper.startswith(("ANTHROPIC_", "CLAUDE_CODE_OAUTH")) or bool(PASSWORD_IN_URL.search(value)))


def secret_text() -> re.Pattern:
    """What a kept file or row must not hold: an Anthropic key or token, and the values of this process's own secret
        variables, as they are and as JSON writes them. A value under 8 characters, or under 16 with only letters or
        only digits, is left, since blanking it would blank ordinary text. So is one that only its `ANTHROPIC_` prefix
        marks, such as a model's name."""
    own = {v for k, v in os.environ.items() if len(v) >= (16 if v.isalpha() or v.isdigit() else 8)
           and is_secret(k.upper().replace("ANTHROPIC_", ""), v)}
    own |= {json.dumps(v)[1:-1] for v in own}
    return re.compile("|".join([KEY, *map(re.escape, sorted(own, key=len, reverse=True))]))


def redact(value, secret: re.Pattern | None = None):
    """`value` with every `secret_text` in it, in nested strings, bytes and keys too, written `[key]`."""
    secret = secret or secret_text()
    if isinstance(value, str):
        return secret.sub("[key]", value)
    if isinstance(value, bytes):
        return re.sub(secret.pattern.encode(), b"[key]", value)
    if isinstance(value, dict):
        return {redact(k, secret): redact(v, secret) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v, secret) for v in value]
    return value


def redact_files(folder: Path) -> None:
    """Blank every secret in every file under `folder`, which the bench copied there to keep."""
    secret = secret_text()
    for root, _, names in os.walk(folder):
        for name in names:
            path = Path(root, name)
            # lstat, so a link is left as copied: following one can fail on a loop or a chain past the path limit.
            if not stat.S_ISREG(os.lstat(path).st_mode):
                continue
            data = path.read_bytes()
            if (clean := redact(data, secret)) != data:
                path.chmod(path.stat().st_mode | stat.S_IWUSR)  # a run can leave a file read-only, as git does
                path.write_bytes(clean)


class RowError(ValueError):
    """A line that isn't a row this harness can read, named by file and line."""


def inside(folder: Path, name: str) -> Path:
    """The path of `name` in `folder`, for a name that comes from a saved row. RowError for one that could lead elsewhere:
    an absolute one, one with `..`, a drive or a backslash, or one that goes through a link."""
    path, parts = folder, PurePosixPath(name).parts if isinstance(name, str) else ()
    safe = parts and ".." not in parts and not (name.startswith("/") or "\\" in name or "\0" in name or PureWindowsPath(name).drive)
    for part in parts if safe else ():
        path /= part
        safe = safe and not path.is_symlink()
    if not safe:
        raise RowError(f"{name!r} is no path inside its folder")
    return path


def lay_out(kept: dict, work: Path) -> None:
    """Bring `work`, a copy of what the task ships, to what a run left: without the files it `removed`, with its `files`."""
    for name in kept["removed"]:
        inside(work, name).unlink()
    for name, text in kept["files"].items():
        path = inside(work, name)
        for above in path.parents:  # a run can put a folder where the task ships a file
            if above.is_file():
                above.unlink()
        if path.is_dir():  # or a file where it ships a folder
            shutil.rmtree(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))


def lock(path: Path) -> IO:
    """The open file that keeps every other process from writing the rows of `path` until it is closed; BlockingIOError
    when another process has it. A stop of any kind frees it. The empty file stays, since a removed one could be locked twice."""
    import fcntl  # Windows has none, and reads and writes rows in the tests alone
    path = path.resolve()
    held = path.with_name(f"{path.name}.lock").open("a")
    try:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BaseException:
        held.close()
        raise
    return held


def append(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torn = False
    if path.is_file() and path.stat().st_size:
        with path.open("rb") as fh:
            fh.seek(-1, os.SEEK_END)
            torn = fh.read(1) != b"\n"  # a run killed mid-write; the new row must not join its line
    with path.open("a", encoding="utf-8") as fh:
        fh.write("\n" * torn + json.dumps(redact(row), sort_keys=True) + "\n")


def read(path: Path) -> list[dict]:
    """The rows of one file, refusing one whose format isn't SCHEMA, since its fields can't be read the same way."""
    rows = []
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError as exc:
            raise RowError(f"{path}:{number}: not a JSON line ({exc})") from None
        if not isinstance(row, dict) or row.get("schema") != SCHEMA:
            raise RowError(f"{path}:{number}: not a row of format {SCHEMA} (`schema`), so another version of the harness wrote it")
        rows.append(row)
    return rows


def split(rows: list[dict], tasks: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """The rows that count, then the rows on an earlier revision of their task in `tasks`, which aren't comparable with
    later runs of it, then the rows whose pass check broke or that the bench stopped before their check finished,
    which were neither solved nor failed."""
    revisions = {t["id"]: t["revision"] for t in tasks}
    counted, stale, unsettled = [], [], []
    for r in rows:
        if r["task_revision"] < revisions.get(r["task"], 0):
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
