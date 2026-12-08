"""What the Claude Code process that runs a hook was started with: its arguments, and the values of named variables in
the environment it launched with, which a settings file's `env` doesn't change. Reading is by name: the rest of the
environment is never kept, printed or logged."""
from __future__ import annotations

import sys
from typing import Iterable

_MAX_BLOCK = 1 << 20  # a process's environment block is read to here at most


def _pid(pid: object) -> str | None:
    return pid if isinstance(pid, str) and pid.isdecimal() and pid.isascii() else None


def _kern_procargs(pid: int) -> bytes | None:
    """macOS: the buffer sysctl KERN_PROCARGS2 gives for process `pid`: a count, the executable path and its padding, the
    arguments, then the environment."""
    import ctypes
    libc = ctypes.CDLL(None)
    libc.sysctl.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_uint, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t),
                            ctypes.c_void_p, ctypes.c_size_t]
    mib = (ctypes.c_int * 3)(1, 49, pid)  # CTL_KERN, KERN_PROCARGS2
    size = ctypes.c_size_t(0)
    if libc.sysctl(mib, 3, None, ctypes.byref(size), None, 0) != 0 or size.value < 4:
        return None
    buf = ctypes.create_string_buffer(size.value)
    if libc.sysctl(mib, 3, buf, ctypes.byref(size), None, 0) != 0:
        return None
    return buf.raw[:size.value]


def _darwin(pid: int) -> tuple[list[bytes], list[bytes]] | None:
    """The arguments and the environment entries of process `pid` on macOS."""
    raw = _kern_procargs(pid)
    if raw is None or len(raw) < 4:
        return None
    count, rest = int.from_bytes(raw[:4], sys.byteorder), raw[4:].split(b"\0")[1:]
    while rest and rest[0] == b"":
        rest.pop(0)
    after = rest[count:]
    return rest[:count], after[:after.index(b"")] if b"" in after else after


def _linux(pid: str, name: str) -> list[bytes]:
    with open(f"/proc/{pid}/{name}", "rb") as fh:
        return fh.read(_MAX_BLOCK).split(b"\0")


def argv(pid: object) -> list[str] | None:
    """The arguments of process `pid`, each one whole, or None where they can't be read, as on Windows."""
    found = _pid(pid)
    if not found:
        return None
    try:
        if sys.platform.startswith("linux"):
            return [arg.decode("utf-8", "replace") for arg in _linux(found, "cmdline")[:-1]]
        if sys.platform == "darwin":
            read = _darwin(int(found))
            return [arg.decode("utf-8", "replace") for arg in read[0]] if read else None
    except (OSError, ValueError, AttributeError, ImportError):
        pass
    return None


def _environment(pid: str) -> list[bytes]:
    """The `NAME=value` entries of process `pid`'s launch environment; empty where they can't be read."""
    try:
        if sys.platform.startswith("linux"):
            return _linux(pid, "environ")
        if sys.platform == "darwin":
            read = _darwin(int(pid))
            return read[1] if read else []
    except (OSError, ValueError, AttributeError, ImportError):
        pass
    return []


def environ(pid: object, names: Iterable[str]) -> dict[str, str]:
    """The values `names` had in the environment process `pid` started with, for the names set there and no others. Empty
    where it can't be read (Windows, another user's process)."""
    wanted, found = set(names), _pid(pid)
    if not wanted or not found:
        return {}
    values = {}
    for entry in _environment(found):
        name, sep, value = entry.partition(b"=")
        key = name.decode("utf-8", "replace")
        if sep and key in wanted:
            values[key] = value.decode("utf-8", "replace")
    return values
