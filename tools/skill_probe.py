"""Runs headless Claude Code sessions with a copy of the plugin that loads no mod, under `max_tier` opus, against a local
endpoint that plays the model, and fails unless the hook on the Skill tool let each forked skill run whose copy and model
it can tell and refused the rest. No model is called and nothing is spent.

The model reads a file that loads nested skills on Fable, then calls skills that fork: a start copy on Haiku and one on
Fable, a copy in an `--add-dir` folder whose name has a space, a `--plugin-dir` plugin's skill by `plugin:skill`, a
personal copy that holds its name over a nested one unless `--setting-sources project` leaves it out, and the bundled
`simplify`, which holds its name over a nested one unless `disableBundledSkills` in `--settings` turns it off. One session
takes its arguments from `--args-from-env`, which reads as unsure on Windows, where every fork it calls is refused. On
Windows the first session also starts from cmd, PowerShell and Git Bash. A second plugin's hook records what the router's
launch readers gave. Run from the repository root, with `claude` on PATH:
python3 tools/skill_probe.py
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler

from headless import run_limited, session_env, sigterm_exits
from live_probe import PLUGIN, LocalServer, events

GO = "SKILL-PROBE-GO"
REFUSED = "Model Router: "
SESSION_TIMEOUT, VERSION_TIMEOUT = 120, 30  # seconds for one session and for one `claude --version`
# Its `env` replaces the value the session started with for the first name and adds the second.
LIMIT = {"pluginConfigs": {"model-router@inline": {"options": {"max_tier": "opus"}}},
         "env": {"MR_SKILL_PROBE_LAUNCH": "settings", "MR_SKILL_PROBE_ADDED": "settings"}}
LAUNCHED = {"MR_SKILL_PROBE_LAUNCH": "launch"}
# Appends, per Skill call, what the router's launch readers gave for the Claude Code process; never a value.
RECORD = """import json, os, sys
out, scripts = sys.argv[1], sys.argv[2]
sys.path.insert(0, scripts)
from modelrouter import launch
pid = os.environ.get("CLAUDE_PID")
got = launch.environ(pid, ["MR_SKILL_PROBE_LAUNCH", "MR_SKILL_PROBE_ADDED", "CLAUDE_CODE_ARGS_FROM_ENV"])
row = {"argv": launch.argv(pid) is not None, "options_sure": launch.options(launch.argv(pid))[1],
       "launch_kept": got.get("MR_SKILL_PROBE_LAUNCH") == "launch",
       "settings_value": got.get("MR_SKILL_PROBE_LAUNCH") == "settings" or "MR_SKILL_PROBE_ADDED" in got,
       "args_from_env": "CLAUDE_CODE_ARGS_FROM_ENV" in got, "hook_args_from_env": "CLAUDE_CODE_ARGS_FROM_ENV" in os.environ,
       "hook_got_settings_env": os.environ.get("MR_SKILL_PROBE_ADDED") == "settings"}
if os.name == "nt" and pid:
    line = launch._windows_line(int(pid))
    row["splits_agree"] = line is not None and launch._windows_split(line) == launch.crt_split(line)
open(out, "a", encoding="utf-8").write(json.dumps(row) + "\\n")
"""
READ = "apps/web/index.txt"  # reading it loads the nested skills beside it
seen: list = []
steps: list = []


def fork(mark: str, model: str) -> str:
    return f"---\ndescription: A forked probe skill\ncontext: fork\nmodel: {model}\n---\nSay {mark}.\n"


def answer(body: dict) -> tuple[str, dict, str]:
    """Who is asking, and the model's next message for it: the main conversation calls each of `steps` in turn."""
    messages = body.get("messages") or [{}]
    text = json.dumps(messages)
    forked = re.findall(r"Say (PROBE-[A-Z-]+-BODY)", text)
    if forked:
        return "fork:" + forked[0], {"type": "text", "text": "Done."}, "end_turn"
    if not body.get("stream") or GO not in json.dumps(messages[0]):
        return "side", {"type": "text", "text": "ok"}, "end_turn"
    done = text.count('"tool_result"')
    if done < len(steps):
        name, outcome = steps[done]
        call = ({"name": "Read", "input": {"file_path": name}} if outcome == "read"
                else {"name": "Skill", "input": {"skill": name}})
        return "main", {"type": "tool_use", **call}, "tool_use"
    return "main", {"type": "text", "text": "All done."}, "end_turn"


def results(body: dict) -> list:
    """The text of each tool result in a request, in order."""
    found = []
    for message in body.get("messages") or []:
        for part in message.get("content") if isinstance(message, dict) and isinstance(message.get("content"), list) else []:
            if isinstance(part, dict) and part.get("type") == "tool_result":
                content = part.get("content")
                found.append(content if isinstance(content, str) else json.dumps(content))
    return found


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        self.send_response(404)
        self.end_headers()

    def do_POST(self) -> None:
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)))
        except ValueError:
            body = {}
        if "/messages" not in self.path or "count_tokens" in self.path:
            return self.send("application/json", b'{"input_tokens": 1}')
        who, block, stop = answer(body)
        seen.append({"who": who, "model": body.get("model"), "results": results(body) if who == "main" else []})
        if body.get("stream"):
            return self.send("text/event-stream", events(body.get("model"), block, stop, len(seen)))
        self.send("application/json", json.dumps({
            "id": "msg_1", "type": "message", "role": "assistant", "model": body.get("model"), "content": [block],
            "stop_reason": stop, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}).encode())

    def send(self, kind: str, data: bytes) -> None:
        self.send_response(200)
        self.send_header("content-type", kind)
        self.end_headers()
        self.wfile.write(data)


def build(home: str, count: int) -> dict:
    """The folders and files the sessions share, and a config folder for each of `count` sessions with a personal skill;
    returns the paths their arguments name."""
    work, far = os.path.join(home, "work"), os.path.join(home, "far dir")
    copy, extra = os.path.join(home, "router"), os.path.join(home, "probe extra")
    shutil.copytree(PLUGIN, copy)
    with open(os.path.join(copy, "hooks", "hooks.json"), encoding="utf-8") as file:
        manifest = json.load(file)
    manifest.pop("modules", None)  # with no mod, the hooks hold the limits alone
    files = {
        os.path.join(copy, "hooks", "hooks.json"): json.dumps(manifest),
        os.path.join(work, ".claude", "skills", "light", "SKILL.md"): fork("PROBE-LIGHT-BODY", "haiku"),
        os.path.join(work, ".claude", "skills", "heavy", "SKILL.md"): fork("PROBE-HEAVY-BODY", "claude-fable-5-2"),
        os.path.join(work, *READ.split("/")): "hello\n",
        os.path.join(work, "apps", "web", ".claude", "skills", "dual", "SKILL.md"): fork("PROBE-DUAL-NESTED-BODY", "claude-fable-5-2"),
        os.path.join(work, "apps", "web", ".claude", "skills", "simplify", "SKILL.md"):
            fork("PROBE-SIMPLIFY-NESTED-BODY", "claude-fable-5-2"),
        os.path.join(far, ".claude", "skills", "far", "SKILL.md"): fork("PROBE-FAR-BODY", "haiku"),
        **{os.path.join(home, f"config-{n}", "skills", "dual", "SKILL.md"): fork("PROBE-DUAL-BODY", "haiku") for n in range(count)},
        os.path.join(extra, "skills", "near", "SKILL.md"): fork("PROBE-NEAR-BODY", "haiku"),
        os.path.join(extra, ".claude-plugin", "plugin.json"): json.dumps({"name": "probe-extra"}),
        os.path.join(extra, "hooks", "hooks.json"): json.dumps({"hooks": {"PreToolUse": [{"matcher": "Skill", "hooks": [{
            "type": "command", "command": sys.executable, "timeout": 30,
            "args": ["-c", RECORD, os.path.join(home, "launch.jsonl"), os.path.join(copy, "scripts")]}]}]}}),
    }
    for path, text in files.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as file:
            file.write(text)
    flag = os.path.join(home, "settings dir", "limit.json")
    os.makedirs(os.path.dirname(flag))
    with open(flag, "w", encoding="utf-8") as file:
        json.dump(LIMIT, file)
    return {"work": work, "far": far, "copy": copy, "extra": extra, "flag": flag}


def sessions(paths: dict) -> list:
    """Each session as its label, its arguments after `claude`, the variables it adds, how it starts, its skill calls with
    what each must do (run its fork on haiku, run with no refusal and no fork, or be refused), and whether the router reads
    its arguments for sure."""
    common = ["--output-format", "json", "--permission-mode", "dontAsk", "--model", "opus", "--allowedTools", "Skill", "Read",
              "--strict-mcp-config", "--plugin-dir", paths["copy"], "--plugin-dir", paths["extra"]]
    flags = ["-p", GO, *common, "--add-dir", paths["far"]]
    read = (os.path.join(paths["work"], *READ.split("/")), "read")
    first = [read, ("light", "haiku"), ("heavy", "refused"), ("far", "haiku"), ("probe-extra:near", "haiku"),
             ("dual", "haiku"), ("simplify", "runs")]
    # Windows keeps no launch environment to read the list from, so there every call is refused.
    windows = os.name == "nt"
    found = [
        ("Flags", [*flags, "--settings", json.dumps(LIMIT)], {}, "direct", first, True),
        ("Setting sources", ["-p", GO, *common, "--setting-sources", "project", "--settings", json.dumps(LIMIT)], {}, "direct",
         [read, ("light", "haiku"), ("dual", "refused")], True),
        ("Bundled skills off", ["-p", GO, *common, "--settings", json.dumps({**LIMIT, "disableBundledSkills": True})], {},
         "direct", [read, ("light", "haiku"), ("simplify", "refused")], True),
        ("Args from env", ["--args-from-env"], {"CLAUDE_CODE_ARGS_FROM_ENV": json.dumps([*flags, "--settings", paths["flag"]])},
         "direct", [read, ("far", "refused" if windows else "haiku"), ("heavy", "refused"),
                    ("dual", "refused" if windows else "haiku")], not windows),
    ]
    if windows:
        # A shell builds the command line itself, so each one's quoting of the folders with a space is read.
        for shell in ("cmd", "powershell", "bash"):
            found.append((f"Flags from {shell}", [*flags, "--settings", paths["flag"]], {}, shell, first, True))
    return found


def git_bash() -> str | None:
    found = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Git", "bin", "bash.exe")
    return found if os.path.isfile(found) else None


def started(claude: str, args: list, via: str) -> list | str | None:
    """The command that starts Claude Code with `args` through `via`, or None where that shell isn't here."""
    if via == "direct":
        return [claude, *args]
    if via == "cmd":
        # /s keeps the rest of the line as written once the outer quotes are taken off.
        return f'cmd.exe /d /s /c "{subprocess.list2cmdline(["claude", *args])}"'
    if via == "powershell":
        shell = shutil.which("pwsh") or shutil.which("powershell")
        quoted = " ".join("'" + arg.replace("'", "''") + "'" for arg in args)
        return [shell, "-NoProfile", "-NonInteractive", "-Command", f"& claude {quoted}; exit $LASTEXITCODE"] if shell else None
    bash = git_bash()
    return [bash, "-c", "claude " + " ".join(map(shlex.quote, args))] if bash else None


def checked(calls: list) -> dict:
    """Each call's line and whether it held: the main conversation's tool results in order, and the forks' requests."""
    main = [row for row in seen if row["who"] == "main"]
    back = max((row["results"] for row in main), key=len, default=[])
    forks = {}
    for row in seen:
        if row["who"].startswith("fork:"):
            forks.setdefault(row["who"][5:], []).append(str(row["model"]))
    lines = {}
    for n, (skill, outcome) in enumerate(calls):
        result = back[n] if n < len(back) else None
        prefix = f"PROBE-{skill.split(':')[-1].upper()}-"
        ran = [model for mark, models in forks.items() if mark.startswith(prefix) for model in models]
        refused = result is not None and REFUSED in result
        if outcome == "haiku":
            lines[f"{skill} ran its fork on haiku"] = not refused and bool(ran) and all("haiku" in model for model in ran)
        elif outcome == "refused":
            lines[f"{skill} was refused by the router"] = refused and not ran
        elif outcome == "runs":
            lines[f"{skill} ran with no refusal and no fork"] = result is not None and not refused and not ran
    return lines


def launch_rows(record: str) -> list:
    try:
        with open(record, encoding="utf-8") as file:
            return [json.loads(line) for line in file if line.strip()]
    except (OSError, ValueError):
        return []


def launch_lines(record: str, sure: bool) -> dict:
    """What the second plugin's hook recorded about the launch readers: the arguments were read, for sure where `sure`,
    and the launch environment gave no value the settings `env` set and, off Windows, kept the one it replaced."""
    rows = launch_rows(record)
    every = lambda key: bool(rows) and all(row.get(key) for row in rows)  # noqa: E731
    lines = {
        "the router read the launch arguments " + ("for sure" if sure else "and found them unsure"):
            every("argv") and (every("options_sure") if sure else not any(row["options_sure"] for row in rows)),
        "the launch environment gave no value the settings env set, which the hook got":
            every("hook_got_settings_env") and not any(row["settings_value"] for row in rows),
    }
    if os.name != "nt":
        lines["the launch environment kept the value the settings env replaced"] = every("launch_kept")
    if os.name == "nt":
        lines["CommandLineToArgvW and the C runtime split the line alike"] = every("splits_agree")
    return lines


def run_session(claude: str, port: int, home: str, work: str, number: int, label: str, args: list, added: dict, via: str,
                calls: list, sure: bool) -> int:
    """One session in its own config folder; prints a line per check and returns the exit code."""
    seen.clear()
    steps[:] = calls
    config, record = os.path.join(home, f"config-{number}"), os.path.join(home, "launch.jsonl")
    with contextlib.suppress(FileNotFoundError):
        os.remove(record)
    env = session_env(home, config, {
        "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{port}", "ANTHROPIC_API_KEY": "a-local-endpoint-takes-any-key",
        **LAUNCHED, **added})
    command = started(claude, args, via)
    if command is None:
        print(f"{label}: skipped, that shell is not here")
        return 0
    done, timed_out = run_limited(command, SESSION_TIMEOUT, cwd=work, env=env)
    version = run_limited([claude, "--version"], VERSION_TIMEOUT, env=env)[0].stdout.strip() or "unknown"
    lines = {**checked(calls), **launch_lines(record, sure)}
    print(f"{label}: {platform.system()} {platform.release()}, Python {platform.python_version()}, Claude Code {version}, "
          f"exit {'timed out' if timed_out else done.returncode}")
    for name, passed in lines.items():
        print("PASS" if passed else "FAIL", name)
    rows = launch_rows(record)
    print("launch readers, held in every Skill call:", ", ".join(sorted(key for key in rows[0] if all(row.get(key) for row in rows)))
          if rows else "none recorded")
    failed = timed_out or done.returncode != 0 or not all(lines.values())
    if timed_out:
        print(f"FAIL claude did not finish within {SESSION_TIMEOUT} s")
    elif done.returncode != 0:
        print(f"FAIL claude exited with code {done.returncode}")
    if failed:
        main = [row for row in seen if row["who"] == "main"]
        print("tool results:", json.dumps(max((row["results"] for row in main), key=len, default=[]))[:3000])
        print("requests:", json.dumps([{key: row[key] for key in ("who", "model")} for row in seen]))
        print("stderr:", done.stderr[-2000:])
        print("stdout:", done.stdout[-2000:])
    return 1 if failed else 0


def main(argv: list = ()) -> int:
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    claude = shutil.which("claude")
    if not claude:
        print("claude is not on PATH")
        return 2
    server = LocalServer(("127.0.0.1", 0), Endpoint)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # A runner's temp folder has an 8.3 short name (RUNNER~1), and Claude Code denies a shell that writes under one.
    home = os.path.realpath(tempfile.mkdtemp())
    try:
        count = len(sessions(dict.fromkeys(("work", "far", "copy", "extra", "flag"), "")))
        paths = build(home, count)
        # A file changed in the moments before a session started counts as changed after it, so the files settle first.
        time.sleep(3)
        codes = [run_session(claude, server.server_address[1], home, paths["work"], number, *session)
                 for number, session in enumerate(sessions(paths))]
    finally:
        server.shutdown()
        shutil.rmtree(home, ignore_errors=True)
    return 1 if any(codes) else 0


if __name__ == "__main__":
    with sigterm_exits():
        sys.exit(main(sys.argv[1:]))
