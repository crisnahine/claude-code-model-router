"""Runs headless Claude Code sessions with the plugin loaded against a local endpoint that plays the model, and fails unless the
plugin's mod did its work. No model is called and nothing is spent.

In the first pass the main conversation starts a `model-router:implementer` agent that writes a file through its shell. The pass also
plants a project `env` block and checks that it sets none of PLANTED for a plugin's hook. The second, with delegation on, moves 100,000
characters with the main session's own shell calls, which only read, and checks that one note comes and nothing is refused. The third
starts an agent of this plugin for each kind of work, one of another installed plugin and one given with --agents, and checks the model
and effort each runs on. The fourth does the same in a session at xhigh, where an agent on the session's own model goes out at high. The
fifth fills the conversation of a fork that `max_tier` holds, and checks the model its summary is asked of. The last offers PowerShell in place of Bash where it is installed. The settings hooks stand aside while the mod runs, so
tools/skill_probe.py covers them. Run from the repository root, with `claude` on PATH:
python3 tools/live_probe.py
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import socketserver
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import record
from headless import VERSION_TIMEOUT, run_limited, sigterm_exits, throwaway, versions

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, "plugins", "model-router")

MARK = "SUBTASK-MARKER-7731"
TOLD_MAIN, ASKED_MAIN = "these project files changed, and not through a file tool", "an agent changed code and no check has passed on it since"
EARLY_MAIN = "no check has passed on code an agent changed"
MADE = "made.py"  # code, since nothing asks for a check of a document
COMMANDS = {"Bash": f"echo 'print(1)' > {MADE}", "PowerShell": f"Set-Content -Path {MADE} -Value 'print(1)'"}
ON = json.dumps({"pluginConfigs": {"model-router@inline": {"options": {"delegation": "on"}}}})
AGENT = "model-router:implementer"
CREW = "CREW-PASS-5520"
# The agents the crew pass starts from an Opus session, none with a model on its call, and what each runs on: its file's model, Haiku for the
# built-in that only finds, and the conversation's own model for one with none. Claude Code gives the effort where no file names one.
CREW_RUNS = {"model-router:scout": ("haiku", "medium"), "model-router:verifier": ("haiku", "medium"), "model-router:implementer": ("sonnet", "medium"),
             "model-router:reviewer": ("opus", "medium"), "model-router:architect": ("opus", "medium"), "Explore": ("haiku", "medium"),
             "general-purpose": ("opus", "medium"), "kit:helper": ("haiku", "low"), "mine": ("haiku", "high")}
# The same in a session at xhigh, where an agent on the conversation's own model takes over no more than high.
OVER = "xhigh"
CREW_OVER = {name: (model, "high" if model == "opus" else effort) for name, (model, effort) in CREW_RUNS.items()}
# One of the agents, given for the session with --agents, which no file holds.
MINE = json.dumps({"mine": {"description": "Helps.", "prompt": "Help.", "model": "haiku", "effort": "high"}})
# The held pass: a fork of an Opus session under a Sonnet cap, whose third reply says its conversation fills the window.
HELD, SUMMED, FILLS = "HELD-PASS-2204", "SUMMED-UP", "echo part2"
HOLD = json.dumps({"pluginConfigs": {"model-router@inline": {"options": {"max_tier": "sonnet"}}}})
WINDOW = 990_000
LONG, BIG, PAST = "LONG-TURN-PASS-4417", "echo " + "x" * 4500, "past-the-line"
FULL = 25  # calls of BIG, each counted at 4,000 characters, that reach the 100,000 where the note comes
OPENS = "Model Router: how to choose the `model`"  # how the rule stands under the list of agents
GUIDE, NOTE = "## Which model", "Some of what is left may go better to agents"  # how the rule for choosing a model and the hand-off note open
SESSION_TIMEOUT = 300  # seconds for one session
PLANTED = ("CLAUDE_PLUGIN_DATA", "CLAUDE_PLUGIN_ROOT", "CLAUDE_CONFIG_DIR", "CLAUDE_PROJECT_DIR", "HOME", "USERPROFILE",
           "HOMEDRIVE", "HOMEPATH")
CONTROL = "MODEL_ROUTER_PROBE_PLANTED"  # set by nothing else, so its arrival shows the block reached the hook
# Appends, per hook run, whether each name held its planted marker; never a value.
RECORD = ("import json, os, sys; out, root, names = sys.argv[1], sys.argv[2], sys.argv[3:]; "
          "open(out, 'a', encoding='utf-8').write(json.dumps({n: os.environ.get(n) == os.path.join(root, n) for n in names}) + '\\n')")
seen: list = []


def events(model: str, block: dict, number: int, tokens: int = 1) -> bytes:
    """One assistant message as the Messages API streams it."""
    if block["type"] == "text":
        start, delta, stop = {**block, "text": ""}, {"type": "text_delta", "text": block["text"]}, "end_turn"
    else:
        start, stop = {**block, "id": f"toolu_{number:02d}", "input": {}}, "tool_use"
        delta = {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
    rows = [{"type": "message_start", "message": {
                "id": f"msg_{number}", "type": "message", "role": "assistant", "model": model, "content": [],
                "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": tokens, "output_tokens": 1}}},
            {"type": "content_block_start", "index": 0, "content_block": start},
            {"type": "content_block_delta", "index": 0, "delta": delta}, {"type": "content_block_stop", "index": 0},
            {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 3}},
            {"type": "message_stop"}]
    return "".join(f"event: {row['type']}\ndata: {json.dumps(row)}\n\n" for row in rows).encode()


def says(text: str) -> dict:
    return {"type": "text", "text": text}


def start(kind: str, prompt: str) -> dict:
    """The call that starts an agent."""
    return {"type": "tool_use", "name": "Agent", "input": {"subagent_type": kind, "description": "do a part", "prompt": prompt}}


def run_it(command: str, shell: str) -> dict:
    return {"type": "tool_use", "name": shell, "input": {"command": command, "description": "Run it"}}


def held_answer(messages: list, shell: str) -> tuple[str, dict]:
    """The held pass: the main conversation forks itself, and the fork works until its conversation is summarized."""
    text = json.dumps(messages)
    if "detailed summary of the conversation" in json.dumps(messages[-2:]):  # a model can get a note after the prompt
        return "summary", says(f"<summary>{HELD} {SUMMED}</summary>")
    if SUMMED in text:
        return "fork", says("Done.")
    if "fork-boilerplate" in text:
        return "fork", run_it(f"echo part{text.count('echo part')}", shell)
    return "main", says("All done.") if '"tool_result"' in text else start("fork", "Do your part, then report.")


def answer(body: dict) -> tuple[str, dict]:
    """Who is asking, and the model's next message for it."""
    messages = body["messages"]
    text, first = json.dumps(messages), json.dumps(messages[0])
    shell = "Bash" if any(tool["name"] == "Bash" for tool in body["tools"]) else "PowerShell"
    if HELD in text:
        return held_answer(messages, shell)
    if crew := next((name for name in CREW_RUNS if f"{CREW} {name} " in first), None):
        return crew, says("Done.")
    results = text.count('"tool_result"')
    if MARK in first:
        return "agent", says("Done.") if results else run_it(COMMANDS[shell], shell)
    steps = [start(AGENT, f"{MARK} Write {MADE} with a shell command, then report.")]
    if CREW in text:
        steps = [start(name, f"{CREW} {name} does its part, then reports.") for name in CREW_RUNS]
    elif LONG in text:  # FULL calls reach the line, so the note comes with the last of them
        steps = [*[run_it(BIG, shell)] * FULL, run_it(f"echo {PAST}", shell), *steps]
    return "main", steps[results] if results < len(steps) else says("All done.")


def results(body: dict) -> list:
    """The text of each tool result in a request, in order."""
    parts = [part for message in body["messages"] if isinstance(message["content"], list) for part in message["content"]]
    return [content if isinstance(content := part.get("content"), str) else json.dumps(content) for part in parts if part["type"] == "tool_result"]


def guide_in(body: dict) -> str:
    """The rule for choosing a model as it stands under the list of agents, every time it stands in a request. None where a tool's description has it."""
    if any(GUIDE in tool["description"] for tool in body["tools"]):
        return ""
    texts = [text for message in body["messages"] for part in ([{"text": message["content"]}] if isinstance(message["content"], str) else message["content"]) if GUIDE in (text := part.get("text", ""))]
    return "".join(text[text.index(GUIDE):].split("\n\nThe following skills are available")[0] for text in texts)


def guided() -> bool:
    """Whether each request of the main conversation carried the rule once, word for word the same, since a change would cost the prompt
    cache, and with the two models an Opus session hands work down to."""
    held = {row["guide"] for row in seen if row["who"] == "main"}
    return len(held) == 1 and all(one.count(GUIDE) == 1 and "- `haiku`: " in one and "- `sonnet`: " in one for one in held)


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
    """The planted names a hook run received as set, from the file the hook writes, and None when no hook ran or the block
    reached none."""
    runs = [json.loads(line) for line in Path(out).read_text(encoding="utf-8").splitlines()] if os.path.exists(out) else []
    if not runs or not all(run[CONTROL] for run in runs):
        return None
    return sorted({name for run in runs for name in PLANTED if run[name]})


class LocalEndpoint(BaseHTTPRequestHandler):
    """The Messages API on this machine. Each tool's own says in `do_POST` what comes back."""

    def log_message(self, *args: object) -> None:
        pass

    def body(self) -> dict:
        return json.loads(self.rfile.read(int(self.headers["content-length"])))

    def send(self, data: bytes, kind: str = "text/event-stream", code: int = 200) -> None:
        self.send_response(code)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class Endpoint(LocalEndpoint):
    def do_POST(self) -> None:
        body = self.body()
        who, block = answer(body)
        text = json.dumps(body["messages"])
        seen.append({"who": who, "model": body["model"], "effort": body.get("output_config", {}).get("effort"),
                     "asked": ASKED_MAIN in text, "told": TOLD_MAIN in text, "early": EARLY_MAIN in text, "named": f"{TOLD_MAIN}: `{MADE}`" in text,
                     "hands_out": any(tool["name"] == "Agent" for tool in body["tools"]), "result": "".join(results(body)[-1:])[:400],
                     "said": text, "notes": text.count(NOTE), "guide": guide_in(body)})
        tokens = WINDOW if block.get("input", {}).get("command") == FILLS else 1
        self.send(events(body["model"], block, len(seen), tokens))


class LocalServer(ThreadingHTTPServer):
    def server_bind(self) -> None:
        # HTTPServer's own does a reverse DNS lookup of the host, which a local endpoint has no use for and which can stall.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


@contextlib.contextmanager
def serving(endpoint: type):
    """The variables that send a session to `endpoint`, which this machine serves meanwhile."""
    server = LocalServer(("127.0.0.1", 0), endpoint)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield {"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_address[1]}", "ANTHROPIC_API_KEY": "a-local-endpoint-takes-any-key"}
    finally:
        server.shutdown()
        server.server_close()


def session(claude: str, prompt: str, *more: str) -> list:
    """The command of one session on Opus."""
    return [claude, "-p", prompt, "--output-format", "json", "--permission-mode", "dontAsk", "--model", "opus", "--strict-mcp-config", *more]


def verdict(label: str, done, timed_out: bool, checks: dict, *facts: str) -> int:
    """Prints a line for each check, and `facts` with what the session printed where it failed; returns the exit code."""
    checks = {**checks, f"claude ended by itself, without an error (exit {'timed out' if timed_out else done.returncode})": done.returncode == 0}
    print(f"{label}:")
    for name, passed in checks.items():
        print("PASS" if passed else "FAIL", name)
    if all(checks.values()):
        return 0
    print(*facts, f"stderr: {done.stderr[-2000:]}", f"stdout: {done.stdout[-2000:]}", sep="\n")
    return 1


def run_pass(claude: str, given: dict, shell: str, long: bool = False) -> int:
    """One session with `shell` as the agent's shell, and when `long` the prompt that has the main conversation pass the line
    where the note comes with delegation on; returns the exit code."""
    seen.clear()
    with throwaway(given) as (home, work, env):
        more = ["--settings", ON] if long else []
        if not long:
            extra, out = plant(home, work)
            more = ["--plugin-dir", extra]
        if shell == "PowerShell":
            # Denying Bash turns the PowerShell tool off unless it is asked for by name.
            env["CLAUDE_CODE_USE_POWERSHELL_TOOL"] = "1"
            more += ["--disallowedTools", "Bash"]
        done, timed_out = run_limited(session(claude, LONG if long else "go", "--allowedTools", "Agent", shell, "--setting-sources", "project",
                                              "--plugin-dir", PLUGIN, *more), SESSION_TIMEOUT, cwd=work, env=env)
        config = Path(home, "config")
        counts = (record.usage(config) or {"agents": {}})["agents"].get(AGENT, {})
        told = record.told(record.books(config))
        wrote = os.path.exists(os.path.join(work, MADE))
        planted = None if long else planted_set(out)
    main, agent = ([row for row in seen if row["who"] == who] for who in ("main", "agent"))
    checks = long_checks(counts, told) if long else {
        f"the agent's {shell} wrote the file": wrote,
        "the agent ran on Sonnet at medium": bool(agent) and "sonnet" in agent[0]["model"] and agent[0]["effort"] == "medium",
        "the agent has no Agent tool to hand its work on with": bool(agent) and not any(row["hands_out"] for row in agent),
        "the plugin's store counts the call at standard": counts.get("levels") == {"standard": 1},
        "the list of agents gave Claude the rule for choosing a model, once and the same on each request": guided(),
        "the conversation held nothing of the router but that rule before the agent started": bool(main) and "Model Router" not in main[0]["said"].replace(OPENS, "", 1),
        "the main conversation was told which file the agent's shell changed": any(row["named"] for row in main),
        "the agent reported once and was not sent back": len(agent) == 2 and not any(row["told"] for row in agent),
        "the main conversation was told, with the agent's work, that no check had run on it": any(row["early"] for row in main),
        "the main conversation got the Stop check's ask": any(row["asked"] for row in main),
        "the conversation's record says it was told of the unchecked work": told == ["work"],
        "a project's env block reached a plugin's hook and set none of " + ", ".join(PLANTED) + " for it": planted == [],
    }
    return verdict("Long-turn pass" if long else f"{shell} pass", done, timed_out, checks,
                   "requests: " + json.dumps([{**row, "said": len(row["said"])} for row in seen]), f"counted: {counts}, told: {told}",
                   f"names a project's env block set for a hook: {planted}")


def kit(folder: str) -> str:
    """A marketplace in `folder` with one plugin, whose one agent names a model and an effort of its own."""
    for path, text in {".claude-plugin/marketplace.json": json.dumps({"name": "market", "owner": {"name": "probe"}, "plugins": [
                           {"name": "kit", "source": "./kit", "description": "one agent"}]}),
                       "kit/.claude-plugin/plugin.json": json.dumps({"name": "kit", "version": "1.0.0", "description": "one agent"}),
                       "kit/agents/helper.md": "---\nname: helper\ndescription: Helps.\nmodel: haiku\neffort: low\n---\nHelp.\n"}.items():
        os.makedirs(os.path.dirname(os.path.join(folder, path)), exist_ok=True)
        Path(folder, path).write_text(text, encoding="utf-8")
    return folder


def run_crew(claude: str, given: dict, effort: str | None = None) -> int:
    """One session with this plugin and another one installed from marketplaces, as a user has them, that starts each agent of CREW_RUNS,
    at Claude Code's own effort or at `effort`; returns the exit code."""
    seen.clear()
    with throwaway(given) as (home, work, env):
        for argv in (["marketplace", "add", ROOT], ["marketplace", "add", kit(os.path.join(home, "market"))],
                     ["install", "model-router@claude-code-model-router"], ["install", "kit@market"]):
            added, _ = run_limited([claude, "plugin", *argv], VERSION_TIMEOUT, cwd=work, env=env)
            if added.returncode:
                print("FAIL claude plugin", *argv, (added.stdout + added.stderr)[-500:])
                return 1
        done, timed_out = run_limited(session(claude, CREW, "--allowedTools", "Agent", "--agents", MINE, *(["--effort", effort] if effort else [])),
                                      SESSION_TIMEOUT, cwd=work, env=env)
    ran = {row["who"]: (row["model"], row["effort"]) for row in seen if row["who"] in CREW_RUNS}
    return verdict(f"Crew pass{f' at {effort}' if effort else ''}", done, timed_out, {
        **({f"the conversation ran at {effort}": {row["effort"] for row in seen if row["who"] == "main"} == {effort}} if effort else {}),
        **{f"{name} ran on {model} at {level}": name in ran and model in ran[name][0] and ran[name][1] == level
           for name, (model, level) in (CREW_OVER if effort else CREW_RUNS).items()}}, f"ran: {ran}")


def run_held(claude: str, given: dict) -> int:
    """One session on Opus under a Sonnet cap, whose fork fills its conversation in the ordinary way; returns the exit code. No hook
    hears the summary's request, so only the endpoint can tell its model."""
    seen.clear()
    with throwaway({**given, "CLAUDE_CODE_FORK_SUBAGENT": "1"}) as (_, work, env):
        done, timed_out = run_limited(session(claude, HELD, "--allowedTools", "Agent", "Bash", "PowerShell", "--plugin-dir", PLUGIN, "--settings", HOLD),
                                      SESSION_TIMEOUT, cwd=work, env=env)
    return verdict("Held pass", done, timed_out, held_checks(), f"requests: {[(row['who'], row['model']) for row in seen]}")


def held_checks() -> dict:
    """What the held pass must show, from the model of each request the endpoint got."""
    fork, summaries = ([row for row in seen if row["who"] == who] for who in ("fork", "summary"))
    return {
        "each request of a fork went out on Sonnet, the most max_tier allows": bool(fork) and all("sonnet" in row["model"] for row in fork),
        "so did the one request for the summary of its full conversation": len(summaries) == 1 and "sonnet" in summaries[0]["model"],
        "the fork went on from that summary": any(SUMMED in row["said"] for row in fork),
    }


def long_checks(counts: dict, told: list) -> dict:
    """What the long-turn pass must show: the session's results as the scripted model was sent them, and what the plugin
    counted and says it told."""
    main = [row for row in seen if row["who"] == "main"]
    back = [row["result"] for row in main]
    return {
        f"the main conversation's {FULL} shell calls of 4,000 characters each ran": sum("xxxxxxxx" in text for text in back) >= FULL,
        "the shell call after the note ran too": any(PAST in text and "Model Router" not in text for text in back),
        "the agent started once": counts.get("calls") == 1,
        "the conversation's record has the hand-off note": "note" in told,
        # A request carries the whole conversation, so the most any one carries is how many times each was given.
        "the delegation note reached the main conversation once": max((row["notes"] for row in main), default=0) == 1,
        "the rule for choosing a model stayed the same on each request": guided(),
    }


def main(argv: list = ()) -> int:
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    claude = shutil.which("claude")
    if not claude:
        print("claude is not on PATH")
        return 2
    print(versions(claude))
    with serving(Endpoint) as given:
        codes = [run_pass(claude, given, "Bash"), run_pass(claude, given, "Bash", long=True), run_crew(claude, given),
                 run_crew(claude, given, OVER), run_held(claude, given)]
        if os.name == "nt" or shutil.which("pwsh"):
            codes.append(run_pass(claude, given, "PowerShell"))
        else:
            print("PowerShell pass skipped: this is not Windows and pwsh (PowerShell 7) is not on PATH")
    return 1 if any(codes) else 0


if __name__ == "__main__":
    with sigterm_exits():
        sys.exit(main(sys.argv[1:]))
