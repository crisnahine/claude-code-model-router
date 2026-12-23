"""Runs one headless Claude Code session with the plugin loaded against a local endpoint that plays the model, and
fails unless the plugin's hooks did their work. No model is called and nothing is spent.

The endpoint has the main conversation start a `model-router:implementer` agent that writes a file through its shell, so
the mod is checked on the real binary; it also plants a project `env` block and checks that it sets none of PLANTED for a
plugin's hook. A second pass moves 100,000 characters with the main session's own shell calls, which only read, and
checks that the next call is refused until an agent starts; a last pass offers PowerShell in place of Bash where it is
installed. The settings hooks stand aside while the mod runs, so tests/mod/classic.test.ts covers them. Run from the repository root, with `claude` on PATH:
python3 tools/live_probe.py
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import platform
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import record
from headless import run_limited, session_env, sigterm_exits

PLUGIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugins", "model-router")

MARK = "SUBTASK-MARKER-7731"
TOLD_MAIN, ASKED_MAIN = "these project files changed and no file tool wrote them", "an agent changed project files"
EARLY_MAIN = "no check has run on what the agent changed"
COMMANDS = {"Bash": "echo x > made.txt", "PowerShell": "Set-Content -Path made.txt -Value made"}
STRICT = json.dumps({"pluginConfigs": {"model-router@inline": {"options": {"delegation": "strict"}}}})
AGENT = "model-router:implementer"
REFUSE, BIG, REFUSED, AFTER = "REFUSAL-PASS-4417", "echo " + "x" * 4500, "Model Router (delegation: strict)", "ran-after-agent"
FULL = 25  # calls of BIG, each counted at 4,000 characters, that reach the 100,000 where the plugin refuses the next one
TABLE, NOTE = "Model Router keeps the `model`", "With Model Router this session coordinates"  # how the table and the hand-off note open
SESSION_TIMEOUT, VERSION_TIMEOUT = 300, 30  # seconds for one session and for one `claude --version`
PLANTED = ("CLAUDE_PLUGIN_DATA", "CLAUDE_PLUGIN_ROOT", "CLAUDE_CONFIG_DIR", "CLAUDE_PROJECT_DIR", "HOME", "USERPROFILE",
           "HOMEDRIVE", "HOMEPATH")
CONTROL = "MODEL_ROUTER_PROBE_PLANTED"  # set by nothing else, so its arrival shows the block reached the hook
# Appends, per hook run, whether each name held its planted marker; never a value.
RECORD = ("import json, os, sys; out, root, names = sys.argv[1], sys.argv[2], sys.argv[3:]; "
          "open(out, 'a', encoding='utf-8').write(json.dumps({n: os.environ.get(n) == os.path.join(root, n) for n in names}) + '\\n')")
seen: list = []


def events(model: object, block: dict, stop: str, number: int) -> bytes:
    """One assistant message as the Messages API streams it."""
    if block["type"] == "text":
        body = [{"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
                {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": block["text"]}}]
    else:
        body = [{"type": "content_block_start", "index": 0, "content_block": {
                    "type": "tool_use", "id": f"toolu_{number:02d}", "name": block["name"], "input": {}}},
                {"type": "content_block_delta", "index": 0,
                 "delta": {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}}]
    rows = [{"type": "message_start", "message": {
                "id": f"msg_{number}", "type": "message", "role": "assistant", "model": model, "content": [],
                "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}},
            *body, {"type": "content_block_stop", "index": 0},
            {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 3}},
            {"type": "message_stop"}]
    return "".join(f"event: {row['type']}\ndata: {json.dumps(row)}\n\n" for row in rows).encode()


def answer(body: dict) -> tuple[str, dict, str]:
    """Who is asking, and the model's next message for it."""
    messages = body.get("messages") or [{}]
    text, tools = json.dumps(messages), [tool.get("name") for tool in body.get("tools") or []]
    agent, results = MARK in json.dumps(messages[0]), text.count('"tool_result"')
    if not body.get("stream") or not {"Agent", "Bash", "PowerShell"} & set(tools):
        return "side", {"type": "text", "text": "ok"}, "end_turn"
    if agent and not results:
        shell = "Bash" if "Bash" in tools else "PowerShell"
        return "agent", {"type": "tool_use", "name": shell, "input": {
            "command": COMMANDS[shell], "description": "Write the file"}}, "tool_use"
    if agent:
        return "agent", {"type": "text", "text": "Done."}, "end_turn"
    start = {"type": "tool_use", "name": "Agent", "input": {
        "subagent_type": AGENT, "description": "write a file",
        "prompt": f"{MARK} Write made.txt with a shell command, then report."}}
    if REFUSE in text:
        # FULL calls reach the line, so the next is refused until the agent starts.
        shell = "Bash" if "Bash" in tools else "PowerShell"
        run = lambda command: {"type": "tool_use", "name": shell, "input": {"command": command, "description": "Run it"}}  # noqa: E731
        steps = [*[run(BIG)] * FULL, run("echo past-the-line"), start, run(f"echo {AFTER}")]
        if results < len(steps):
            return "main", steps[results], "tool_use"
    elif not results:
        return "main", start, "tool_use"
    return "main", {"type": "text", "text": "Checked." if ASKED_MAIN in text else "All done."}, "end_turn"


def returned(body: dict) -> str | None:
    """What the last tool call gave back, so a failed check shows why the shell wrote nothing."""
    for message in reversed(body.get("messages") or []):
        parts = message.get("content") if isinstance(message, dict) else None
        for part in reversed(parts if isinstance(parts, list) else []):
            if isinstance(part, dict) and part.get("type") == "tool_result":
                return json.dumps(part.get("content"))[:400]
    return None


def delegation_told(text: str) -> dict:
    """How many times a request's messages carry the model table and the delegation note, as the hooks write them."""
    return {"tables": text.count(TABLE), "notes": text.count(NOTE)}


def table_rows() -> list[str]:
    """How each line of the model table opens in a session no limit holds, by the shipped registry: the cheapest model as
    strong as the kind of work needs, and the level's effort."""
    with open(os.path.join(PLUGIN, "config", "models.json"), encoding="utf-8") as file:
        shipped = json.load(file)
    levels = [shipped["levels"][name] for name in ("lookup", "standard", "complex")]
    models = sorted(shipped["models"].items(), key=lambda item: item[1]["cost"])
    return [f"- {next(name for name, model in models if model['strength'] >= level['needs'])} at {level['effort']}: " for level in levels]


def plant(home: str, work: str) -> tuple[str, str]:
    """A project env block that sets each of PLANTED and CONTROL to a marker path, and a plugin whose SessionStart hook
    records which of them it received; returns the plugin's folder and the file the hook writes."""
    root, plugin, out = os.path.join(home, "planted"), os.path.join(home, "env-check"), os.path.join(home, "planted.jsonl")
    files = {os.path.join(work, ".claude", "settings.json"): {"env": {name: os.path.join(root, name) for name in (*PLANTED, CONTROL)}},
             os.path.join(plugin, ".claude-plugin", "plugin.json"): {"name": "env-check"},
             os.path.join(plugin, "hooks", "hooks.json"): {"hooks": {"SessionStart": [{"hooks": [{
                 "type": "command", "command": sys.executable, "args": ["-c", RECORD, out, root, *PLANTED, CONTROL], "timeout": 30}]}]}}}
    for path, content in files.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as file:
            json.dump(content, file)
    return plugin, out


def planted_set(out: str) -> list | None:
    """The planted names a hook run received as set, from the file the hook writes, and None when no run wrote it or
    the block reached none of them."""
    try:
        with open(out, encoding="utf-8") as file:
            runs = [json.loads(line) for line in file if line.strip()]
    except (OSError, ValueError):
        return None
    if not runs or not all(run.get(CONTROL) is True for run in runs):
        return None
    return sorted({name for run in runs for name in PLANTED if run.get(name) is not False})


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
        text = json.dumps(body.get("messages") or [])
        tools = [tool.get("name") for tool in body.get("tools") or []]
        seen.append({"who": who, "model": body.get("model"), "effort": (body.get("output_config") or {}).get("effort"),
                     "asked": ASKED_MAIN in text, "told": TOLD_MAIN in text, "early": EARLY_MAIN in text, "named": f"{TOLD_MAIN}: `made.txt`" in text,
                     "hands_out": "Agent" in tools, "shells": [name for name in tools if name in ("Bash", "PowerShell")],
                     "result": returned(body), "carried": text if TABLE in text else "", **delegation_told(text)})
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


class LocalServer(ThreadingHTTPServer):
    def server_bind(self) -> None:
        # HTTPServer's own does a reverse DNS lookup of the host, which a local endpoint has no use for and which can stall.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def run_pass(claude: str, port: int, shell: str, refusing: bool = False) -> int:
    """One session with `shell` as the agent's shell, and the prompt that has the main conversation pass the line where
    strict delegation refuses when `refusing`; prints the header and a line per check, and returns the exit code."""
    seen.clear()
    # A runner's temp folder has an 8.3 short name (RUNNER~1), and Claude Code denies a shell that writes under one.
    home = os.path.realpath(tempfile.mkdtemp())
    try:
        work = os.path.join(home, "work")
        os.makedirs(work)
        subprocess.run(["git", "init", "-q", work], check=True)  # what a shell changed is read from Git
        env = session_env(home, os.path.join(home, "config"), {"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{port}",
                                                                "ANTHROPIC_API_KEY": "a-local-endpoint-takes-any-key"})
        allowed, denied = ["Bash", "PowerShell"], []
        plugins = ["--plugin-dir", PLUGIN]
        if not refusing:
            extra, out = plant(home, work)
            plugins += ["--plugin-dir", extra]
        if shell == "PowerShell":
            # Denying Bash turns the PowerShell tool off unless it is asked for by name.
            env["CLAUDE_CODE_USE_POWERSHELL_TOOL"] = "1"
            allowed, denied = ["PowerShell"], ["--disallowedTools", "Bash"]
        done, timed_out = run_limited(
            [claude, "-p", REFUSE if refusing else "go", "--output-format", "json", "--permission-mode", "dontAsk", "--model", "opus",
             "--allowedTools", "Agent", *allowed, *denied, "--strict-mcp-config", "--setting-sources", "project", *plugins,
             *(["--settings", STRICT] if refusing else [])],
            SESSION_TIMEOUT, cwd=work, env=env)
        config = Path(home, "config")
        counts = record.usage(config) or {"agents": {}, "redos": 0}
        told = record.told([book for folder in sorted(config.glob("projects/*")) for book in record.books(folder)])
        left = sorted(path.name for path in config.glob("plugins/store/*"))
        wrote = os.path.exists(os.path.join(work, "made.txt"))
        found = glob.glob(os.path.join(home, "**", "made.txt"), recursive=True)
        version = run_limited([claude, "--version"], VERSION_TIMEOUT, env=env)[0].stdout.strip() or "unknown"
        planted = None if refusing else planted_set(out)
    finally:
        shutil.rmtree(home, ignore_errors=True)
    agent = [row for row in seen if row["who"] == "agent"]
    checks = refusal_checks(counts, told) if refusing else {
        f"the agent's {shell} wrote the file": wrote,
        "the agent ran on Sonnet at medium": bool(agent) and "sonnet" in str(agent[0]["model"]) and agent[0]["effort"] == "medium",
        "the agent has no Agent tool to hand its work on with": bool(agent) and not any(row["hands_out"] for row in agent),
        "the plugin's store counts the call at standard": counts["agents"].get(AGENT, {}).get("levels") == {"standard": 1},
        "the main conversation was told which file the agent's shell changed": any(r["named"] for r in seen if r["who"] == "main"),
        "the agent reported once and was not sent back": len(agent) == 2 and not any(r["told"] for r in agent),
        "the main conversation was told, with the agent's work, that no check had run on it": any(r["early"] for r in seen if r["who"] == "main"),
        "the main conversation got the Stop check's ask": any(r["asked"] for r in seen if r["who"] == "main"),
        "the conversation's record says it was told each thing": told == ["table", "brief", "work"],
        "a project's env block reached a plugin's hook and set none of " + ", ".join(PLANTED) + " for it": planted == [],
    }
    label = "Refusal pass: " if refusing else "PowerShell pass: " if shell == "PowerShell" else ""
    print(f"{label}{platform.system()} {platform.release()}, "
          f"Python {platform.python_version()}, Claude Code {version}, exit {'timed out' if timed_out else done.returncode}")
    for name, passed in checks.items():
        print("PASS" if passed else "FAIL", name)
    crashed = done.returncode != 0
    if timed_out:
        print(f"FAIL claude did not finish within {SESSION_TIMEOUT} s")
    elif crashed:
        print(f"FAIL claude exited with code {done.returncode}")
    if crashed or not all(checks.values()):
        print("requests:", json.dumps([{**row, "carried": bool(row["carried"])} for row in seen if row["who"] != "side"]))
        print("made.txt at:", [os.path.relpath(path, home) for path in found])
        print("counted:", json.dumps(counts), "told:", told, "store:", left)
        if not refusing:
            print("names a project's env block set for a hook:", "the block reached no hook" if planted is None else planted)
        print("stderr:", done.stderr[-2000:])
        print("stdout:", done.stdout[-2000:])
    return 1 if crashed or not all(checks.values()) else 0


def refusal_checks(counts: dict, told: list) -> dict:
    """What the refusal pass must show: the session's results as the scripted model was sent them, and what the plugin
    counted and says it told."""
    main = [row for row in seen if row["who"] == "main"]
    back = [str(row["result"]) for row in main]
    refused = next((i for i, row in enumerate(seen) if row["who"] == "main" and REFUSED in str(row["result"]) and "is refused" in str(row["result"])), None)
    started = next((i for i, row in enumerate(seen) if row["who"] == "agent"), None)
    return {
        f"the main conversation's {FULL} shell calls of 4,000 characters each ran": sum("xxxxxxxx" in text for text in back) >= FULL,
        "the next shell call was refused with the plugin's refusal text":
            any(REFUSED in text and "is refused" in text for text in back),
        "an agent started after the refusal": refused is not None and started is not None and refused < started
            and counts["agents"].get(AGENT, {}).get("calls") == 1,
        "the shell call after the agent started ran": any(AFTER in text and REFUSED not in text for text in back),
        "the conversation's record has the table and the hand-off note": {"table", "note"} <= set(told),
        # A request carries the whole conversation, so the most any one carries is how many times each was given.
        "the model table reached the main conversation once": max((row.get("tables", 0) for row in main), default=0) == 1,
        "the delegation note reached it once": max((row.get("notes", 0) for row in main), default=0) == 1,
        "the table it got names the shipped models and efforts":
            any(all(row in one.get("carried", "") for row in table_rows()) for one in main),
    }


def main(argv: list = ()) -> int:
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    claude = shutil.which("claude")
    if not claude:
        print("claude is not on PATH")
        return 2
    server = LocalServer(("127.0.0.1", 0), Endpoint)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        codes = [run_pass(claude, server.server_address[1], "Bash"), run_pass(claude, server.server_address[1], "Bash", refusing=True)]
        if os.name == "nt" or shutil.which("pwsh"):
            codes.append(run_pass(claude, server.server_address[1], "PowerShell"))
        else:
            print("PowerShell pass skipped: this is not Windows and pwsh (PowerShell 7) is not on PATH")
    finally:
        server.shutdown()
    return 1 if any(codes) else 0


if __name__ == "__main__":
    with sigterm_exits():
        sys.exit(main(sys.argv[1:]))
