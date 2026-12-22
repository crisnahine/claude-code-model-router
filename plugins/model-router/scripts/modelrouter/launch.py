"""What the Claude Code process that runs a hook was started with: its arguments, and the values of named variables in
the environment it launched with, which a settings file's `env` doesn't change. Reading is by name: the rest of the
environment is never kept, printed or logged."""
from __future__ import annotations

import json
import os
import re
import sys
from typing import Iterable

_MAX_BLOCK = 1 << 20  # a process's environment block is read to here at most


def _pid(pid: object) -> str | None:
    return pid if isinstance(pid, str) and pid.isdecimal() and pid.isascii() else None


# AI_AGENT on 2.1.351 to 2.1.354, such as claude-code_2-1-354_harness, and the executable of a native install.
_AI_AGENT = re.compile(r"claude-code_(\d+)-(\d+)-(\d+)(?!\d)")
_NATIVE = re.compile(r"/claude/versions/(?:bundles/)?(\d+)\.(\d+)\.(\d+)(?=[@/ ]|$)")


def claude_code(path: bool = False) -> tuple[int, ...]:
    """The version of the Claude Code this hook runs in, or () where nothing names it: the AI_AGENT it gives each process
    it starts, else, with `path`, that of its executable, for where another tool set that first. On macOS the path costs
    an import of ctypes."""
    found = _AI_AGENT.match(os.environ.get("AI_AGENT", ""))
    if not found and path:
        found = _NATIVE.search(_executable(os.environ.get("CLAUDE_PID")))
    return tuple(map(int, found.groups())) if found else ()


def _executable(pid: object) -> str:
    """The path of the file process `pid` runs, or "" where it can't be read, as on Windows."""
    found = _pid(pid)
    try:
        if found and sys.platform.startswith("linux"):
            return os.readlink(f"/proc/{found}/exe")
        if found and sys.platform == "darwin":
            import ctypes
            buf = ctypes.create_string_buffer(4096)  # PROC_PIDPATHINFO_MAXSIZE
            ctypes.CDLL(None).proc_pidpath(int(found), buf, 4096)
            return buf.value.decode("utf-8", "replace")
    except (OSError, ValueError, AttributeError, ImportError):
        pass
    return ""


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
    """The arguments of process `pid`, each one whole, or None where they can't be read for sure."""
    found = _pid(pid)
    if not found:
        return None
    try:
        if sys.platform.startswith("linux"):
            args = [arg.decode("utf-8", "replace") for arg in _linux(found, "cmdline")[:-1]]
        elif sys.platform == "darwin":
            read = _darwin(int(found))
            args = [arg.decode("utf-8", "replace") for arg in read[0]] if read else None
        elif sys.platform == "win32":
            args = _windows_args(int(found))
        else:
            return None
    except (OSError, ValueError, AttributeError, ImportError):
        return None
    return _from_env(found, args) if args and args[1:2] == ["--args-from-env"] else args


def crt_split(line: str) -> list[str]:
    """A Windows command line split as the Microsoft C runtime from 2008 on splits it. The first argument ends at a space
    or tab outside quotes, and its quotes are dropped. In the rest, 2n backslashes and a quote give n backslashes and
    open or close a quote, and 2n+1 give n and a plain quote. Inside quotes, two quotes give one and stay inside, and a
    line that ends inside quotes ends the last argument."""
    i, n, first, quoted = 0, len(line), [], False
    while i < n and (quoted or line[i] not in " \t"):
        if line[i] == '"':
            quoted = not quoted
        else:
            first.append(line[i])
        i += 1
    args = ["".join(first)]
    while True:
        while i < n and line[i] in " \t":
            i += 1
        if i >= n:
            return args
        arg, quoted = [], False
        while i < n:
            slashes = 0
            while i < n and line[i] == "\\":
                slashes, i = slashes + 1, i + 1
            if i < n and line[i] == '"':
                arg.append("\\" * (slashes // 2))
                if slashes % 2 or quoted and line[i + 1:i + 2] == '"':
                    arg.append('"')
                    i += 1 if slashes % 2 else 2
                else:
                    quoted, i = not quoted, i + 1
                continue
            arg.append("\\" * slashes)
            if i >= n or not quoted and line[i] in " \t":
                break
            arg.append(line[i])
            i += 1
        args.append("".join(arg))


def _ntdll():
    import ctypes
    return ctypes.WinDLL("ntdll")


def _shell32():
    import ctypes
    return ctypes.WinDLL("shell32", use_last_error=True)


def _declare(kernel32, ntdll) -> None:
    import ctypes
    void = ctypes.c_void_p
    kernel32.OpenProcess.argtypes, kernel32.OpenProcess.restype = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32], void
    kernel32.CloseHandle.argtypes = [void]
    ntdll.NtQueryInformationProcess.argtypes = [void, ctypes.c_int, void, ctypes.c_ulong, void]
    ntdll.NtQueryInformationProcess.restype = ctypes.c_long


_QUERY, _COMMAND_LINE = 0x1000, 60  # PROCESS_QUERY_LIMITED_INFORMATION, and the NtQueryInformationProcess class


def _windows_line(pid: int) -> str | None:
    """Process `pid`'s command line on Windows, from NtQueryInformationProcess, which gives a UNICODE_STRING and the
    text after it in the buffer it fills."""
    import ctypes

    class Text(ctypes.Structure):
        _fields_ = [("Length", ctypes.c_ushort), ("MaximumLength", ctypes.c_ushort), ("Buffer", ctypes.c_void_p)]

    kernel32, ntdll = _kernel32(), _ntdll()
    _declare(kernel32, ntdll)
    handle = kernel32.OpenProcess(_QUERY, False, pid)
    if not handle:
        return None
    head, size = ctypes.sizeof(Text), (ctypes.c_ulong * 1)()
    try:
        ntdll.NtQueryInformationProcess(handle, _COMMAND_LINE, None, 0, size)
        if not head <= size[0] <= head + 0x10000:
            return None
        buf = ctypes.create_string_buffer(size[0])
        if ntdll.NtQueryInformationProcess(handle, _COMMAND_LINE, buf, size[0], size) != 0:
            return None
    finally:
        kernel32.CloseHandle(handle)
    text = Text.from_buffer(buf)
    at = (text.Buffer or 0) - ctypes.addressof(buf)
    if text.Length % 2 or at < head or at + text.Length > len(buf):
        return None
    try:
        return buf.raw[at:at + text.Length].decode("utf-16-le")
    except UnicodeDecodeError:  # a lone surrogate, which no split here reads the same as Claude Code's runtime
        return None


def _windows_split(line: str) -> list[str] | None:
    """shell32's CommandLineToArgvW on `line`."""
    import ctypes
    shell32, kernel32 = _shell32(), _kernel32()
    shell32.CommandLineToArgvW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p]
    shell32.CommandLineToArgvW.restype = ctypes.POINTER(ctypes.c_wchar_p)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    count = (ctypes.c_int * 1)()
    listed = shell32.CommandLineToArgvW(line, count)
    if not listed:
        return None
    try:
        return [listed[i] or "" for i in range(count[0])]
    finally:
        kernel32.LocalFree(listed)


def _windows_args(pid: int) -> list[str] | None:
    """Process `pid`'s arguments on Windows, where the two splits of its command line agree; else None, since Claude
    Code's runtime may read a line they differ on either way."""
    line = _windows_line(pid) if 0 < pid < 1 << 32 else None
    if line is None:
        return None
    args = crt_split(line)
    return args if _windows_split(line) == args else None


def _from_env(pid: str, args: list[str]) -> list[str]:
    """Claude Code puts the JSON list in CLAUDE_CODE_ARGS_FROM_ENV in place of a first argument `--args-from-env`; left as
    it is where that can't be read, which reads as unsure."""
    try:
        listed = json.loads(environ(pid, ["CLAUDE_CODE_ARGS_FROM_ENV"]).get("CLAUDE_CODE_ARGS_FROM_ENV", ""))
    except (ValueError, RecursionError):
        return args
    if not isinstance(listed, list) or not all(isinstance(arg, str) for arg in listed):
        return args
    return [args[0], *listed, *args[2:]]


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
    where it can't be read: on Windows, whose environment block Claude Code rewrites with the settings' `env` (measured
    on 2.1.351 and 2.1.352), and for another user's process."""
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


def _kernel32():
    import ctypes
    return ctypes.WinDLL("kernel32", use_last_error=True)


def _windows_started(pid: int) -> float | None:
    """When process `pid` started on Windows: its creation time from GetProcessTimes."""
    import ctypes

    class FileTime(ctypes.Structure):
        _fields_ = [("dwLowDateTime", ctypes.c_uint32), ("dwHighDateTime", ctypes.c_uint32)]

    kernel32 = _kernel32()
    kernel32.OpenProcess.argtypes, kernel32.OpenProcess.restype = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32], ctypes.c_void_p
    kernel32.GetProcessTimes.argtypes = [ctypes.c_void_p, *[ctypes.POINTER(FileTime)] * 4]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        times = [FileTime() for _ in range(4)]
        if not kernel32.GetProcessTimes(handle, *map(ctypes.pointer, times)):
            return None
    finally:
        kernel32.CloseHandle(handle)
    created = times[0].dwHighDateTime << 32 | times[0].dwLowDateTime
    # A FILETIME counts 100 ns from 1601.
    return (created - 116_444_736_000_000_000) / 1e7 if created > 116_444_736_000_000_000 else None


def started(pid: object) -> float | None:
    """When process `pid` started, in seconds since the epoch, or None where that can't be read. On Linux it can read a
    few hundredths of a second late, never early."""
    from . import config
    return config._kept(("started", pid), lambda: _started(pid)) if isinstance(pid, str) else _started(pid)


def _started(pid: object) -> float | None:
    found = _pid(pid)
    if not found:
        return None
    try:
        if sys.platform == "win32":
            return _windows_started(int(found))
        if sys.platform.startswith("linux"):
            import time
            with open(f"/proc/{found}/stat", "rb") as fh:
                ticks = int(fh.read(4096).rsplit(b")", 1)[1].split()[19])
            with open("/proc/uptime", "rb") as fh:
                up = float(fh.read(64).split()[0])
            return _first_read(found, ticks, time.time() - up + (ticks + 1) / os.sysconf("SC_CLK_TCK"))
        if sys.platform == "darwin":
            import ctypes
            import struct
            libc = ctypes.CDLL(None)
            libc.sysctl.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_uint, ctypes.c_void_p,
                                    ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p, ctypes.c_size_t]
            mib = (ctypes.c_int * 4)(1, 14, 1, int(found))  # CTL_KERN, KERN_PROC, KERN_PROC_PID
            size = ctypes.c_size_t(648)
            buf = ctypes.create_string_buffer(size.value)
            if libc.sysctl(mib, 4, buf, ctypes.byref(size), None, 0) != 0 or size.value < 16:
                return None
            seconds, micros = struct.unpack_from("=qi", buf.raw, 0)  # kinfo_proc opens with p_starttime
            return seconds + micros / 1e6 if seconds > 0 else None
    except (OSError, ValueError, IndexError, AttributeError, ImportError):
        pass
    return None


BOOT = "/proc/sys/kernel/random/boot_id"
STARTS = "process-starts"


def _first_read(pid: str, ticks: int, now: float) -> float:
    """The start a hook of process `pid` first read, else `now`: a step of the wall clock, as when a virtual machine
    wakes, moves every later reading."""
    from . import store
    try:
        with open(BOOT, "rb") as fh:
            boot = fh.read(64).decode("ascii", "replace").strip()
    except OSError:
        boot = ""
    born = [boot, ticks]

    def kept(data: dict) -> float | None:
        entry = data.get(pid)
        at = entry.get("at") if isinstance(entry, dict) and entry.get("born") == born else None
        return at if store.is_number(at) else None

    def change(data: dict) -> None:
        for key in [k for k in data if not (_pid(k) and os.path.exists(f"/proc/{k}"))]:
            del data[key]
        if kept(data) is None:
            data[pid] = {"born": born, "at": now}
    path = store.data_dir() / f"{STARTS}.json"
    at = kept(store.load_state_file(path, durable=False))
    if at is None and pid == os.environ.get("CLAUDE_PID"):
        try:
            at = kept(store.try_update(path, change, durable=False)[0])
        except OSError:
            pass
    return now if at is None else at


# How much earlier than `started` a change made after the start can look: Linux counts a start in ticks and reads it up
# to 0.02 s late (measured), and a Windows file time can trail by a clock tick.
_START_SLACK = 0.03 if sys.platform.startswith("linux") else 0.02 if sys.platform == "win32" else 0.0


# A modified time this far past the status time was set, not made: one read in whole seconds runs up to 2.03 s past it.
AHEAD_NS = 3 * 10**9


def change_times(info: os.stat_result, status: bool = os.name != "nt") -> tuple[int, ...]:
    """A file's times that can tell when it last changed, in nanoseconds. With `status`, off Windows, where setting a time
    moves the status time, a modified time ahead of that was set, as an unzip or `rsync -a` does, and tells nothing."""
    written, changed = info.st_mtime_ns, info.st_ctime_ns
    return (changed,) if status and 0 < changed < written - AHEAD_NS else (written, changed)


def changed_by(info: os.stat_result, status: bool = os.name != "nt") -> float:
    """The latest time the last change to a file could have been, by `change_times`, on the clock `started` reads: a time
    in whole seconds can be up to a second early, or two where it is even, as on FAT, and one in hundredths a hundredth."""
    return max(ns / 1e9 + _coarse(ns) for ns in change_times(info, status)) + _START_SLACK


def _coarse(ns: int) -> float:
    return 2.0 if ns % 2_000_000_000 == 0 else 1.0 if ns % 1_000_000_000 == 0 else 0.01 if ns % 10_000_000 == 0 else 0.0


# Claude Code's options on 2.1.350 and 2.1.351, hidden ones included, by what each takes, as measured: a command line
# refuses to start on any other, though a `--bg` worker's own arguments are others. Its parser gives a value option the
# next argument whatever it holds, a list option that one and those after it up to the next that starts with "-", and an
# optional one the next unless that starts with "-"; the last of a repeated option wins.
_FLAG, _VALUE, _LIST, _OPTIONAL = "flag", "value", "list", "optional"
_TAKES = {
    **dict.fromkeys((
        "--agents-view-if-allowed", "--allow-account-switch", "--allow-dangerously-skip-permissions",
        "--allow-other-models", "--await-claim", "--await-initialize", "--ax-screen-reader", "--background",
        "--bare", "--bg", "--brief", "--chrome", "--continue", "--dangerously-skip-permissions",
        "--debug-to-stderr", "--deep-link-origin", "--desktop", "--disable-slash-commands",
        "--enable-auth-status", "--enable-auto-mode", "--exclude-dynamic-system-prompt-sections",
        "--fork-session", "--forward-subagent-text", "--help", "--hold-repository-while-parked",
        "--host-auth-is-org-sign-in", "--host-keeps-route", "--ide", "--ignore-persisted-trust",
        "--include-hook-events", "--include-partial-messages", "--include-unsupported-models", "--init",
        "--init-only", "--maintenance", "--managed-settings-in-initialize", "--no-chrome",
        "--no-session-persistence", "--plan-mode-required", "--print", "--replay-user-messages",
        "--reply-on-resume", "--restricted", "--safe-mode", "--self-hosted-runner-wizard", "--session-mirror",
        "--stand-in-rules-from-checkout", "--strict-mcp-config", "--tmux", "--verbose", "--version"), _FLAG),
    **dict.fromkeys((
        "--advisor", "--agent", "--agent-color", "--agent-id", "--agent-name", "--agent-type", "--agents",
        "--append-subagent-system-prompt", "--append-subagent-system-prompt-file", "--append-system-prompt",
        "--append-system-prompt-file", "--attach-serve", "--autocompact", "--client-data-url",
        "--correlation-id", "--debug-file", "--deep-link-cwd-b64", "--deep-link-last-fetch", "--deep-link-repo",
        "--effort", "--environment", "--fallback-model", "--fast-mode", "--forward-home-settings",
        "--handle-uri", "--inherit-permission-mode", "--initialize-fields", "--input-format",
        "--instruction-dirs", "--json-schema", "--launch-model-request", "--lead-shell-folder", "--lead-verify-key",
        "--managed-settings", "--max-budget-usd", "--max-thinking-tokens", "--max-turns",
        "--messaging-socket-path", "--metadata", "--model", "--name", "--on-branch", "--output-format",
        "--parent-session-id", "--permission-mode", "--permission-prompt-tool", "--permission-prompts",
        "--plan-mode-instructions", "--plugin-dir", "--plugin-dir-no-mcp", "--plugin-url", "--pool",
        "--prefill", "--prefill-b64", "--proactivity", "--project-config-root", "--ref",
        "--remote-control-session-name-prefix", "--resume-drops-turn", "--resume-session-at", "--rewind-files",
        "--runner-declares", "--sdk-url", "--session-began-as-copy", "--session-id", "--setting-sources",
        "--settings", "--system-prompt", "--system-prompt-file", "--system-prompt-snapshot", "--task-budget",
        "--team-name", "--teammate-mode", "--thinking", "--thinking-display", "--tree-ready-file",
        "--watch-artifact", "--watch-artifact-no-autoreact", "--workload"), _VALUE),
    **dict.fromkeys((
        "--add-dir", "--allowed-tools", "--allowedTools", "--betas", "--channels", "--checkout-stand-in",
        "--dangerously-load-development-channels", "--disallowed-tools", "--disallowedTools", "--file",
        "--mcp-config", "--tools"), _LIST),
    **dict.fromkeys((
        "--cloud", "--debug", "--from-pr", "--prompt-suggestions", "--rc", "--remote", "--remote-control",
        "--resume", "--teleport", "--worktree"), _OPTIONAL),
}
_SPELLED = {"-c": "--continue", "-d": "--debug", "-h": "--help", "-n": "--name", "-p": "--print", "-r": "--resume",
            "-v": "--version", "-w": "--worktree"}


def _dashed(arg: str) -> bool:
    return len(arg) > 1 and arg.startswith("-")


def options(argv: list[str] | None) -> tuple[list[tuple[str, str | None]], bool]:
    """The options of a Claude Code command line as its parser reads them, each by its long name with its value, in
    order; and whether the reading is sure: an option this table doesn't know, as a `--bg` worker's are, or an argument
    Claude Code would refuse to start on makes it unsure, as does a line that can't be read."""
    if not argv:
        return [], False
    found: list[tuple[str, str | None]] = []
    args, sure, listing, i = list(argv[1:]), True, None, 0
    while i < len(args):
        arg = args[i]
        i += 1
        if arg == "--":
            break
        if listing and not _dashed(arg):
            found.append((listing, arg))
            continue
        listing = None
        if not _dashed(arg):
            continue
        if arg.startswith("--"):
            name, eq, attached = arg.partition("=")
            takes = _TAKES.get(name)
            if takes is None or eq and takes == _FLAG:
                sure = False
                continue
            if eq:
                found.append((name, attached))
                continue
        else:
            name = _SPELLED.get(arg[:2], "")
            takes = _TAKES.get(name)
            if takes is None:
                sure = False
                continue
            if len(arg) > 2:
                if takes == _FLAG:  # a cluster of short flags: the rest is read again as one
                    found.append((name, None))
                    args.insert(i, "-" + arg[2:])
                else:
                    found.append((name, arg[2:]))
                continue
        if takes == _FLAG:
            found.append((name, None))
        elif takes == _OPTIONAL:
            taken = i < len(args) and not _dashed(args[i])
            found.append((name, args[i] if taken else None))
            i += taken
        elif i < len(args):
            found.append((name, args[i]))
            i += 1
            listing = name if takes == _LIST else None
        else:
            sure = False
    return found, sure


def mentions(argv: list[str] | None, name: str) -> list[str]:
    """Every value some reading of `argv` could give option `name`, for a line that can't be read for sure: the argument
    after each `name`, `--` or not, the rest of each `name=`, and for a list option the arguments after those up to the
    next that starts with "-"."""
    found: list[str] = []
    args = argv[1:] if argv else []
    for i, arg in enumerate(args):
        if arg.startswith(name + "="):
            found.append(arg[len(name) + 1:])
        elif arg == name:
            found += args[i + 1:i + 2]
            if _TAKES.get(name) == _LIST:
                for more in args[i + 2:]:
                    if _dashed(more):
                        break
                    found.append(more)
    return found


# Options that run the session in another folder than the one it started in, as `--worktree` and `--project-config-root`
# do, or that may: Claude Code reads a relative argument from the folder it started in all the same.
MOVING = frozenset(("--worktree", "--project-config-root", "--checkout-stand-in", "--deep-link-repo", "--teleport"))


def moved(found: list[tuple[str, str | None]]) -> bool:
    """Whether the session may run in another folder than the one it started in, so CLAUDE_PROJECT_DIR may not be the
    folder Claude Code read a relative argument from."""
    return any(option in MOVING for option, _ in found)


def last(found: list[tuple[str, str | None]], name: str) -> str | None:
    """The value of the last `name` in `found`, which is what Claude Code takes."""
    return next((value for option, value in reversed(found) if option == name), None)
