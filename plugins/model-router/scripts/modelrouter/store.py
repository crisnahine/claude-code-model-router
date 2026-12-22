"""State files and the ledger. Writes are atomic, read-modify-write cycles take a lock,
and every read tolerates junk."""
from __future__ import annotations

import contextlib
import datetime as _dt
import json
import math
import os
import stat
import sys
import time
from pathlib import Path
from typing import Any, Callable, Iterator

LEDGER_MAX_BYTES = 4 * 1024 * 1024
LEDGER_MAX_DAYS = 30  # Claude Code's own default cleanupPeriodDays, which never reaches plugin data
KEEP_ENTRIES = 200
KEEP_SET_ASIDE = 3  # copies of an unreadable state file kept for a person to look at
LOCK_WAIT_SECONDS = 1.0
LOCK_RETRY_SECONDS = 1.0  # a patient write's second wait, sized so its hook stays inside its timeout
LOCK_POLL_MAX = 0.01  # the longest sleep between tries, so a waiter isn't starved by newcomers
KEPT_RECORDS = 100  # calls kept per record file
FILE_MAX_BYTES = 4 * 1024 * 1024  # an override file or plugin record over this says nothing
# The version written into each shared file (state.json, locks.json), which
# several releases can write at once. A file with no version has today's shape.
SCHEMA = 1
DURABLE = ("state.json", "locks.json")


_clock: Callable[[], float] | None = None


def now() -> float:
    """The wall-clock time stamped into state and compared with it; lock waits read the real clock, so a frozen clock
    never stalls a lock."""
    return (_clock or time.time)()


def is_number(value: Any) -> bool:
    """A finite int or float, not a bool: json.loads also yields nan, infinity and huge ints."""
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    except OverflowError:
        return False


def stamp(value: Any) -> float:
    """A stored time or count: the number itself, or 0 when it is junk, nan, infinite or too big for a float."""
    return value if is_number(value) else 0


def set_clock(clock: Callable[[], float] | None) -> None:
    """Replace the state clock, or restore the real one with None. For tests."""
    global _clock
    _clock = clock


def claude_home() -> Path:
    # The scrub removes CLAUDE_CONFIG_DIR from hooks but keeps CLAUDE_PLUGIN_DATA, so read the folder from there. Where
    # CLAUDE_CODE_PLUGIN_CACHE_DIR moved the data folder, that is only the config folder if it holds the .claude.json
    # Claude Code writes in a CLAUDE_CONFIG_DIR, and the home folder holds the default config's. A relative one is read
    # from the folder the session started in, which a repository can fill, so it names no config folder.
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    if config:
        return Path(config)
    data = Path(os.environ.get("CLAUDE_PLUGIN_DATA") or ".")
    home = Path.home()
    moved = os.environ.get("CLAUDE_CODE_PLUGIN_CACHE_DIR", "").strip()
    if data.is_absolute() and data.parent.name == "data" and data.parent.parent.name == "plugins":
        found = data.parent.parent.parent
        if not moved or found == home / ".claude" or os.path.isabs(os.path.expanduser(moved)) and found != home \
                and os.path.isfile(found / ".claude.json"):
            return found
    return home / ".claude"


_private: set[Path] = set()


def data_dir() -> Path:
    env = os.environ.get("CLAUDE_PLUGIN_DATA")
    path = Path(env) if env else claude_home() / "plugins" / "data" / "model-router-local"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        return path
    if path not in _private:
        # Claude Code creates the folder itself, so a mode on mkdir would not apply.
        with contextlib.suppress(OSError):
            os.chmod(path, 0o700)
        _private.add(path)
    return path


def spare_dir(make: bool = False) -> Path | None:
    """The user's own folder in the system's temp folder, for a record the data folder can't take, or None where there
    is none or another user could write there."""
    temp = next((os.environ[name] for name in ("TMPDIR", "TEMP", "TMP") if os.environ.get(name)), "/tmp")
    user = os.getuid() if hasattr(os, "getuid") else None
    path = Path(temp) / ("model-router" if user is None else f"model-router-{user}")
    try:
        if make:
            with contextlib.suppress(FileExistsError):
                os.mkdir(path, 0o700)
        info = os.lstat(path)
    except (OSError, ValueError):
        return None
    private = user is None or info.st_uid == user and not info.st_mode & 0o077
    return path if stat.S_ISDIR(info.st_mode) and private else None


class TooDeep(ValueError):
    """JSON nested past Python's recursion limit."""


def loads(raw: str | bytes, **options: Any) -> Any:
    """json.loads, with the RecursionError that deep nesting raises turned into the ValueError every caller handles."""
    try:
        return json.loads(raw, **options)
    except RecursionError as exc:
        raise TooDeep("nested too deeply") from exc


_digest: Callable[[bytes], Any] | None = None


def sha256(data: bytes) -> str:
    """The hex SHA-256 of `data`, from Python's own module where it has one: hashlib loads OpenSSL first, which costs a hook
    up to 6 ms."""
    global _digest
    if _digest is None:
        # Kept, since Python walks its whole path again for each import that fails.
        try:
            from _sha2 import sha256 as _digest  # 3.12 and later
        except ImportError:
            try:
                from _sha256 import sha256 as _digest  # type: ignore[no-redef]
            except ImportError:
                from hashlib import sha256 as _digest  # type: ignore[no-redef]
    return _digest(data).hexdigest()


def junction(entry: Any) -> bool:
    """A Windows junction, which `is_dir(follow_symlinks=False)` reads as a plain folder and which can point at a parent."""
    if hasattr(entry, "is_junction"):  # Python 3.12
        return entry.is_junction()
    # The tag of a junction, IO_REPARSE_TAG_MOUNT_POINT. A cloud folder such as OneDrive's has another and is scanned.
    return getattr(entry.stat(follow_symlinks=False), "st_reparse_tag", 0) == 0xA0000003


def read_head(path: Path | str, size: int, follow: bool = True) -> bytes | None:
    """At most `size` bytes from the start of a regular file, else None; the open doesn't block, so a FIFO a repository's
    symlink points at can't hang a hook. With `follow` off a file that is a symlink is None where the system can tell."""
    nofollow = 0 if follow else getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0) | nofollow)
    except (OSError, ValueError):
        return None
    try:
        with open(fd, "rb") as fh:
            return fh.read(size) if stat.S_ISREG(os.fstat(fd).st_mode) else None
    except OSError:
        return None


def short_int(digits: str) -> float:
    # Python turns digits into an int in quadratic time, so a megabyte of them would stall the hook. Longer reads as
    # infinite, which every reader already drops as not a finite number.
    return int(digits) if len(digits) <= 64 else math.inf


def load_dict(path: Path, limit: int | None = None) -> dict:
    """A JSON object file, or {} when it is missing, unreadable, malformed, nested too deeply or over FILE_MAX_BYTES
    (or the smaller `limit`)."""
    size = min(limit or FILE_MAX_BYTES, FILE_MAX_BYTES)
    raw = read_head(path, size + 1)
    if raw is None or len(raw) > size:
        return {}
    try:
        value = loads(raw, parse_int=short_int)
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


# Files earlier releases wrote and nothing reads now.
_RETIRED = frozenset({"upstream.json", "learned.json", "prompts.json", "mod.json"})
# A write's temp file lives for milliseconds, so one this old belongs to a hook that was killed.
_TMP_KEPT = 3600


def sweep() -> None:
    """Remove from the data folder, and from the launcher's bytecode, what nothing will read again."""
    _sweep_bytecode()
    try:
        with os.scandir(data_dir()) as entries:
            for entry in entries:
                try:
                    if (entry.name[:-6] if entry.name.endswith(".flock") else entry.name) in _RETIRED or (
                            entry.name.endswith(".tmp") and time.time() - entry.stat(follow_symlinks=False).st_mtime > _TMP_KEPT):
                        os.unlink(entry.path)
                except OSError:
                    pass
    except OSError:
        pass


_BYTECODE_SWEPT = 24 * 3600


def _sweep_bytecode() -> None:
    """Once a day, drop the bytecode the launcher kept for a source folder that is gone: an updated plugin's, a temp
    copy's."""
    kept = sys.pycache_prefix or ""
    # Only the launcher's own folder, which mirrors each source folder's full path. Another prefix is someone else's.
    if not kept.endswith(os.path.join(".cache", "model-router", "pycache")):
        return
    try:
        if time.time() - os.stat(kept).st_mtime < _BYTECODE_SWEPT:
            return
        os.utime(kept)
    except OSError:
        return
    folders = [kept]
    while folders:
        folder = folders.pop()
        try:
            with os.scandir(folder) as entries:
                found = list(entries)
        except OSError:
            continue
        if folder != kept and not os.path.isdir(os.sep + os.path.relpath(folder, kept)):
            for below, _, files in os.walk(folder, topdown=False):
                try:
                    for name in files:
                        if name.endswith(".pyc"):
                            os.unlink(os.path.join(below, name))
                    os.rmdir(below)
                except OSError:
                    pass
        # A folder that holds bytecode is a package whose source is still there, so nothing below it is looked at.
        elif not any(entry.name.endswith(".pyc") for entry in found):
            folders += [entry.path for entry in found if entry.is_dir(follow_symlinks=False)]


def write_atomic(path: Path, text: str, newline: str | None = None) -> None:
    # A unique temp name per process, then an atomic rename: a reader never sees a
    # half-written file.
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{time.monotonic_ns()}.tmp")
    try:
        with _private_file(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, newline) as fh:
            fh.write(text)
    except OSError:  # a full disk, and the sweep would leave the temp file there for an hour
        tmp.unlink(missing_ok=True)
        raise
    for _ in range(40):
        try:
            tmp.replace(path)
            return
        except PermissionError:  # Windows: another process has the file open this instant
            time.sleep(0.025)
    try:
        tmp.unlink()
    except OSError:
        pass
    raise OSError(f"could not replace {path.name}")


def _private_file(path: Path, flags: int, newline: str | None = None) -> Any:
    # Without O_BINARY a Windows descriptor translates newlines a second time, so each row would end in \r\r\n.
    fd = os.open(str(path), flags | getattr(os, "O_BINARY", 0), 0o600)
    return os.fdopen(fd, "a" if flags & os.O_APPEND else "w", encoding="utf-8", newline=newline)


# The session whose hook is running, written into the lock files it holds, so a wait can
# tell another session's lock from its own.
owner: str | None = None


class Busy(OSError):
    """Another process held the lock past LOCK_WAIT_SECONDS (and LOCK_RETRY_SECONDS more for a patient write), so the
    write was skipped."""


def lock_counts() -> dict:
    """Lock waits, waits on another session's lock and skipped writes, per file."""
    return _read_state(data_dir() / "locks.json")[0]


def _count(path: Path, *events: str) -> None:
    # Written without a lock, after the state lock is let go: two at once can lose a count,
    # never a state update.
    counts_path = path.with_name("locks.json")
    try:
        counts, status = _read_state(counts_path)
        if status not in ("ok", "corrupt"):  # counts that no longer parse start over: they are only figures
            return
        entry = counts.get(path.name)
        entry = entry if isinstance(entry, dict) else {}
        for event in events:
            entry[event] = int(stamp(entry.get(event))) + 1
        entry["at"] = now()
        counts[path.name] = entry
        write_atomic(counts_path, json.dumps({**counts, "schema": SCHEMA}, separators=(",", ":"), sort_keys=True))
    except (OSError, ValueError, TypeError):
        pass


@contextlib.contextmanager
def locked(path: Path, patient: bool = False) -> Iterator[None]:
    """Serialize read-modify-write cycles on one file across processes; a lock still held after LOCK_WAIT_SECONDS, or
    LOCK_RETRY_SECONDS after that when `patient`, raises Busy, so the caller skips its write and a hook never hangs a
    session."""
    # An OS lock on a file that stays on disk: the system frees it when its holder exits, and a waiter takes it on a later poll.
    lock = path.with_name(path.name + ".flock")
    deadline = time.monotonic() + LOCK_WAIT_SECONDS + (LOCK_RETRY_SECONDS if patient else 0)
    delay = 0.001
    events: list[str] = []
    holder = ""
    handle = os.open(str(lock), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        while True:
            try:
                _try_lock(handle)
                break
            except _HELD:
                pass
            except OSError:
                break  # this filesystem can't lock: a write without one beats no routing
            if "waits" not in events:
                events.append("waits")
            if owner and not holder:
                try:
                    # Byte 0 is the locked byte, which Windows won't let a waiter read.
                    with open(lock, "rb") as fh:
                        fh.seek(1)
                        holder = fh.read().decode("utf-8", "replace")  # empty until the holder writes its name
                except OSError:
                    pass
                if holder and holder != owner:
                    events.append("other_session")
            if time.monotonic() >= deadline:
                events[events.index("waits")] = "skipped"
                _count(path, *events)
                raise Busy(f"{lock.name} is held by another process")
            time.sleep(delay)
            delay = min(delay * 2, LOCK_POLL_MAX)
        with contextlib.suppress(OSError):
            os.ftruncate(handle, 0)  # a holder that was killed left its name
            if owner:
                os.write(handle, b" " + owner.encode("utf-8"))
        try:
            yield
        finally:
            with contextlib.suppress(OSError):
                os.ftruncate(handle, 0)
            with contextlib.suppress(OSError):
                _unlock(handle)
            if events:
                _count(path, *events)
    finally:
        os.close(handle)


if os.name == "nt":
    import msvcrt

    # The CRT's _locking sets EACCES (PermissionError) for a held range; a filesystem that can't lock fails otherwise.
    _HELD = PermissionError

    def _try_lock(handle: int) -> None:
        os.lseek(handle, 0, os.SEEK_SET)
        msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)

    def _unlock(handle: int) -> None:
        os.lseek(handle, 0, os.SEEK_SET)
        msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    # Anything else, such as ENOLCK on a mount without flock, means this filesystem can't lock, so `locked` writes without one.
    _HELD = BlockingIOError

    def _try_lock(handle: int) -> None:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(handle: int) -> None:
        fcntl.flock(handle, fcntl.LOCK_UN)


def _read_state(path: Path, durable: bool = True) -> tuple[dict, str]:
    """One state file without its version key, and how it read: ok, corrupt, newer (a shared file from a later release)
    or unreadable; a per-session file has no version to check."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return {}, "ok"
    except OSError:
        return {}, "unreadable"
    try:
        data = loads(raw)
    except ValueError:
        return {}, "corrupt"
    if not isinstance(data, dict):
        return {}, "corrupt"
    version = data.pop("schema", 0)
    if not durable:
        return data, "ok"
    if type(version) is not int or version < 0:
        return {}, "corrupt"
    return data, "newer" if version > SCHEMA else "ok"


def load_state_file(path: Path, durable: bool = True) -> dict:
    return _read_state(path, durable)[0]


def _set_aside(path: Path) -> bool:
    when = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    base = f"{path.name}.corrupt-{when}"
    # Two set-asides can share a stamp (Windows' clock ticks in about 15 ms), so a counter one
    # above the newest copy with this stamp keeps each one and still sorts it last. Never overwrite.
    taken = sorted(p.name for p in path.parent.glob(base + "*"))
    n = 0 if not taken else 1 if taken[-1] == base else int(taken[-1][len(base) + 1:]) + 1
    if n > 999:
        return False
    target = path.with_name(base + (f"-{n:03d}" if n else ""))
    try:
        os.replace(path, target)
    except OSError:
        return False
    # Stamps sort by time, so the oldest copies come first.
    for old in sorted(path.parent.glob(f"{path.name}.corrupt-*"))[:-KEEP_SET_ASIDE]:
        try:
            old.unlink()
        except OSError:
            pass
    return True


def set_aside() -> list[Path]:
    """State files that failed to parse and were moved out of the way."""
    return sorted(data_dir().glob("*.corrupt-*"))


def newer_files() -> list[Path]:
    """Shared files a later release wrote, which this one reads but never updates."""
    return [p for p in (data_dir() / name for name in DURABLE) if _read_state(p)[1] == "newer"]


def try_update(path: Path, change: Callable[[dict], Any], durable: bool = True,
               patient: bool = False) -> tuple[dict, str]:
    """Load one state file, let `change` edit it in place and save it under its lock (waiting longer when `patient`);
    returns the data and "saved", or why not: newer, unreadable, corrupt or busy (`change` then edited a copy)."""
    # A shared (`durable`) file keeps its version; one that fails to parse is moved aside first, and a newer or unmovable one is never written.
    # A per-session file that fails to parse is replaced.
    entered = False
    try:
        with locked(path, patient):
            entered = True
            data, status = _read_state(path, durable)
            writable = status == "ok" or (status == "corrupt" and (not durable or _set_aside(path)))
            change(data)
            if writable:
                saved = {**data, "schema": SCHEMA} if durable else data
                try:
                    write_atomic(path, json.dumps(saved, separators=(",", ":"), sort_keys=True))
                except OSError:  # a full disk or an I/O error: nothing was saved, and the hook still has its job
                    return data, "unreadable"
            return data, "saved" if writable else status
    except Busy:
        data = _read_state(path, durable)[0]
        change(data)
        return data, "busy"
    except OSError:
        if entered:
            raise
        data = _read_state(path, durable)[0]  # no lock file can be opened: no folder, or one that can't be written
        change(data)
        return data, "unreadable"


def state_path() -> Path:
    return data_dir() / "state.json"


def load_state() -> dict:
    return load_state_file(state_path())


def update_state(change: Callable[[dict], Any]) -> dict:
    return try_update(state_path(), change)[0]


def _keyed(name: str) -> Path:
    return data_dir() / f"{name}.json"


def load_entry(name: str, key: str | None) -> dict:
    entry = load_state_file(_keyed(name), durable=False).get(key) if key else None
    return entry if isinstance(entry, dict) else {}


def mutate_entry(name: str, key: str | None, change: Callable[[dict], Any], max_age: float | None = None,
                 patient: bool = False) -> str:
    """Edit one record of a keyed file in place under its lock, keeping the KEEP_ENTRIES newest records and, with
    `max_age`, dropping older ones; returns "saved" or why not (see try_update; "unkeyed" with no key)."""
    if not key:
        return "unkeyed"

    def apply(data: dict) -> None:
        entry = data.get(key)
        entry = entry if isinstance(entry, dict) else {}
        change(entry)
        entry["_at"] = now()
        data[key] = entry

        def written(k: str) -> float:
            return stamp(data[k].get("_at")) if isinstance(data[k], dict) else 0
        if max_age is not None:
            for old in [k for k in data if now() - written(k) > max_age]:
                del data[old]
        if len(data) > KEEP_ENTRIES:
            for old in sorted(data, key=written)[:len(data) - KEEP_ENTRIES]:
                del data[old]

    return try_update(_keyed(name), apply, durable=False, patient=patient)[1]


def save_entry(name: str, key: str | None, entry: dict) -> None:
    def replace(current: dict) -> None:
        current.clear()
        current.update(entry)
    mutate_entry(name, key, replace)


def drop_entry(name: str, key: str | None) -> None:
    if key:
        try_update(_keyed(name), lambda data: data.pop(key, None), durable=False)



def part_path(name: str, part: str) -> Path:
    """The file of one part of a state kept a file per part, such as per Claude Code process, so a hook reads only its own."""
    return data_dir() / f"{name}-{part}.json"


def _plain_part(part: object) -> bool:
    return isinstance(part, str) and part.isascii() and part.replace("-", "").isalnum()


def load_part(name: str, part: str | None) -> dict:
    return load_state_file(part_path(name, part), durable=False) if _plain_part(part) else {}


def update_part(name: str, part: str | None, change: Callable[[dict], Any], stale: Callable[[str, float], bool]) -> str:
    """Edit one part's file in place under its lock, then remove each other part `stale` names, given its part and write
    time, and all but the KEEP_ENTRIES newest; returns "saved" or why not (see try_update; "unkeyed" with no plain part)."""
    if not _plain_part(part):
        return "unkeyed"
    status = try_update(part_path(name, part), change, durable=False)[1]
    prefix = f"{name}-"
    found, locks = [], []
    try:
        with os.scandir(data_dir()) as entries:
            for entry in entries:
                if not entry.name.startswith(prefix) or entry.name.startswith(f"{prefix}{part}.json"):
                    continue
                with contextlib.suppress(OSError):
                    row = (entry.stat(follow_symlinks=False).st_mtime, entry.name[len(prefix):].split(".json")[0], entry.path)
                    if entry.name.endswith(".json"):
                        found.append(row)
                    elif entry.name.endswith(".json.flock"):
                        locks.append(row)
    except OSError:
        return status
    for n, (written, other, path) in enumerate(sorted(found, reverse=True)):
        # A live part past the cap keeps its lock file, which its own process may hold.
        if stale(other, written) or n >= KEEP_ENTRIES - 1:
            with contextlib.suppress(OSError):
                os.unlink(path)
    for written, other, path in locks:
        if stale(other, written):
            with contextlib.suppress(OSError):
                os.unlink(path)
    return status


def keep(records: dict, key: str, record: dict, kept: int | None = None) -> None:
    """Store a record stamped with the time, and drop the oldest past `kept` (KEPT_RECORDS)."""
    kept = KEPT_RECORDS if kept is None else kept
    records[key] = {**record, "at": now()}
    keys = [k for k, v in records.items() if isinstance(v, dict)]
    for old in sorted(keys, key=lambda k: stamp(records[k].get("at")))[:-kept]:
        del records[old]


def ledger_path() -> Path:
    return data_dir() / "ledger.jsonl"


def _older(line: str, cutoff: _dt.datetime) -> bool | None:
    """Whether a ledger line's row is older than `cutoff` (a time with no zone is UTC), or None when it has no readable
    time."""
    try:
        ts = _dt.datetime.fromisoformat(loads(line)["ts"])
        return (ts if ts.tzinfo else ts.replace(tzinfo=_dt.timezone.utc)) < cutoff
    except (KeyError, ValueError, TypeError):
        return None


def _replaced(lines: list[str]) -> list[str]:
    """`lines` without each running usage row a later one for the same agent replaces: each holds the agent's totals."""
    seen, kept = set(), []
    for line in reversed(lines):
        try:
            row = loads(line)
            agent = json.dumps([row["session"], row["agent_id"]]) if row["event"] == "usage" and row.get("running") else None
        except (KeyError, ValueError, TypeError, AttributeError):
            agent = None
        if agent is None or agent not in seen:
            kept.append(line)
        seen.add(agent)
    return kept[::-1]


def append_ledger(entry: dict) -> None:
    """Append one row, trimming rows older than LEDGER_MAX_DAYS about once a day and, past LEDGER_MAX_BYTES, the usage
    rows a later one replaces, then the older half if the rest still fills half the cap."""
    at = _dt.datetime.now(_dt.timezone.utc)
    entry = {"ts": at.isoformat(timespec="seconds"), **entry}
    cutoff = at - _dt.timedelta(days=LEDGER_MAX_DAYS)
    path = ledger_path()
    try:
        # The append takes the lock too: a row written between a trim's read and its
        # replace would land in the file the trim throws away.
        with locked(path):
            # A hook killed mid-append leaves a line with no end, which this row must not join.
            try:
                with path.open("rb") as raw:
                    raw.seek(-1, os.SEEK_END)
                    torn = raw.read(1) != b"\n"
            except OSError:  # missing or empty
                torn = False
            with _private_file(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND) as fh:
                fh.write("\n" * torn + json.dumps(entry) + "\n")
            # A bad byte reads as U+FFFD, so its line is one more that doesn't parse.
            with path.open(encoding="utf-8", errors="replace") as fh:
                oldest = next((found for found in map(lambda line: _older(line, cutoff - _dt.timedelta(days=1)), fh)
                               if found is not None), False)
            big = path.stat().st_size > LEDGER_MAX_BYTES
            if oldest or big:
                lines = [line for line in path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
                         if line.strip() and not _older(line, cutoff)]
                if big:
                    lines = _replaced(lines)
                    if sum(len(line.encode("utf-8")) for line in lines) > LEDGER_MAX_BYTES // 2:
                        lines = lines[len(lines) // 2:]
                write_atomic(path, "".join(lines))
    except OSError:
        pass
