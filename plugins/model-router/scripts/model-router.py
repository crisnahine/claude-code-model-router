#!/usr/bin/env python3
"""Entry point for the Model Router plugin's hooks and skills. See modelrouter/cli.py."""
import sys

# Too old: exit 87 before reading stdin so model-router.sh tries the next interpreter.
# Python compiles the whole file first, so keep it to syntax every version parses (no f-strings, annotations or walrus).
if sys.version_info < (3, 9):
    sys.exit(87)


def private_cache(home, uid):
    """A bytecode folder under `home` that only this user can write, made if it is missing, else None."""
    import os
    import stat
    parent = os.path.join(home, ".cache", "model-router")
    cache = os.path.join(parent, "pycache")
    try:
        os.makedirs(cache, mode=0o700, exist_ok=True)
        for folder in (parent, cache):
            found = os.lstat(folder)
            if not stat.S_ISDIR(found.st_mode) or found.st_uid != uid:
                return None
            if found.st_mode & 0o077:
                os.chmod(folder, 0o700)
    except OSError:
        return None
    return cache


def failed():
    """Exits 86 for a typed skill, which the launcher blocks under a limit, where the runtime failed before its own
    check could answer; 1 for anything else. Names only the error's type and place, as the handler's guard does."""
    import io
    import os
    import traceback
    kind, _, trace = sys.exc_info()
    code = 86 if sys.argv[1:2] == ["user-prompt"] and typed_skill(hook_bytes()) else 1
    where = traceback.extract_tb(trace)[-1] if trace else None
    place = "%s:%s" % (os.path.basename(where.filename), where.lineno) if where else "start"
    try:
        sys.stderr.write("model-router %s: %s at %s; this hook gave no answer\n" % (" ".join(sys.argv[1:2]), kind.__name__, place))
        sys.stderr.flush()
    except Exception:
        sys.stderr = io.StringIO()  # else Python's exit flushes the failed write again and exits 120
    sys.exit(code)


def hook_bytes():
    """The hook's input: what the runtime already read from stdin, else stdin itself."""
    kept = getattr(sys.modules.get("modelrouter.cli"), "hook_bytes", b"")
    try:
        return kept or sys.stdin.buffer.read()
    except Exception:
        return kept


def typed_skill(raw):
    """Whether raw hook input is a command the user typed that may be a skill."""
    import json
    try:
        return typed_command(json.loads(raw))
    except Exception:
        return False


def typed_command(given):
    """As `skills.typed_command` reads it, with its FORKS."""
    if not isinstance(given, dict):
        return False
    name, source = given.get("command_name"), given.get("command_source")
    return given.get("hook_event_name") == "UserPromptExpansion" and given.get("expansion_type") == "slash_command" \
        and isinstance(name, str) and (source not in ("builtin", "bundled") or source == "bundled" and name.strip() in FORKS)


FORKS = ("code-review",)


def cache_bytecode():
    """Points Python at a private bytecode folder, since Apple's 3.9 writes none under -I and ships none for its library."""
    if not sys.dont_write_bytecode:
        return
    try:
        import os
        import pwd
        # From the password database, never from HOME.
        cache = private_cache(pwd.getpwuid(os.getuid()).pw_dir, os.getuid())
    except (ImportError, KeyError, OSError):
        return
    if cache:
        sys.pycache_prefix, sys.dont_write_bytecode = cache, False


if __name__ == "__main__":
    import gc
    import os
    # A hook ends in well under a second, so an early pass over what its imports made frees nothing and costs time.
    gc.set_threshold(100000)
    cache_bytecode()
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from modelrouter.cli import main
        code = main()
    except SystemExit:
        raise
    except BaseException:
        failed()
    # Python's own shutdown only frees what the end of the process frees anyway. A failed write is left to it.
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except Exception:
        sys.exit(code)
    os._exit(code)
