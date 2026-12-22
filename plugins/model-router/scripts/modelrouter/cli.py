"""Command line: hook commands read hook JSON on stdin; policy, models, explain and usage serve skills and scripts."""
from __future__ import annotations

import io
import json
import os
import re
import sys
import types

from . import agents, health, hooks, settings, store


# Hook fields the handlers use as text: as file keys, paths, or things to match against.
_TEXT_FIELDS = ("session_id", "cwd", "transcript_path", "prompt", "agent_id", "agent_type",
                "model", "to_model", "error")
_FREE_TEXT = ("prompt", "error")
_SESSION_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")


def _well_formed(hook_input: object) -> dict:
    """Hook input with anything of the wrong type dropped, so a handler sees a field as text or not at all. A field
    that can't be written as UTF-8, or that holds a NUL (outside free text), is dropped too."""
    if not isinstance(hook_input, dict):
        return {}
    return {key: value for key, value in hook_input.items()
            if key not in _TEXT_FIELDS or _usable(key, value)}


def _usable(key: str, value: object) -> bool:
    if not isinstance(value, str):
        return False
    if not value.isascii():
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            return False
    return key in _FREE_TEXT or "\x00" not in value


_NEWER = "left as is: {} was written by a newer Model Router release."
_BUSY = "left as is: another Model Router process held {}. Run it again."


def _reset_health() -> str:
    removed = False
    try:
        removed, status = health.forget()
    except OSError:
        status = "unreadable"
    if status == "saved":
        return "Learned availability cleared." if removed else "No learned availability to clear."
    if status == "newer":
        return "Learned availability " + _NEWER.format("state.json")
    if status == "busy":
        return "Learned availability " + _BUSY.format("state.json")
    return "Learned availability left as is: state.json could not be read or written."


# What the two skills that pass the user's words through accept; anything else is ignored.
_TAKES = {"models": "reset, --json and the option flags", "usage": "a number of days and --json"}


hook_bytes = b""  # a hook's raw input, which the entry point rereads if the runtime fails past its own guard
_WORDS = "--words-from-stdin"
_WORDS_MAX = 64 * 1024


def _typed_words() -> list[str]:
    """What the person typed after a skill command, which the skill line sends on stdin so that no quote, `$(` or `;` in
    it reaches a shell. Split as a shell would, else on blanks where a quote never closes."""
    try:
        text = "" if sys.stdin.isatty() else sys.stdin.buffer.read(_WORDS_MAX).decode("utf-8", "replace")
    except (AttributeError, OSError, ValueError):
        return []
    import shlex
    try:
        return shlex.split(text)
    except ValueError:
        return text.split()


class _Typed(Exception):
    """A malformed word the user typed after a skill command."""


def _reject(cmd: str, message: str) -> None:
    raise _Typed(f"model-router {cmd}: {message}. It takes only {_TAKES[cmd]}, so nothing was shown.")


def _days(typed: str) -> int | None:
    """A positive whole number of days, capped at 100 years so the cutoff stays a date; else None."""
    if not typed.isdecimal():
        return None
    import unicodedata
    digits = "".join(str(unicodedata.decimal(c)) for c in typed).lstrip("0")
    if not digits:
        return None
    return 36500 if len(digits) > 5 else min(int(digits), 36500)


def _parser():
    import argparse
    parser = argparse.ArgumentParser(prog="model-router")
    parser.add_argument("--data-dir", help="plugin data directory; skills pass ${CLAUDE_PLUGIN_DATA}")
    options = argparse.ArgumentParser(add_help=False)
    for key in settings.OPTIONS:
        options.add_argument("--" + key.replace("_", "-"), dest=key)
    options.add_argument("--session-id", help="the session whose lists and switch to read; skills pass ${CLAUDE_SESSION_ID}")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in hooks.HANDLERS:
        sub.add_parser(name)
    sub.add_parser("policy", parents=[options])
    models = sub.add_parser("models", parents=[options])
    models.add_argument("action", nargs="*")
    models.add_argument("--reset", action="store_true")
    models.add_argument("--json", action="store_true")
    p = sub.add_parser("explain", parents=[options])
    p.add_argument("--agent")
    p.add_argument("--model")
    p.add_argument("--effort")
    p.add_argument("text", nargs="*")
    usage = sub.add_parser("usage")
    usage.add_argument("days", nargs="?", default="7")
    usage.add_argument("--json", action="store_true")
    # Their skill lines end in whatever the user typed, and a non-zero exit aborts the skill.
    for name, p in (("models", models), ("usage", usage)):
        p.add_argument(_WORDS, action="store_true", dest="words_from_stdin")
        p.error = lambda message, cmd=name: _reject(cmd, message)  # type: ignore[method-assign]
    return parser


def main(argv: list[str] | None = None) -> int:
    global hook_bytes
    for stream in (sys.stdout, sys.stderr):
        # A pipe on Windows takes the locale's code page, which can't hold every word a user types.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    typed = sys.argv[1:] if argv is None else list(argv)
    if len(typed) == 1 and typed[0] in hooks.HANDLERS:  # a hook takes no flags, so argparse has nothing to read
        parser, args, extra = None, types.SimpleNamespace(cmd=typed[0], data_dir=None), []
    else:
        parser = _parser()
        try:
            args, extra = parser.parse_known_args(typed)
            if getattr(args, "words_from_stdin", False):
                typed = [word for word in typed if word != _WORDS] + _typed_words()
                args, extra = parser.parse_known_args(typed)
        except _Typed as exc:
            print(exc, file=sys.stderr if "--json" in typed else sys.stdout)
            return 0
    if extra and args.cmd not in _TAKES:
        parser.error("unrecognized arguments: " + " ".join(extra))
    if args.data_dir and "${" not in args.data_dir:
        os.environ["CLAUDE_PLUGIN_DATA"] = args.data_dir
    # Skills pass options as flags from ${user_config.KEY}, since the Bash tool doesn't carry CLAUDE_PLUGIN_OPTION_<KEY>.
    given = set(settings.OPTIONS) if args.cmd.startswith("mod-") else set()  # the mod passes its register() options
    for key in settings.OPTIONS:
        value = getattr(args, key, None)
        if value and "${" not in value:  # an unsubstituted ${user_config.KEY} leaves the option at its default
            os.environ[f"CLAUDE_PLUGIN_OPTION_{key.upper()}"] = value
            given.add(key)
    settings.given = frozenset(given)
    settings.hook_run = args.cmd in hooks.HANDLERS

    if args.cmd in hooks.HANDLERS:
        hook_input: dict = {}
        try:
            hook_bytes = sys.stdin.buffer.read()
            try:
                # Bytes: json detects UTF-8 itself, where the text stream would decode in the locale's code page.
                hook_input = store.loads(hook_bytes)
            except ValueError:
                hook_input = {}
            hook_input = _well_formed(hook_input)
            if isinstance(hook_input.get("session_id"), str):
                store.owner = hook_input["session_id"]
            agents.begin_run()
            try:
                output = hooks.HANDLERS[args.cmd](hook_input)
            finally:
                agents.end_run()
            if output:
                print(json.dumps(output), flush=True)  # a failed write lands in the guard, not at Python's exit
        except BaseException as exc:  # noqa: BLE001 - a hook must never break the session, nor end on an interrupt
            # Exit 1 is Claude Code's non-blocking error, shown as a hook error notice, and the mod's failed round trip.
            # Only the type and place are named: an exception's text can carry a repository's.
            import traceback
            where = traceback.extract_tb(exc.__traceback__)[-1]
            try:
                print(f"model-router {args.cmd}: {type(exc).__name__} at {os.path.basename(where.filename)}:{where.lineno}; "
                      "this hook gave no answer", file=sys.stderr, flush=True)
            except Exception:  # a full disk or a closed stderr: else Python's exit flushes it again and exits 120
                sys.stderr = io.StringIO()
            try:
                sys.stdout.flush()
            except Exception:  # the same for an answer whose write failed, which the launcher discards
                sys.stdout = io.StringIO()
            # 86: the launcher blocks a typed skill under a limit; 1 would let it run unchecked.
            if args.cmd == "user-prompt" and isinstance(hook_input, dict):
                from . import skills
                if skills.typed_command(hook_input):
                    return 86
            return 1
        return 0

    from . import report

    # An unsubstituted ${CLAUDE_SESSION_ID} or anything Claude typed that isn't an id reads as no session.
    session_id = getattr(args, "session_id", None)
    snap = settings.Snapshot({"session_id": session_id} if session_id and _SESSION_ID.fullmatch(session_id) else None)
    if args.cmd == "policy":
        print(report.policy(snap))
    elif args.cmd == "models":
        extra = args.action + extra
        if args.reset or "reset" in extra:
            cleared = _reset_health()
            if args.json:
                print(cleared, file=sys.stderr)
            else:
                print(f"{cleared}\n")
        print(json.dumps(report.models_data(snap), indent=2) if args.json
              else report.models(snap))
    elif args.cmd == "explain":
        print(report.explain(snap, " ".join(args.text), args.agent, args.model, args.effort))
    elif args.cmd == "usage":
        days = _days(args.days)
        if days is None:
            days = 7
            extra.insert(0, args.days)
        print(json.dumps(report.usage_data(days), indent=2) if args.json else report.usage(days))
    ignored = [word for word in extra if word != "reset" or args.cmd != "models"]
    if ignored:
        print(f"Ignored {' '.join(ignored)!r}: {args.cmd} takes only {_TAKES[args.cmd]}.",
              file=sys.stderr if args.json else sys.stdout)
    return 0
