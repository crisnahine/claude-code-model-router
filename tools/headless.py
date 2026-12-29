"""What the live tools share to start a Claude Code session: a home that is thrown away, its environment, and an end that takes
the whole process tree with it."""
from __future__ import annotations

import contextlib
import os
import platform
import shutil
import signal
import subprocess
import tempfile
import threading

VERSION_TIMEOUT = 30  # seconds for one `claude --version`
ENDS = [getattr(signal, name) for name in ("SIGTERM", "SIGHUP") if hasattr(signal, name)]  # Windows has no SIGHUP


def session_env(home: str, config: str, given: dict) -> dict:
    """This process's environment with no setting of Claude Code's, Anthropic's, AWS's or an eval's, a fake home, and `given` added."""
    # A login or a key of the person's own must never reach the session, and none of their settings may steer it.
    env = {name: value for name, value in os.environ.items() if not name.upper().startswith(("ANTHROPIC_", "AWS_", "CLAUDE", "DISABLE_", "EVAL_"))}
    env.update(given, HOME=home, USERPROFILE=home, CLAUDE_CONFIG_DIR=config, CLAUDE_CODE_TMPDIR=home,
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_TELEMETRY="1", DISABLE_AUTOUPDATER="1",
               CLAUDE_CODE_DISABLE_CLAUDE_MDS="1", CLAUDE_CODE_DISABLE_AUTO_MEMORY="1")
    if "//127.0.0.1" in given.get("ANTHROPIC_BASE_URL", ""):
        env.update(NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")  # else the person's proxy gets its requests
    return env


@contextlib.contextmanager
def throwaway(given: dict):
    """A home that is gone afterwards, a project in it, and the environment of a session there with `given` added."""
    # A runner's temp folder has an 8.3 short name (RUNNER~1), and Claude Code denies a shell that writes under one.
    home = os.path.realpath(tempfile.mkdtemp())
    try:
        work = os.path.join(home, "work")
        subprocess.run(["git", "init", "-q", work], check=True)  # what a shell changed is read from Git
        yield home, work, session_env(home, os.path.join(home, "config"), given)
    finally:
        shutil.rmtree(home, ignore_errors=True)


def versions(claude: str) -> str:
    """The system, the Python and the Claude Code a tool runs on, for the head of its output."""
    said = run_limited([claude, "--version"], VERSION_TIMEOUT)[0].stdout.strip()
    return f"{platform.system()} {platform.release()}, Python {platform.python_version()}, Claude Code {said or 'unknown'}"


def _text(value) -> str:
    """What a timed-out run left on a pipe; subprocess may hand it back as bytes."""
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else value or ""


def kill_tree(proc, windows: bool) -> None:
    """Ends the process and everything it started. On Windows the child is cmd.exe running the .cmd shim. Elsewhere Claude Code gets five
    seconds to end its shell commands itself, since each runs in a group of its own."""
    try:
        if windows:
            if subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=10).returncode:
                proc.kill()
        else:
            try:
                os.killpg(proc.pid, signal.SIGTERM)  # the child leads its own session
                with contextlib.suppress(subprocess.TimeoutExpired):
                    proc.wait(timeout=5)
            finally:
                end_group(proc)
    except (OSError, subprocess.SubprocessError):
        proc.kill()


def end_group(proc) -> None:
    """Ends what is left of the child's own process group. A shell command that Claude Code started and left running has another."""
    with contextlib.suppress(OSError):  # an empty group, or one not ours to signal
        os.killpg(proc.pid, getattr(signal, "SIGKILL", signal.SIGTERM))


@contextlib.contextmanager
def held():
    """Keeps a SIGINT, SIGTERM or SIGHUP until the block ends, and hands it to its own handler then."""
    if threading.current_thread() is not threading.main_thread():  # handlers run in the main thread only, and only it can set one
        yield
        return
    noted = []
    had = {one: signal.signal(one, lambda signum, frame: noted.append(signum))
           for one in (signal.SIGINT, *ENDS) if callable(signal.getsignal(one))}
    try:
        yield
    finally:
        for one, before in had.items():
            signal.signal(one, before)
        if noted:
            had[noted[0]](noted[0], None)


@contextlib.contextmanager
def running(argv: list[str], windows: bool = os.name == "nt", **kwargs):
    """A process for the length of the block. With the block ends what is left in its process group."""
    proc = None
    try:
        with held():  # one inside Popen would leave a child that nothing here can end
            proc = subprocess.Popen(argv, start_new_session=not windows, **kwargs)
        yield proc
        if proc.poll() is None:
            kill_tree(proc, windows)
            with contextlib.suppress(subprocess.TimeoutExpired):
                proc.wait(timeout=10)
        elif not windows:  # taskkill finds nothing once the child has exited
            end_group(proc)
    except BaseException:
        if proc is not None:
            with contextlib.suppress(Exception):  # a failed kill must not replace the exception being raised
                kill_tree(proc, windows)  # an interrupt must not leave the session running after the caller deletes its home
            with contextlib.suppress(Exception):
                proc.wait(timeout=10)  # Windows can't remove the home while the child still holds files in it
        raise
    finally:
        # On Windows communicate reads stdout and stderr on threads; closing a pipe one still reads waits for that read.
        for pipe in () if proc is None else (proc.stdin,) if windows else (proc.stdin, proc.stdout, proc.stderr):
            if pipe is not None:
                with contextlib.suppress(Exception):
                    pipe.close()


def run_limited(argv: list[str], timeout: int, input: str | None = None, windows: bool = os.name == "nt", **kwargs):
    """subprocess.run with a limit that ends the whole process tree, returning the result and whether it timed out; a tree that still holds the pipes 10 s after the kill costs the rest of the output."""
    with running(argv, windows, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                 encoding="utf-8", errors="replace", **kwargs) as proc:
        try:
            out, err = proc.communicate(input, timeout=timeout)
            return subprocess.CompletedProcess(argv, proc.returncode, out, err), False
        except subprocess.TimeoutExpired:
            kill_tree(proc, windows)
        try:
            out, err = proc.communicate(timeout=10)
        except subprocess.TimeoutExpired as exc:
            out, err = _text(exc.stdout), _text(exc.stderr)
        return subprocess.CompletedProcess(argv, -1, out, err), True


def _exit(signum, frame) -> None:
    for one in ENDS:  # a second signal must not cut short the cleanup the first one started
        signal.signal(one, signal.SIG_IGN)
    raise SystemExit(128 + signum)


@contextlib.contextmanager
def sigterm_exits(windows: bool = os.name == "nt"):
    """While inside, SIGTERM and the SIGHUP of a closed terminal raise SystemExit, so `run_limited` ends the session's tree and `finally` blocks run."""
    if windows:  # Windows ends a process without running a SIGTERM handler
        yield
        return
    # A tool started by nohup ignores SIGHUP, and goes on doing so.
    had = {one: signal.signal(one, _exit) for one in ENDS if one == signal.SIGTERM or signal.getsignal(one) != signal.SIG_IGN}
    try:
        yield
    finally:
        for one, before in had.items():
            signal.signal(one, signal.SIG_DFL if before is None else before)  # None: not set from Python
