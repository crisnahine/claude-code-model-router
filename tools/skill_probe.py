"""Runs headless Claude Code sessions with a copy of the plugin that loads no mod, as where a company blocks mods, against a
local endpoint that plays the model, and fails unless the settings hooks routed and refused what they should. No model is
called and nothing is spent.

Under `max_tier` opus the model starts an agent that names Fable, then calls skills that fork: one on Haiku, one on Fable, a
`--plugin-dir` plugin's, a personal one that holds its name over a nested one, and the bundled `simplify`. A second session
sets no limit, and a third has no Node.js on PATH, where guard.sh holds the limit alone. Run from the repository root, with
`claude` on PATH: python3 tools/skill_probe.py
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler
from pathlib import Path

from headless import run_limited, session_env, sigterm_exits
from live_probe import PLUGIN, LocalServer, events

GO = "SKILL-PROBE-GO"
REFUSED = "Model Router"
SESSION_TIMEOUT, VERSION_TIMEOUT = 120, 30  # seconds for one session and for one `claude --version`
LIMIT = {"pluginConfigs": {"model-router@inline": {"options": {"max_tier": "opus"}}}}
READ = "apps/web/index.txt"  # reading it loads the nested skills beside it
seen: list = []
steps: list = []


def fork(mark: str, model: str) -> str:
    return f"---\ndescription: A forked probe skill\ncontext: fork\nmodel: {model}\n---\nSay {mark}.\n"


def tool_use(name: str, outcome: str) -> dict:
    """The call for one step: a file to read, `agent:MODEL` for an agent that names that model, or a skill."""
    if outcome == "read":
        return {"name": "Read", "input": {"file_path": name}}
    if name.startswith("agent:"):
        model = name.split(":")[1]
        return {"name": "Agent", "input": {"subagent_type": "general-purpose", "description": "Probe", "model": model,
                                           "prompt": f"Say PROBE-{model.upper()}-BODY."}}
    return {"name": "Skill", "input": {"skill": name}}


def answer(body: dict) -> tuple[str, dict, str]:
    """Who is asking, and the model's next message for it: the main conversation makes the call of each of `steps` in turn."""
    messages = body.get("messages") or [{}]
    text = json.dumps(messages)
    is_main = GO in json.dumps(messages[0])  # its own calls hold an agent's prompt too
    agent = None if is_main else re.search(r"Say (PROBE-[A-Z-]+-BODY)", text)
    if agent:
        return "agent:" + agent[1], {"type": "text", "text": "Done."}, "end_turn"
    if not body.get("stream") or not is_main:
        return "side", {"type": "text", "text": "ok"}, "end_turn"
    done = text.count('"tool_result"')
    if done < len(steps):
        return "main", {"type": "tool_use", **tool_use(*steps[done])}, "tool_use"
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
    work, copy, extra = (os.path.join(home, name) for name in ("work", "router", "probe extra"))
    shutil.copytree(PLUGIN, copy)
    with open(os.path.join(copy, "hooks", "hooks.json"), encoding="utf-8") as file:
        manifest = json.load(file)
    del manifest["modules"]  # with no mod, the settings hooks do the work
    files = {
        os.path.join(copy, "hooks", "hooks.json"): json.dumps(manifest),
        os.path.join(work, ".claude", "skills", "light", "SKILL.md"): fork("PROBE-LIGHT-BODY", "haiku"),
        os.path.join(work, ".claude", "skills", "heavy", "SKILL.md"): fork("PROBE-HEAVY-BODY", "fable"),
        os.path.join(work, *READ.split("/")): "hello\n",
        os.path.join(work, "apps", "web", ".claude", "skills", "dual", "SKILL.md"): fork("PROBE-DUAL-NESTED-BODY", "fable"),
        **{os.path.join(home, f"config-{n}", "skills", "dual", "SKILL.md"): fork("PROBE-DUAL-BODY", "haiku") for n in range(count)},
        os.path.join(extra, "skills", "near", "SKILL.md"): fork("PROBE-NEAR-BODY", "haiku"),
        os.path.join(extra, ".claude-plugin", "plugin.json"): json.dumps({"name": "probe-extra"}),
    }
    for path, text in files.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as file:
            file.write(text)
    return {"work": work, "copy": copy, "extra": extra}


def sessions(work: str) -> list:
    """Each session as its label, its settings, whether it has Node.js, and its calls with what each must do: run an agent on
    that model, run with no refusal and no agent, or be refused."""
    read = (os.path.join(work, *READ.split("/")), "read")
    return [
        ("Node.js", LIMIT, True, [read, ("agent:fable", "opus"), ("light", "haiku"), ("heavy", "refused"), ("probe-extra:near", "haiku"),
                                  ("dual", "haiku"), ("simplify", "runs")]),
        ("No limit", {}, True, [("heavy", "fable")]),
        ("No Node.js", LIMIT, False, [("agent:fable", "refused"), ("agent:opus", "opus"), ("light", "refused"), ("simplify", "refused")]),
    ]


def without_node(path: str) -> str:
    """PATH with every folder that holds a Node.js taken out."""
    return os.pathsep.join(folder for folder in path.split(os.pathsep) if folder and not shutil.which("node", path=folder))


def checked(calls: list) -> dict:
    """Each call's line and whether it held: the main conversation's tool results in order, and the agents' requests."""
    back = max((row["results"] for row in seen if row["who"] == "main"), key=len, default=[])
    lines = {}
    for n, (name, outcome) in enumerate(calls):
        if outcome == "read":
            continue
        result = back[n] if n < len(back) else None
        mark = f"agent:PROBE-{name.split(':')[-1].upper()}-"
        ran = [str(row["model"]) for row in seen if row["who"].startswith(mark)]
        refused = result is not None and REFUSED in result
        if outcome == "refused":
            lines[f"{name} was refused by the router"] = refused and not ran
        elif outcome == "runs":
            lines[f"{name} ran with no refusal and no agent"] = result is not None and not refused and not ran
        else:
            lines[f"{name} ran its agent on {outcome}"] = not refused and bool(ran) and all(outcome in model for model in ran)
    return lines


def recorded(config: str) -> int:
    """The Agent calls the settings hooks have on record for the config folder's session."""
    books = [json.loads(path.read_text(encoding="utf-8")).get("book") or {}
             for path in Path(config).glob("plugins/data/model-router*/sessions/*.json")]
    return sum((book.get("tally") or {}).get("calls", 0) for book in books)


def run_session(claude: str, port: int, home: str, paths: dict, number: int, label: str, settings: dict, has_node: bool, calls: list) -> int:
    """One session in its own config folder; prints a line per check and returns the exit code."""
    seen.clear()
    steps[:] = calls
    config = os.path.join(home, f"config-{number}")
    env = session_env(home, config, {"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{port}", "ANTHROPIC_API_KEY": "a-local-endpoint-takes-any-key"})
    if not has_node:
        env["PATH"] = without_node(env["PATH"])
        with open(claude, "rb") as file:
            is_script = file.read(2) == b"#!" or claude.lower().endswith(".cmd")
        if is_script or not shutil.which("sh", path=env["PATH"]):
            print(f"{label}: skipped, since `claude` or `sh` can't start here without Node.js's folder on PATH")
            return 0
    argv = [claude, "-p", GO, "--output-format", "json", "--permission-mode", "dontAsk", "--model", "opus", "--allowedTools", "Agent", "Skill",
            "Read", "--strict-mcp-config", "--plugin-dir", paths["copy"], "--plugin-dir", paths["extra"], "--settings", json.dumps(settings)]
    done, timed_out = run_limited(argv, SESSION_TIMEOUT, cwd=paths["work"], env=env)
    version = run_limited([claude, "--version"], VERSION_TIMEOUT, env=env)[0].stdout.strip() or "unknown"
    wanted = sum(name.startswith("agent:") for name, _ in calls) if has_node else 0
    lines = {**checked(calls), f"the settings hooks have {wanted} Agent call(s) on record": recorded(config) == wanted,
             "no mod kept anything": not list(Path(config).glob("plugins/store/model-router*"))}
    print(f"{label}: {platform.system()} {platform.release()}, Python {platform.python_version()}, Claude Code {version}, "
          f"exit {'timed out' if timed_out else done.returncode}")
    for name, passed in lines.items():
        print("PASS" if passed else "FAIL", name)
    failed = timed_out or done.returncode != 0 or not all(lines.values())
    if timed_out:
        print(f"FAIL claude did not finish within {SESSION_TIMEOUT} s")
    elif done.returncode != 0:
        print(f"FAIL claude exited with code {done.returncode}")
    if failed:
        print("tool results:", json.dumps(max((row["results"] for row in seen if row["who"] == "main"), key=len, default=[]))[:3000])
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
        paths = build(home, len(sessions("")))
        codes = [run_session(claude, server.server_address[1], home, paths, number, *session)
                 for number, session in enumerate(sessions(paths["work"]))]
    finally:
        server.shutdown()
        shutil.rmtree(home, ignore_errors=True)
    return 1 if any(codes) else 0


if __name__ == "__main__":
    with sigterm_exits():
        sys.exit(main(sys.argv[1:]))
