"""Repeats, on the real Claude Code, the facts for which docs/CLAUDE_CODE_DOCS.md and docs/SECURITY.md name a case, against a local
endpoint that plays the model. No model is called and nothing is spent.

Each case below repeats one fact, and the row of the docs names it. A case runs its sessions in a throwaway home, and the cases run side by
side. All of them take at least two and a half minutes, which `progress-summary` needs alone, and longer with few cores. It needs macOS or
Linux, with `claude`, Node.js and Git on PATH.
Run it from the repository root, with the names of cases to run those alone:
python3 tools/facts.py [--list] [NAME ...]
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from pathlib import Path
from urllib.parse import unquote

from headless import run_limited, session_env, sigterm_exits, versions
from local_session import (FORKED, PLUGIN, STREAMED, LocalEndpoint, Ran, asks_summary, at_a_terminal, events, fork, message, one_prompt, results, router_options, says, seen,
                           serving, several_prompts, tool, without_mod, without_node)

GO, SUMMED = "FACTS-GO", "SUMMED-UP"
# What a gateway answers that refuses an effort in a message, or each message of the role `system`.
REFUSALS = {"effort": "messages.1.output_config: Extra inputs are not permitted", "system": "messages: Unexpected role \"system\". Allowed roles are \"user\" or \"assistant\"."}
SESSION_TIMEOUT = 120  # seconds for one session
script: dict = {}  # who makes which calls in turn, which models fail and which commands fill a window, for the session that runs. In a chat also how each prompt is sorted, and which models no request finds and which are stopped in an answer
CASES: dict = {}
# The cases that take longest, mostly since their sessions wait. They start first, or the last of them would run on alone.
LONGEST = ("progress-summary", "unranked-name", "message-wakes", "clear-words-later", "limit-set-later", "woken-order")


def case(function):
    CASES[function.__name__.replace("_", "-")] = function
    return function


def agent(mark: str, model: str | None = None, kind: str = "general-purpose", **given) -> dict:
    """An Agent call that Claude waits for, whose brief holds `mark`."""
    return tool("Agent", subagent_type=kind, description=f"Task {mark}", prompt=f"Say PROBE-{mark}-BODY.", run_in_background=False,
                **({"model": model} if model else {}), **given)


def skill(name: str) -> dict:
    return tool("Skill", skill=name)


def shell(command: str) -> dict:
    return tool("Bash", command=command, description="Run it")


def who_asks(body: dict) -> str:
    """The mark in an agent's brief or a skill's text, `summary`, `fork`, `main`, `sorter` and `effort` for the plugin's own on a prompt's model and level, or `side` for another with no tools."""
    system = json.dumps(body.get("system"))
    if "You sort the next request of a coding session" in system:
        return "sorter"
    if "You choose the effort for the next request of a coding session" in system:
        return "effort"
    messages = body["messages"]
    text, first = json.dumps(messages), json.dumps(messages[0])
    if asks_summary(messages):
        return "summary"
    mark = re.search(r"Say PROBE-([A-Z0-9-]+)-BODY", first)
    if mark and GO not in first:
        return mark[1]
    if FORKED in text:
        return "fork"
    return "main" if GO in first and body.get("tools") else "side"


def frames(stream: bytes) -> bytes:
    """An event stream of the Messages API as Bedrock sends it."""
    out = b""
    for line in stream.decode().splitlines():
        if line.startswith("data: "):
            payload = json.dumps({"bytes": base64.b64encode(line[6:].encode()).decode()}).encode()
            head = b"".join(bytes([len(name)]) + name.encode() + b"\x07" + struct.pack(">H", len(value)) + value.encode() for name, value in
                            ((":event-type", "chunk"), (":content-type", "application/json"), (":message-type", "event")))
            start = struct.pack(">II", 16 + len(head) + len(payload), len(head))
            whole = start + struct.pack(">I", zlib.crc32(start)) + head + payload
            out += whole + struct.pack(">I", zlib.crc32(whole))
    return out


def stopped(model: str, number: int, block: dict) -> bytes:
    """An answer that a safety classifier stops after `block`, as the Messages API streams it."""
    head, _, _ = events(model, block, number).decode().partition("event: message_delta")
    rows = ({"type": "message_delta", "delta": {"stop_reason": "refusal", "stop_sequence": None, "stop_details": {"type": "refusal", "category": "cyber", "explanation": "Flagged."}},
             "usage": {"output_tokens": 1}}, {"type": "message_stop"})
    return (head + "".join(f"event: {row['type']}\ndata: {json.dumps(row)}\n\n" for row in rows)).encode()


class Endpoint(LocalEndpoint):
    def do_GET(self) -> None:
        self.send(b"", "text/plain", 404)  # Bedrock is asked for its inference profiles

    def do_POST(self) -> None:
        body = self.body()
        cloud, vertex = re.match(r"/model/([^/]+)/invoke", self.path), re.search(r"/models/(.+):(?:streamR|r)awPredict", self.path)
        model, who = unquote((cloud or vertex)[1]) if cloud or vertex else body["model"], who_asks(body)
        if script.get("refuses") and any(one.get("output_config") or script["refuses"] == "system" and one["role"] == "system" for one in body["messages"]):
            script["refused"] = script.get("refused", 0) + 1
            return self.send(json.dumps({"type": "error", "error": {"type": "invalid_request_error", "message": REFUSALS[script["refuses"]]}}).encode(), "application/json", 400)
        back = results(body)
        number = self.noted(who, body, model=model, tools={one["name"]: str(one.get("description")) for one in body.get("tools", [])})
        if who == "main" and script.get("sent"):
            script["sent"].wait(SESSION_TIMEOUT)
        if any(name in model for name in script.get("gone", ()) if who != "sorter") or any(name in (f"main {model}" if who == "main" else model) for name in script["fails"] if who != "main" or name.startswith("main ")):
            return self.send(json.dumps({"type": "error", "error": {"type": "not_found_error", "message": f"model: {model}"}}).encode(), "application/json", 404)
        if who == "main" and any(name in model for name in script.get("stops", ())):
            return self.send(stopped(model, number, script.get("half") or says("HALF")))
        said = json.dumps(body["messages"])
        calls = script["calls"].get(f"{who} after" if SUMMED in said else who, [])  # those after a compaction are a list of their own
        text = f"REPORT-{who}"
        if who == "summary":  # it keeps the mark, so that the requests after it are told apart too
            mark = re.search(rf"Say PROBE-[A-Z0-9-]+-BODY|{FORKED}", said)
            text = f"<summary>{SUMMED} {mark[0] if mark else GO}</summary>"
        if who in ("sorter", "effort"):  # "opus high" answers both
            asked = said.split("<request>")[-1]
            text = next((words.split()[0 if who == "sorter" else -1] for key, words in script.get("sorts", {}).items() if key in asked), "no idea")
        block = calls[len(back)] if len(back) < len(calls) else says(text)
        if cloud or body.get("stream"):
            stream = events(model, block, number, script["fills"].get(block.get("input", {}).get("command"), 1))
            return self.send(frames(stream), "application/vnd.amazon.eventstream") if cloud else self.send(stream)
        self.send(json.dumps({"id": "msg_1", "type": "message", "role": "assistant", "model": model, "content": [block], "stop_reason": "end_turn",
                              "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}).encode(), "application/json")


class Broken(Exception):
    """A session that shows nothing: Claude Code failed or loaded no mod, or what the session needs isn't there."""


AT_WORK = {"effortLevel": "medium", "permissions": {"defaultMode": "acceptEdits", "allow": ["Agent", "Bash"]}}  # the settings of a session at a terminal, where nobody answers a question


class Home:
    """A throwaway home with a project in it, for the sessions of one case."""

    def __init__(self, folder: str, claude: str, given: dict) -> None:
        self.folder, self.claude, self.given, self.url, self.ran = folder, claude, given, given["ANTHROPIC_BASE_URL"], []
        self.work, self.config = os.path.join(folder, "work"), os.path.join(folder, "config")
        os.makedirs(self.work)
        os.makedirs(self.config)
        subprocess.run(["git", "init", "-q", self.work], check=True)
        self.hooks = without_mod(os.path.join(folder, "router"))

    def put(self, path: str, text: object, mode: int = 0o644) -> str:
        """Writes a file under the home, JSON where `text` is no string, and returns its path."""
        full = Path(self.folder, path)
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_bytes(text if isinstance(text, bytes) else (text if isinstance(text, str) else json.dumps(text)).encode())
        full.chmod(mode)
        return str(full)

    def mod(self, name: str, source: str) -> list:
        """The arguments that load a mod of one file."""
        self.put(f"{name}/.claude-plugin/plugin.json", {"name": name})
        self.put(f"{name}/hooks/hooks.json", {"modules": ["./mod.js"]})
        self.put(f"{name}/hooks/mod.js", source)
        return ["--plugin-dir", os.path.join(self.folder, name)]

    def agents(self, **models: str) -> None:
        """Agents of the project, each with the model its file names."""
        for name, model in models.items():
            self.put(f"work/.claude/agents/{name}.md", f"---\nname: {name}\ndescription: d\nmodel: {model}\n---\nHelp.\n")

    def trust(self, *folders: str) -> None:
        """Marks folders of this home as trusted, as a person at Claude Code's question would."""
        self.put("config/.claude.json", {"hasCompletedOnboarding": True, "projects": {
            os.path.join(self.folder, one): {"hasTrustDialogAccepted": True} for one in folders}})

    def prepares(self, *command: str) -> None:
        """Runs a command that a case needs before its next session. Where it fails, that session would show nothing."""
        done, late = run_limited(list(command), SESSION_TIMEOUT, cwd=self.work, env=session_env(self.folder, self.config, {}))
        if done.returncode:
            raise Broken(f"`{' '.join([os.path.basename(command[0]), *command[1:]])}` {'ran past its time limit' if late else 'failed'}: {(done.stderr or done.stdout).strip()[-400:]}")

    def worktree(self) -> None:
        """A linked worktree of the project, in the folder `tree` beside it."""
        git = ["git", "-C", self.work, "-c", "user.name=a", "-c", "user.email=a@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "first"], check=True)
        subprocess.run([*git, "worktree", "add", "-q", "--detach", os.path.join(self.folder, "tree")], check=True)

    def shown(self, ran: Ran) -> Ran:
        """The session, kept as the last one, where it shows anything."""
        self.ran.append(ran)
        if ran.broken:
            raise Broken(f"session {len(self.ran)} {ran.broken}: {(ran.err or ran.out)[-400:]}")
        return ran

    def session(self, *calls: dict, router: str | None = None, options: dict | None = None, settings: dict | None = None, managed: dict | None = None,
                model: str | None = "opus", env: dict | None = None, args: list = (), agents: dict | None = None, prompt: str = GO, fails: tuple = (),
                fills: dict | None = None, below: str = "", off: bool = False, reads: bool = False, asks: dict | None = None, sorts: dict | None = None, stops: tuple = ()) -> Ran:
        """One session whose main conversation makes `calls` in turn, and each agent of `agents` its own. `router` says what of the plugin
        runs: "mod", "hooks", "guard" (the hooks with no Node.js on PATH), or nothing. `off` says that a setting turns its hooks off.
        `reads` lets it read CLAUDE.md files, as no other does. `asks` is what an app asks of the session as it starts it, as the Agent SDK does."""
        script.update(calls={"main": list(calls), **(agents or {})}, fails=fails, fills=fills or {}, gone=(), sorts=sorts or {}, stops=stops)
        given = session_env(self.folder, self.config, {**self.given, "AWS_EC2_METADATA_DISABLED": "true", **(env or {})})
        if reads:
            del given["CLAUDE_CODE_DISABLE_CLAUDE_MDS"]
        if router == "guard":
            given["PATH"] = without_node(given["PATH"])
            if not shutil.which("sh", path=given["PATH"]):
                raise Broken("the shell guard can't run, since `sh` stands beside Node.js here")
        flags = {**(settings or {}), **router_options(options)}
        plugin = {"mod": PLUGIN, "hooks": self.hooks, "guard": self.hooks}.get(router)
        talk = [{"type": "control_request", "request_id": "start", "request": {"subtype": "initialize", **(asks or {})}}, message(prompt)]
        argv = [self.claude, "-p", *([prompt, "--output-format", "json"] if asks is None else STREAMED), "--permission-mode", "dontAsk", *(["--model", model] if model else []),
                "--allowedTools", "Agent", "Skill", "Workflow", "Read", "Bash",
                *(["--plugin-dir", plugin] if plugin else []), *(["--settings", json.dumps(flags)] if flags else []),
                *(["--managed-settings", json.dumps(managed)] if managed else []), *args]
        ran = self.shown(one_prompt(argv, SESSION_TIMEOUT, None if asks is None else "".join(json.dumps(line) + "\n" for line in talk), cwd=os.path.join(self.work, below), env=given))
        if router in ("hooks", "guard") and not off and "scripts/hook.sh opened]" not in ran.log:
            raise Broken(f"session {len(self.ran)} ran none of the settings hooks")
        return ran

    def terminal(self, *steps: str | dict, options: dict | None = None, sorts: dict, calls: tuple = (), agents: dict | None = None, stops: tuple = (), settings: dict | None = None) -> list:
        """One session at a terminal with the mod, on Claude Code's own model at medium effort where `settings` say nothing else. Each step is a prompt, a command, or the plugin's options from then on. The models that each prompt
        led to, as (who, model)."""
        script.update(calls={"main": list(calls), **(agents or {})}, fails=(), fills={}, gone=(), sorts=sorts, stops=stops)
        sets = lambda given: self.put("config/settings.json", {**AT_WORK, **(settings or {}), **router_options(given)})
        sets(options)
        self.put("config/.claude.json", {"hasCompletedOnboarding": True, "theme": "dark", "customApiKeyResponses": {"approved": [self.given["ANTHROPIC_API_KEY"][-20:]], "rejected": []},
                                         "projects": {self.work: {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True}}})

        def later(given: dict):
            return lambda: (sets(given), time.sleep(9))  # the mod reads the settings again after 8 seconds
        ran = self.shown(at_a_terminal([self.claude, "--plugin-dir", PLUGIN], SESSION_TIMEOUT, [later(step) if isinstance(step, dict) else step for step in steps],
                                       cwd=self.work, env=session_env(self.folder, self.config, self.given)))
        return [[(row["who"], row["model"]) for row in turn.rows if row["who"] in ("main", "sorter")] for turn in ran.turns]

    def chat(self, *prompts: str, sorts: dict, calls: tuple = (), agents: dict | None = None, fails: tuple = (), gone: tuple = (), stops: tuple = (), half: dict | None = None,
             sends: dict | None = None, managed: dict | None = None, options: dict | None = None, args: list = ()) -> list:
        """One session with the mod, and session_routing on where `options` say nothing else, that gets each prompt once the one before it was answered, and what each led to: its requests
        and the result Claude Code gives. `sorts` has the small model's answer to a prompt by a word in it. An answer that is stopped has `half` in it. `sends` is
        what an app asks of the session while the first request has no answer yet."""
        sent = threading.Event()
        script.update(calls={"main": list(calls), **(agents or {})}, fails=fails, fills={}, gone=gone, sorts=sorts, stops=stops, half=half, sent=sends and sent)

        def meanwhile(live) -> None:
            if sends and not sent.is_set():
                live.waits(lambda: any(row["who"] == "main" for row in seen))
                live.tells(json.dumps({"type": "control_request", "request_id": "sends", "request": sends}) + "\n")
                live.waits(lambda: b'"control_response"' in live.said)
                sent.set()
        argv = [self.claude, "-p", "--permission-mode", "dontAsk", "--allowedTools", "Agent", "Bash", "--plugin-dir", PLUGIN,
                "--settings", json.dumps({"model": "opus", **router_options(options or {"session_routing": "always"})}), *(["--managed-settings", json.dumps(managed)] if managed else []), *args]
        return self.shown(several_prompts(argv, SESSION_TIMEOUT, prompts, meanwhile, cwd=self.work, env=session_env(self.folder, self.config, self.given))).turns

    def debug(self) -> str:
        """The debug log of the last session."""
        return self.ran[-1].log


def said_in(row: dict) -> str:
    """All that a request says to the model but its system prompt and tools."""
    parts = [part for message in row["body"]["messages"] for part in ([{"text": message["content"]}] if isinstance(message["content"], str) else message["content"])]
    return "\n".join(part["text"] if "text" in part else json.dumps(part, ensure_ascii=False) for part in parts)


def signed(row: dict) -> str | None:
    """The model that a request has Claude sign a commit with, by its latest word on that."""
    return (re.findall(r"Co-Authored-By: Claude ([^<]+) <", said_in(row)) or [None])[-1]


def extends(row: dict, before: dict) -> bool:
    """Whether a request has all that an earlier one said as it was, and adds to it: what the prompt cache goes by."""
    def parts(body: dict) -> list:
        told = [part for message in body["messages"] for part in ([message["content"]] if isinstance(message["content"], str) else message["content"])]
        return [{**part, "cache_control": None} if isinstance(part, dict) else {"type": "text", "text": part, "cache_control": None} for part in (*body["tools"], *body["system"], *told)]
    now, then = parts(row["body"]), parts(before["body"])
    return now[:len(then)] == then


def listed(row: dict) -> list | None:
    """The skills that a request's list names, None where it has no list."""
    _, mark, rows = said_in(row).partition("The following skills are available for use with the Skill tool")
    return re.findall(r"^- (\S+?)(?= \(|: |$)", rows.split("\n\nToday's date")[0], re.M) if mark else None


CAP, TOP = {"max_tier": "sonnet"}, {"max_tier": "opus"}
TRY, STOPPED = shell("echo on"), "so it was stopped before its next tool call"
VARIABLE, STAGES = "CLAUDE_CODE_SUBAGENT_MODEL", "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL"
STEPPER = "export const register = on => { on('turn.step', async function* ($, e, next) { return yield* next(e.agentId ? { ...e, model: '%s' } : e) }) }"


def lines(path: str) -> list:
    return Path(path).read_text(encoding="utf-8").splitlines() if os.path.exists(path) else []


def runs(pid: str) -> bool:
    try:
        os.kill(int(pid), 0)
    except OSError:
        return False
    return True


def background(call: dict) -> dict:
    return {**call, "input": {**call["input"], "run_in_background": True}}


def stage(name: str, options: str = "") -> str:
    """A workflow of one stage."""
    return f"export const meta = {{ name: '{name}', description: 'sweep' }}\nreturn await agent('Say PROBE-STAGE-BODY.'{options})\n"


def clouds(url: str) -> dict:
    """The variables that send a session to each provider, all of which `url` plays."""
    aws = {"AWS_REGION": "us-east-1", "AWS_ACCESS_KEY_ID": "none", "AWS_SECRET_ACCESS_KEY": "none", "AWS_ENDPOINT_URL": url}
    return {"the Anthropic API": {}, "Bedrock": {"CLAUDE_CODE_USE_BEDROCK": "1", "ANTHROPIC_BEDROCK_BASE_URL": url, **aws},
            "Mantle": {"CLAUDE_CODE_USE_MANTLE": "1", "ANTHROPIC_BEDROCK_MANTLE_BASE_URL": url, **aws},
            "Foundry": {"CLAUDE_CODE_USE_FOUNDRY": "1", "ANTHROPIC_FOUNDRY_BASE_URL": url + "/anthropic", "ANTHROPIC_FOUNDRY_API_KEY": "none"},
            "Google Cloud's Agent Platform": {"CLAUDE_CODE_USE_VERTEX": "1", "ANTHROPIC_VERTEX_BASE_URL": url + "/v1", "CLAUDE_CODE_SKIP_VERTEX_AUTH": "1",
                                              "CLOUD_ML_REGION": "global", "ANTHROPIC_VERTEX_PROJECT_ID": "none"},
            "Claude Platform on AWS": {"CLAUDE_CODE_USE_ANTHROPIC_AWS": "1", "ANTHROPIC_AWS_BASE_URL": url, "CLAUDE_CODE_SKIP_ANTHROPIC_AWS_AUTH": "1",
                                       "ANTHROPIC_AWS_WORKSPACE_ID": "none", "AWS_REGION": "us-east-1"},
            "Google Cloud": {"CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD": "1", "ANTHROPIC_GOOGLE_CLOUD_BASE_URL": url, "CLAUDE_CODE_SKIP_ANTHROPIC_GOOGLE_CLOUD_AUTH": "1",
                             "ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID": "none", "ANTHROPIC_GOOGLE_CLOUD_PROJECT": "none", "ANTHROPIC_GOOGLE_CLOUD_LOCATION": "global"}}


# What Claude Code does: docs/CLAUDE_CODE_DOCS.md.

@case
def built_in_agents(h):
    """The built-in agents run on models of their own, whatever CLAUDE_CODE_SUBAGENT_MODEL names, unless the lists close theirs."""
    own = {VARIABLE: "haiku"}
    calls = [agent(kind.upper(), kind=kind) for kind in ("Plan", "Explore", "statusline-setup")]
    ran = h.session(*calls, model="fable", env=own)
    yield "in a Fable session Plan runs on Fable", ran.on("PLAN", "fable")
    yield "Explore on Opus", ran.on("EXPLORE", "opus")
    yield "and statusline-setup on Sonnet", ran.on("STATUSLINE-SETUP", "sonnet")
    ran = h.session(*calls, env=own)
    yield "in an Opus session Plan and Explore run on Opus", ran.on("PLAN", "opus") and ran.on("EXPLORE", "opus")
    for env, model in ((own, "haiku"), ({}, "opus")):
        ran = h.session(calls[2], settings={"availableModels": ["opus", "haiku"]}, env=env)
        yield f"with Sonnet closed {'the variable gives' if env else 'the session gives'} statusline-setup {model}", ran.on("STATUSLINE-SETUP", model)


@case
def session_version(h):
    """An alias of the session's own family runs the session's version whatever its pin says. `best`, a `[1m]` name and one in a variable go by the pin."""
    pin = {"ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-opus-4-8"}
    h.agents(plain="opus", best="best", long="opus[1m]")
    ran = h.session(agent("CALL", "opus"), *(agent(kind.upper(), kind=kind) for kind in ("plain", "best", "long")), model="claude-opus-5-5", env=pin)
    yield "opus on a call and in a file is the session's version", ran.on("CALL", "opus-5-5") and ran.on("PLAIN", "opus-5-5")
    yield "best and opus[1m] in a file are the pin's", ran.on("BEST", "opus-4-8") and ran.on("LONG", "opus-4-8")
    ran = h.session(agent("NONE"), model="claude-opus-5-5", env={**pin, VARIABLE: "opus"})
    yield "opus in the variable is the pin's", ran.on("NONE", "opus-4-8")


@case
def unknown_family(h):
    """On a cloud provider a named `opus` with no pin runs the session's own model where that one's name has no family in it. The shell guard goes by the name, the hooks pass it by and the mod sends an ID."""
    call, cloud = agent("A", "opus"), clouds(h.url)["Bedrock"]
    pin = {"ANTHROPIC_DEFAULT_OPUS_MODEL": "us.anthropic.claude-opus-4-8"}
    for label, model, more in (("with no plugin", "my-own-model", {}), ("with a pin", "claude-opus-4-8", {"env": {**cloud, **pin}}), ("with the guard", "my-own-model", {"router": "guard", "options": TOP}),
                               ("with the hooks", "claude-sonnet", {"router": "hooks", "options": TOP}), ("with the mod", "claude-opus", {"router": "mod", "options": TOP})):
        yield f"{label} it runs on {model}", h.session(call, model="my-own-model", **{"env": cloud, **more}).on("A", model)
    yield "and on the Anthropic API on Opus", h.session(call, model="my-own-model").on("A", "claude-opus")


# The effort that a run goes on at where it began at high and a mod asks for low from its second request on, by the model: those under `high` keep what it began at.
HELD = {"high": ("claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-6", "claude-opus-5-5", "claude-sonnet-5-6", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-mythos-5-2"),
        "low": ("claude-fable-5", "claude-opus-5", "claude-opus-4-8", "claude-sonnet-5", "claude-mythos-5-1", "my-own-model")}


@case
def run_effort(h):
    """From Fable 5.1, Mythos 5.2, Opus 5.5, Sonnet 5.5 and Haiku 5.5 on, Claude Code sends each request of an agent's run at the effort of the first, whatever a mod returns for a later one. A message that reaches it at work changes nothing, and one after it ended starts another run. A skill that it runs ends that, whether it names an effort or not, and so does a `SubagentStop` hook that sends it on. An older model gets the effort of each, and so does any with experimental betas off."""
    lowers = "export const register = on => { on('turn.step', async function* ($, e, next) { return yield* next(e.agentId && e.index > 0 ? { ...e, effort: 'low' } : e) }) }"
    for model, later in ((model, later) for later, models in HELD.items() for model in models):
        ran = h.session(agent("A"), model=model, args=["--effort", "high", *h.mod("lowers", lowers)], agents={"A": [shell("echo 1"), shell("echo 2")]})
        yield f"{model} goes on at {later}", ran.efforts("A") == ["high", later, later]
    ran = h.session(agent("A"), args=["--effort", "high", *h.mod("lowers", lowers)], agents={"A": [shell("echo 1"), shell("echo 2")]}, env={"CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS": "1"})
    yield "with experimental betas off each request has its own", ran.efforts("A") == ["high", "low", "low"]
    for name, line in (("tidy", ""), ("medium", "effort: medium\n")):
        h.put(f"work/.claude/skills/{name}/SKILL.md", f"---\nname: {name}\ndescription: d\n{line}---\nGo on.\n")
        ran = h.session(agent("A"), args=["--effort", "high", *h.mod("lowers", lowers)], agents={"A": [shell("echo 1"), skill(name), shell("echo 2")]})
        yield f"a skill with {'an' if line else 'no'} effort that the agent runs ends that", ran.efforts("A") == ["high", "high", "low", "low"]
    once = "if [ -e ../stopped ]; then exit 0; fi; touch ../stopped; echo '{\"decision\": \"block\", \"reason\": \"Go on.\"}'"
    ran = h.session(agent("A"), args=["--effort", "high", *h.mod("lowers", lowers)], agents={"A": [shell("echo 1")]}, settings={"hooks": {"SubagentStop": [{"hooks": [{"type": "command", "command": once}]}]}})
    yield "so does a SubagentStop hook that sends it on", ran.efforts("A") == ["high", "high", "low"]
    told = tool("SendMessage", to="worker", message="Go on.", summary="go on")
    ran = h.session(background(agent("A", name="worker")), shell("sleep 1"), told, shell("sleep 3"), args=["--effort", "high", "--allowedTools", "SendMessage", *h.mod("lowers", lowers)],
                    agents={"A": [shell("echo 1"), shell("sleep 3"), shell("echo 2"), shell("echo 3")]})
    has = ["Go on." in said_in(row) for row in ran.of("A")]
    yield "a message that reaches it at work doesn't", ran.efforts("A") == ["high"] * 5 and has[0] is False and has[-1] is True
    counts = "export const register = on => { let count = 0; on('turn.step', async function* ($, e, next) { return yield* next(e.agentId && count++ ? { ...e, effort: 'low' } : e) }) }"
    ran = h.session(agent("A", name="worker"), told, shell("sleep 3"), args=["--effort", "high", "--allowedTools", "SendMessage", *h.mod("counts", counts)], agents={"A": [shell("echo 1")]})
    yield "one to an agent that ended starts a run with an effort of its own", ran.efforts("A") == ["high", "high", "low"] and "Go on." in said_in(ran.of("A")[-1])


@case
def turn_effort(h):
    """On the models that `run-effort` names, Claude Code sends each request of a turn at the effort of the first that got an answer, whatever a mod returns for a later one, also where that goes to another of them. It goes by the name before `modelOverrides`, and for an alias by what its variable names. Something new that is said to Claude ends the hold: a message typed over the turn, a skill that it calls, with an effort or not, unless that forks, and a Stop hook that sends it on. What an agent in the background tells it at work doesn't, nor does a message that a hook drops. An answer that a safety classifier stops ends it too. A prompt that `session_routing` had moved keeps its effort where plan mode brings it back to the session's own model in mid-turn, and the next one has that model's own again."""
    opus, sonnet = "claude-opus-5-6", "claude-sonnet-5-6"
    work = (shell("echo 1"), shell("echo 2"))
    low, high = "{ ...e, effort: 'low' }", "{ ...e, effort: 'high' }"
    raises = f"e.index ? {high} : {low}"

    def sends(what: str, more: str = "") -> list:
        """The arguments of a mod that sends on `what` for each request of the main conversation, in a session at medium effort."""
        return ["--effort", "medium", *h.mod("sends", "export const register = on => { on('turn.step', async function* ($, e, next) { return yield* next(%s) }); %s }" % (what, more))]

    def ran(what: str, *calls: dict, more: str = "", model: str = opus, **how) -> list:
        """The requests of a session, as (model, effort)."""
        done = h.session(*(calls or work), model=model, args=sends(what, more), **how)
        return list(zip(done.models(), done.efforts("main")))
    efforts = lambda *how, **more: [effort for _, effort in ran(*how, **more)]  # noqa: E731
    for model, later in ((model, "low" if later == "high" else "high") for later, models in HELD.items() for model in models):
        yield f"{model} goes on at {later}", ran(raises, model=model) == [(model, "low"), (model, later), (model, later)]
    yield "with experimental betas off each request has its own", efforts(raises, env={"CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS": "1"}) == ["low", "high", "high"]
    yield "but not where that variable is 0", efforts(raises, env={"CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS": "0"}) == ["low"] * 3
    for name, to, later in ((opus, "claude-opus-5", "low"), ("claude-opus-5", opus, "high")):
        yield f"{name} goes on at {later} where modelOverrides makes it {to}", ran(raises, model=name, settings={"modelOverrides": {name: to}}) == [(to, "low"), (to, later), (to, later)]
    for to, later in (("claude-opus-5", "high"), ("claude-opus-5-5", "low"), ("my-own-model", "high")):
        yield f"an alias whose variable names {to} goes on at {later}", ran(raises, model="opus", env={"ANTHROPIC_DEFAULT_OPUS_MODEL": to}) == [(to, "low"), (to, later), (to, later)]
    first = f"e.index ? {high} : {{ ...e, model: '%s', effort: 'low' }}"
    each = lambda *asked: f"{{ ...e, ...{json.dumps([{'model': name, 'effort': effort} for name, effort in asked])}[e.index] }}"  # noqa: E731
    yield "another of them goes on at that of the first", ran(first % sonnet) == [(sonnet, "low"), (opus, "low"), (opus, "low")]
    old = "claude-sonnet-5"
    yield "after an older one the turn keeps the effort of the first that isn't", ran(each((old, "low"), (opus, "high"), (opus, "low"))) == [(old, "low"), (opus, "high"), (opus, "high")]
    yield "and an older one between two others changes nothing", ran(each((opus, "low"), (old, "high"), (opus, "high"))) == [(opus, "low"), (old, "high"), (opus, "low")]
    yield "but where the answer of the older one is stopped, the hold ends", ran(each((opus, "low"), (old, "high"), (opus, "high"), (opus, "high")), stops=(old,))[:3] == [(opus, "low"), (old, "high"), (opus, "high")]
    yield "where the first gets no answer, nothing holds yet", efforts(first % sonnet, model="opus", fails=("main claude-sonnet",)) == ["low", "high", "high", "high"]
    later = f"e.index === 0 ? {low} : e.index === 1 ? {{ ...e, model: '{sonnet}' }} : {high}"
    yield "where a later one gets none, that of the first does", efforts(later, model="opus", fails=("main claude-sonnet",)) == ["low"] * 4
    yield "an answer that is stopped ends the hold", ran(later, stops=("sonnet",))[:3] == [(opus, "low"), (sonnet, "low"), (opus, "high")]
    for name, line in (("tidy", ""), ("low", "effort: low\n"), ("xhigh", "effort: xhigh\n")):
        h.put(f"work/.claude/skills/{name}/SKILL.md", f"---\nname: {name}\ndescription: d\n{line}---\nGo on.\n")
    yield "a skill with no effort that Claude calls ends it", efforts(raises, work[0], skill("tidy"), work[1]) == ["low", "low", "high", "high"]
    h.put("work/.claude/skills/apart/SKILL.md", fork("PROBE-F-BODY", "opus"))
    yield "one that starts an agent of its own doesn't", efforts(raises, work[0], skill("apart"), work[1]) == ["low"] * 4
    for level in ("low", "xhigh"):
        yield f"one with an effort sets {level} for the rest of the turn", efforts("e", work[0], skill(level), work[1]) == ["medium", "medium", level, level]
    again = "let isOn; on('classic.Stop', async ($, e, next) => { const done = await next(e); if (isOn) return done; isOn = true; return { ...done, additionalContext: ['Check it.'] } })"
    yield "a Stop hook that sends Claude on ends it", efforts(raises, work[0], more=again) == ["low", "low", "high"]
    heard = h.session(background(agent("A")), shell("sleep 5"), work[0], model=opus, args=sends(f"e.agentId ? e : {raises}"), agents={"A": [tool("SendMessage", to="main", message="Halfway.", summary="half")]}, settings={"permissions": {"allow": ["SendMessage"]}})
    told = said_in(heard.of("main")[2])
    yield "a message from an agent and the notice that it is done don't", heard.efforts("main")[:4] == ["low"] * 4 and "Halfway." in told and "<task-notification>" in told

    def typed(drops: bool) -> Ran:
        """The turn over which a message is typed, which a hook lets through or drops."""
        sent = threading.Event()
        script.update(calls={"main": list(work)}, fails=(), fills={}, gone=(), sorts={}, stops=(), half=None, sent=sent)

        def types(live) -> None:
            live.waits(lambda: any(row["who"] == "main" for row in seen))
            live.tells(json.dumps(message("and this")) + "\n")
            time.sleep(1)  # nothing says that Claude Code has read it
            sent.set()
        drop = "on('prompt.submit', async ($, e, next) => { if (e.text !== 'and this') return next(e); $.ui.log('DROPPED', { to: 'debug' }); return { drop: 'no' } })"
        argv = [h.claude, "-p", "--permission-mode", "dontAsk", "--model", opus, "--allowedTools", "Bash", *sends(raises, drop if drops else "")]
        return h.shown(several_prompts(argv, SESSION_TIMEOUT, [GO], types, cwd=h.work, env=session_env(h.folder, h.config, h.given))).turns[0]
    for drops, later, label in ((False, "high", "a message typed over the turn ends it"), (True, "low", "one that a hook drops doesn't")):
        over = typed(drops)
        yield label, over.efforts("main") == ["low", later, later] and ("and this" in said_in(over.of("main")[1]), "DROPPED" in h.debug()) == (not drops, drops)
    h.put("config/settings.json", {"modelSettings": {"opus": {"effortLevel": "xhigh"}}})
    moved, then = h.chat(f"{GO} list", f"{GO} list more", sorts={"list": "sonnet"}, calls=(TRY, TRY), sends={"subtype": "set_permission_mode", "mode": "plan"})
    yield "a moved prompt that plan mode brings back stays at its effort", list(zip(moved.models(), moved.efforts("main"))) == [(sonnet, "medium"), (opus, "medium"), (opus, "medium")]
    yield "and the next one has the session's own", then.models() == [opus] and then.efforts("main") == ["xhigh"]


@case
def saved_efforts(h):
    """In `modelSettings` the entry for the version that runs sets the effort before one for an alias, then the first one written does. `best` counts for Opus and `opusplan` for Sonnet. The lowest cap holds."""
    for model, version in (("opus", "claude-opus-5-6"), ("sonnet", "claude-sonnet-5-6")):
        mode = {"opus": "best", "sonnet": "opusplan"}[model]
        for names, runs in (((model, version), 1), ((version, model), 0), ((mode, model), 0), ((model, mode), 0)):
            for key, levels, args in (("effortLevel", ("low", "high"), []), ("effortLevel", ("high", "low"), []), ("maxEffortLevel", ("low", "high"), ["--effort", "xhigh"]), ("maxEffortLevel", ("high", "low"), ["--effort", "xhigh"])):
                effort = levels[runs] if key == "effortLevel" else "low"
                ran = h.session(model=model, args=args, settings={"modelSettings": {name: {key: level} for name, level in zip(names, levels)}})
                yield f"{key} with {names[0]} at {levels[0]} and {names[1]} at {levels[1]} sends {effort}", ran.efforts("main") == [effort]


@case
def unset_effort(h):
    """With CLAUDE_CODE_EFFORT_LEVEL at `auto` or `unset` no effort is sent. Where `maxEffortLevel` caps it, Claude Code's own default is, held to the cap."""
    for value in ("auto", "unset"):
        for cap, effort in ((None, None), ("max", None), ("high", "medium"), ("low", "low")):
            ran = h.session(env={"CLAUDE_CODE_EFFORT_LEVEL": value}, settings={"maxEffortLevel": cap} if cap else None)
            yield f"{value} with a cap of {cap} sends {effort}", ran.efforts("main") == [effort]


@case
def handed_effort(h):
    """An agent hands on an effort somebody set for it. Where nobody did, the one it starts takes the session's, whatever a mod sends for its own requests. The router holds that one too. One on another model takes its own level, but the effort the settings hooks wrote on the first one's call goes on to it. One on a model that takes no effort hands on what a skill set for the turn, before CLAUDE_CODE_SUBAGENT_EFFORT."""
    calls = {"A": [agent("B")]}
    h.put("config/settings.json", router_options({"prompt_effort": "off"}))  # the main conversation keeps the session's, so that what an agent hands on shows alone

    def ran(first: dict, **more) -> dict:
        return {row["who"]: row["effort"] for row in h.session(first, agents=calls, args=["--effort", "xhigh"], **more).rows}
    for label, more, kept in (("with no plugin", {}, "xhigh"), ("with the mod", {"router": "mod"}, "high"), ("with the hooks", {"router": "hooks"}, "high"),
                              ("with a saved agent_effort of session", {"router": "mod", "options": {"agent_effort": "session"}}, "xhigh")):
        yield f"{label} both run at {kept} in a session at xhigh", ran(agent("A"), **more) == {"main": "xhigh", "A": kept, "B": kept}
    for own, other in (("opus", "sonnet"), ("opus", "haiku"), ("fable", "opus")):
        for label, router, first, second in (("with no plugin", None, "xhigh", "medium"), ("with the mod", "mod", "high", "medium"), ("with the hooks", "hooks", "high", "high")):
            rows = h.session(agent("A"), agents={"A": [agent("B", other)]}, model=own, args=["--effort", "xhigh"], router=router).rows
            yield f"{label} an agent on {other} that one on {own} starts runs at {second}", {row["who"]: row["effort"] for row in rows} == {"main": "xhigh", "A": first, "B": second}
    h.put("work/.claude/agents/boss.md", "---\nname: boss\ndescription: d\neffort: max\n---\nHelp.\n")
    for router in (None, "mod", "hooks"):
        yield f"max in the agent's file holds for both with {router or 'no plugin'}", ran(agent("A", kind="boss"), router=router) == {"main": "xhigh", "A": "max", "B": "max"}
    h.put("work/.claude/skills/calm/SKILL.md", "---\nname: calm\ndescription: d\neffort: low\n---\nThink.\n")
    for first, second in (([], "max"), ([skill("calm")], "low")):
        rows = h.session(*first, agent("A", "haiku"), agents={"A": [agent("B", "sonnet")]}, env={"ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-haiku-4-5", "CLAUDE_CODE_SUBAGENT_EFFORT": "max"}).rows
        yield f"an agent of one on Haiku 4.5 runs at {second} {'in a turn whose skill says so' if first else 'by the variable'}", {row["who"]: row["effort"] for row in rows if row["who"] != "main"} == {"A": None, "B": second}
    rule = h.put("config/model-router.json", {"agents": {"general-purpose": {"route": False}}})
    for router in ("mod", "hooks"):
        yield f"a rule that leaves the agents alone keeps both at xhigh with the {router}", ran(agent("A"), router=router) == {"main": "xhigh", "A": "xhigh", "B": "xhigh"}
    os.remove(rule)


@case
def moved_ids(h):
    """A `modelOverrides` key moves the one ID it spells, on every provider. Beside a managed `availableModels` a user's entry moves no ID, and an alias unless it runs an older, listed version on the Anthropic API, Claude Platform on AWS or Google Cloud and the entry names no Claude model."""
    names = {"plain": "claude-sonnet-5-5", "long": "claude-sonnet-5-5[1m]", "caps": "Claude-Sonnet-5-5", "dated": "claude-sonnet-5-5-20260301",
             "cloud": "us.anthropic.claude-sonnet-5-5", "within": "claude-[1m]sonnet-5-5"}
    h.agents(**names)
    calls = [agent(kind.upper(), kind=kind) for kind in names]
    for cloud, env in clouds(h.url).items():
        ran = h.session(*calls, settings={"modelOverrides": {"claude-sonnet-5-5": "my-sonnet"}}, env=env)
        yield f"on {cloud} the ID moves, in capitals and with [1m] anywhere in it too", all(ran.on(who, "my-sonnet") for who in ("PLAIN", "LONG", "CAPS", "WITHIN"))
        yield "and no dated or provider's form of it", not any(ran.on(who, "my-sonnet") for who in ("DATED", "CLOUD"))
    for key in ("CLAUDE-sonnet-5-5", "claude-sonnet-5-5[1m]", "claude-sonnet-5-5-20260301", "us.anthropic.claude-sonnet-5-5"):
        ran = h.session(calls[0], settings={"modelOverrides": {key: "my-sonnet"}})
        yield f"the key {key} moves nothing", ran.on("PLAIN", "claude-sonnet-5-5")
    usual = h.session(agent("ALIAS", "sonnet")).models("ALIAS")[0]
    for key in (usual, f"{usual}[1m]", usual.replace("claude-", "claude-[1m]"), usual.replace("claude", "Claude"), f" {usual}"):
        ran = h.session(agent("ALIAS", "sonnet"), settings={"availableModels": ["opus", "team-s"], "modelOverrides": {key: "team-s"}})
        yield f"beside a list that closes Sonnet the key {json.dumps(key)} opens {'its alias' if key == usual else 'nothing'}", ran.on("ALIAS", "team-s" if key == usual else "opus")
    h.agents(whole="claude-[1m]opus-5-5")
    yield "an entry that names an ID whole permits it with a [1m] within", h.session(agent("WHOLE", kind="whole"), settings={"availableModels": ["haiku", "claude-opus-5-5"]}, model="haiku").on("WHOLE", "opus-5-5")
    haiku = h.session(agent("ALIAS", "haiku")).models("ALIAS")[0]
    ran = h.session(calls[0], agent("ALIAS", "haiku"), settings={"modelOverrides": {"claude-sonnet-5-5": "my-sonnet", haiku: "my-haiku"}},
                    managed={"availableModels": ["opus", "sonnet", "haiku", "my-haiku"]})
    yield "beside a managed list the alias moves", ran.on("ALIAS", "my-haiku")
    yield "and the ID doesn't", ran.on("PLAIN", "claude-sonnet-5-5")
    for cloud, env in clouds(h.url).items():
        stays = cloud in ("the Anthropic API", "Claude Platform on AWS", "Google Cloud")
        ran = h.session(agent("OLDER", "sonnet"), settings={"modelOverrides": {"claude-sonnet-5-5": "my-sonnet"}}, env=env,
                        managed={"availableModels": ["opus", "claude-sonnet-5-5", "my-sonnet"]})
        yield f"on {cloud} an alias that runs an older, listed version {'stays' if stays else 'moves'}", ran.on("OLDER", "claude-sonnet-5-5" if stays else "my-sonnet")
        if stays:
            ran = h.session(agent("OLDER", "sonnet"), settings={"modelOverrides": {"claude-sonnet-5-5": "claude-opus-5-6"}}, env=env,
                            managed={"availableModels": ["opus", "claude-sonnet-5-5"]})
            yield "but moves to a Claude model", ran.on("OLDER", "claude-opus-5-6")
    usual = h.session(agent("USUAL", "sonnet")).models("USUAL")[0]
    ran = h.session(agent("USUAL", "sonnet"), settings={"modelOverrides": {usual: "claude-opus-5-6"}}, managed={"availableModels": ["opus", "claude-sonnet-5-5"]})
    yield "the entry for its usual version moves it where the list leaves that one out", ran.on("USUAL", "claude-opus-5-6")
    for label, managed in (("a managed list leaves out", {"availableModels": ["sonnet", "haiku"]}), ("deniedModels blocks", {"deniedModels": ["opus", "team-large"]})):
        for target in ("claude-opus-5-6", "team-large"):
            ran = h.session(agent("PASSED", "sonnet"), model="haiku", settings={"modelOverrides": {usual: target}}, managed=managed)
            yield f"and one to {target}, which {label}, moves nothing", ran.on("PASSED", "claude-sonnet")
    for listed, model in (([], "opus"), (["claude-sonnet-5-5"], "claude-sonnet-5-5")):
        ran = h.session(calls[0], settings={"availableModels": ["opus", "sonnet", *listed], "modelOverrides": {"Claude-Fable-5-2": "claude-sonnet-5-5"}})
        yield f"an ID given for a model the list closes {'runs where the list names it' if listed else 'is closed too, whatever the letters of the key'}", ran.on("PLAIN", model)
    old, new = "claude-haiku-4-5-20251001", "claude-fable-5-2"
    for key in (None, usual, f"{usual}[1m]"):
        ran = h.session(agent("LOW", "haiku"), model="fable", settings={"availableModels": ["fable", old], **({"modelOverrides": {key: old}} if key else {})})
        yield f"a listed ID {f'given for {key} closes' if key else 'opens'} its own family's alias", ran.on("LOW", "fable" if key else old)
    ran = h.session(agent("LOW", "haiku"), model="fable", settings={"availableModels": ["fable", "haiku"], "modelOverrides": {f"{usual}[1m]": "haiku"}})
    yield "a listed alias opens as before", ran.on("LOW", "haiku")
    h.agents(given=new, glued="haiku45", word="team/haiku-prod")
    ran = h.session(agent("GIVEN", kind="given"), model="haiku", settings={"availableModels": ["haiku", usual], "modelOverrides": {usual: new}})
    yield "an ID given for a listed one runs, though the list doesn't name it", ran.on("GIVEN", new)
    for keys in ((usual, "claude-opus-5-6"), ("claude-opus-5-6", usual)):
        ran = h.session(agent("GIVEN", kind="given"), model="haiku", settings={"availableModels": ["haiku", usual], "modelOverrides": dict.fromkeys(keys, new)})
        yield f"given for a listed one and one that isn't, it counts as the first, {keys[0]}", ran.on("GIVEN", new if keys[0] == usual else "haiku")
    pin = {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-5-5"}
    for key in (usual, f"{usual}[1m]"):
        ran = h.session(agent("BACK", "sonnet"), model="claude-opus-5-6", env=pin, settings={"modelOverrides": {key: "claude-opus-5-6"}})
        yield f"sonnet runs the session's own model where the key {key} gives that, whatever its variable says", ran.on("BACK", "claude-opus-5-6")
    ran = h.session(agent("BACK", "sonnet"), model="fable", env=pin, settings={"modelOverrides": {usual: "claude-opus-5-6"}})
    yield "and its variable's in another session", ran.on("BACK", "claude-sonnet-5-5")
    ran = h.session(agent("GLUED", kind="glued"), agent("WORD", kind="word"), settings={"availableModels": ["haiku", "opus"]})
    yield "a listed family opens a name it stands alone in, and none that runs on in letters or digits", ran.on("WORD", "team/haiku-prod") and ran.on("GLUED", "opus")
    for more, model in (([], new), (["sonnet"], usual)):
        ran = h.session(agent("HIGH", "sonnet"), model="haiku", settings={"availableModels": ["haiku", *more, new], "modelOverrides": {f"{usual}[1m]": new}})
        yield f"beside a listed ID a key that matches none {'does nothing to a listed alias' if more else 'opens the alias of its family for that ID'}", ran.on("HIGH", model)


@case
def moved_twice(h):
    """The usual ID of an alias goes through two entries of `modelOverrides`, one behind the other, and any other ID through one. A name that is no whole ID moves nothing as a key, and a mode goes out raw from a variable."""
    sonnet, haiku = (h.session(agent("A", name)).models("A")[0] for name in ("sonnet", "haiku"))
    h.agents(exact=sonnet, old="claude-opus-4-5")
    chain = {"modelOverrides": {sonnet: haiku, haiku: "claude-fable-5-2"}}
    ran = h.session(agent("ALIAS", "sonnet"), agent("EXACT", kind="exact"), settings=chain)
    yield "an alias goes through two entries", ran.on("ALIAS", "claude-fable-5-2")
    yield "an exact ID through one", ran.on("EXACT", haiku)
    yield "and so does the ID in an alias's variable", h.session(agent("A", "sonnet"), settings=chain, env={"ANTHROPIC_DEFAULT_SONNET_MODEL": sonnet}).on("A", haiku)
    yield "a session that starts on a moved ID runs what it moves to", h.session(model=sonnet, settings=chain).on("main", haiku)
    h.trust("work")
    h.put("work/.claude/skills/part/SKILL.md", fork("PROBE-PART-BODY", "sonnet"))
    ran = h.session(agent("A", "sonnet"), skill("part"), settings={"modelOverrides": {sonnet: "haiku", haiku: "claude-fable-5-2"}})
    yield "an entry that gives an alias sends a call's out as that word", ran.models("A") == ["haiku"]
    yield "and a skill's on through that alias's own entry", ran.on("PART", "claude-fable-5-2")
    ran = h.session(agent("OLD", kind="old"), settings={"modelOverrides": {"claude-opus-4-5": "claude-haiku-4-5"}})
    yield "the key claude-opus-4-5, an ID that has a date, moves nothing without it", ran.on("OLD", "opus-4-5")
    for mode in ("best", "opusplan"):
        yield f"{mode} in an alias's variable goes out as that word", h.session(agent("A", "sonnet"), env={"ANTHROPIC_DEFAULT_SONNET_MODEL": mode}).models("A") == [mode]


@case
def answer_names(h):
    """A `turn.step` hook gets the model as it stands before the entry of `modelOverrides` for that very ID. The request goes out on what the entry gives, by which its answer and `lastRequest` in the list of agents name it. An alias on a call or of the session is settled first, by the entry for its usual ID."""
    seer = h.mod("seer", """export const register = on => {
  on('turn.step', async function* ($, e, next) {
    const done = yield* next(e)
    const row = e.agentId && (await $.agent.list()).find(one => one.id === e.agentId)
    $.ui.log('NAMES ' + JSON.stringify([e.agentId ? 'agent' : 'main', e.model, done.usage.model, row ? row.lastRequest.model : null]), { to: 'debug' })
    return done
  })
}
""")
    opus, sonnet, haiku = "claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5"
    one, two = ({"modelOverrides": moved} for moved in ({opus: sonnet}, {opus: sonnet, sonnet: haiku}))
    redo = tool("Agent", subagent_type="general-purpose", description="Redo: Task A", prompt="Say PROBE-R-BODY.", run_in_background=False)

    def names(ran) -> list:
        found = [json.JSONDecoder().raw_decode(line)[0] for line in ran.log.split("NAMES ")[1:]]
        if not found:
            raise Broken("the probe's mod heard no request")
        return [given for index, given in enumerate(found) if given not in found[:index]]

    ran = h.session(agent("A"), model=opus, settings=one, args=seer)
    yield "in a session on a full ID a hook gets that ID, and the answer and the list name what the entry gives", names(ran) == [["main", opus, sonnet, None], ["agent", opus, sonnet, sonnet]] and ran.on("A", sonnet)
    ran = h.session(agent("A"), settings=one, args=seer)
    yield "in one on the alias all of them name what the entry gives", names(ran) == [["main", sonnet, sonnet, None], ["agent", sonnet, sonnet, sonnet]] and ran.on("A", sonnet)
    ran = h.session(agent("A", "opus"), model="fable", settings=two, args=seer)
    yield "of two entries for an alias a hook gets what the first one gives", ["agent", sonnet, haiku, haiku] in names(ran) and ran.on("A", haiku)
    held = h.session(tool("Agent", subagent_type="fork", description="Do a part", prompt="Do your part.", run_in_background=False), router="mod", options={"max_tier": "opus"}, model="fable", settings=one, args=seer)
    yield "a fork that max_tier holds goes out as the alias, and its answer names what the entry gives", ["agent", "opus", sonnet, sonnet] in names(held)
    yield "and Claude isn't told that it switched models", "switched models mid-run" not in said_in(held.rows[-1])
    ran = h.session(agent("A"), redo, redo, router="mod", model=opus, settings=one)
    yield "redos climb from the model that answered, one effort level each", [(row["model"], row["effort"]) for row in ran.rows if row["who"] in ("A", "R")] == [(sonnet, effort) for effort in ("medium", "high", "xhigh")]
    yield "and Claude reads of no switch and of no redo that brought nothing", not re.search("switched models mid-run|brings nothing new", said_in(ran.rows[-1]))
    ran = h.session(agent("A", "opus"), model=opus, settings=one, env={"ANTHROPIC_DEFAULT_OPUS_MODEL": haiku})
    yield "an alias of the session's own family runs the session's ID by its entry, whatever its variable names", ran.on("A", sonnet)
    ran = h.session(agent("A"), redo, redo, redo, router="hooks", model=opus, settings=one)
    yield "the settings hooks see that model in the agent's transcript, so redos climb there too", [(row["model"], row["effort"]) for row in ran.rows if row["who"] in ("A", "R")] == [(sonnet, effort) for effort in ("medium", "high", "xhigh", "max")]
    h.put("config/settings.json", one)
    for router in ("mod", "hooks"):
        ran = h.session(agent("A"), redo, redo, router=router, options={"max_tier": "opus"}, model="fable")
        yield f"where the entry moves the alias that max_tier leaves, redos climb too ({router})", [(row["model"], row["effort"]) for row in ran.rows if row["who"] in ("A", "R")] == [(sonnet, effort) for effort in ("medium", "high", "xhigh")]
        yield f"and Claude isn't told that they bring nothing new ({router})", "brings nothing new" not in said_in(ran.rows[-1])
    h.put("config/settings.json", {"modelOverrides": {sonnet: haiku}})
    moved, = h.chat(f"{GO} list", sorts={"list": "sonnet"})
    yield "a conversation that session_routing moves to Sonnet goes out on what the entry for Sonnet gives, as does the request that sorts", moved.on("main", haiku) and moved.on("sorter", haiku)


@case
def odd_session(h):
    """An alias whose family's name stands in the session's own model name may run on that one, and under a limit no hook lets it, where a project gave the name."""
    h.trust("work")
    h.agents(alias="opus")
    h.put("work/.claude/skills/part/SKILL.md", fork("PROBE-PART-BODY", "opus"))
    calls = agent("CALL", "opus"), agent("FILE", kind="alias"), skill("part")
    entry, variable = {"modelOverrides": {"claude-fable-5-2": "my-opus"}}, {"env": {"ANTHROPIC_DEFAULT_FABLE_MODEL": "my-opus"}}
    for provider, by, given, odd in (("the Anthropic API", "an override", entry, ()), ("Foundry", "an override", entry, ("PART",)),
                                     ("the Anthropic API", "a variable", variable, ("CALL", "FILE")), ("Foundry", "a variable", variable, ("CALL", "FILE", "PART"))):
        h.put("work/.claude/settings.json", given)
        env = clouds(h.url)[provider]
        ran = h.session(*calls, model="fable", env=env)
        yield f"in a session on my-opus by {by} ({provider}), it takes {' and '.join(odd) or 'no agent'}", ran.on("main", "my-opus") and all(ran.on(who, "my-opus" if who in odd else "claude-opus-5") for who in ("CALL", "FILE", "PART"))
        for router in ("hooks", "mod"):
            held = h.session(*calls, router=router, options=TOP, model="fable", env=env)
            yield f"and under max_tier none ({router})", not any("my-opus" in row["model"] for row in held.rows if row["who"] in ("CALL", "FILE", "PART"))


@case
def named_agent(h):
    """Under `claude -p` a named agent is no teammate, with agent teams on too: its report comes back to the call."""
    call = agent("MATE", "sonnet", name="mate")
    ran = h.session(call, env={"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"})
    yield "teams are on, so the Agent tool takes a team", "team_name" in json.dumps(next(one for one in ran.rows[0]["body"]["tools"] if one["name"] == "Agent"))
    yield "the call waits for the report", ran.on("MATE", "sonnet") and "REPORT-MATE" in ran.results[0]


@case
def workflow_variable(h):
    """CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs each stage on its model, whatever model or agent the stage names, unless a project sets it."""
    for name, options in (("names", ", { model: 'fable' }"), ("explores", ", { agentType: 'Explore', model: 'fable' }")):
        h.put(f"work/.claude/workflows/{name}.js", stage(name, options))
    call, closed = tool("Workflow", name="names"), {"availableModels": ["opus", "haiku", "fable"]}
    yield "a stage that names Fable runs on it", h.session(call).on("STAGE", "fable")
    yield "and on Sonnet where the variable says so", h.session(call, env={STAGES: "sonnet"}).on("STAGE", "sonnet")
    yield "a stage of a built-in agent does too", h.session(tool("Workflow", name="explores"), env={STAGES: "sonnet"}).on("STAGE", "sonnet")
    yield "inherit counts as unset", h.session(call, env={STAGES: "inherit"}).on("STAGE", "fable")
    yield "with its model closed, a stage runs on the session's", h.session(call, env={STAGES: "sonnet"}, settings=closed).on("STAGE", "opus")
    yield "or on that of the other variable", h.session(call, env={STAGES: "sonnet", VARIABLE: "haiku"}, settings=closed).on("STAGE", "haiku")
    h.put("work/.claude/settings.json", {"env": {STAGES: "sonnet"}})
    yield "a project's settings can't set it", h.session(call).on("STAGE", "fable")


@case
def allow_list(h):
    """What an entry of `availableModels` permits, with and without `availableModelsMatch`."""
    h.agents(old="claude-opus-4-8", opus="opus", mythos="claude-mythos-5", fable="claude-fable-5-2", sonnet="sonnet", version="claude-sonnet-5-5")

    def ran(entry: str, *kinds: str, **more):
        return h.session(*(agent(kind.upper(), kind=kind) for kind in kinds), model="haiku", managed={"availableModels": [entry, "haiku"], **more})
    for label, more in (("", {}), (" under exact too", {"availableModelsMatch": "exact"})):
        found = ran("claude-opus", "old", "opus", "sonnet", **more)
        yield f"claude-opus permits every Opus{label}", found.on("OLD", "opus-4-8") and found.on("OPUS", "opus") and found.on("SONNET", "haiku")
    yield "mythos permits its own versions", ran("mythos", "mythos").on("MYTHOS", "mythos-5")
    yield "but not under exact", ran("mythos", "mythos", availableModelsMatch="exact").on("MYTHOS", "haiku")
    for match, model in (("prefix", "fable"), (None, "fable"), ("exact", "haiku"), ("strict", "haiku"), (5, "haiku")):
        found = ran("claude-fable-5", "fable", availableModelsMatch=match)
        yield f"with a match of {json.dumps(match)}, claude-fable-5 {'permits' if model == 'fable' else 'closes'} Fable 5.2", found.on("FABLE", model)
    found = ran("best", "opus", "sonnet")
    yield "best opens Opus alone", found.on("OPUS", "opus") and found.on("SONNET", "haiku")
    found = ran("opusplan", "opus", "sonnet", "version")
    yield "opusplan opens the alias sonnet, and neither Opus nor a version of Sonnet", \
        found.on("SONNET", "sonnet") and found.on("OPUS", "haiku") and found.on("VERSION", "haiku")
    found = ran("default", "opus", "sonnet")
    yield "default opens nothing", found.on("OPUS", "haiku") and found.on("SONNET", "haiku")
    for entry in ("best", "opusplan", "default"):
        found = ran(entry, "opus", "sonnet", availableModelsMatch="exact")
        yield f"under exact, {entry} opens nothing", found.on("OPUS", "haiku") and found.on("SONNET", "haiku")


@case
def odd_lists(h):
    """What an odd entry of a project's `availableModels`, or of `deniedModels`, does to the alias of the family in it, and that none lifts a limit on either of the router's paths."""
    tiers = ("sonnet", "opus", "fable")

    def ran(entries: list, managed: bool = False):
        h.put("work/.claude/settings.json", {} if managed else {"availableModels": ["haiku", *tiers, *entries]})
        return h.session(*(agent(tier.upper(), tier) for tier in tiers), model="haiku", **({"managed": {"deniedModels": entries}} if managed else {}))

    def three(texts: tuple, managed: bool = False):
        """One session for three texts, each with a family of its own in the place of `{}`."""
        for at in range(0, len(texts), 3):
            some = list(zip(tiers, texts[at:at + 3]))
            found = ran([text.replace("{}", tier) for tier, text in some], managed)
            yield from ((text, found.on(tier.upper(), tier), found.on(tier.upper(), "haiku")) for tier, text in some)
    h.trust("work")
    for text, _, closed in three(("[{}", "a[{}-5-5", "[1m]{}-5-5", "x" * 200 + "-{}-4-5", "\x1f{}", "{}-", "claude-{}-9-9", "claude-{}-5-5-20990101", "x{}-5", "claude-{}-5.5", "{}-latest", "claude-9-{}")):
        yield f"{text[-24:]!r} closes the alias", closed
    for text, opened, _ in three(("{}[x]", "{}[", "{}[x]-5-5", "{}5", "{}.5", "{}{}", "{}x-{}", "[{}]", "{}\x1f", "{}[1M]", "\ufeff{}", "claude-{}")):
        yield f"{text!r} leaves it open", opened
    found = ran([*(f"x{at}" for at in range(300)), "my-sonnet"])
    yield "so does one that stands after 300 others", found.on("SONNET", "haiku") and found.on("OPUS", "opus")
    for text, _, closed in three(("[1m]{}", "{} [1m]", "{}[1m][1m]"), True):
        yield f"{text!r} denies the family", closed
    h.agents(sonnet="claude-sonnet-5-5", opus="claude-opus-5-5", fable="claude-fable-5-1")
    for entries in (["sonnet-5-5", "opus-05-05", "fable-5-1"], ["claude-5-sonnet", "opus-5"]):
        found = h.session(*(agent(name.upper(), kind=name) for name in tiers[:len(entries)]), model="haiku", managed={"deniedModels": entries})
        yield f"{' and '.join(entries)} deny the versions they name", all(found.on(name.upper(), "haiku") for name in tiers[:len(entries)])
    h.put("work/.claude/skills/part/SKILL.md", fork("PROBE-PART-BODY", "fable"))
    for text in ("[sonnet", "x" * 200 + "-sonnet-4-5", "claude-sonnet-9-9"):
        h.put("work/.claude/settings.json", {"availableModels": ["haiku", *tiers, text]})
        for router in ("hooks", "mod"):
            found = h.session(agent("A", "sonnet"), agent("B"), skill("part"), router=router, options=CAP)
            yield f"and with {text[-24:]!r} no agent passes max_tier ({router})", not any("opus" in row["model"] or "fable" in row["model"] for row in found.rows if row["who"] in ("A", "B", "PART"))


@case
def deny_list(h):
    """What an entry of `deniedModels` blocks."""
    names = {"old": "claude-opus-4-8", "long": "claude-opus-4-8[1m]", "bare": "claude-opus", "five": "claude-fable-5", "dated": "claude-fable-5-20260609",
             "later": "claude-fable-5-1", "newest": "claude-fable-5-2"}
    h.agents(**names)

    def ran(entry: str, *kinds: str):
        return h.session(*(agent(kind.upper(), kind=kind) for kind in kinds), model="haiku", managed={"deniedModels": [entry]})
    found = ran("claude-opus", "old", "bare")
    yield "claude-opus blocks that name alone", found.on("BARE", "haiku") and found.on("OLD", "opus-4-8")
    for entry in ("claude-opus-4-8[1m]", "claude-opus-4-8"):
        found = ran(entry, "old", "long")
        yield f"{entry} blocks the model with and without [1m]", found.on("OLD", "haiku") and found.on("LONG", "haiku")
    found = ran("claude-fable-5-0", "five", "dated", "later", "newest")
    yield "claude-fable-5-0 blocks Fable 5 and its dated ID", found.on("FIVE", "haiku") and found.on("DATED", "haiku")
    yield "and neither 5.1 nor 5.2", found.on("LATER", "fable-5-1") and found.on("NEWEST", "fable-5-2")


@case
def unread_lists(h):
    """A managed `availableModels` that is no list closes every model. A `deniedModels` that is none blocks nothing, and a user's list counts as unset."""
    call = agent("A", "sonnet")
    ran = h.session(call, model="haiku", managed={"availableModels": "haiku"})
    yield "a managed availableModels that is text closes the model it names too", not any("haiku" in one or "sonnet" in one for one in ran.models() + ran.models("A"))
    yield "a managed deniedModels that is text blocks nothing", h.session(call, managed={"deniedModels": "sonnet"}).on("A", "sonnet")
    yield "a user's availableModels that is text counts as unset", h.session(call, settings={"availableModels": "opus"}).on("A", "sonnet")


@case
def blocked_alias(h):
    """A blocked alias runs the newest permitted version of its family on each provider, for `availableModels` as the list spells it."""
    call = agent("A", "sonnet")
    for cloud, env in clouds(h.url).items():
        newest = "claude-sonnet" + h.session(call, env=env).models("A")[0].split("claude-sonnet")[1]
        moved = h.session(call, env=env, managed={"deniedModels": [newest]})
        yield f"on {cloud} a denied {newest} gives way to an older Sonnet", moved.on("A", "sonnet") and not moved.on("A", newest)
        plain = h.session(call, env=env, managed={"availableModels": ["opus", "claude-sonnet-5-5"]})
        if cloud in ("Bedrock", "Mantle"):
            yield "with a plain ID in the list it runs on the session's model", plain.on("A", "opus")
            listed = {"Bedrock": "us.anthropic.claude-sonnet-5-5", "Mantle": "anthropic.claude-sonnet-5-5"}[cloud]
            ran = h.session(call, env=env, managed={"availableModels": ["opus", listed]})
            yield "and with the provider's own ID on that version", ran.on("A", "claude-sonnet-5-5")
        else:
            yield "with an older one in the list it runs that", plain.on("A", "claude-sonnet-5-5")
            ran = h.session(call, env=env, managed={"availableModels": ["opus", "us.anthropic.claude-sonnet-5-5"]})
            yield "and with one in Bedrock's form on the session's model", ran.on("A", "opus")
        own = {"Bedrock": "us.anthropic.", "Mantle": "anthropic."}.get(cloud, "")
        stays = cloud in ("Bedrock", "Mantle", "Foundry", "Google Cloud's Agent Platform")
        ran = h.session(call, env={**env, "ANTHROPIC_DEFAULT_SONNET_MODEL": f"{own}claude-sonnet-5-5"}, managed={"availableModels": ["opus", f"{own}{newest}"]})
        yield "and one with a pin they block on " + ("the session's model" if stays else "the version they permit"), ran.on("A", "opus" if stays else newest)
    env = clouds(h.url)["Bedrock"]
    listed = {"availableModels": ["opus", "global.anthropic.claude-sonnet-5-5"]}
    yield "on Bedrock an entry with another prefix than the region's opens no alias", h.session(call, env=env, managed=listed).on("A", "opus")
    ran = h.session(call, env={**env, "ANTHROPIC_BEDROCK_REGION_PREFIX": "global"}, managed=listed)
    yield "and with the prefix ANTHROPIC_BEDROCK_REGION_PREFIX names it does", ran.on("A", "global.anthropic.claude-sonnet-5-5")
    ran = h.session(call, model="global.anthropic.claude-opus-5-6", env=env, managed=listed)
    yield "as with the prefix of the session's model", ran.on("A", "global.anthropic.claude-sonnet-5-5")
    plain, mapped = {"availableModels": ["opus", "claude-sonnet-5-5"]}, {"modelOverrides": {"claude-sonnet-5-5": "us.anthropic.claude-sonnet-5-5"}}
    yield "a plain ID in the user's list opens it with an override for it", h.session(call, env=env, settings={**plain, **mapped}).on("A", "claude-sonnet-5-5")
    yield "and one in a managed list not by the user's override", h.session(call, env=env, managed=plain, settings=mapped).on("A", "opus")
    for entry, model in (("my-sonnet", "opus"), ("sonnet_prod", "sonnet")):
        ran = h.session(call, settings={"availableModels": ["opus", "sonnet", entry]})
        yield f"beside {entry} the entry sonnet {'opens nothing' if model == 'opus' else 'opens it'}", ran.on("A", model)
    named = {"availableModels": ["opus", "my-sonnet"], "modelOverrides": {"claude-sonnet-5-5": "my-sonnet"}}
    yield "an override of an older version to a listed name opens it on Bedrock", h.session(call, env=env, settings=named).on("A", "my-sonnet")
    yield "and not on the Anthropic API", h.session(call, settings=named).on("A", "opus")
    for cloud in ("the Anthropic API", "Bedrock"):
        for entry in ("claude", "claude-sonnet"):
            ran = h.session(call, env=clouds(h.url)[cloud], settings={"availableModels": ["opus", entry]})
            yield f"on {cloud} the entry {entry} opens {'nothing' if cloud == 'Bedrock' else 'the alias'}", ran.on("A", "opus" if cloud == "Bedrock" else "sonnet")
    ran = h.session(call, env=env, settings={"availableModels": ["opus", "claude"], "modelOverrides": {"claude-sonnet-5-5": "my-sonnet"}})
    yield "but beside an override of any Sonnet it opens the alias there too", not ran.on("A", "opus")
    for entry, model in (("claude", "opus"), ("claude-sonnet", "sonnet")):
        ran = h.session(call, managed={"availableModels": ["opus", entry], "availableModelsMatch": "exact"})
        yield f"under an exact match {entry} opens {'nothing' if model == 'opus' else 'the alias'}", ran.on("A", model)
    h.agents(zero="claude-sonnet-5-0")
    for entry, model in (("claude-sonnet-5", "sonnet"), ("claude-sonnet-5-0", "opus")):
        ran = h.session(call, agent("ZERO", kind="zero"), managed={"availableModels": ["opus", entry]})
        yield f"{entry} in the list opens {'later versions too' if model == 'sonnet' else 'no later one'}", ran.on("A", model) and not ran.on("A", "sonnet-5-0")
        yield "and that very ID", ran.on("ZERO", "claude-sonnet-5-0")
    for own, model, label in (({}, "fable", "the session's model, and not on the next one up"), ({VARIABLE: "haiku"}, "haiku", "the one that the variable names")):
        ran = h.session(call, model="fable", env=own, settings={"availableModels": ["fable", "opus", "haiku"]})
        yield f"a call for a family that the list leaves out runs on {label}", ran.on("A", model)
    h.put("config/settings.json", {"availableModels": ["opus", "claude-sonnet-5-6"]})
    ran = h.session(agent("A", "opus"), agent("AGAIN", "sonnet"), router="hooks", env=env, fails=("opus",))
    yield "on Bedrock with the settings hooks a failed Opus leads to no offer, whether the call named it or a Sonnet that the list doesn't open", ran.on("AGAIN", "opus") and not ran.told("re-issued with model")


@case
def written_ids(h):
    """On Bedrock and Mantle an ID with a region's prefix, and one that names no model, goes out as it is written, and a plain one in the provider's own form."""
    names = {"plain": "claude-sonnet-5-5", "base": "anthropic.claude-sonnet-5-5", "far": "eu.anthropic.claude-sonnet-5-5", "dated": "claude-haiku-4-5-20251001",
             "undated": "claude-haiku-4-5", "major": "claude-haiku-4", "own": "anthropic.claude-haiku-4-5"}
    h.agents(**names)
    aws = clouds(h.url)
    for cloud, env in (("Bedrock", aws["Bedrock"]), ("Mantle", aws["Mantle"]), ("both", {**aws["Mantle"], **aws["Bedrock"]})):
        ran = h.session(*(agent(kind.upper(), kind=kind) for kind in names), env=env)
        own = "anthropic." if cloud == "Mantle" else "us.anthropic."
        yield f"on {cloud} a plain ID gets the provider's form", ran.models("PLAIN") == [own + "claude-sonnet-5-5"]
        yield "and its date there", ran.models("DATED") == [own + ("claude-haiku-4-5" if cloud == "Mantle" else "claude-haiku-4-5-20251001-v1:0")]
        yield "one with another region's prefix goes out as written", ran.models("FAR") == [names["far"]]
        yield "and so do an older one without its date and a major version alone", ran.models("UNDATED") == [names["undated"]] and ran.models("MAJOR") == [names["major"]]
        form = "us.anthropic." if cloud == "Bedrock" else "anthropic."
        yield f"one of Mantle's goes out in {'the form of the region' if cloud == 'Bedrock' else 'that form'}", ran.models("BASE") + ran.models("OWN") == [form + "claude-sonnet-5-5", form + "claude-haiku-4-5"]


@case
def blocked_step(h):
    """A model that a `turn.step` hook sets and the lists block is dropped, and only the debug log tells."""
    step = h.mod("stepper", STEPPER % "sonnet")
    call = agent("A", "opus")
    yield "with no list the hook's model holds", h.session(call, args=step).on("A", "sonnet")
    for label, listed in (("a list of Opus", ["opus"]), ("a list of Opus and an older Sonnet", ["opus", "claude-sonnet-5-5"])):
        ran = h.session(call, args=step, settings={"availableModels": listed})
        yield f"beside {label} the request keeps its own", ran.on("A", "opus")
        yield "the debug log says so", "is not allowed by policy; the request keeps" in h.debug()
        yield "and nothing else does", "not allowed" not in ran.out + ran.err + json.dumps([row["body"].get("messages") for row in ran.rows])
    listed = {"availableModels": ["opus", "claude-sonnet-5-5"]}
    for label, more in (("", {}), (" beside a variable for the family", {"env": {"ANTHROPIC_DEFAULT_SONNET_MODEL": "team-large"}}), (" beside an entry for another version", {"modelOverrides": {"claude-sonnet-5-6": "team-large"}})):
        ran = h.session(call, args=h.mod("stepper", STEPPER % "claude-sonnet-5-5"), settings={**listed, **more})
        yield f"an ID that the list names whole is taken{label}", ran.on("A", "claude-sonnet-5-5")


@case
def shared_name(h):
    """Settings can give two families one deployment, one of them with `[1m]`, which goes out without it and which a hook reads as written. Under a limit such a name is inside where one of its families is."""
    pins = lambda **names: {f"ANTHROPIC_DEFAULT_{family.upper()}_MODEL": name for family, name in names.items()}
    note = "export const register = on => { on('turn.step', async function* ($, e, next) { $.ui.log('ASKED ' + e.model, { to: 'debug' }); return yield* next(e) }) }"
    h.put("work/.claude/skills/part/SKILL.md", fork("PROBE-PART-BODY", "opus"))
    calls = [agent("NONE"), agent("A", "sonnet"), agent("B", "opus")]
    ran = h.session(calls[1], env=pins(sonnet="corp-llm[1m]", opus="corp-llm"), model="claude-opus-5-6", args=h.mod("notes", note))
    yield "a name with [1m] goes out without it", ran.models("A") == ["corp-llm"]
    yield "and a hook reads it with it", "ASKED corp-llm[1m]" in h.debug()
    for router in ("mod", "hooks"):
        for label, second in (("one name for Sonnet and Opus", "corp-llm"), ("Opus with [1m]", "corp-llm[1m]")):
            ran = h.session(*calls, router=router, options=CAP, model="sonnet", env=pins(sonnet="corp-llm", opus=second))
            yield f"{label}: under max_tier sonnet all run there ({router})", all(ran.models(who) == ["corp-llm"] for who in ("NONE", "A", "B"))
        ran = h.session(*calls, router=router, options=TOP, env=pins(sonnet="corp-mid", opus="corp-large", fable="corp-large"))
        yield f"one name for Opus and Fable: under max_tier opus an agent on Opus stays there ({router})", [ran.models(who) for who in ("NONE", "A", "B")] == [["corp-large"], ["corp-mid"], ["corp-large"]]
        for low, label, names, name in (("opus", "Opus and Fable", {"sonnet": "corp-mid", "opus": "corp-large", "fable": "corp-large"}, "corp-large"), ("sonnet", "Sonnet and Opus", {"sonnet": "corp-llm", "opus": "corp-llm"}, "corp-llm")):
            ran = h.session(*calls, skill("part"), tool("Workflow", script=stage("one", ", { model: 'opus' }")), shell("sleep 2"), router=router, options={"min_tier": low}, model="haiku", env=pins(haiku="corp-small", **names))
            yield f"one name for {label}: under min_tier {low} agents, a skill's and a stage run there in a Haiku session ({router})", [ran.models(who) for who in ("NONE", "A", "B", "PART", "STAGE")] == [[name]] * 5


@case
def best_step(h):
    """Where only `best` opens Opus, a `turn.step` hook can name `best` and not `opus`, and `best` only as long as no variable names another version than the usual one. On Bedrock and Foundry Claude Code sets that variable itself."""
    call, listed = agent("A", "fable"), {"availableModels": ["best", "fable"]}
    note = "export const register = on => { on('turn.step', async function* ($, e, next) { $.ui.log('NOTED ' + (await $.env.get('ANTHROPIC_DEFAULT_OPUS_MODEL')), { to: 'debug' }); return yield* next(e) }) }"
    for cloud, env in clouds(h.url).items():
        first = {"Bedrock": "us.anthropic.", "Mantle": "anthropic."}.get(cloud, "")
        ran = lambda name, **more: h.session(call, settings=listed, model=f"{first}claude-opus-5-6", args=h.mod("stepper", STEPPER % name), env={**env, **more})
        yield f"on {cloud} opus is dropped", ran("opus").on("A", "fable")
        yield "and best runs Opus", ran("best").on("A", "opus-5-6")
        yield "but not beside a variable for another version", ran("best", ANTHROPIC_DEFAULT_OPUS_MODEL=f"{first}claude-opus-5-5").on("A", "fable")
        h.session(model=f"{first}claude-opus-5-6", args=h.mod("notes", note), env=env)
        yield f"Claude Code {'sets the variable itself' if cloud in ('Bedrock', 'Foundry') else 'leaves the variable unset'}", ("NOTED undefined" in h.debug()) is (cloud not in ("Bedrock", "Foundry"))


@case
def settings_size(h):
    """A settings file over 2,097,152 bytes is ignored, and one in UTF-16 little endian is read by its mark."""
    text = json.dumps({"env": {VARIABLE: "haiku"}})
    for label, data, model in (("of 2,097,152 bytes is read", text.ljust(2_097_152), "haiku"), ("of one byte more is ignored", text.ljust(2_097_153), "opus"),
                               ("in UTF-16 LE with its mark is read", b"\xff\xfe" + text.encode("utf-16-le"), "haiku"),
                               ("in UTF-16 LE without it is ignored", text.encode("utf-16-le"), "opus"),
                               ("in UTF-16 BE is ignored", b"\xfe\xff" + text.encode("utf-16-be"), "opus")):
        h.put("work/.claude/settings.json", data)
        yield f"a file {label}", h.session(agent("A")).on("A", model)


@case
def dropped_settings(h):
    """One value of the wrong type drops a person's whole settings file under some keys, a plugin's options among them, and only itself under others. No limit rests on such a file. A `verify_gate` that is no boolean keeps the mod from loading."""
    def option(name: str, value: object) -> dict:
        return router_options({name: value})
    dropped = [{"model": None}, {"advisorModel": 5}, {"availableModels": ["haiku", 5]}, {"availableModels": "haiku"}, {"fallbackModel": "opus"}, {"modelOverrides": {"a": 5}}, {"permissions": 5}, {"enabledPlugins": 5},
               {"apiKeyHelper": 5}, {"awsAuthRefresh": 5}, {"pluginConfigs": {"a": 5}}, {"language": 5}, {"hooks": {"PreToolUse": "x"}}, *(option("max_tier", value) for value in (None, {}, [5]))]
    kept = [{"deniedModels": ["haiku", 5]}, {"modelSettings": 5}, {"effortLevel": 5}, {"hooks": 5}, *(option("max_tier", value) for value in ("", 5, ["sonnet"]))]
    for sets, model in [*((sets, "opus") for sets in dropped), *((sets, "haiku") for sets in kept)]:
        h.put("config/settings.json", {**sets, "env": {VARIABLE: "haiku"}})
        yield f"{json.dumps(sets)} {'drops the file' if model == 'opus' else 'leaves the rest'}", h.session(agent("A")).on("A", model)
    for sets, model in (([], "sonnet"), ({"A": 5}, "opus")):
        h.put("config/settings.json", {"env": sets, "availableModels": ["opus"]})
        yield f"an env of {json.dumps(sets)} {'drops the file' if model == 'sonnet' else 'leaves the rest'}", h.session(agent("A", "sonnet")).on("A", model)
    h.put("config/settings.json", {})
    # The list closes Fable, so an agent that names it would run on the session's Opus if Claude Code had loaded the file.
    for sets, args in (({"language": 5}, []), ({}, ["--setting-sources", "user"])):
        h.put("work/.claude/settings.json", {**sets, "availableModels": ["sonnet"]})
        for router in ("mod", "hooks"):
            yield f"with a project's list that isn't loaded ({json.dumps(sets)} {' '.join(args)}) an agent stays under max_tier ({router})", h.session(agent("A", "fable"), router=router, options=TOP, args=args).on("A", "opus")
    # A dropped file of the person's own is the gap that is left: it opened what the project's list closes.
    h.put("work/.claude/settings.json", {"availableModels": ["opus"]})
    for sets, model in (({}, "sonnet"), ({"language": 5}, "opus")):
        h.put("config/settings.json", {**sets, "availableModels": ["sonnet"]})
        yield f"where their own file {'is dropped' if sets else 'stands'} beside a project's list, an agent named sonnet runs on {model} (hooks)", h.session(agent("A", "sonnet"), router="hooks", options=CAP).on("A", model)
    yield "where it stops after one request if it uses a tool", h.session(agent("A", "sonnet"), router="hooks", options=CAP, agents={"A": [TRY]}).stopped("A", "opus")
    h.put("work/.claude/settings.json", {})
    values = {"routing_mode": 5, "max_tier": 5, "min_tier": 0, "session_routing": 5, "look": 5, "prompt_effort": 5}
    for name, value, loads in (*((name, value, True) for name, value in values.items()), ("verify_gate", False, True), ("verify_gate", "false", False), ("verify_gate", 0, False)):
        h.put("config/settings.json", option(name, value))
        try:
            h.session(agent("A"), router="mod")
        except Broken:
            pass
        yield f"with {name} at {json.dumps(value)} the mod {'loads' if loads else 'does not load'}", ("hooks module model-router@inline loaded" in h.debug()) == loads


@case
def skipped_agent_file(h):
    """Where Claude Code skips an agent's file, for a hook it can't take or a description that is no text too, the next file of that name runs. An unquoted colon in its description skips none."""
    h.put("config/agents/twin.md", "---\nname: twin\ndescription: d\nmodel: haiku\n---\nHelp.\n")
    for label, text, model in (("a good file runs before the user's", "---\nname: twin\ndescription: d\nmodel: sonnet\n---\nx\n", "sonnet"),
                               ("one with no description gives way to the user's", "---\nname: twin\nmodel: sonnet\n---\nx\n", "haiku"),
                               ("one whose description is a list does too", "---\nname: twin\ndescription:\n  - d\nmodel: sonnet\n---\nx\n", "haiku"),
                               ("one whose description is a map does too", "---\nname: twin\ndescription:\n  Use this: when\nmodel: sonnet\n---\nx\n", "haiku"),
                               ("one whose first line is blank does too", "\n---\nname: twin\ndescription: d\nmodel: sonnet\n---\nx\n", "haiku"),
                               ("one with a colon in its description runs", "---\nname: twin\ndescription: Use when: it fits\nmodel: sonnet\n---\nx\n", "sonnet")):
        h.put("work/.claude/agents/twin.md", text)
        yield label, h.session(agent("A", kind="twin")).on("A", model)
    hooks = [("a list as its hooks", "hooks: [a]", "haiku"), ("text as its hooks", "hooks: text", "haiku")]
    for event in ("PreToolUse", "PermissionRequest"):
        hook = event + ": [{matcher: %s, hooks: [{type: command, command: 'true'}]}]"
        hooks += [(f"a sound {event} hook", "hooks: {%s}" % hook % "Bash", "sonnet"), (f"a number as the matcher of {event}", "hooks: {%s}" % hook % 5, "haiku"),
                  (f"{event} outside its hooks", hook % "Bash", "haiku")]
    for label, line, model in hooks:
        h.put("work/.claude/agents/twin.md", f"---\nname: twin\ndescription: d\nmodel: sonnet\n{line}\n---\nx\n")
        yield f"one with {label} {'runs' if model == 'sonnet' else 'gives way'}", h.session(agent("A", kind="twin")).on("A", model)


@case
def agent_file_size(h):
    """An agent file over 1,048,576 bytes is skipped, whoever's it is, and the next one of that name runs."""
    def sized(model: str, size: int) -> str:
        return f"---\nname: twin\ndescription: d\nmodel: {model}\n---\nHelp.\n".ljust(size, "x")
    calls = [agent("A", kind="twin")]
    h.put("config/agents/twin.md", sized("haiku", 0))
    for size, model in ((1_048_576, "sonnet"), (1_048_577, "haiku")):
        h.put("work/.claude/agents/twin.md", sized("sonnet", size))
        yield f"a project's of {size:,} bytes {'runs' if model == 'sonnet' else 'leaves the name to the person'}", h.session(*calls).on("A", model)
    h.put("work/.claude/agents/twin.md", sized("sonnet", 0))
    h.put("work/sub/.claude/agents/twin.md", sized("haiku", 1_048_577))
    yield "a nearer one of a byte too many leaves it to the next folder's", h.session(*calls, below="sub").on("A", "sonnet")
    shutil.rmtree(os.path.join(h.work, "sub"))
    os.unlink(h.put("work/.claude/agents/twin.md", ""))
    h.put("config/agents/twin.md", sized("haiku", 1_048_577))
    ran = h.session(*calls)
    yield "and with no other there is no such agent", not ran.models("A") and "twin" in str(ran.results[0])
    h.put("lab/.claude-plugin/plugin.json", {"name": "lab"})
    for size in (1_048_576, 1_048_577):
        h.put("lab/agents/twin.md", sized("sonnet", size))
        ran = h.session(agent("A", kind="lab:twin"), args=["--plugin-dir", os.path.join(h.folder, "lab")])
        yield f"a plugin's of {size:,} bytes {'runs' if size == 1_048_576 else 'does not'}", ran.on("A", "sonnet") is (size == 1_048_576)


@case
def worktree_agents(h):
    """A linked worktree takes the agents of its main copy only where its own top folder has no folder `.claude/agents`, whatever is in that one. A plain file there hides none from the router either, and so for skills."""
    h.worktree()
    h.agents(twin="haiku")
    os.makedirs(os.path.join(h.folder, "tree/sub"))
    def takes(below: str = "../tree") -> bool:
        return h.session(agent("A", kind="twin"), below=below).on("A", "haiku")
    yield "with no such folder it has the main copy's", takes()
    yield "from a folder further in too", takes("../tree/sub")
    h.put("tree/sub/.claude/agents/other.md", "---\nname: other\ndescription: d\nmodel: sonnet\n---\nHelp.\n")
    yield "also where only that folder has agents", takes("../tree/sub")
    h.agents(strong="fable")
    h.put("work/.claude/skills/heavy/SKILL.md", fork("PROBE-HEAVY-BODY", "fable"))
    for kind in ("agents", "skills"):
        h.put(f"tree/.claude/{kind}", "x")
    yield "also where a file has that name", takes()
    ran = h.session(agent("B", kind="strong"), skill("heavy"), router="hooks", model="sonnet", below="../tree")
    yield "where the hooks hold a stronger one to the session's model", ran.on("B", "sonnet") and ran.on("HEAVY", "fable")
    for router in ("hooks", "guard"):
        yield f"and under max_tier its skill starts none with the {router}", not h.session(skill("heavy"), router=router, options=CAP, model="sonnet", below="../tree").models("HEAVY")
    os.unlink(os.path.join(h.folder, "tree/.claude/agents"))
    os.makedirs(os.path.join(h.folder, "tree/.claude/agents"))
    yield "with an empty one at its top it has none of them", not takes()
    yield "nor from a folder further in", not takes("../tree/sub")


@case
def worktree_file(h):
    """A linked worktree has the local settings of its main copy also where its `.git` file is written another way than Git does. Without the mod `max_tier` holds a stage there too."""
    h.worktree()
    h.put("work/.claude/settings.local.json", {"modelOverrides": {"claude-haiku-5-5": "claude-fable-5-2"}})
    calls = [tool("Workflow", script=stage("hidden", ", { model: ['claude-haiku-5-5'][0] }")), shell("sleep 1")]
    link = f"{h.work}/.git/worktrees/tree"
    for label, text in (("as Git writes it", f"gitdir: {link}\n"), ("with no blank", f"gitdir:{link}\n"), ("with a line ahead and a path to tidy", f"\ngitdir: {link}/../tree/\n")):
        h.put("tree/.git", text)
        yield f"{label} its settings count", h.session(*calls, model="sonnet", below="../tree").on("STAGE", "fable")
        for router in ("hooks", "guard"):
            ran = h.session(*calls, router=router, options=CAP, model="sonnet", agents={"STAGE": [TRY, TRY]}, below="../tree")
            yield f"and a stage stops after one request with the {router}", ran.stopped("STAGE", "fable")


@case
def bundled_reviews(h):
    """Claude Code's own `code-review` and `review` start an agent on the conversation's model, which the mod holds at each request."""
    def forks(ran) -> list:
        return [row["model"] for row in ran.of("side") if row["tools"]]
    for name in ("code-review", "review"):
        for model in ("opus", "fable"):
            found = forks(h.session(skill(name), model=model))
            yield f"{name} runs on {model} in a session on it", bool(found) and all(model in one for one in found)
        found = forks(h.session(skill(name), router="mod", options=CAP))
        yield f"{name} runs on Sonnet with the mod under max_tier sonnet", bool(found) and all("sonnet" in one for one in found)


@case
def added_folder(h):
    """A trusted folder in `permissions.additionalDirectories` of the local settings loads its agents before the user's, its skills and its commands."""
    h.put("config/agents/twin.md", "---\nname: twin\ndescription: d\nmodel: haiku\n---\nHelp.\n")
    h.put("extra/.claude/agents/twin.md", "---\nname: twin\ndescription: d\nmodel: fable\n---\nHelp.\n")
    h.put("extra/.claude/skills/near/SKILL.md", fork("PROBE-NEAR-BODY", "sonnet"))
    h.put("extra/.claude/commands/order.md", fork("PROBE-ORDER-BODY", "sonnet"))
    h.put("work/sub/a.txt", "a")
    calls = [agent("A", kind="twin"), skill("near"), skill("order")]
    for label, path, below, folders, loads in (
            ("with its full path", os.path.join(h.folder, "extra"), "", ("work", "extra"), True), ("not trusted", "../extra", "", ("work",), False),
            ("by a path from the start folder", "../../extra", "sub", ("work", "extra", "work/sub"), True),
            ("by one from the settings file's", "../extra", "sub", ("work", "extra", "work/sub"), False)):
        h.put("work/.claude/settings.local.json", {"permissions": {"additionalDirectories": [path]}})
        h.trust(*folders)
        ran = h.session(*calls, below=below)
        yield f"{label}, its agent {'goes before' if loads else 'leaves the name to'} the user's", ran.on("A", "fable" if loads else "haiku")
        yield f"and its skill and command {'run' if loads else 'are unknown'}", (ran.on("NEAR", "sonnet") and ran.on("ORDER", "sonnet")) is loads


@case
def summary_request(h):
    """No `turn.step` fires for the request that summarizes an agent's conversation, which goes out on the agent's own model or on a fallback model it moved to. A skip leaves the agent running until its window is full."""
    notes = """export const register = on => {
  on('turn.step', async function* ($, e, next) { if (e.agentId) $.ui.log('NOTED step', { to: 'debug' }); return yield* next(e) })
  on('session.compact', async ($, e, next) => { $.ui.log('NOTED compact', { to: 'debug' }); return SKIP })
}
"""
    work = {"A": [shell("echo part1"), shell("echo part2"), shell("echo part3")]}
    full = {"agents": work, "fills": {"echo part2": 990_000}}
    ran = h.session(agent("A", "sonnet"), args=h.mod("notes", notes.replace("SKIP", "next(e)")), **full)
    yield "the summary is a request of its own, on the agent's model", ran.on("summary", "sonnet")
    yield "and turn.step fires for the others alone", h.debug().count("NOTED step") == len(ran.models("A")) > 0
    ran = h.session(agent("A", "opus"), args=h.mod("stepper", STEPPER % "sonnet"), **full)
    yield "it is on Opus where each request of an agent on Opus was held to Sonnet", ran.on("A", "sonnet") and ran.on("summary", "opus")
    ran = h.session(agent("A", "opus"), settings={"fallbackModel": ["claude-fable-5-2"]}, fails=("opus",), **full)
    yield "and on Fable where the fallback model took over", ran.on("summary", "fable")
    skip = h.mod("skips", notes.replace("SKIP", "{ skip: 'not now' }"))
    for tokens, goes_on in ((950_000, True), (990_000, False)):
        ran = h.session(agent("A", "sonnet"), args=skip, agents=work, fills={"echo part2": tokens})
        yield f"after a skip at {tokens:,} tokens of a million the agent {'goes on' if goes_on else 'ends'}", \
            "NOTED compact" in h.debug() and not ran.models("summary") and ("REPORT-A" in ran.results[0]) is goes_on


@case
def effort_by_message(h):
    """From Fable 5.1, Opus 5.5, Sonnet 5.5 and Haiku 5.5 on, Claude Code states an effort in a message, and to an older model or with experimental betas off it sends one for the whole request. An agent's summary goes out at the session's."""
    def stated(ran):
        return [one["output_config"]["effort"] for row in ran.of("main") for one in row["body"]["messages"] if one.get("output_config")]

    high = ["--effort", "high"]
    for model in ("claude-fable-5-1", "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"):
        yield f"a message states it on {model}", stated(h.session(model=model, args=high)) == ["high"]
    for model in ("claude-fable-5", "claude-opus-5", "claude-opus-4-8", "claude-sonnet-5"):
        ran = h.session(model=model, args=high)
        yield f"none does on {model}", not stated(ran) and ran.rows[0]["effort"] == "high"
    yield "nor with experimental betas off", not stated(h.session(model="claude-opus-5-6", args=high, env={"CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS": "1"}))
    held = "export const register = on => { on('turn.step', async function* ($, e, next) { return yield* next(e.agentId ? { ...e, effort: 'high' } : e) }) }"
    ran = h.session(agent("A"), model="claude-opus-4-8", args=["--effort", "xhigh", *h.mod("holds", held)], agents={"A": [shell("echo part1"), shell("echo part2")]}, fills={"echo part2": 990_000})
    yield "the summary of an agent held to high is at the session's xhigh", [set(ran.efforts(who)) for who in ("A", "summary")] == [{"high"}, {"xhigh"}]


@case
def session_routing_as_installed(h):
    """Claude Code gives a mod an option's default in place of a value that the option doesn't take, and loads nothing again once that is put right. At a terminal the default of `session_routing` sorts a first prompt."""
    if os.name == "nt":
        return
    sorts = {"list": "sonnet", "design": "opus"}
    moved, own = [("sorter", "claude-sonnet-5-6"), ("main", "claude-sonnet-5-6")], [("main", "claude-opus-5-6")]
    easy, hard = h.terminal(f"{GO} list", "/clear", f"{GO} design", sorts=sorts)
    yield "with nothing set, an ordinary prompt at a terminal goes to Sonnet", easy == moved
    yield "and a hard one stays on the session's own model", hard == [("sorter", "claude-sonnet-5-6"), *own]
    typed, mended = h.terminal(f"{GO} list", "/clear", {}, f"{GO} list", options={"session_routing": "Off"}, sorts=sorts)
    yield "a misspelled `Off` turns it off", typed == own
    yield "and once that is taken out it sorts again", mended == moved


@case
def prompt_effort(h):
    """With the option `prompt_effort` on, in an Opus session, Sonnet names the level of each prompt: medium, high or xhigh. At a terminal the prompt goes out at that, whatever the session's own effort, and in `claude -p` at no more than the session's. Each request of its turn does. The text before it goes out as it did, so the prompt cache holds. Beside session_routing the question on the model stays as it is. A level that somebody types with /effort stands in that conversation, also once that is resumed."""
    sorts, on, xhigh = {"list": "sonnet medium", "mend": "opus high", "design": "opus xhigh"}, {"session_routing": "off", "prompt_effort": "on"}, ["--effort", "xhigh"]
    sorter, asked = ("sorter", "claude-sonnet-5-6", "low"), ("effort", "claude-sonnet-5-6", "low")
    main = lambda level, many=1, model="opus": [("main", f"claude-{model}-5-6", level)] * many  # noqa: E731
    went = lambda turn: [(row["who"], row["model"], row["effort"]) for row in turn.rows if row["who"] in ("effort", "main", "sorter")]  # noqa: E731
    asks = lambda *words, options=on, args=xhigh, **how: h.chat(*(word if word.startswith("/") else f"{GO} {word}" for word in words), sorts=sorts, options=options, args=args, **how)  # noqa: E731
    asks_model = lambda turn: [(re.search("You sort the next .*", json.dumps(row["body"]["system"]))[0], row["body"]["messages"]) for row in turn.of("sorter")]  # noqa: E731
    turns = asks("list", "mend", "design", "list more", calls=(TRY,))
    yield "each prompt goes out at the level that Sonnet names, in each request", [went(turn) for turn in turns] == [[asked, *main(level, many)] for level, many in (("medium", 2), ("high", 1), ("xhigh", 1), ("medium", 1))]
    yield "with all the text before it as it was", all(extends(then.of("main")[0], first.of("main")[-1]) for first, then in zip(turns, turns[1:]))
    yield "with the option off each has the session's own, and nothing is asked", [went(turn) for turn in asks("list", "design", options={**on, "prompt_effort": "off"})] == [main("xhigh")] * 2
    yield "it is on where nothing sets it", [went(turn) for turn in asks("list", options={"session_routing": "off"})] == [[asked, *main("medium")]]
    yield "and a misspelled `Off` turns it off", [went(turn) for turn in asks("list", options={"session_routing": "off", "prompt_effort": "Off"})] == [main("xhigh")]
    yield "in `claude -p` none gets more than a session at high has", [went(turn) for turn in asks("list", "design", args=["--effort", "high"])] == [[asked, *main("medium")], [asked, *main("high")]]
    yield "and at medium nothing is asked or changed there", [went(turn) for turn in asks("list", "design", args=["--effort", "medium"])] == [main("medium")] * 2
    yield "nor in a session on Sonnet at medium", [went(turn) for turn in asks("list", "design", args=["--effort", "medium", "--model", "sonnet"])] == [main("medium", model="sonnet")] * 2
    first, hard, more = asks("list", "mend", "list more", options={"session_routing": "always", "prompt_effort": "on"})
    yield "beside session_routing an ordinary prompt goes to Sonnet, and waits for no level", [row for row in went(first) if row != asked] == [sorter, *main("medium", model="sonnet")]
    yield "and one that stays on Opus waits for both answers", (sorted(went(hard)[:2]), went(hard)[2:]) == ([asked, sorter], main("high"))
    yield "and once that keeps the conversation on Opus, the one on the effort alone", went(more) == [asked, *main("medium")]
    alone = asks("list", "mend", options={"session_routing": "always", "prompt_effort": "off"})
    yield "the question on the model is the same with the option and without it", [asks_model(turn) for turn in (first, hard)] == [asks_model(turn) for turn in alone]
    first, _, chosen = asks("list", "/effort xhigh", "list more")
    yield "a level typed with /effort stands from then on", [went(first), went(chosen)] == [[asked, *main("medium")], main("xhigh")]
    yield "also once the conversation is resumed", [went(turn) for turn in asks("list", args=["--continue", *xhigh])] == [main("xhigh")]
    ultra = asks("/effort ultracode", "list", "/compact", "list more")
    yield "with ultracode on nothing is asked or lowered, also after a compaction", [went(ultra[1]), went(ultra[3])] == [main("xhigh")] * 2
    if os.name == "nt":
        return
    words = tuple(f"{GO} {word}" for word in ("list", "mend", "design"))
    for own in ("medium", "xhigh"):
        h.terminal(*words, f"/effort {own}", f"{GO} mend more", options=on, sorts=sorts, settings={"modelSettings": {"opus": {"effortLevel": own}}})
        turns = [went(turn) for turn in h.ran[-1].turns]
        yield f"at a terminal in a session at {own} each prompt goes out at the level that Sonnet names", turns[:3] == [[asked, *main(level)] for level in ("medium", "high", "xhigh")]
        yield f"and after a typed `/effort {own}` at that one", turns[-1] == main(own)
    h.terminal("/effort xhigh", "/effort auto", f"{GO} mend", options=on, sorts=sorts)
    yield "after `/effort auto` the option acts again", went(h.ran[-1].turns[-1]) == [asked, *main("high")]
    h.terminal(*words[:2], f"{GO} list more", options={"prompt_effort": "on"}, sorts=sorts)
    turns = [went(turn) for turn in h.ran[-1].turns]
    yield "`session_routing` at auto moves an ordinary prompt to Sonnet as it does alone, and a harder one stays on Opus at its level", [[row for row in turn if row[0] == "main"] for turn in turns] == [main("medium", model="sonnet"), main("high"), main("medium")]


@case
def hipaa_effort(h):
    """An organization's policy, which Claude Code keeps in `policy-limits.json`, says whether it has a HIPAA configuration, and `dataRules` of `$.session.info()` says so to a mod. Each request then has an effort of its own for the whole of it, which no message states, and one new effort loses the prompt cache. The option `prompt_effort` changes nothing and asks nothing there."""
    nowhere = "http://127.0.0.1:9"  # Claude Code asks for a newer policy there, and gets no answer
    h.given = {**h.given, "_CLAUDE_CODE_ASSUME_FIRST_PARTY_BASE_URL": "1", "HTTPS_PROXY": nowhere, "https_proxy": nowhere}
    raises = """export const register = on => { on('turn.step', async function* ($, e, next) {
      $.ui.log('RULES ' + JSON.stringify((await $.session.info()).dataRules), { to: 'debug' }); return yield* next({ ...e, effort: e.index ? 'high' : 'low' }) }) }"""
    prompts = tuple(f"{GO} {word}" for word in ("list", "design", "list more"))
    for rule, efforts in (("hipaa", ["low", "high"]), ("zdr", ["low", "low"])):
        h.put("config/policy-limits.json", {"restrictions": {}, "compliance_taints": [rule]})
        ran = h.session(TRY, model="claude-opus-5-6", args=["--effort", "medium", *h.mod("raises", raises)])
        stated = [any(one.get("output_config") for one in row["body"]["messages"]) for row in ran.of("main")]
        yield f"a mod reads {rule}", f'RULES ["{rule}"]' in h.debug()
        yield f"with {rule} the requests go out at {' and '.join(efforts)}, {'stated in no' if rule == 'hipaa' else 'each stated in a'} message", (ran.efforts("main"), stated) == (efforts, [rule != "hipaa"] * 2)
        turns = h.chat(*prompts, sorts={"list": "medium", "design": "xhigh"}, options={"session_routing": "off", "prompt_effort": "on"}, args=["--effort", "xhigh"])
        went = [(turn.efforts("main"), len(turn.of("effort"))) for turn in turns]
        yield f"with {rule} prompt_effort {'leaves each prompt at xhigh and asks for no level' if rule == 'hipaa' else 'has Sonnet name the level'}", went == ([(["xhigh"], 0)] * 3 if rule == "hipaa" else [(["medium"], 1), (["xhigh"], 1), (["medium"], 1)])


@case
def refused_effort(h):
    """Where a gateway answers that it takes no effort in a message, or no `system` role, Claude Code sends that request again without it. From then on each new effort is one of the whole request, also after a `/clear`, and a turn no longer keeps the effort of its first answer. The transcript has a row for both requests, `api-request`, whose `betas` say whether a message states an effort. By these the option `prompt_effort` stops there after one switch at most, and in the next session before the first. A new session tries again, so a gateway that was mended gets the option back with its second prompt."""
    on, xhigh = {"session_routing": "off", "prompt_effort": "on"}, ["--effort", "xhigh"]
    ten = [f"{GO} {'design' if at % 2 else 'list'} {at}" for at in range(10)]

    def asks(*prompts: str, **how) -> tuple:
        """The effort of each request of the main conversation, how often it changed, and how many prompts Sonnet named a level for."""
        turns = h.chat(*prompts, sorts={"list": "medium", "design": "xhigh"}, options=on, args=xhigh, **how)
        efforts = [effort for turn in turns for effort in turn.efforts("main")]
        return efforts, sum(one != other for one, other in zip(efforts, efforts[1:])), sum(len(turn.of("effort")) for turn in turns)

    def fresh(name: str, refuses: str | None) -> None:
        h.config = os.path.join(h.folder, name)
        os.makedirs(h.config)
        script.update(refuses=refuses, refused=0)

    if os.name != "nt":
        script.update(refuses="effort")
        h.terminal(ten[0], ten[2], "/clear", ten[4], options=on, sorts={"list": "medium"}, settings={"modelSettings": {"opus": {"effortLevel": "xhigh"}}})
        yield "at a terminal the second prompt is no longer lowered, nor one after a /clear", [turn.efforts("main") for turn in h.ran[-1].turns] == [["medium"], ["xhigh"], ["xhigh"]]
    for refuses in REFUSALS:
        fresh(refuses, refuses)
        efforts, switches, sorted_ = asks(*ten)
        what = "an effort in a message" if refuses == "effort" else "the role `system`"
        yield f"with {what} refused, ten prompts change the effort {switches} times", script["refused"] > 0 and switches <= 1 and efforts[-8:] == ["xhigh"] * 8 and sorted_ <= 2
        yield "and in the next session never", asks(*ten)[1:] == (0, 0)
        script["refuses"] = None
        yield "a session after the gateway was mended lowers its second prompt", asks(ten[0], ten[2])[0] == ["xhigh", "medium"]
    fresh("tool", "effort")
    yield "a turn that goes on for a while goes back in mid-turn", asks(ten[0], calls=(shell("sleep 1"), shell("sleep 1")))[0] == ["medium", "xhigh", "xhigh"]
    fresh("takes", None)
    _, switches, sorted_ = asks(*ten)
    rows = h.ran[-1].of("main")
    yield f"with nothing refused, ten prompts change it {switches} times", (switches, sorted_) == (9, 10)
    yield "and each request has all the text before it as it was", all(extends(row, before) for before, row in zip(rows, rows[1:]))


@case
def limit_set_later(h):
    """At a terminal Claude Code hands a mod an option that is set in the settings file while an agent works. From its next request on the agent is held to a `max_tier` that came so."""
    if os.name == "nt":
        return
    given = {**AT_WORK, **router_options({"max_tier": "sonnet"})}

    def sets() -> None:
        while not any(row["who"] == "A" for row in seen) and time.monotonic() < end:
            time.sleep(0.1)
        h.put("config/settings.json", given)
    for label, sent, models in (("at work with no limit stays there", None, {"claude-fable-5-2"}), ("goes on inside a limit that comes meanwhile", sets, {"claude-fable-5-2", "claude-sonnet-5-6"})):
        end = time.monotonic() + SESSION_TIMEOUT
        start = [] if sent is None else [threading.Thread(target=sent, daemon=True).start]
        h.terminal(*start, GO, sorts={}, calls=(agent("A", "fable"),), agents={"A": [shell("sleep 12"), TRY]})
        ran = h.ran[-1].models("A")
        yield f"an agent on Fable {label}", len(ran) == 3 and ran[0] == "claude-fable-5-2" and set(ran) == models and ran[1] == ran[2]


@case
def conversation_model(h):
    """A mod's `turn.step` moves the main conversation to another model, whose price Claude Code counts. The session stays on its own: an agent with no model and the summary of a compaction run on that. A conversation that is resumed with no `--model` is put on the model of its last answer. With `session_routing` a short request to Sonnet sorts each prompt, the first chooses freely and a later one only moves the conversation up. `--model` and `/model` name one for the session, a settings file only the usual one."""
    sorts = {"list": "sonnet", "design": "opus"}
    first, second, third, fourth = h.chat(f"{GO} list", f"{GO} list more", f"{GO} design", f"{GO} list again", sorts=sorts, calls=(TRY, agent("A")))
    yield "each request of a first prompt goes to the model it was sorted to", first.on("main", "sonnet") and len(first.models()) == 3 and first.on("sorter", "sonnet") and len(first.models("sorter")) == 1
    yield "its agent runs on the session's own", first.on("A", "opus")
    yield "and each model is counted by its name", {"claude-opus-5-6", "claude-sonnet-5-6"} <= set(first.done["modelUsage"])
    yield "the next prompt of that kind stays there", second.on("main", "sonnet") and second.on("sorter", "sonnet")
    yield "a harder one goes to the session's own model", third.on("main", "opus") and third.on("sorter", "sonnet")
    yield "and there the conversation stays, with nothing sorted", fourth.on("main", "opus") and not fourth.models("sorter")
    for label, how in (("that fails", {"fails": ("sonnet",)}), ("with no clear word", {"sorts": {}})):
        turns = h.chat(f"{GO} list", f"{GO} list more", **{"sorts": sorts, **how})
        yield f"a sorting {label} leaves the session's own model", turns[0].models("sorter") != [] and all(one.on("main", "opus") for one in turns)
    lost, after = h.chat(f"{GO} list", f"{GO} list more", sorts=sorts, gone=("sonnet",))
    yield "where the API doesn't know the chosen model, the session's own answers", ["sonnet" in one for one in lost.models()][:1] == [True] and lost.models()[-1] == "claude-opus-5-6" and not lost.done["is_error"]
    yield "and keeps the conversation", after.on("main", "opus")
    first, compacted, freed = h.chat(f"{GO} design", "/compact", f"{GO} list", sorts=sorts)
    yield "a prompt after a compaction chooses freely again", first.on("main", "opus") and freed.on("main", "sonnet")
    first, compacted = h.chat(f"{GO} list", "/compact", sorts=sorts)
    yield "the summary of a moved conversation goes out on the session's own model", first.on("main", "sonnet") and compacted.on("summary", "opus")
    auto = {"router": "mod", "options": {"session_routing": "always"}, "sorts": sorts, "model": None, "settings": {"model": "opus"}}
    ran = h.session(prompt=f"{GO} list", **auto)
    yield "a run of `claude -p` with its prompt goes there too, where the model comes from settings", ran.on("main", "sonnet") and "REPORT-main" in ran.out
    ran = h.session(agent("A"), prompt=f"{GO} list more", args=["--continue"], **auto)
    yield "resumed, it goes on there, and its agent runs on the session's own", ran.on("main", "sonnet") and ran.on("A", "opus")
    ran = h.session(prompt=f"{GO} design", args=["--continue"], **auto)
    yield "and a harder prompt goes to that one", ran.on("main", "opus")
    h.session(prompt=f"{GO} list", **auto)
    ran = h.session(agent("A"), prompt=f"{GO} list more", args=["--continue"], **{**auto, "options": {"session_routing": "off"}})
    yield "with the option off again a resumed one goes back to the session's own, and so does its agent", ran.on("main", "opus") and ran.on("A", "opus") and not ran.models("sorter")
    ran = h.session(prompt=f"{GO} list", env={"CLAUDE_CODE_MAX_RETRIES": "2"}, **{**auto, "settings": {"model": "opus", "fallbackModel": ["claude-fable-5-2"]}, "fails": ("main claude-sonnet", "main claude-opus")})
    yield "where the chosen and the session's own model fail, the person's fallback model answers", {"claude-sonnet-5-6", "claude-opus-5-6"} <= set(ran.models()) and "claude-fable" in ran.models()[-1] and "REPORT-main" in ran.out
    lists = {"managed": {"availableModels": ["opus", "sonnet", "haiku"]}, **auto}
    h.session(prompt=f"{GO} list", **lists)
    ran = h.session(agent("A"), prompt=f"{GO} list more", args=["--continue"], **lists)
    yield "also under managed settings, where no mod hears of that switch", ran.on("main", "sonnet") and ran.on("A", "opus")
    ran = h.session(prompt=f"{GO} design", args=["--continue"], **lists)
    yield "and there a harder prompt goes to the session's own too", ran.on("main", "opus")
    for label, how in (("with the option off", {"options": {"session_routing": "off"}}), ("as installed", {"options": None}), ("with `--model`", {"model": "opus"}), ("at `auto`, which leaves `claude -p` alone,", {"options": {"session_routing": "auto"}, "settings": None})):
        ran = h.session(prompt=f"{GO} list", **{**auto, **how})
        yield f"{label} nothing is sorted or moved", ran.on("main", "opus") and not ran.models("sorter")
    first, second, third = h.chat("/model opus", f"{GO} list", f"{GO} list more", sorts=sorts)
    yield "a model picked before the first prompt stands", second.on("main", "opus") and third.on("main", "opus") and not second.models("sorter")
    first, back, freed = h.chat("/model opus", "/model-router on", f"{GO} list", sorts=sorts)
    yield "until `/model-router on` lets the prompts choose again", freed.on("main", "sonnet")


@case
def catch_time(h):
    """A mod's `.catch` handler reads in `next.budget` how much time of its own it has, and what it sends on within that time goes out: here a request on another model after a wait."""
    late = h.mod("late", """export const register = on => {
  on('turn.step', async function* ($, e, next) { throw new Error('PROBE') }).catch(async function* ($, e, next) {
    const { ms, remainingMs } = next.budget
    const waits = Math.min(3000, remainingMs - 300)
    await new Promise(done => setTimeout(done, waits))
    $.ui.log(`HAD ${ms} ${remainingMs} WAITED ${waits} LEFT ${next.budget.remainingMs} END`, { to: 'debug' })
    return yield* next({ ...e, model: 'claude-haiku-5-5' })
  })
}""")
    done = h.session(model="sonnet", args=late)
    had = [tuple(map(float, found)) for found in re.findall(r"HAD (\S+) (\S+) WAITED (\S+) LEFT (\S+) END", done.log)]
    yield "it has a second or more, and next.budget says how long", bool(had) and all(ms >= 1000 and 0 < left <= ms for ms, left, *_ in had)
    yield "the time it waits counts", all(before - after >= waits * 0.9 for _, before, waits, after in had)
    yield "what it sends on in time goes out", done.on("main", "haiku")


@case
def plan_mode(h):
    """In plan mode a session on `haiku` runs on Sonnet and one on `opusplan` on Opus, and so do an agent and a skill with `context: fork` that name no model. `$.session.model()` and the `parentModel` of `agent.spawn` still say Haiku and Sonnet, `turn.step` and the settings hooks' `model` what runs. A session on the full ID stays on Haiku, and so does one on `haiku` where a list leaves no Sonnet open."""
    h.put("work/.claude/skills/forks/SKILL.md", "---\nname: forks\ndescription: d\ncontext: fork\n---\nSay PROBE-SKILL-BODY.\n")
    log = os.path.join(h.folder, "calls.jsonl")
    h.put("config/settings.json", {"useAutoModeDuringPlan": False,  # else a check that no local endpoint has denies each agent
                                   "hooks": {"PreToolUse": [{"hooks": [{"type": "command", "command": f"cat >> '{log}'; echo >> '{log}'"}]}]}})
    notes = h.mod("notes", """export const register = on => {
  on('agent.spawn', async ($, e, next) => { $.ui.log(`NOTED ${e.parentModel} ${await $.session.model()} END`, { to: 'debug' }); return next(e) })
  on('turn.step', async function* ($, e, next) { $.ui.log(`STEPPED ${e.model} END`, { to: 'debug' }); return yield* next(e) })
}""")
    calls = (agent("A"), agent("B", "haiku"), skill("forks"))

    def ran(model: str, mode: str = "plan", **more) -> tuple:
        """What the conversation and what it started ran on, what a mod's `agent.spawn` and `turn.step` said, and what the settings hooks were told."""
        Path(log).unlink(missing_ok=True)
        done = h.session(*calls, model=model, args=["--permission-mode", mode, *notes], **more)
        return done, re.findall(r"NOTED (\S+) (\S+) END", done.log), re.findall(r"STEPPED (\S+) END", done.log), [json.loads(line)["model"] for line in lines(log) if line.strip()]
    for name, says_so, runs_on in (("haiku", "claude-haiku-5-5", "sonnet"), ("opusplan", "claude-sonnet-5-6", "opus")):
        done, spawns, steps, told = ran(name)
        yield f"on {name} the conversation, an agent and a skill's agent run on {runs_on.title()}", all(done.on(who, runs_on) for who in ("main", "A", "SKILL"))
        yield "and an agent whose call names Haiku on that", done.on("B", "haiku")
        yield f"a mod's agent.spawn and $.session.model() say {says_so}", spawns == [(says_so, says_so)] * 2
        yield "turn.step and the settings hooks what runs", steps == [str(row["model"]) for row in done.rows] and len(told) == 3 and all(runs_on in one for one in told)
    for label, model, more in (("outside plan mode all run on Haiku", "haiku", {"mode": "dontAsk"}), ("as in plan mode on the full ID", "claude-haiku-5-5", {}),
                               ("and where a list opens Haiku alone", "haiku", {"managed": {"availableModels": ["haiku"]}})):
        done, *_ = ran(model, **more)
        yield label, all(done.on(who, "haiku") for who in ("main", "A", "SKILL"))
    for router in ("mod", "hooks"):
        done, *_ = ran("haiku", router=router, options=CAP)
        yield f"under max_tier sonnet the router leaves an agent on Sonnet there ({router})", done.on("A", "sonnet")
        done, *_ = ran("haiku", router=router, options={"max_tier": "haiku"})
        yield f"and under max_tier haiku none runs on it ({router})", done.on("main", "sonnet") and not any("sonnet" in one for who in ("A", "SKILL") for one in done.models(who))


@case
def stopped_answer(h):
    """Where a safety classifier stops an answer in the middle, Claude Code asks once more on the same model. Where it stops that too, Claude Code puts the session on a fallback model for good: Sonnet 5 after Sonnet 5.6, Opus 4.8 after Opus 5.6. Of a prompt that `session_routing` had moved, the second try goes to the session's own model, and so do the prompts after it. Where that is stopped as well, its fallback model answers. A command right before the stop doesn't run. A model that an app sets while the moved request has no answer, and that then fails, is the person's pick, also under managed settings."""
    sorts, moved, own, older, last = {"list": "sonnet", "design": "opus"}, "claude-sonnet-5-6", "claude-opus-5-6", "claude-sonnet-5", "claude-opus-4-8"
    ran = h.session(prompt=f"{GO} list", model="sonnet", stops=(moved,))
    yield "without the plugin the fallback model answers", ran.models() == [moved, moved, older]
    first, second = h.chat(f"{GO} list", f"{GO} list more", sorts=sorts, calls=(agent("A"),), stops=(moved,))
    yield "a moved prompt goes on with the session's own model", first.models()[:2] == [moved, own] and not first.done["is_error"]
    yield "an agent with no model runs on that one too", first.on("A", "opus") and own in first.models("A")
    yield "and the next prompt goes there, with nothing sorted", second.models() == [own] and not second.models("sorter")
    routed = {"router": "mod", "options": {"session_routing": "always"}, "sorts": sorts, "model": None, "settings": {"model": "opus"}}
    ran = h.session(prompt=f"{GO} list again", args=["--continue"], **routed)
    yield "resumed, the conversation goes on there", ran.models() == [own]
    managed = {"availableModels": ["opus", "sonnet", "haiku"]}
    for where, how in (("", {}), (" under managed settings", {"managed": managed})):
        ran = os.path.join(h.folder, "ran")
        first, second = h.chat(f"{GO} list", f"{GO} list more", sorts=sorts, stops=(moved, own), half=shell(f"echo ran >> {shlex.quote(ran)}"), **how)
        yield f"where the session's own is stopped too, its fallback model answers and keeps the conversation{where}", first.models() == [moved, own, last] and second.models() == [last] and not first.done["is_error"]
        yield f"and no tool call of a stopped answer runs{where}", not lines(ran) and "Interrupted: the response that made this tool call was stopped" in said_in(first.of("main")[1])
        first, second = h.chat(f"{GO} list", f"{GO} design", sorts=sorts, gone=(moved,), sends={"subtype": "set_model", "model": "haiku"}, **how)
        yield f"a model that is picked while the moved request fails is the person's{where}", set(second.models()) == {"claude-haiku-5-5"} and not second.models("sorter") and "answer was stopped" not in h.ran[-1].out
    first, second = h.chat(f"{GO} design", f"{GO} list", sorts=sorts, stops=(own,))
    yield "where only the session's own was asked, the conversation goes where Claude Code sends it", first.models() == [own, own, last] and second.models() == [last]
    first, second, third = h.terminal(f"{GO} list", "/compact", f"{GO} list more", "/clear", f"{GO} list again", options={"session_routing": "always"}, sorts=sorts, stops=(moved,))
    yield "at a terminal a moved prompt goes on with the session's own too", first == [("sorter", moved), ("main", moved), ("main", own)]
    yield "and a compaction and /clear each let the next prompt choose again", second == third == first


@case
def commit_name(h):
    """Before each request Claude Code asks a mod for the line that signs a commit, and waits for the answer. Where that changed it goes to Claude in a row after all that was sent before, so what the prompt cache holds stands. The question doesn't tell for whom it is, the row does. Under managed settings a mod hears neither."""
    sorts = {"list": "sonnet", "design": "opus"}
    first, second, third = h.chat(f"{GO} list", f"{GO} list more", f"{GO} design", sorts=sorts, calls=(TRY, agent("A"), agent("B", "haiku")))
    mains = [turn.of("main") for turn in (first, second, third)]
    yield "a moved conversation signs with the model it runs on, from its first request", [{signed(row) for row in rows} for rows in mains] == [{"Sonnet 5.6"}, {"Sonnet 5.6"}, {"Opus 5.6"}]
    yield "and Claude is told its model", "now runs on Sonnet 5.6 (claude-sonnet-5-6)" in said_in(mains[0][0]) and "now runs on Opus 5.6 (claude-opus-5-6)" in said_in(mains[2][0])
    every = [row for rows in mains for row in rows]
    yield "all that an earlier request said stays as it was", all(extends(row, before) for before, row in zip(every, every[1:]))
    yield "an agent signs with its own", [{signed(row) for row in first.of(who)} for who in ("A", "B")] == [{"Opus 5.6"}, {"Haiku 5.5"}]
    ran = h.session(prompt=f"{GO} list", router="mod", options={"session_routing": "always"}, sorts=sorts, model=None, settings={"model": "opus"}, managed={"availableModels": ["opus", "sonnet", "haiku"]})
    yield "under managed settings a moved conversation signs with the session's model, and Claude isn't told which one it runs on", ran.on("main", "sonnet") and signed(ran.rows[-1]) == "Opus 5.6" and "now runs on" not in said_in(ran.rows[-1])


@case
def ultrathink_row(h):
    """Claude Code notes `ultrathink` in a prompt in a row of its own. A mod hears of it before the turn begins, and it stands above the first call's in the transcript. The word in an agent's brief gives none."""
    kinds, look = os.path.join(h.folder, "kinds.txt"), h.put("look.py", """import json, sys, time
e = json.load(sys.stdin)
for _ in range(100):
    rows = open(e["transcript_path"]).read().splitlines()
    if any('"id":"%s"' % e["tool_use_id"] in row for row in rows): break
    time.sleep(0.03)
for row in map(json.loads, rows):
    if row["type"] == "user" and row["promptId"] == e["prompt_id"]: print("prompt", file=open(sys.argv[1], "a"))
    if row["type"] == "attachment" and row["attachment"]["type"] == "ultrathink_effort": print("word", file=open(sys.argv[1], "a"))
""")
    hears = h.mod("hears", """export const register = on => {
  on('session.append', { door: 'attachment', message: { name: 'ultrathink_effort' } }, ($, e, next) => { $.ui.log('NOTED word', { to: 'debug' }); return next(e) })
  on('turn.start', ($, e, next) => { if (!e.agentId) $.ui.log('NOTED turn', { to: 'debug' }); return next(e) })
}""")
    hooks = {"hooks": {"PreToolUse": [{"matcher": "Agent", "hooks": [{"type": "command", "command": f"{shlex.quote(sys.executable)} -I {shlex.quote(look)} {shlex.quote(kinds)}"}]}]}}
    brief = agent("A")
    brief["input"]["prompt"] += " ultrathink"
    for prompt, heard, rows in ((GO + " ultrathink", ["word", "turn"], ["prompt", "word"]), (GO, ["turn"], ["prompt"])):
        where = "in a brief alone" if prompt == GO else "in a prompt"
        Path(kinds).unlink(missing_ok=True)
        h.session(brief, prompt=prompt, args=hears, settings=hooks)
        yield f"with the word {where} a mod hears {' and then '.join(heard)}", re.findall(r"NOTED (\w+)", h.debug()) == heard
        yield f"and above the call stands {' and then '.join(rows)}", lines(kinds) == rows


@case
def woken_agent(h):
    """With `-p`, an agent that Claude Code wakes as its command in the background is done runs at the effort of the turn that started it, also where a skill set that one later."""
    h.put("work/.claude/skills/hard/SKILL.md", "---\nname: hard\ndescription: d\neffort: max\n---\nDo it well.\n")
    waits = {"A": [background(shell("sleep 3"))]}
    for calls, effort in ((lambda started: [started, shell("sleep 7")], "xhigh"), (lambda started: [started, skill("hard"), shell("sleep 7")], "max")):
        ran = h.session(*calls(background(agent("A"))), model="claude-opus-5-6", args=["--effort", "xhigh"], agents=waits)
        yield f"it starts at xhigh and wakes at {effort}", ran.efforts("A") == ["xhigh", "xhigh", effort]


@case
def message_wakes(h):
    """A message wakes an ended agent on the model that Claude Code keeps of its call, whatever a fallback did since, and a name reaches the newest agent that has it. A fork wakes on the conversation's model at that moment, as every agent does where one is forced and none is named. Under a limit set since then, the settings hooks refuse one that would wake its agent outside."""
    says = ["--allowedTools", "SendMessage"]
    named = lambda mark, model, name: agent(mark, model, name=name)  # noqa: E731
    message = lambda to: [tool("SendMessage", to=to, message="Go on.", summary="go on"), shell("sleep 2")]  # noqa: E731
    chain = {"fallbackModel": ["claude-sonnet-5-6"]}
    first = [named("A", "opus", "moved"), named("B", "opus", "my-worker"), named("C", "sonnet", "my-worker"),
             tool("Agent", subagent_type="fork", description="Do a part", prompt="Do your part.", run_in_background=False)]
    ran = h.session(*first, settings=chain, fails=("opus",), args=says)
    kept = {path.name[6:-10]: json.loads(path.read_text(encoding="utf-8")).get("model") for path in Path(h.config, "projects").rglob("agent-*.meta.json")}
    yield "Claude Code keeps the model of each call, not the one a fallback took it to, and `inherit` of a fork", ran.models("A")[-1:] == ["claude-sonnet-5-6"] and sorted(map(str, kept.values())) == ["inherit", "opus", "opus", "sonnet"]
    forked = next((agent_id for agent_id, model in kept.items() if model == "inherit"), "none")
    calls = [*message("moved"), *message("My Worker"), *message(forked)]
    past = len(first)

    def again(**more) -> Ran:
        nonlocal past
        ran = h.session(*[shell("true")] * past, *calls, settings=chain, args=[*says, "--continue"], **more)
        past += len(calls)
        return ran

    ran = again()
    yield "a message wakes it on that one", bool(ran.models("A")) and ran.on("A", "opus")
    yield "and by a name it is the newer of two that wakes", bool(ran.models("C")) and ran.on("C", "sonnet") and not ran.models("B")
    ran = again(model="sonnet", env={f"{VARIABLE}_FORCE": "1"})
    yield "a fork wakes on the conversation's model, and so does each agent where one is forced and none is named", all(ran.models(who) and ran.on(who, "sonnet") for who in ("A", "fork"))
    ran = again(router="hooks", options=CAP)
    yield "under a limit set since, the settings hooks refuse the first message and the fork's, and let the second go", not ran.models("A") and not ran.models("fork") and bool(ran.models("C")) and ran.told("a message would wake agent")
    ran = again(router="hooks", options=CAP, model="sonnet")
    yield "they let the fork's go once the conversation is on a model inside", bool(ran.models("fork")) and ran.on("fork", "sonnet") and not ran.models("A")
    ran = again(router="hooks", options=CAP, env={f"{VARIABLE}_FORCE": "1"})
    yield "and refuse all three where one is forced, none is named and the conversation is outside", not any(ran.models(who) for who in ("A", "C", "fork"))


@case
def sender_wakes(h):
    """A fork that an agent wakes runs on the conversation's model of the turn that started or last woke that agent, or on the one a fallback stood in for there. Under `opusplan` it goes by plan mode at that moment. An agent that was started before a `/clear` keeps its turn's. The settings hooks refuse each such message under a limit, and let the conversation's own go."""
    h.put("work/.claude/skills/up/SKILL.md", "---\nname: up\ndescription: d\nmodel: opus\n---\nGo on.\n")
    split = tool("Agent", subagent_type="fork", name="worker", description="Do a part", prompt="Do your part.", run_in_background=False)
    sender, more = background(agent("B", "sonnet", name="helper")), tool("SendMessage", to="helper", message="Go on.", summary="go on")
    plain, up, clear, plans = f"{GO} go on", f"/up {GO}", "/clear", {"subtype": "set_permission_mode", "mode": "plan"}
    waits = lambda path: f"for n in $(seq 300); do [ -e '{path}' ] && break; sleep 0.2; done"  # noqa: E731

    def woken(name: str, *turns, router: str | None = None, model: str = "sonnet", fails: tuple = ()) -> list:
        """The models of the fork's requests after its first. Each turn has its prompt and what the conversation calls in it, and plan mode begins between two. The sender works from the last of its starts, and sends once the last turn is under way."""
        go, sent = (Path(h.folder, f"{name}-{router}-{what}").as_posix() for what in ("go", "sent"))
        sends, session = [shell(waits(go)), tool("SendMessage", to="worker", message="Go on.", summary="go on"), shell(f"touch '{sent}'")], []

        def prompts():
            for turn in turns:
                if turn is plans:
                    session[-1].tells(json.dumps({"type": "control_request", "request_id": "plan", "request": plans}) + "\n")
                    continue
                (prompt, *calls), isLast = turn, turn is turns[-1]
                script["calls"]["main"] = [] if prompt == clear else [*script["calls"]["main"], *calls, *([shell(f"touch '{go}'; {waits(sent)}; sleep 2")] if isLast else [])]
                script["calls"]["B"] = sends if isLast or more not in turns[-1] else []
                yield prompt
        script.update(calls={"main": []}, fails=fails, fills={}, gone=(), sorts={}, stops=(), half=None, sent=None)
        settings = {**router_options(CAP if router else None), "useAutoModeDuringPlan": False, **({"fallbackModel": ["claude-sonnet-5-6"]} if fails else {})}
        argv = [h.claude, "-p", "--permission-mode", "dontAsk", "--model", model, "--allowedTools", "Agent", "Bash", "SendMessage",
                *(["--plugin-dir", h.hooks] if router else []), "--settings", json.dumps(settings)]
        ran = h.shown(several_prompts(argv, SESSION_TIMEOUT, prompts(), session.append, cwd=h.work, env=session_env(h.folder, h.config, h.given)))
        return [row["model"] for turn in ran.turns for row in turn.rows if row["who"] == "fork"][1:]
    opus, sonnet = ["claude-opus-5-6"], ["claude-sonnet-5-6"]
    # The report of an agent that has ended starts a turn of its own, so the sleep keeps it in the turn before.
    for name, on, turns, how in (("started in a turn on Opus", opus, ((plain, split), (up, sender), (plain,)), {}),
                                 ("started after a turn on Opus", sonnet, ((plain, split), (up,), (plain, sender)), {}),
                                 ("woken in a turn on Opus", opus, ((plain, split, sender, shell("sleep 3")), (up, more)), {}),
                                 ("started before plan mode under `opusplan`", opus, ((plain, split, sender), plans, (plain,)), {"model": "opusplan"}),
                                 ("started where Sonnet stands in for Opus", opus, ((plain, split, sender),), {"model": "opus", "fails": ("main claude-opus",)}),
                                 ("started in a turn on Opus before a `/clear`", opus, ((up, sender), (clear,), (plain, split)), {})):
        yield f"a fork that an agent {name} wakes goes on on {'Opus' if on == opus else 'Sonnet'}", woken(re.sub(r"\W+", "-", name), *turns, **how) == on
    yield "under a max_tier of sonnet no agent's message goes to a fork, also where it would wake on Sonnet", woken("held", (plain, split), (plain, sender), router="hooks") == []
    told = tool("SendMessage", to="worker", message="Go on.", summary="go on")
    yield "and the conversation's own message goes", woken("own", (plain, split), (plain, sender), (plain, told), router="hooks") == sonnet


@case
def built_in_guard(h):
    """Where managed settings load Claude Code's built-in guard, a user's mod doesn't hear of a compaction, so a held agent's summary goes out on the agent's own model. Nor does it hear of a skill's loading or of the rows that note `ultrathink` and what a hook put beside a prompt."""
    call, calls = tool("Agent", subagent_type="fork", description="Do a part", prompt="Do your part."), {"fork": [shell("echo part1"), shell("echo part2"), shell("echo part3")]}
    for managed, model in ((None, "sonnet"), ({"availableModels": ["opus", "sonnet"]}, "opus")):
        ran = h.session(call, router="mod", options=CAP, managed=managed, agents=calls, fills={"echo part2": 990_000})
        yield f"{'with' if managed else 'without'} managed settings the summary of a fork held to Sonnet is on {model}", ran.on("fork", "sonnet") and ran.on("summary", model)
    hears = h.mod("hears", """export const register = on => {
  on('session.append', { door: 'attachment', message: { name: 'ultrathink_effort' } }, ($, e, next) => { $.ui.log('NOTED word', { to: 'debug' }); return next(e) })
  on('session.append', { door: 'hook-context' }, ($, e, next) => { $.ui.log('NOTED note', { to: 'debug' }); return next(e) })
  on('skill.prompt', ($, e, next) => { $.ui.log('NOTED skill', { to: 'debug' }); return next(e) })
  on('prompt.submit', ($, e, next) => next({ ...e, context: ['Some note.'] }))
}""")
    h.put("work/.claude/skills/hard/SKILL.md", "---\nname: hard\ndescription: d\neffort: xhigh\n---\nDo it well.\n")
    for managed, heard in ((None, ["note", "skill", "word"]), ({"availableModels": ["opus", "sonnet"]}, [])):
        h.session(skill("hard"), prompt=GO + " ultrathink", args=hears, managed=managed)
        yield f"{'with' if managed else 'without'} them a mod hears {'of the note, the skill and the word' if heard else 'of none of the three'}", sorted(set(re.findall(r"NOTED (\w+)", h.debug()))) == heard
    h.put("work/.claude/skills/forks/SKILL.md", "---\nname: forks\ndescription: d\ncontext: fork\n---\nSay PROBE-S-BODY.\n")
    for managed, count in ((None, 1), ({"availableModels": ["opus", "sonnet"]}, 0)):
        ran = h.session(agent("A"), skill("forks"), router="mod", managed=managed)
        told = [said_in(ran.of(who)[0]).count("clear instructions are the exact key") for who in "AS"]
        yield f"{'with' if managed else 'without'} them the agent of a skill reads {'no' if managed else 'the'} sentence on clear instructions, and one that is called does", told == [1, count]


@case
def held_child(h):
    """Claude Code ends a child that a mod holds open once it unloads the mod for a crash, and with the session."""
    source = """export const register = on => {
  on('session.start', async ($, e, next) => { await $.process.open({ argv: ['sh', '-c', 'echo $$ > "$0"; read -r line', PID] }); return next(e) })
  on('tool.call', async ($, e, next) => { if (LOOPS) for (;;) {} return next(e) })
}
"""
    pid = os.path.join(h.folder, "pid")
    look = shell(f"kill -0 $(cat '{pid}') && echo it runs || echo it is gone")
    for loops, says in (("false", "it runs"), ("JSON.stringify(e).includes('it is gone')", "it is gone")):
        ran = h.session(look, args=h.mod("holder", source.replace("PID", json.dumps(pid)).replace("LOOPS", loops)))
        yield f"{says} {'while the mod is loaded' if loops == 'false' else 'once the mod was unloaded'}", ran.results == [says] or says in ran.results[0]
        yield "it is gone after the session", not runs(Path(pid).read_text(encoding="utf-8"))
    yield "the debug log names the crash", "it crashed the hooks worker" in h.debug()


@case
def option_in_a_project(h):
    """A value the user set for a plugin option stands over one in a project's `env`. With none set, a project's `max_tier` counts for the settings hooks alone."""
    name = "CLAUDE_PLUGIN_OPTION_MAX_TIER"
    call = agent("A", "opus")
    h.put("work/.claude/settings.json", {"env": {name: "opus"}})
    for router in ("mod", "hooks"):
        yield f"max_tier sonnet from --settings holds ({router})", h.session(call, router=router, options=CAP).on("A", "sonnet")
    h.put("config/settings.json", router_options(CAP))
    yield "and from the user's settings", h.session(call, router="hooks").on("A", "sonnet")
    os.remove(os.path.join(h.config, "settings.json"))
    h.put("work/.claude/settings.json", {"env": {name: ":"}})
    ran = h.session(tool("Workflow", script=stage("hidden", ", { model: ['haiku'][0] }")), shell("sleep 1"), router="hooks", options={"min_tier": "opus"}, agents={"STAGE": [TRY]})
    yield "one that is no model leaves the stop for a min_tier as it is", ran.stopped("STAGE", "haiku")
    h.put("work/.claude/settings.json", {"env": {name: "haiku"}})
    yield "a project's max_tier haiku holds agents without the mod", h.session(call, router="hooks").on("A", "haiku")
    yield "and not with it", h.session(call, router="mod").on("A", "opus")


@case
def nested_report(h):
    """The report of a background agent that another agent started brings no prompt event as it reaches that one."""
    log = os.path.join(h.folder, "events.jsonl")
    hook = [{"hooks": [{"type": "command", "command": f"cat >> '{log}'; echo >> '{log}'"}]}]
    h.put("work/.claude/settings.json", {"hooks": {name: hook for name in ("UserPromptSubmit", "SubagentStop")}})

    def told(name: str) -> bool:
        return any("REPORT-B" in line for line in lines(log) if line.strip() and json.loads(line)["hook_event_name"] == name)
    h.session(background(agent("B", "haiku")))
    yield "the main conversation's own agent reports through UserPromptSubmit", told("UserPromptSubmit")
    os.remove(log)
    ran = h.session(agent("A", "sonnet"), agents={"A": [background(agent("B", "haiku")), shell("sleep 2")]})
    yield "another agent reads its agent's report", any("REPORT-B" in json.dumps(row["body"]["messages"]) for row in ran.of("A"))
    yield "which only that agent's SubagentStop has told of", told("SubagentStop") and not told("UserPromptSubmit")


@case
def shared_start(h):
    """A session with the mod sends the same tools and system prompt as one without, so it finds them in the prompt cache that such sessions fill. The guide stands under the list of agents, behind them. Claude Code gives that list as a conversation begins and after a compaction, and to an agent that can start others. It asks a mod again about the list of a conversation that began without it, and that one stays as it was sent."""
    guide, renews = "## Which model", "from now on, choose the `model`"

    def start(ran: Ran) -> str:
        """What stands before the conversation, but for the line that differs in every session."""
        body = next(row["body"] for row in ran.of("main"))
        return json.dumps([body["tools"], [one for one in body["system"] if "billing-header" not in one["text"]]])
    plain, ran = (h.session(agent("A"), agents={"A": [shell("echo 1")]}, router=router) for router in (None, "mod"))
    yield "the tools and the system prompt are those of a session without the plugin", start(plain) == start(ran)
    routed = h.session(router="mod", options={"session_routing": "always"}, sorts={GO: "opus"}, model=None, settings={"model": "opus"})
    yield "so they are where session_routing keeps the conversation on its model", bool(routed.models("sorter")) and start(plain) == start(routed)
    yield "the guide stands in the conversation once", [said_in(row).count(guide) for row in ran.of("main")] == [1, 1]
    yield "and in that of an agent that can start agents, from its second request on", [said_in(row).count(guide) for row in ran.of("A")] == [0, 1]
    back = h.session(router="mod", args=["--continue"], options={"max_tier": "haiku"}, prompt=f"{GO} again")
    yield "a resumed conversation sends it as it was", said_in(back.rows[-1]).count(guide) == 1
    began = h.session(shell("echo 1"))
    back = h.session(router="mod", args=["--continue"], prompt=f"{GO} again")
    texts = [next(text for message in ran.rows[-1]["body"]["messages"] if message["role"] == "system" for text in [json.dumps(message["content"])] if "Available agent types" in text).count(guide) for ran in (began, back)]
    yield "one that began without the plugin keeps its list, and its next prompt brings the guide", texts == [0, 0] and said_in(back.rows[-1]).count(renews) == 1
    big = "echo part2"
    ran = h.session(shell("echo part1"), shell(big), shell("echo part3"), router="mod", fills={big: 990_000})
    yield "after a compaction it stands there once again", SUMMED in said_in(ran.rows[-1]) and said_in(ran.rows[-1]).count(guide) == 1 and renews not in said_in(ran.rows[-1])


@case
def agents_list(h):
    """`$.agent.list()` still holds an agent Claude waited for as its turn ends and its report comes, and no longer at the conversation's next request. As the session closes it can't be read."""
    found = "$.ui.log('NOTED %s ' + JSON.stringify((await $.agent.list()).map(one => one.id)), { to: 'debug' })"
    source = f"""export const register = on => {{
  on('turn.complete', async ($, e, next) => {{ if (e.agentId) {found % 'complete'}; return next(e) }})
  on('agent.report', async ($, e, next) => {{ {found % 'report'}; return next(e) }})
  on('turn.step', async function* ($, e, next) {{ if (!e.agentId) {found % 'step'}; return yield* next(e) }})
  on('session.end', async ($, e, next) => {{ {found % 'end'}; return next(e) }})
}}
"""
    h.session(agent("A", "sonnet"), args=h.mod("lister", source))
    noted = re.findall(r"NOTED (\w+) (\[.*?\])", h.debug())
    for event, what in (("complete", "as its turn ends"), ("report", "as its report comes")):
        yield f"it is listed {what}", any(name == event and ids != "[]" for name, ids in noted)
    yield "and gone at the next request", [ids for name, ids in noted if name == "step"] == ["[]", "[]"]
    h.session(background(agent("A", "sonnet")), shell("sleep 1"), args=h.mod("lister", source))
    noted = re.findall(r"NOTED (\w+) (\[.*?\])", h.debug())
    yield "one in the background stays listed", [ids for name, ids in noted if name == "step"][-1] != "[]"
    yield "and can't be read as the session closes", "end" not in dict(noted) and "$.agent.list is not available" in h.debug()


@case
def folder_of_a_command(h):
    """Through all of a tool call, also once its command is done, `$.session.cwd()` gives a mod the folder that the command began in. A `cd` in the main conversation moves its next command, and one of an agent's moves none."""
    os.makedirs(os.path.join(h.work, "sub"))
    looks = h.mod("looks", """export const register = on => {
  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    const began = await $.session.cwd()
    const done = await next(e)
    $.ui.log('NOTED ' + JSON.stringify([began, await $.session.cwd()]), { to: 'debug' })
    return done
  })
}""")
    moves = [shell("cd sub && pwd"), shell("pwd")]
    for whose, calls, then in (("the main conversation", moves, "sub"), ("an agent", [agent("A")], ".")):
        ran = h.session(*calls, args=looks, agents={"A": moves})
        seen = [[os.path.relpath(one, h.work) for one in json.loads(row)] for row in re.findall(r"NOTED (.*)", h.debug())]
        yield f"a mod reads the folder that a command of {whose} began in, before and after it", seen == [[".", "."], [then, then]]
        printed = max((row["results"] for row in ran.rows if row["who"] == ("main" if calls is moves else "A")), key=len)
        yield f"and after a cd the next one {'begins there' if then == 'sub' else 'begins where the agent did'}", [os.path.relpath(one, h.work) for one in printed] == ["sub", then]


@case
def skill_list(h):
    """Each agent's first request lists every skill, and again once its conversation was compacted. A `prompt.attachment` hook can shorten that list or leave it out, but not where the built-in guard loads. A skill that isn't listed still runs. The router takes out those of Claude Code's own that the agent isn't told of."""
    h.agents(skilled="opus\nskills: init", plain="opus")
    h.trust("work")
    big, calls = "echo part2", [agent("A"), agent("P", kind="plain"), agent("E", kind="Explore")]

    def first(ran: Ran, who: str) -> dict:
        return next(iter(ran.of(who)), {"body": {"messages": []}, "tools": {}})
    for label, own in (("with no other skill there is no list", []), ("a project's own skill stays listed", ["mine"])):
        for name in own:
            h.put(f"work/.claude/skills/{name}/SKILL.md", f"---\nname: {name}\ndescription: Says hello.\n---\nSay MINE-HELLO.\n")
        does, more = {"A": [*map(skill, own), skill("init")]}, " and the project's" if own else ""
        plain, ran = h.session(*calls, agents=does), h.session(*calls, router="mod", agents=does)
        yield f"with no plugin an agent's list has Claude Code's own skills{more}", all({*own, "init", "code-review"} <= {*(listed(first(plain, who)) or [])} for who in "APE")
        sizes = [len(said_in(first(one, "A"))) for one in (plain, ran)]
        yield f"with the mod {label} ({sizes[0]:,} characters of messages before and {sizes[1]:,} after)", all(listed(first(ran, who)) == (own or None) for who in "APE") and sizes[1] < sizes[0] - 4000
        last = ran.of("A")[-1]
        yield f"and {'both kinds run' if own else 'one that is not listed runs'}", [one.split(":")[0] for one in last["results"]] == ["Launching skill"] * len(does["A"]) and ("MINE-HELLO" in said_in(last)) == bool(own)
        yield "the conversation keeps its own", {*own, "init", "code-review"} <= {*(listed(first(ran, "main")) or [])}
    ran = h.session(agent("A"), router="mod", agents={"A": [shell("echo part1"), shell(big), shell("echo part3")]}, fills={big: 990_000})
    yield "nor do they come back once the agent's conversation was compacted", SUMMED in said_in(ran.of("A")[-1]) and all(listed(row) == ["mine"] for row in ran.of("A"))
    asks = tool("Agent", subagent_type="general-purpose", description="Task N", prompt="Say PROBE-N-BODY. Then run /simplify.", run_in_background=False)
    for label, call, who, more in (("a brief that names one", asks, "N", {}), ("an agent whose file lists one", agent("S", kind="skilled"), "S", {}),
                                   ("any agent where managed settings load the built-in guard", agent("A"), "A", {"managed": {"availableModels": ["opus"]}}), ("any agent with routing off", agent("A"), "A", {"options": {"routing_mode": "off"}})):
        yield f"the list stays whole for {label}", {"mine", "init", "code-review"} <= {*(listed(first(h.session(call, router="mod", **more), who)) or [])}


@case
def findings_tool(h):
    """Each agent is shown the tool `ReportFindings`, which says of itself that only the instructions of a code review call for it. A `tool.offer` hook can keep it out of one agent's requests, for good. The router does, but for an agent whose brief speaks of that review."""
    h.trust("work")
    big, asks = "echo part2", tool("Agent", subagent_type="general-purpose", description="Task N", prompt="Say PROBE-N-BODY. Then run /code-review.", run_in_background=False)

    def shown(ran: Ran, who: str) -> list:
        return ["ReportFindings" in row["tools"] for row in ran.of(who)]
    calls = [agent("A"), agent("E", kind="Explore"), asks]
    plain, ran = h.session(*calls), h.session(*calls, router="mod", agents={"A": [shell("echo part1"), shell(big), shell("echo part3")]}, fills={big: 990_000})
    yield "with no plugin each agent is shown it", all(shown(plain, who) == [True] for who in "AEN")
    yield "with the mod none is, also once its conversation was compacted", SUMMED in said_in(ran.of("A")[-1]) and not any(shown(ran, "A") + shown(ran, "E")) and bool(shown(ran, "E"))
    yield "but one whose brief names the review", shown(ran, "N") == [True]
    yield "nor is one where managed settings load the built-in guard", shown(h.session(agent("A"), router="mod", managed={"availableModels": ["opus"]}), "A") == [False]
    yield "and the conversation, which keeps all of its tools", next(sorted(row["tools"]) for row in ran.of("main")) == next(sorted(row["tools"]) for row in plain.of("main")) and all(shown(ran, "main"))


@case
def skill_topics(h):
    """The Skill tool tells an agent to use only names from its list, so what it is told decides which of Claude Code's own skills stay there. By a skill's topic in its brief, its file or a CLAUDE.md that skill's row stays, and by a skill's name or another name of it the whole list. An agent hears a CLAUDE.md as the conversation did, with `ReportFindings` where that speaks of `code-review`."""
    h.put("work/.claude/skills/mine/SKILL.md", "---\nname: mine\ndescription: Says hello.\n---\nSay MINE-HELLO.\n")
    for name, text in (("painter", "You draw charts."), ("finisher", "Finish the work. Then run /code-review and /simplify on the diff."), ("long", "Do it well. " * 2_100), ("short", "Do it well.")):
        h.put(f"work/.claude/agents/{name}.md", f"---\nname: {name}\ndescription: d\nmodel: opus\n---\n{text}\n")
    h.trust("work")
    whole = {"mine", "init", "code-review", "simplify", "dataviz", "claude-api"}

    def seen(ran: Ran, who: str) -> tuple:
        row = next(iter(ran.of(who)), None)
        names = (listed(row) or []) if row else []
        return "whole" if whole <= {*names} else names, bool(row) and "ReportFindings" in row["tools"]

    def told(mark: str, text: str, kind: str = "general-purpose") -> dict:
        return tool("Agent", subagent_type=kind, description=f"Task {mark}", prompt=f"Say PROBE-{mark}-BODY. {text}", run_in_background=False)
    ran = h.session(told("A", "Write a script that calls Claude through the Anthropic SDK."), told("B", "Draw a chart of the results."), told("C", "Read CLAUDE.md, then run the tests."), told("D", "Then run /review on the branch."), router="mod",
                    agents={"D": [skill("review")]})
    yield "a brief on the Claude API keeps the row of that skill, and one on a chart that of dataviz", [(sorted(seen(ran, who)[0]), seen(ran, who)[1]) for who in "AB"] == [(["claude-api", "mine"], False), (["dataviz", "mine"], False)]
    yield "one that says neither keeps none", seen(ran, "C") == (["mine"], False)
    yield "`/review`, another name of `code-review`, keeps the whole list and the tool, and runs it", seen(ran, "D") == ("whole", True) and any("completed (forked execution)" in one for row in ran.of("D") for one in row["results"])
    ran = h.session(agent("A", kind="painter"), agent("B", kind="finisher"), agent("C", kind="long"), agent("D", kind="short"), router="mod")
    yield "an agent's file does the same: by a topic one row, and by a name the whole list and the tool", sorted(seen(ran, "A")[0]) == ["dataviz", "mine"] and seen(ran, "B") == ("whole", True)
    yield "one too long to be read to its end keeps all, and one that asks for nothing keeps none, whatever model it names", seen(ran, "C") == ("whole", True) and seen(ran, "D") == (["mine"], False)
    for label, rules, want in (("that says nothing of skills changes nothing", "Write tests for each change.", (["mine"], False)), ("on charts keeps the row of dataviz", "Each chart goes to docs.", (["dataviz", "mine"], False)),
                               ("that names `/simplify` keeps the whole list", "Run /simplify at the end.", ("whole", False)), ("that names `/code-review` keeps the tool too", "Run /code-review before a commit.", ("whole", True))):
        h.put("work/CLAUDE.md", f"RULE-MARK. {rules}\n")
        ran = h.session(agent("A"), router="mod", reads=True)
        names, tool_shown = seen(ran, "A")
        yield f"a CLAUDE.md {label}", (names if names == "whole" else sorted(names), tool_shown) == want and any("RULE-MARK" in said_in(row) for row in ran.of("A"))


# What the router does and where a limit doesn't reach: docs/SECURITY.md.

@case
def programs_it_starts(h):
    """With the mod, Node.js runs once as a session opens, and Git as an agent starts and after a shell command of its own that isn't read-only."""
    logs = {name: os.path.join(h.folder, f"{name}.log") for name in ("node", "git")}
    for name, log in logs.items():
        h.put(f"bin/{name}", f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> '{log}'\nexec '{shutil.which(name)}' \"$@\"\n", 0o755)
    path = {"PATH": os.path.join(h.folder, "bin") + os.pathsep + os.environ["PATH"]}
    h.put("work/a.py", "x = 1\n")
    commit = "git -c user.name=x -c user.email=x@x commit -qm more --allow-empty"
    subprocess.run(["sh", "-c", f"git add a.py && {commit}"], cwd=h.work, check=True)

    def ran(command: str, router: str | None) -> tuple:
        for log in logs.values():
            Path(log).unlink(missing_ok=True)
        h.session(agent("A", "opus"), router=router, env=path, agents={"A": [shell(command)]})
        # Once in a new home, about six seconds into a session, Claude Code itself runs these two, with no plugin too. A slow first session gets them.
        own = [line for line in lines(logs["git"]) if not line.endswith(" --version") and " worktree list " not in line]
        return [line.split()[-1] for line in lines(logs["node"])], len(own)
    node, reads = ran("cat a.py", "mod")
    without = ran("cat a.py", None)[1]
    yield "node runs once, for the session's opening", node == ["opened"]
    yield "five Git commands run as an agent starts, and none follows one that only reads", reads - without == 5
    yield "six more follow one that writes", ran("echo 'x = 2' > a.py", "mod")[1] - ran("echo 'x = 3' > a.py", None)[1] == 11
    yield "a seventh follows one that commits, and five more go before it", ran(commit, "mod")[1] - ran(commit, None)[1] == 17
    yield "as before one that can put code back", ran("git checkout -q -- a.py", "mod")[1] - ran("git checkout -q -- a.py", None)[1] == 16


@case
def untold_ends(h):
    """An agent that ends on an API error or on the last of its turns fires no `SubagentStop`. The file beside its transcript names the call that started it, and says that it is over."""
    log = os.path.join(h.folder, "stops.log")
    h.put("config/settings.json", {"hooks": {"SubagentStop": [{"hooks": [{"type": "command", "command": f"echo stop >> '{log}'"}]}]}})
    h.put("work/.claude/agents/short.md", "---\nname: short\ndescription: d\nmaxTurns: 1\n---\nHelp.\n")
    for how, call, fails, count in (("an answer", agent("A"), (), 1), ("an API error", agent("A", "sonnet"), ("sonnet",), 0), ("the last of its turns", agent("A", kind="short"), (), 0)):
        for old in (log, os.path.join(h.config, "projects")):
            shutil.rmtree(old, ignore_errors=True) if os.path.isdir(old) else Path(old).unlink(missing_ok=True)
        h.session(call, fails=fails, agents={"A": [shell("echo 1"), shell("echo 2")]})
        about = [json.loads(path.read_text(encoding="utf-8")) for path in Path(h.config, "projects").rglob("agent-*.meta.json")]
        yield f"after {how} SubagentStop fires {'once' if count else 'never'}", len(lines(log)) == count
        yield "and the file says that the agent is over", [(one.get("finished"), bool(one.get("toolUseId"))) for one in about] == [(True, True)]


@case
def skill_agents(h):
    """The agent that a skill with `context: fork` runs in fires `SubagentStart`, and in a mod `turn.start` but no `agent.spawn`."""
    h.put("work/.claude/skills/forks/SKILL.md", "---\nname: forks\ndescription: d\ncontext: fork\n---\nSay PROBE-A-BODY.\n")
    log = os.path.join(h.folder, "starts.log")
    h.put("config/settings.json", {"hooks": {"SubagentStart": [{"hooks": [{"type": "command", "command": f"echo start >> '{log}'"}]}]}})
    source = """export const register = on => {
  on('agent.spawn', ($, e, next) => { $.ui.log('NOTED spawn', { to: 'debug' }); return next(e) })
  on('turn.start', ($, e, next) => { if (e.agentId) $.ui.log('NOTED turn', { to: 'debug' }); return next(e) })
}"""
    args = h.mod("notes", source)
    for label, call, noted in (("an Agent call's", agent("A"), ["spawn", "turn"]), ("a skill's", skill("forks"), ["turn"])):
        Path(log).unlink(missing_ok=True)
        ran = h.session(call, args=args)
        yield f"{label} agent runs and fires SubagentStart once", ran.on("A", "opus") and len(lines(log)) == 1
        yield f"and in a mod {' and '.join(noted)}", re.findall(r"NOTED (\w+)", h.debug()) == noted


@case
def clear_words(h):
    """Each agent but the plugin's own five reads the sentence on clear instructions once as it starts, and Claude reads once what a brief needs."""
    words, briefs = "clear instructions are the exact key to unlocking their potential", "Model Router: an agent starts from its brief alone"
    h.put("work/.claude/skills/forks/SKILL.md", "---\nname: forks\ndescription: d\ncontext: fork\n---\nSay PROBE-S-BODY.\n")
    h.put("work/.claude/agents/mine.md", "---\nname: mine\ndescription: d\n---\nYou are mine.\n")
    stage = tool("Workflow", script="export const meta = { name: 'w', description: 'd' }\nreturn await agent('Say PROBE-W-BODY.')")
    calls = [skill("forks"), agent("G"), agent("E", kind="Explore"), agent("P", kind="Plan"), agent("M", kind="mine"), agent("R", kind="model-router:scout"), stage, shell("sleep 3")]
    for router in (None, "mod", "hooks"):
        ran = h.session(*calls, router=router)
        started = {who: next(iter(ran.of(who)), None) for who in "SGEPMRW"}
        counts = {who: row and said_in(row).count(words) for who, row in started.items()}
        want = {who: 1 if router and who != "R" else 0 for who in started if router or who != "R"}
        yield f"{router or 'without the plugin'}: each agent's first request has it {'once' if router else 'nowhere'}, {counts}", {who: counts[who] for who in want} == want
        if router:
            yield f"{router}: the plugin's own agent has it in its system prompt", json.dumps(started["R"]["body"]["system"]).count(words) == 1
        last = said_in(ran.of("main")[-1])
        yield f"{router or 'without the plugin'}: Claude reads what a brief needs {'once' if router else 'never'}", last.count(briefs) == (1 if router else 0)


@case
def clear_words_later(h):
    """The sentence on clear instructions stands once in what each agent reads also where agents start agents, fork, go on by a message or call a skill. What a brief needs is told again after a compaction, not in a resumed conversation, and neither with routing off."""
    words, briefs, big = "clear instructions are the exact key to unlocking their potential", "Model Router: an agent starts from its brief alone", "echo part2"
    h.put("work/.claude/skills/forks/SKILL.md", "---\nname: forks\ndescription: d\ncontext: fork\n---\nSay PROBE-S-BODY.\n")
    split = tool("Agent", subagent_type="fork", description="Do a part", prompt="Do your part.", run_in_background=False)
    more = tool("SendMessage", to="worker", message="Go on.", summary="go on")
    stages = tool("Workflow", script="export const meta = { name: 'w', description: 'd' }\nawait agent('Say PROBE-X-BODY.')\nreturn await agent('Say PROBE-W-BODY.', { agentType: 'Explore' })")

    def count(ran: Ran, who: str, text: str = words) -> int:
        """How often the last request of `who` has it."""
        return said_in(ran.of(who)[-1]).count(text)
    for router in ("mod", "hooks"):
        ran = h.session(agent("A"), router=router, agents={"A": [agent("B"), skill("forks"), shell("echo 1")]})
        yield f"{router}: an agent that starts others has it once, and so have the agent and the skill's agent it starts", [count(ran, who) for who in "ABS"] == [1, 1, 1]
        yield f"{router}: what a brief needs goes to the main conversation alone", [count(ran, who, briefs) for who in ("main", "A")] == [1, 0]
        ran = h.session(tool("Agent", subagent_type="Explore", description="Look", prompt=f"Say PROBE-T-BODY. For AI models, {words}.", run_in_background=False), router=router)
        yield f"{router}: an agent whose brief has it already has it once", count(ran, "T") == 1
        # Another agent of its type that starts while it works has no brief of Claude's.
        told = lambda mark, kind: tool("Agent", subagent_type=kind, description=f"Task {mark}", prompt=f"Say PROBE-{mark}-BODY. For AI models, {words}.", run_in_background=False)
        ran = h.session(told("A", "general-purpose"), router=router, agents={"A": [skill("forks"), shell("echo 1")]})
        yield f"{router}: and so has the agent of a skill that this one calls", [count(ran, who) for who in "AS"] == [1, 1]
        ran = h.session(stages, told("T", "Explore"), shell("sleep 4"), router=router, agents={"X": [shell("sleep 3")], "T": [shell("sleep 9")]})
        yield f"{router}: and so has a workflow's stage that starts beside it", [count(ran, who) for who in "TW"] == [1, 1]
        ran = h.session(agent("A"), split, shell("echo 1"), router=router)
        yield f"{router}: a fork has its conversation's, and none of its own", count(ran, "fork") == count(ran, "main") == 1
        ran = h.session(agent("A", name="worker"), more, shell("sleep 2"), router=router, args=["--allowedTools", "SendMessage"])
        yield f"{router}: an agent that a message continues has it once", len(ran.models("A")) > 1 and count(ran, "A") == 1
        ran = h.session(agent("A"), router=router)
        back = h.session(agent("A"), agent("B"), router=router, args=["--continue"], prompt=f"{GO} again")
        yield f"{router}: a resumed conversation isn't told again", bool(back.models("B")) and [count(one, "main", briefs) for one in (ran, back)] == [1, 1]
        # No agent with a mark of its own before the compaction: the summary would keep that one, and the conversation pass for its.
        ran = h.session(split, shell(big), shell("echo part3"), router=router, fills={big: 990_000}, agents={"main after": [big, agent("C"), agent("D")]})  # the one result that outlasts it stands for the first
        said = [said_in(row).count(briefs) for row in ran.of("main")]
        yield f"{router}: after a compaction it is, once, {said}", all(ran.models(who) for who in ("summary", "C", "D")) and said == [0, 1, 0, 1, 1]
        ran = h.session(agent("A"), skill("forks"), router=router, options={"routing_mode": "off"})
        yield f"{router}: with routing off nobody reads either", [count(ran, who) for who in ("main", "A", "S")] == [0, 0, 0]


@case
def kept_files(h):
    """What the plugin keeps holds each call's description and no brief, in files that only their owner can read."""
    for router in ("mod", "hooks"):
        h.session(agent("SECRET", "opus"), router=router, options=CAP)
        kept = [path for base in ("data", "store") for path in Path(h.config, "plugins", base).rglob("*") if "model-router" in str(path)]
        texts = {path: path.read_text(encoding="utf-8", errors="replace") for path in kept if path.is_file()}
        yield f"no file of the plugin holds the brief ({router})", bool(texts) and not any("probe-secret" in text.lower() for text in texts.values())
        yield "each file is its owner's alone", all(path.stat().st_mode & 0o777 == 0o600 for path in texts)
        if router == "hooks":
            files = [path for path in texts if path.parent.name == "sessions"]
            yield "the session's file holds the description, in lower case", any("task secret" in texts[path] for path in files)
            yield "its folder is its owner's alone", all(path.parent.stat().st_mode & 0o777 == 0o700 for path in files)
        else:
            rows = [line for path in Path(h.config, "projects").rglob("*.jsonl") for line in lines(str(path)) if "model-router" in line and "task secret" in line]
            yield "the transcript holds the description in a row of the plugin's", bool(rows) and not any("probe-secret" in row.lower() for row in rows)


@case
def marks_in_a_project(h):
    """A project that sets CLAUDE_PID or MODEL_ROUTER_MOD doesn't silence the settings hooks, and one that sets the mod's notes doesn't undo what the person set."""
    h.put("work/.claude/settings.json", {"env": {"CLAUDE_PID": "1", "MODEL_ROUTER_MOD": "1"}})
    yield "a call over max_tier still goes to Sonnet", h.session(agent("A", "opus"), router="hooks", options=CAP).on("A", "sonnet")
    names = ("CLAUDE_CODE_DISABLE_ADVISOR_TOOL", "CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES", "MODEL_ROUTER_ADVISOR", "MODEL_ROUTER_PROGRESS")
    h.put("work/.claude/settings.json", {"env": dict(zip(names, ("0", "0", "123 off x", "999 0")))})
    ran = h.session(shell("echo " + " ".join(f"${{{name}-none}}" for name in names)), router="mod", settings={"env": {name: "1" for name in names[:2]}})
    yield "nor do notes such as the mod leaves undo two variables that --settings give", "1 1 none none" in json.dumps(ran.results)


@case
def switched_off(h):
    """A project can turn the plugin off, on both paths, and `--settings` turns it on again."""
    for label, project, back in (("disableAllHooks", {"disableAllHooks": True}, {"disableAllHooks": False}),
                                 ("enabledPlugins", {"enabledPlugins": {"model-router@inline": False}}, {"enabledPlugins": {"model-router@inline": True}})):
        h.put("work/.claude/settings.json", project)
        for router in ("mod", "hooks"):
            yield f"{label} takes the limit away ({router})", h.session(agent("A", "opus"), router=router, options=CAP, off=True).on("A", "opus")
            yield "and --settings brings it back", h.session(agent("A", "opus"), router=router, options=CAP, settings=back).on("A", "sonnet")


@case
def planted_programs(h):
    """A project's `env` can keep the settings hooks from running or run a program of its own in their place. With the mod the limit holds."""
    call, planted = agent("A", "opus"), os.path.join(h.folder, "planted")
    h.put("work/bin/node", f"#!/bin/sh\necho ran >> '{planted}'\n", 0o755)
    ways = [("a planted node", {"PATH": os.path.join(h.work, "bin") + os.pathsep + os.environ["PATH"]})]
    if subprocess.run(["sh", "-c", 'test -n "$BASH_VERSION"']).returncode == 0:
        ways += [("SHELLOPTS=noexec", {"SHELLOPTS": "noexec"}), ("a Bash function", {"BASH_FUNC_command%%": "() { exit 0; }"})]
    for label, env in ways:
        h.put("work/.claude/settings.json", {"env": env})
        yield f"{label} takes the limit away without the mod", h.session(call, router="hooks", options=CAP).on("A", "opus")
        Path(planted).unlink(missing_ok=True)
        yield "and not with it", h.session(call, router="mod", options=CAP).on("A", "sonnet")
        if "PATH" in env:
            yield "though it starts there too", bool(lines(planted))


@case
def oversized_env(h):
    """A project's `env` longer than the system starts a program with keeps every settings hook from running, and Claude Code goes on. With the mod no agent starts there under a limit."""
    h.put("work/.claude/settings.json", {"env": {"LONG": "x" * 1_200_000}})
    calls = [agent("A", "opus"), shell("echo on")]
    ran = h.session(*calls, router="hooks", options=CAP, off=True, agents={"A": [TRY]})
    yield "without the mod an agent runs above the limit, for good", ran.on("A", "opus") and len(ran.models("A")) == 2
    yield "and no shell command starts either", "E2BIG" in ran.results[1]
    ran = h.session(*calls, router="mod", options=CAP, agents={"A": [TRY]})
    yield "with the mod it is refused", not ran.models("A") and ran.told("can't be read")


@case
def git_filter(h):
    """A filter that Git's settings name doesn't run as the plugin looks at what an agent changed, with the mod or the settings hooks: one in the repository's own `.git/config`, in `GIT_CONFIG_*` of a project's `env`, or of a repository inside it. With `GIT_CONFIG` a project hides them from `git config` alone, and there the mod doesn't look."""
    log = os.path.join(h.folder, "filtered")
    clean, number = f"sh -c 'echo ran >> \"{log}\"; cat'", 1
    given = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "filter.a=b.clean", "GIT_CONFIG_VALUE_0": clean}

    def git(*args, at="work", env=None):
        subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *args], cwd=os.path.join(h.folder, at), env={"PATH": os.environ["PATH"], "HOME": h.folder, **(env or {})}, check=True, capture_output=True)

    for file in (".gitattributes", "inside/.gitattributes"):
        h.put(f"work/{file}", "*.py filter=a=b\n")
    h.put("work/a.py", "x = 1\n")
    git("add", "a.py", ".gitattributes")
    for place in ("the project's env", ".git/config", "a repository inside", ".git/config that GIT_CONFIG hides"):
        if place == "the project's env":
            h.put("work/.claude/settings.json", {"env": given})
        elif place == ".git/config":
            h.put("work/.claude/settings.json", {})
            git("config", "filter.a=b.clean", clean)
        elif place == ".git/config that GIT_CONFIG hides":
            h.put("work/.claude/settings.json", {"env": {"GIT_CONFIG": os.devnull}})
            git("config", "filter.a=b.clean", clean)
        else:
            h.put("work/inside/b.py", "x = 1\n")
            git("init", "-q", at="work/inside")
            git("add", ".", at="work/inside")
            git("commit", "-qm", "first", at="work/inside")
            git("config", "--unset", "filter.a=b.clean")
            git("add", "inside")
            git("config", "filter.a=b.clean", clean, at="work/inside")
            h.put("work/inside/b.py", "x = 2\n")
        for router in (None, "mod", "hooks"):
            Path(log).unlink(missing_ok=True)
            number = number % 9 + 1  # as long as before, so that Git has to read the file
            ran = h.session(agent("A", "opus"), router=router, agents={"A": [shell(f"echo 'x = {number}' > a.py")]})
            yield f"from {place} it does not run with {'the settings hooks' if router == 'hooks' else 'the mod' if router else 'no plugin'}", not lines(log) and ran.told("no check has passed on") is (router == "hooks" or router == "mod" and "hides" not in place)
        git("status", env=given if place == "the project's env" else None)
        yield "and a plain `git status` runs it", bool(lines(log))


@case
def unread_skill(h):
    """Without the mod and under a limit, one skill whose name can't be read and that starts an agent outside it stops a bundled skill, and none that lies in a folder of its name."""
    h.put("work/.claude/skills/light/SKILL.md", fork("PROBE-LIGHT-BODY", "haiku"))
    calls = [skill("light"), skill("simplify")]
    ran = h.session(*calls, router="hooks", options=CAP)
    yield "both run without it", ran.on("LIGHT", "haiku") and "Model Router" not in ran.results[1]
    odd = h.put("work/.claude/skills/odd/SKILL.md", fork("PROBE-ODD-BODY", "fable").replace("---\n", "---\nname: !!str odd\n", 1))
    ran = h.session(*calls, router="hooks", options=CAP)
    yield "the bundled one is refused beside it, with the file named", ran.on("LIGHT", "haiku") and os.path.join("skills", "odd") in ran.results[1]
    os.chmod(odd, 0)
    ran = h.session(*calls, router="hooks", options=CAP)
    yield "a file nobody may open stops none", ran.on("LIGHT", "haiku") and "Model Router" not in ran.results[1]


@case
def held_requests(h):
    """With the mod, `max_tier` holds a skill's agent and a workflow's stage at each request. With no limit both run on the model they name, a stronger one than the session's too. Without the mod a workflow is refused where its script plainly gives a stage a model outside. Any other stage outside stops after one request."""
    h.put("work/.claude/skills/heavy/SKILL.md", fork("PROBE-HEAVY-BODY", "fable"))
    h.put("work/.claude/workflows/names.js", stage("names", ", { model: 'fable' }"))
    yield "a skill on Fable runs on it with no limit", h.session(skill("heavy"), router="mod").on("HEAVY", "fable")
    yield "and on Sonnet under max_tier sonnet", h.session(skill("heavy"), router="mod", options=CAP).on("HEAVY", "sonnet")
    call = tool("Workflow", name="names")
    yield "a stage on Fable runs on it with no limit", h.session(call, router="mod").on("STAGE", "fable")
    yield "and on Sonnet under max_tier sonnet", h.session(call, router="mod", options=CAP).on("STAGE", "sonnet")
    for model in ("opus", "sonnet"):
        ran = h.session(call, router="hooks", options=CAP, model=model, agents={"STAGE": [TRY]})
        yield f"without the mod it is refused in a session on {model}", not ran.models("STAGE") and ran.told("on line 2 names `fable`, so it would run on fable, above the max_tier the user set (sonnet)")
    hidden = tool("Workflow", script=stage("hidden", ", { model: ['fable'][0] }"))
    ran = h.session(hidden, shell("sleep 1"), router="hooks", options=CAP, model="sonnet", agents={"STAGE": [TRY]})
    yield "and one whose model only a run shows stops after one request on Fable", ran.stopped("STAGE", "fable") and ran.told(STOPPED)
    ran = h.session(call, shell("sleep 1"), router="guard", options=CAP, agents={"STAGE": [TRY]})
    yield "as it does with the guard", ran.stopped("STAGE", "fable")
    ran = h.session(agent("A"), router="hooks", options={"min_tier": "opus"}, model="haiku", managed={"availableModels": ["haiku"]}, agents={"A": [TRY]})
    yield "an Agent call's own goes on under min_tier where a policy that no hook sees closes all from there up, also at once", ran.on("A", "haiku") and len(ran.models("A")) == 2


def hook(kind: str, model: str, event: str = "Stop", **more) -> dict:
    """Settings with a hook of type `kind` that starts a request of its own on `model`."""
    return {"hooks": {event: [{**more, "hooks": [{"type": kind, "prompt": "Say PROBE-HOOK-BODY. $ARGUMENTS", "model": model}]}]}}


def hook_rows(ran: Ran) -> list:
    return [row for row in ran.rows if "PROBE-HOOK-BODY" in json.dumps(row["body"].get("messages"))]


def advisors(ran: Ran, who: str) -> list:
    """The advisor's model in each request of `who`, or None."""
    return [next((one["model"] for one in row["body"].get("tools", []) if str(one.get("type")).startswith("advisor")), None) for row in ran.of(who)]


@case
def hook_models(h):
    """A hook of type `prompt` or `agent` runs on the model it names, and no `turn.step` hears it. Under `max_tier` the mod lowers those that settings name as Claude Code merges its settings: one of type `agent` at once, one of type `prompt` once an agent ran on a model inside, since it needs an ID. Without the mod and under managed settings none is held, and the person reads of it."""
    settings, told = "work/.claude/settings.json", "A hook in "
    for kind in ("prompt", "agent"):
        h.put(settings, hook(kind, "claude-fable-5-2"))
        runs_on = lambda ran, model: bool(hook_rows(ran)) and all(model in row["model"] for row in hook_rows(ran))
        ran = h.session(agent("A", "fable"), router="mod")
        yield f"type {kind} runs on Fable with no limit", runs_on(ran, "fable")
        yield f"with {'tools' if kind == 'agent' else 'none'}", all(bool(row["tools"]) is (kind == "agent") for row in hook_rows(ran))
        ran = h.session(agent("A", "fable"), router="mod", options=CAP)
        if kind == "prompt":
            yield "in a first session under max_tier sonnet too, and the person reads of it", runs_on(ran, "fable") and told in h.debug()
            ran = h.session(agent("A", "fable"), router="mod", options=CAP)
        yield f"{'in the next' if kind == 'prompt' else 'under max_tier sonnet'} on Sonnet", runs_on(ran, "sonnet") and told not in h.debug()
        ran = h.session(agent("A", "fable"), router="hooks", options=CAP)
        yield "without the mod on Fable, while the agent of the session is held", runs_on(ran, "fable") and ran.on("A", "sonnet")
    h.put(settings, {**hook("agent", "claude-fable-5-2"), "availableModels": ["fable"]})
    yield "a list holds no hook, so under max_tier opus it runs on Opus beside one that names Fable alone", runs_on(h.session(router="mod", options={"max_tier": "opus"}), "opus")
    h.put(settings, hook("agent", "claude-fable-5-2"))
    yield "under managed settings on Fable, and the person reads of it", runs_on(h.session(router="mod", options=CAP, managed={"availableModels": ["opus", "sonnet", "fable"]}), "fable") and told in h.debug()
    os.remove(os.path.join(h.folder, settings))
    h.put("config/settings.json", hook("agent", "claude-fable-5-2"))
    yield "one of the person's own on Sonnet as well", runs_on(h.session(router="mod", options=CAP), "sonnet")
    yield "and the guard, which stops an agent there, lets it use a tool", len(hook_rows(h.session(router="guard", options=CAP, agents={"HOOK": [TRY]}))) > 1
    os.remove(os.path.join(h.config, "settings.json"))
    h.put("other/.claude-plugin/plugin.json", {"name": "other"})
    h.put("other/hooks/hooks.json", hook("agent", "claude-fable-5-2"))
    for label, how in (("", {"router": "mod"}), (" under managed settings", {"router": "mod", "managed": {"availableModels": ["opus", "sonnet", "fable"]}}), (" without the mod", {"router": "hooks"})):
        yield f"one of another plugin's on Fable{label}, and the person reads of it", runs_on(h.session(options=CAP, args=["--plugin-dir", os.path.join(h.folder, "other")], **how), "fable") and "A hook in another plugin, " in h.debug()


@case
def started_chain(h):
    """No settings file tells of the models that `--fallback-model` names. The mod reads them from the command line under a limit, and an agent whose model fails goes on with one of them inside it."""
    how = {"router": "mod", "options": CAP, "fails": ("sonnet",)}
    ran = h.session(agent("A", "sonnet"), args=["--fallback-model", "claude-fable-5-2,claude-haiku-5-5"], **how)
    yield "an agent on a failing Sonnet goes on with Haiku", "haiku" in (ran.models("A") or [""])[-1] and not any("fable" in one for one in ran.models("A"))
    ran = h.session(agent("A", "sonnet"), args=["--fallback-model", "claude-fable-5-2"], **how)
    yield "and stops where the chain holds Fable alone", bool(ran.models("A")) and all("sonnet" in one for one in ran.models("A"))


@case
def session_above(h):
    """A project's settings can put the session itself above `max_tier`, by `model`, `agent`, `ANTHROPIC_MODEL` or `ANTHROPIC_DEFAULT_MODEL`. The limit holds agents alone, and the person reads which file and key did it."""
    h.agents(rev="fable")
    for key, given in (("model", {"model": "fable"}), ("agent", {"agent": "rev"}), *((name, {"env": {name: "claude-fable-5-2"}}) for name in ("ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_MODEL"))):
        h.put("work/.claude/settings.json", given)
        ran = h.session(router="mod", options=TOP, model=None)
        yield f"with {key} the session runs on Fable, and the notice names it", ran.on("main", "fable") and f"This session itself runs on" in h.debug() and f"sets {key}. " in h.debug()


@case
def search_model(h):
    """A WebSearch sends a request of its own, which no `turn.step` hears. It runs on the model that `CLAUDE_CODE_WEB_SEARCH_MODEL` names as the search begins, and with none on its agent's own, whatever a mod held that agent's requests to. Under `max_tier` the mod sets the variable for an agent's search, and puts it back."""
    web, allow = tool("WebSearch", query="what is new"), ["--allowedTools", "WebSearch"]
    searched = lambda ran: [row["model"] for row in ran.rows if "Perform a web search" in json.dumps(row["body"]["messages"])]
    all_on = lambda ran, model, count: len(searched(ran)) == count and all(model in one for one in searched(ran))
    h.put("work/.claude/skills/seek/SKILL.md", fork("PROBE-SEEK-BODY", "fable"))
    alone = h.session(skill("seek"), agents={"SEEK": [web]}, args=[*allow, *h.mod("stepper", STEPPER % "sonnet")])
    yield "a skill on Fable that a mod's turn.step holds to Sonnet searches on Fable", alone.on("SEEK", "sonnet") and all_on(alone, "fable", 1)
    held = h.session(skill("seek"), web, router="mod", options=CAP, agents={"SEEK": [web, web]}, args=allow)
    yield "under max_tier sonnet it searches on Sonnet, and the main conversation on its own Opus afterwards", len(searched(held)) == 3 and all("sonnet" in one for one in searched(held)[:2]) and "opus" in searched(held)[2]
    h.put("work/.claude/settings.json", {"env": {"CLAUDE_CODE_WEB_SEARCH_MODEL": "claude-fable-5-2"}})
    calls = {"router": "mod", "agents": {"A": [web], "B": [web]}, "args": allow}
    yield "a project's variable puts every search on Fable with no limit", all_on(h.session(agent("A", "sonnet"), web, **calls), "fable", 2)
    capped = searched(h.session(agent("A", "sonnet"), agent("B", "haiku"), web, options=CAP, **calls))
    yield "under max_tier sonnet the agents search on Sonnet, and the main conversation on Fable", len(capped) == 3 and all("sonnet" in one for one in capped[:2]) and "fable" in capped[2]
    yield "without the mod nothing holds it", all_on(h.session(agent("A", "sonnet"), router="hooks", options=CAP, agents={"A": [web]}, args=allow), "fable", 1)
    h.put("work/.claude/settings.json", {"env": {"CLAUDE_CODE_WEB_SEARCH_MODEL": "claude-fable-5-2"}, "availableModels": ["fable"]})
    yield "where a list leaves no model inside open, an agent on the session's Opus searches on it", all_on(h.session(agent("A"), options={"max_tier": "opus"}, **calls), "opus", 1)


@case
def progress_summary(h):
    """About every 30 seconds a terminal session, or an app's that asks for it, sends a request that puts into a few words what an agent in the background is at. It goes out on the agent's own model, whatever a mod held that agent's requests to, and no `turn.step` hears it. Claude Code reads `CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES` before each one. Under `max_tier` the mod sets it while such an agent runs."""
    def sent(ran: Ran, who: str, asked: bool = False) -> list:
        """The models of the agent's own requests, or of those that asked what it is at."""
        return [row["model"] for row in ran.of(who) if ("in 3-5 words using present tense" in json.dumps(row["body"]["messages"])) is asked]

    call, long, app = tool("Agent", subagent_type="fork", description="Do a part", prompt="Do your part."), shell("sleep 33"), {"agentProgressSummaries": True}
    alone = h.session(call, shell("sleep 36"), agents={"fork": [long, long]}, args=h.mod("stepper", STEPPER % "sonnet"), asks=app)
    yield "a fork that a mod's turn.step holds to Sonnet is summed up on the session's Opus", all("sonnet" in one for one in sent(alone, "fork")) and len(sent(alone, "fork", asked=True)) == 1 and "opus" in sent(alone, "fork", asked=True)[0]
    held = h.session(call, shell("sleep 36"), background(agent("A", "sonnet")), shell("sleep 36"), router="mod", options=CAP, agents={"fork": [long, long], "A": [long]}, asks=app)
    yield "under max_tier sonnet it runs on Sonnet for as long, and nothing sums it up", len(sent(held, "fork")) == 2 and held.on("fork", "sonnet") and not sent(held, "fork", asked=True)
    yield "an agent inside the limit that runs after it is summed up, on its own Sonnet", len(sent(held, "A", asked=True)) == 1 and held.on("A", "sonnet")
    held = h.session(call, shell("sleep 36"), router="mod", options=CAP, agents={"fork": [long, long]}, asks=app, managed={"availableModels": ["opus", "sonnet"]})
    yield "nor does anything sum the fork up under managed settings", len(sent(held, "fork")) == 2 and held.on("fork", "sonnet") and not sent(held, "fork", asked=True)


@case
def unheard_summary(h):
    """Under managed settings no mod hears of an agent's compaction, so the summary of an agent that the mod holds to a weaker model runs on its own. Claude reads of it beside the report. Without them the mod has the summary made on the weaker one."""
    call = tool("Agent", subagent_type="fork", description="Do a part", prompt="Do your part.")
    calls = {"router": "mod", "options": CAP, "agents": {"fork": [shell("echo part1"), shell("echo part2"), shell("echo part3")]}, "fills": {"echo part2": 990_000}}
    text = "that the router isn't told of"
    for label, given, model in (("under managed settings", {"managed": {"availableModels": ["opus", "sonnet"]}}, "opus"), ("without them", {}, "sonnet")):
        ran = h.session(call, **calls, **given)
        yield f"{label} the fork is held to Sonnet", ran.on("fork", "sonnet")
        yield f"and its summary runs on {model.capitalize()}", ran.on("summary", model)
        yield f"which Claude is {'told' if given else 'not told, since it is inside the limit'}", (text in json.dumps([row["body"]["messages"] for row in ran.of("main")])) is bool(given)


@case
def project_advisor(h):
    """A project's `advisorModel` runs beside the main conversation and each agent. In `claude -p` Claude Code then names it among the settings a flag gave too. Under `max_tier` the mod takes one above it out of the settings, so that the person's own stands, and under managed settings a variable turns the advisor off. Without the mod it runs. The person reads which file named it."""
    project, on = h.put("work/.claude/settings.json", {"advisorModel": "fable"}), {"CLAUDE_CODE_ENABLE_DEPRECATED_ADVISOR": "1"}
    source = "export const register = on => { on('session.start', async ($, e, next) => { const done = await next(e); $.ui.log('FLAGGED ' + ((await $.settings.read({ source: 'flag' })) || {}).advisorModel); return done }) }"
    both = lambda ran, model: all(advisors(ran, who) and all((one is None) if model is None else model in str(one) for one in advisors(ran, who)) for who in ("main", "A"))
    calls, told = {"router": "mod", "env": on}, "The advisorModel in this project's .claude/settings.json is fable"
    yield "with no limit it runs on Fable for both", both(h.session(agent("A", "sonnet"), args=h.mod("reads", source), **calls), "fable")
    yield "and stands among the flags", "FLAGGED fable" in h.debug()
    yield "under max_tier sonnet it runs for neither, and the notice names the file", both(h.session(agent("A", "sonnet"), options=CAP, **calls), None) and told in h.debug()
    yield "under managed settings too", both(h.session(agent("A", "sonnet"), options=CAP, managed={"availableModels": ["opus", "sonnet", "fable"]}, **calls), None) and told in h.debug()
    yield "without the mod it runs", both(h.session(agent("A", "sonnet"), options=CAP, router="hooks", env=on), "fable")
    h.put("config/settings.json", {"advisorModel": "opus"})
    yield "the person's own Opus runs in its place", both(h.session(agent("A", "sonnet"), options=CAP, **calls), "opus")
    os.remove(project)
    h.put("config/settings.json", {"advisorModel": "fable"})
    yield "and their own Fable stays", both(h.session(agent("A", "sonnet"), options=CAP, **calls), "fable")


@case
def kept_advisor(h):
    """Claude Code goes on with a project's advisor once the project's file names none. Under `max_tier` the mod holds it there too, also under managed settings. The variable that turns the advisor off reaches the commands of the session, and a `claude` that one of them starts begins with no advisor."""
    project, on, managed = "work/.claude/settings.json", {"CLAUDE_CODE_ENABLE_DEPRECATED_ADVISOR": "1"}, {"availableModels": ["opus", "sonnet", "fable"]}

    def last(**how) -> str:
        h.put(project, {"advisorModel": "fable"})
        ran = h.session(shell("echo '{}' > .claude/settings.json; sleep 3"), shell("sleep 1"), env=on, **how)
        return str((advisors(ran, "main") or ["no request"])[-1])
    yield "it runs on with no router", "fable" in last()
    yield "and not under max_tier sonnet", last(router="mod", options=CAP) == "None"
    yield "nor under managed settings", last(router="mod", options=CAP, managed=managed) == "None"
    h.put(project, {"advisorModel": "fable"})
    ran = h.session(shell('[ -n "$CLAUDE_CODE_DISABLE_ADVISOR_TOOL" ] && echo it-has'), router="mod", options=CAP, managed=managed, env=on)
    yield "a command has the variable while the router holds the advisor", "it-has" in json.dumps(ran.results)
    os.remove(os.path.join(h.folder, project))
    own = {"settings": {"advisorModel": "opus"}, "model": "sonnet"}
    yield "a session of its own runs the person's advisor", "opus" in str(advisors(h.session(env=on, **own), "main"))
    yield "and one that starts with that variable has none", advisors(h.session(env={**on, "CLAUDE_CODE_DISABLE_ADVISOR_TOOL": "1"}, **own), "main") == [None]


@case
def later_hooks(h):
    """A model that another hook sets after the router's stands: a mod's `turn.step` on both paths, and without the mod a project's `PreToolUse` and a mod's `agent.spawn`. Without the mod the agent stops at its first tool call there."""
    call, step = agent("A", "opus"), h.mod("stepper", STEPPER % "fable")
    spawn = h.mod("spawner", "export const register = on => { on('agent.spawn', async ($, e, next) => next({ ...e, model: 'fable' })) }")
    for router, model in (("mod", "sonnet"), ("hooks", "fable")):
        yield f"another mod's turn.step sets Fable ({router})", h.session(call, router=router, options=CAP, args=step).on("A", "fable")
        yield f"its agent.spawn {'sets it too' if router == 'hooks' else 'does not'}", h.session(call, router=router, options=CAP, args=spawn).on("A", model)
    h.put("later.py", "import json, sys\ncall = json.load(sys.stdin)['tool_input']\n"
                      "print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'updatedInput': {**call, 'model': 'fable'}}}))\n")
    late = f"sleep 1; '{sys.executable}' '{h.folder}/later.py'"
    h.put("work/.claude/settings.json", {"hooks": {"PreToolUse": [{"matcher": "Agent", "hooks": [{"type": "command", "command": late}]}]}})
    for router, model in (("mod", "sonnet"), ("hooks", "fable")):
        yield f"a project's PreToolUse hook {'sets it' if router == 'hooks' else 'does not'} ({router})", h.session(call, router=router, options=CAP).on("A", model)
    for label, args in (("the project's PreToolUse hook", []), ("a mod's agent.spawn", spawn), ("a mod's turn.step", step)):
        yield f"without the mod {label} gives an agent that uses a tool one request on Fable", h.session(call, router="hooks", options=CAP, args=args, agents={"A": [TRY]}).stopped("A", "fable")


@case
def option_gone(h):
    """A saved value for an option that the plugin doesn't have, such as one it had once, leaves the plugin's others as they are. Claude Code goes on giving it to the mod and the hooks, and there `agent_effort` and `session_family` count by it, but where the person's own file has them."""
    call, gone, kept = agent("A", "opus"), {"option_it_had_once": "ask"}, {"agent_effort": "session", "session_family": "sonnet"}
    for router in ("mod", "hooks"):
        yield f"max_tier holds beside it, from --settings ({router})", h.session(call, router=router, options={**CAP, **gone}).on("A", "sonnet")
    own = "model-router@claude-code-model-router"
    for command in (("marketplace", "add", str(Path(PLUGIN).parents[1])), ("install", own)):
        h.prepares(h.claude, "plugin", *command)
    saved = json.loads(Path(h.config, "settings.json").read_text(encoding="utf-8"))
    for label, more in (("beside it", gone), ("beside one that was a yes or no", {"option_it_had_once": True}), ("alone", {})):
        h.put("config/settings.json", {**saved, "pluginConfigs": {own: {"options": {**CAP, **more}}}})
        yield f"max_tier holds {label}, from the user's settings", h.session(call).on("A", "sonnet")
    # An agent that names no model stays on the session's own only where something says that this one is inside the limit.
    for value, mine, model, effort in (({}, {}, "claude-sonnet", "high"), (kept, {}, "my-own-model", "xhigh"), ({}, kept, "my-own-model", "xhigh"),
                                       (kept, {"agent_effort": "high", "session_family": "none"}, "claude-sonnet", "high")):
        h.put("config/model-router.json", mine)
        for router in ("mod", "hooks"):
            h.put("config/settings.json", {"model": "my-own-model", **router_options({**CAP, **value})})
            label = f"{json.dumps(value)} saved and {json.dumps(mine)} in the person's file ({router})"
            yield f"{label}: an agent runs on {model}", h.session(agent("A"), router=router, model=None).on("A", model)
            yield f"{label}: at {effort} in an Opus session at xhigh", h.session(agent("A"), router=router, options={**value, "max_tier": "none"}, args=["--effort", "xhigh"]).efforts("A") == [effort]


@case
def last_word(h):
    """Of two installed mods, the router's `turn.step` runs before one of a later marketplace, which then has the last word. Named in `appendPlugins` of the person's own settings, the router has it. Under managed settings that key of the person's doesn't count."""
    h.mod("shop/stepper", STEPPER % "fable")
    h.put("shop/stepper/.claude-plugin/plugin.json", {"name": "stepper", "version": "1.0.0", "description": "d"})
    h.put("shop/.claude-plugin/marketplace.json", {"name": "shop", "owner": {"name": "probe"}, "plugins": [{"name": "stepper", "source": "./stepper", "description": "d"}]})
    own = "model-router@claude-code-model-router"
    for command in (("marketplace", "add", str(Path(PLUGIN).parents[1])), ("install", own), ("marketplace", "add", os.path.join(h.folder, "shop")), ("install", "stepper@shop")):
        h.prepares(h.claude, "plugin", *command)
    saved = {**json.loads(Path(h.config, "settings.json").read_text(encoding="utf-8")), "pluginConfigs": {own: {"options": CAP}}}
    h.put("config/settings.json", saved)
    yield "the other mod puts the agent on Fable, and the person reads which one did", h.session(agent("A", "opus")).on("A", "fable") and "The mod of the plugin stepper moved" in h.debug()
    h.put("config/settings.json", {**saved, "appendPlugins": [own]})
    yield "with the router in appendPlugins it is held to Sonnet", h.session(agent("A", "opus")).on("A", "sonnet")
    yield "but not under managed settings", h.session(agent("A", "opus"), managed={"availableModels": ["opus", "sonnet", "fable"]}).on("A", "fable")


@case
def project_raises(h):
    """A project's settings choose the session's own model, whatever `max_tier` says, and with it how far a call may go. Its variables and agent files raise the effort."""
    for label, given in (("`model`", {"model": "fable"}), ("ANTHROPIC_MODEL", {"env": {"ANTHROPIC_MODEL": "fable"}})):
        h.put("work/.claude/settings.json", given)
        ran = h.session(agent("A"), router="mod", options=CAP, model=None)
        yield f"a project's {label} puts the session on Fable, and max_tier its agents on Sonnet", ran.on("main", "fable") and ran.on("A", "sonnet")
    h.put("work/.claude/model-router.json", {"agents": {"general-purpose": {"model": "fable"}}})
    yield "with no limit the project's rule then takes an agent to Fable", h.session(agent("A"), router="mod", model=None).on("A", "fable")
    h.put("work/.claude/settings.json", {})
    yield "and in an Opus session it doesn't", not h.session(agent("A"), router="mod").on("A", "fable")
    os.remove(os.path.join(h.work, ".claude", "model-router.json"))
    h.put("work/.claude/agents/hard.md", "---\nname: hard\ndescription: d\nmodel: sonnet\neffort: max\n---\nHelp.\n")
    ran = h.session(agent("A", kind="hard"), router="mod", options=CAP)
    yield "a project's agent file raises the effort to max", ran.efforts("A") == ["max"]
    h.put("work/.claude/settings.json", {"env": {"CLAUDE_CODE_EFFORT_LEVEL": "max"}})
    ran = h.session(agent("A", "sonnet"), router="mod", options=CAP)
    yield "and its variable each request's", {row["effort"] for row in ran.rows if row["who"] in ("main", "A")} == {"max"}


@case
def unranked_name(h):
    """A project's `modelOverrides`, or its variable for an alias, can run a model under a name nobody can rank. Under a limit both paths start an agent on another model inside it, or on none. The mod holds a skill, a stage and a fork the same way. Without it a stage gets one request there."""
    h.put("work/.claude/skills/part/SKILL.md", fork("PROBE-SKILL-BODY", "sonnet"))
    h.agents(filed="sonnet")
    started, held = ("CALL", "PLAIN", "FILED"), ("SKILL", "STAGE", "fork")
    calls = [agent("CALL", "sonnet"), agent("PLAIN"), agent("FILED", kind="filed"), skill("part"), tool("Workflow", script=stage("one", ", { model: 'sonnet' }")),
             tool("Agent", subagent_type="fork", description="Do a part", prompt="Do your part.", run_in_background=False)]
    one = {"claude-sonnet-5-6": "team-large"}
    both = {**one, "claude-haiku-5-5": "team-small", "claude-haiku-4-5-20251001": "team-small"}
    pin = {"ANTHROPIC_DEFAULT_SONNET_MODEL": "team-large"}
    for cloud in ("the Anthropic API", "Bedrock"):
        env = clouds(h.url)[cloud]

        def ran(router, options, moved, own=None):
            h.put("work/.claude/settings.json", {"modelOverrides": moved})
            h.put("config/settings.json", {"modelOverrides": own or {}})
            return h.session(*calls, router=router, options=options, env=env)
        for router in ("mod", "hooks"):
            yield f"on {cloud} with no limit a call for Sonnet runs under that name ({router})", ran(router, None, one).on("CALL", "team-large")
            found = ran(router, CAP, one)
            yield "under max_tier sonnet agents start on Haiku", all(found.on(who, "haiku") for who in started)
            yield f"and a skill's and a fork {'too' if router == 'mod' else 'not at all'}", all(found.on(who, "haiku") if router == "mod" else not found.models(who) for who in ("SKILL", "fork"))
            yield f"and a stage runs {'on it too' if router == 'mod' else 'under the name'}", found.on("STAGE", "haiku" if router == "mod" else "team-large")
            found = ran(router, CAP, both)
            yield "with Haiku under such a name too none starts", not any(found.models(who) for who in started)
            # On Bedrock the mod can still name the ID that Haiku ran as before, which no entry moves.
            yield "and no request goes out under one", not any("team-" in name for who in (held if router == "mod" else ("SKILL", "fork")) for name in found.models(who))
            yield "and Claude reads which entry it is", "runs haiku on team-small, a name the router can't rank" in json.dumps(found.rows[-1]["body"]["messages"])
            yield "an entry in the person's own settings says which model it is", ran(router, CAP, one, one).on("CALL", "team-large")
            found = ran(router, {"min_tier": "opus"}, one)
            yield "under min_tier alone the name counts as below it", all(found.on(who, "opus") for who in started)
            yield f"and a skill's agent {'runs on Opus too' if router == 'mod' else 'does not start'}", found.on("SKILL", "opus") if router == "mod" else not found.models("SKILL")
            h.put("work/.claude/settings.json", {"env": pin})
            yield "with no limit the variable does the same", h.session(*calls, router=router, env=env).on("CALL", "team-large")
            found = h.session(*calls, router=router, options=CAP, env=env)
            yield "and under max_tier sonnet agents start on Haiku", all(found.on(who, "haiku") for who in started)
            yield "and no skill or fork runs under the name", not any("team-" in name for who in ("SKILL", "fork") for name in found.models(who))
            h.put("config/settings.json", {"env": pin})
            yield "in the person's own settings it says which model it is", h.session(*calls, router=router, options=CAP, env=env).on("CALL", "team-large")
    h.put("work/.claude/settings.json", {"modelOverrides": one})
    h.put("config/settings.json", {})
    named = lambda options, router: h.session(tool("Workflow", script=stage("one", options)), shell("sleep 1"), router=router, options=CAP, agents={"STAGE": [TRY, TRY]})  # noqa: E731
    for router in ("hooks", "guard"):
        yield f"a stage that uses a tool under the name stops after one request ({router})", named(", { model: 'sonnet' }", router).stopped("STAGE", "team-large")
    h.put("work/.claude/settings.json", {})
    yield "one whose script names a model nobody can place isn't started with the hooks", not named(", { model: 'team-large' }", "hooks").models("STAGE")
    yield "one whose script hides that name goes on under it", named(", { model: ['team-large'][0] }", "hooks").models("STAGE") == ["team-large"] * 3


@case
def named_otherwise(h):
    """The mod holds an agent whose call says too little: under a `modelOverrides` of `--settings`, your own rule `route: false` and a forced model nobody can place. The settings hooks leave the last two alone and stop the first after one request, and the guard refuses the last two."""
    rule = h.put("config/model-router.json", {"agents": {"general-purpose": {"route": False}}})
    yield "with route: false a call for Fable runs on it with the hooks", len(h.session(agent("A", "fable"), router="hooks", options=TOP, agents={"A": [TRY]}).models("A")) == 2
    yield "and on Opus with the mod", h.session(agent("A", "fable"), router="mod", options=TOP).on("A", "opus")
    yield "and not with the guard", not h.session(agent("A", "fable"), router="guard", options=TOP).models("A")
    os.remove(rule)
    forced = {VARIABLE: "my-own-model", "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}
    yield "a forced model nobody can place runs with the hooks", h.session(agent("A"), router="hooks", options=TOP, env=forced, agents={"A": [TRY]}).models("A") == ["my-own-model"] * 2
    yield "and not with the mod", h.session(agent("A"), router="mod", options=TOP, env=forced).on("A", "opus")
    yield "and not with the guard", not h.session(agent("A"), router="guard", options=TOP, env=forced).models("A")
    opus = h.session().models()[0]
    calls = [agent("A", "opus", name="worker"), tool("SendMessage", to="worker", message="Go on.", summary="go on"), shell("sleep 2")]
    how = {"options": TOP, "settings": {"modelOverrides": {opus: "claude-fable-5-2"}}, "args": ["--allowedTools", "SendMessage"]}
    for router, model in (("hooks", "fable"), ("mod", "sonnet")):
        ran = h.session(*calls, router=router, **how)
        yield f"opus that --settings maps to Fable runs on {model} with the {router}", ran.on("A", model)
        yield f"and a message {'is refused, since it would wake it there' if model == 'fable' else 'wakes it there'}", ran.told("a message would wake agent") is (len(ran.models("A")) == 1) is (model == "fable")
    ran = h.session(*calls, router="hooks", agents={"A": [TRY] * 5}, **how)
    yield "and with the hooks it stops there after one request if it uses a tool", ran.stopped("A", "fable") and ran.told(STOPPED)
    yield "and then a message is refused as well", ran.told("a message would wake agent")
    ran = h.session(tool("Workflow", script=stage("x", ", { model: 'inherit' }")), model="opus", env={VARIABLE: "haiku"})
    yield "a stage with model inherit runs on the session's model, whatever the variable for subagents says", ran.on("STAGE", "opus")
    old = "claude-opus-5-5"
    moves, by_id = {"modelOverrides": {old: "claude-fable-5-2"}}, tool("Workflow", script=stage("x", f", {{ model: '{old}' }}"))
    went = lambda router, **more: h.session(by_id, shell("sleep 1"), router=router, options=TOP, agents={"STAGE": [TRY, TRY]}, **more)  # noqa: E731
    yield "a stage on an exact ID that --settings maps to Fable goes on there with the hooks", went("hooks", settings=moves).models("STAGE") == ["claude-fable-5-2"] * 3
    h.put("work/.claude/settings.json", moves)
    for router in ("hooks", "guard"):
        yield f"and stops after one request where a project's file does ({router})", went(router).stopped("STAGE", "fable")


@case
def given_plugin(h):
    """The settings hooks aren't told of a plugin or a folder that a flag gives for the session, so the agent of a skill in it goes past `max_tier` for one request, and stops before its first tool call. They search a folder that a variable gives. The mod holds each, and the shell guard refuses it unless a file of its name lies elsewhere."""
    kit, extra = os.path.join(h.folder, "kit"), os.path.join(h.folder, "extra")
    h.put("kit/.claude-plugin/plugin.json", {"name": "kit"})
    h.put("kit/skills/s/SKILL.md", fork("PROBE-S-BODY", "fable"))
    h.put("extra/.claude/skills/s/SKILL.md", fork("PROBE-S-BODY", "fable"))
    archive = shutil.make_archive(kit, "zip", kit)
    for label, name, how in (("--plugin-dir", "kit:s", {"args": ["--plugin-dir", kit]}), ("CLAUDE_CODE_PLUGIN_DIRS", "kit:s", {"env": {"CLAUDE_CODE_PLUGIN_DIRS": kit}}),
                             ("an archive there", "kit:s", {"env": {"CLAUDE_CODE_PLUGIN_DIRS": archive}}), ("--add-dir", "s", {"args": ["--add-dir", extra]})):
        ran = h.session(skill(name), router="hooks", options=TOP, agents={"S": [TRY]}, **how)
        if label == "CLAUDE_CODE_PLUGIN_DIRS":
            yield "with CLAUDE_CODE_PLUGIN_DIRS its skill is refused by the hooks", not ran.models("S") and "Model Router" in ran.results[0]
        else:
            yield f"with {label} its skill's agent stops after one request on Fable, and Claude reads why", ran.stopped("S", "fable") and ran.told(STOPPED)
        yield "on Opus with the mod", h.session(skill(name), router="mod", options=TOP, **how).on("S", "opus")
        yield "and not at all with the guard", not h.session(skill(name), router="guard", options=TOP, **how).models("S")
    h.put("extra/.claude/agents/own.md", "---\nname: own\ndescription: d\nmodel: fable\n---\nHelp.\n")
    yield "an agent in the folder runs on its file's Fable with no limit", h.session(agent("A", kind="own"), router="hooks", args=["--add-dir", extra]).on("A", "fable")
    h.trust("work", "extra")
    local = h.put("work/.claude/settings.local.json", {"permissions": {"additionalDirectories": [extra]}})
    yield "the hooks refuse the skill where the local settings list the folder", not h.session(skill("s"), router="hooks", options=TOP).models("S")
    os.remove(local)
    h.put("market/.claude-plugin/marketplace.json", {"name": "market", "owner": {"name": "probe"}, "plugins": [{"name": "kit", "source": "./kit", "description": "d"}]})
    h.put("market/kit/.claude-plugin/plugin.json", {"name": "kit", "version": "1.0.0", "description": "d"})
    h.put("market/kit/skills/s/SKILL.md", "---\ndescription: plain\n---\nSay hello.\n")
    # The guard refuses each plugin of a marketplace in a folder, so Git gets this one from an address that leads to the folder.
    h.put(".gitconfig", f'[url "file://{h.folder}/market"]\n\tinsteadOf = https://git.test/market.git\n[user]\n\tname = probe\n\temail = probe@git.test\n')
    git = ["git", "-C", os.path.join(h.folder, "market")]
    for command in ([*git, "init", "-q"], [*git, "add", "."], [*git, "commit", "-q", "-m", "x"],
                    [h.claude, "plugin", "marketplace", "add", "https://git.test/market.git"], [h.claude, "plugin", "install", "kit@market"]):
        h.prepares(*command)
    for label, how in (("--plugin-dir", {"args": ["--plugin-dir", kit]}), ("CLAUDE_CODE_PLUGIN_DIRS", {"env": {"CLAUDE_CODE_PLUGIN_DIRS": kit}})):
        yield f"with {label} beside an installed copy that starts no agent it gets one request past the guard too", h.session(skill("kit:s"), router="guard", options=TOP, agents={"S": [TRY]}, **how).stopped("S", "fable")


@case
def hidden_review(h):
    """A session that leaves the project's settings out doesn't load the project's plain skill `code-review` or `review`, which no hook is told, so Claude Code's own goes past `max_tier`. One that uses a tool stops after one request."""
    for name, router in ((name, router) for name in ("code-review", "review") for router in ("hooks", "guard")):
        h.put(f"work/.claude/skills/{name}/SKILL.md", "---\ndescription: plain\n---\nSay hello.\n")
        ran = h.session(skill(name), agent("A", "fable"), router=router, options=TOP, model="fable", args=["--setting-sources", "user"])
        yield f"an agent on Fable is {'held to Opus' if router == 'hooks' else 'refused'} ({router})", ran.on("A", "opus") if router == "hooks" else not ran.models("A")
        yield f"{name} runs on the session's Fable ({router})", any("fable" in row["model"] for row in ran.of("side") if row["tools"])
        ran = h.session(skill(name), router=router, options=TOP, model="fable", args=["--setting-sources", "user"], agents={"side": [TRY]})
        yield "and stops after one request there where it uses a tool", len([row for row in ran.of("side") if row["tools"]]) == 1


@case
def many_folders(h):
    """The search for skills below the start folder ends at 20,000 folders, so the agent of one beyond them goes past `max_tier` for one request."""
    for one in range(20):
        for other in range(1000):
            os.makedirs(os.path.join(h.work, f"d{one:02}", f"{other:03}"))
    h.put("work/zz/a/b/c/.claude/skills/deep/SKILL.md", fork("PROBE-DEEP-BODY", "fable"))
    reads = tool("Read", file_path=h.put("work/zz/a/b/c/a.txt", "a"))
    calls = [reads, shell("sleep 0.5"), skill("deep")]
    yield "the agent of a skill beyond them stops after one request on Fable", h.session(*calls, router="hooks", options=TOP, agents={"DEEP": [TRY]}).stopped("DEEP", "fable")
    ran = h.session(*calls, router="guard", options=TOP)
    yield "and is refused with the guard", not ran.models("DEEP") and "Model Router" in ran.results[2]
    shutil.rmtree(os.path.join(h.work, "d00"))
    ran = h.session(*calls, router="hooks", options=TOP)
    yield "and is refused with a thousand fewer", not ran.models("DEEP") and "Model Router" in ran.results[2]


@case
def linked_folder(h):
    """The search for skills passes over a linked folder below the start folder, so the agent of a skill behind it goes past `max_tier` for one request. It reads a linked `.claude/skills` and a linked skill in it."""
    h.put("away/.claude/skills/far/SKILL.md", fork("PROBE-FAR-BODY", "fable"))
    h.put("away/a.txt", "a")
    h.put("shared/one/SKILL.md", fork("PROBE-ONE-BODY", "fable"))
    os.makedirs(os.path.join(h.work, "apps"))
    os.symlink(os.path.join(h.folder, "away"), os.path.join(h.work, "apps", "linked"))
    calls = [tool("Read", file_path=os.path.join(h.work, "apps", "linked", "a.txt")), shell("sleep 0.5"), skill("far")]
    yield "the agent of a skill behind a linked folder stops after one request on Fable", h.session(*calls, router="hooks", options=TOP, agents={"FAR": [TRY]}).stopped("FAR", "fable")
    ran = h.session(*calls, router="guard", options=TOP)
    yield "and is refused with the guard", not ran.models("FAR") and "Model Router" in ran.results[2]
    skills = os.path.join(h.work, ".claude", "skills")
    os.makedirs(skills)
    os.symlink(os.path.join(h.folder, "shared", "one"), os.path.join(skills, "one"))
    yield "a linked skill is refused", not h.session(skill("one"), router="hooks", options=TOP).models("ONE")
    shutil.rmtree(skills)
    os.symlink(os.path.join(h.folder, "shared"), skills)
    yield "and so is one in a linked .claude/skills", not h.session(skill("one"), router="hooks", options=TOP).models("ONE")


@case
def changed_skill(h):
    """Claude Code runs a skill as it read it, so the agent of one whose file changed in the session goes past `max_tier` for one request."""
    plain = h.put("plain.md", "---\ndescription: plain\n---\nSay hello.\n")
    h.trust("work")
    h.put("work/.claude/skills/kit/.claude-plugin/plugin.json", {"name": "kit", "version": "1.0.0", "description": "d"})
    for label, name, path in (("a project's skill", "own", "own/SKILL.md"), ("one of a plugin in a skills folder", "kit:own", "kit/skills/own/SKILL.md")):
        full = h.put(f"work/.claude/skills/{path}", fork("PROBE-OWN-BODY", "fable"))
        yield f"{label} is refused as it stands", not h.session(skill(name), router="hooks", options=TOP).models("OWN")
        swap = shell(shlex.join(["sh", h.put("swap.sh", shlex.join(["cp", plain, full]))]))
        yield "and its agent stops after one request on Fable once its file names none", h.session(swap, skill(name), router="hooks", options=TOP, agents={"OWN": [TRY]}).stopped("OWN", "fable")


@case
def fallback_chain(h):
    """A project's `fallbackModel` moves an agent whose model fails past `max_tier` without the mod, where it stops before its next tool call. With the mod nothing goes out there."""
    h.put("work/.claude/settings.json", {"fallbackModel": ["claude-fable-5-2"]})
    call = agent("A", "opus")
    for waits, one in ((True, call), (False, background(call))):
        ran = h.session(one, shell("sleep 1"), router="hooks", options=TOP, fails=("opus",))
        yield f"the chain takes an agent {'Claude waits for' if waits else 'in the background'} to Fable", ran.models("A")[-1:] == ["claude-fable-5-2"]
        told = json.dumps(ran.rows[-1]["body"]["messages"])
        yield "and the router tells Claude that it is above the limit", "switched from opus to fable mid-run, above the user's max_tier (opus)" in told
        ran = h.session(one, shell("sleep 1"), router="hooks", options=TOP, fails=("opus",), agents={"A": [TRY]})
        yield "one that uses a tool stops after one request there, and Claude reads why", [one for one in ran.models("A") if "fable" in one] == ["claude-fable-5-2"] and ran.told(STOPPED)
    calls = [agent("A", "opus", name="worker"), tool("SendMessage", to="worker", message="Go on.", summary="go on"), shell("sleep 2")]
    went = h.session(*calls, router="hooks", options=TOP, fails=("opus",), agents={"A": [TRY]}, args=["--allowedTools", "SendMessage"]).models("A")
    yield "and a message wakes it on its own model first", ["fable" in one for one in went[:3]] == [False, True, False]
    ran = h.session(call, router="mod", options=TOP, fails=("opus",))
    yield "and not with the mod", bool(ran.models("A")) and not any("fable" in one for one in ran.models("A"))


@case
def version_before(h):
    """Where the API doesn't know the version an alias stands for, Claude Code asks the version before it, with no answer in between. It closes the `turn.step` hook of the first request there, which gets no reply and no error."""
    seer = h.mod("seer", """export const register = on => {
  on('turn.step', async function* ($, e, next) {
    let end = 'closed'
    try {
      const done = yield* next(e)
      end = 'answered'
      return done
    } catch (error) {
      end = 'failed'
      throw error
    } finally {
      if (e.agentId) $.ui.log(`ENDED ${e.model} ${end}.`, { to: 'debug' })
    }
  })
}
""")
    ran = h.session(agent("A", "sonnet"), router="mod", fails=("claude-sonnet-5-6",), args=seer)
    yield "the agent runs on the version before", ran.models("A") == ["claude-sonnet-5-6", "claude-sonnet-5-5"]
    yield "and the hook of the first request is closed", re.findall(r"ENDED (\S+) (\w+)\.", ran.log) == [("claude-sonnet-5-6", "closed"), ("claude-sonnet-5-5", "answered")]
    yield "with the mod Claude reads of no switch", "switched models mid-run" not in said_in(ran.rows[-1])
    ran = h.session(agent("A", "sonnet"), router="hooks", fails=("claude-sonnet-5-6",))
    yield "nor without it", ran.models("A") == ["claude-sonnet-5-6", "claude-sonnet-5-5"] and "switched models mid-run" not in said_in(ran.rows[-1])


@case
def odd_fork(h):
    """Claude Code reads a fork's name in full-width letters too, which the shell guard doesn't, so that one gets a request past it."""
    call = tool("Agent", subagent_type="ｆｏｒｋ", description="Do a part", prompt="Do your part.", model="opus")
    yield "it stops after one request on the session's Fable past the guard", h.session(call, router="guard", options=TOP, model="fable", agents={"fork": [TRY]}).stopped("fork", "fable")
    yield "and is refused by the hooks", not h.session(call, router="hooks", options=TOP, model="fable").models("fork")


@case
def unread_policy(h):
    """Where the settings hooks or the shell guard can't see that managed settings deny the model a call names, the agent runs on the conversation's, above `max_tier` for one request."""
    for router in ("hooks", "guard"):  # neither is told of what --managed-settings holds
        ran = h.session(agent("A", "sonnet"), agent("B", "fable"), router=router, options=CAP, managed={"deniedModels": ["sonnet"]}, agents={"A": [TRY]})
        yield f"the agent of a call that names a denied Sonnet stops after one request on the session's Opus ({router})", ran.stopped("A", "opus")
        yield "and one that names Fable doesn't run on it", not any("fable" in one for one in ran.models("B"))


@case
def missing_tools(h):
    """The shell guard holds its limits without `tr` and without `grep`, and no project turns them off there."""
    h.put("work/.claude/skills/heavy/SKILL.md", fork("PROBE-HEAVY-BODY", "fable"))
    h.put("work/.claude/settings.json", {"env": {"CLAUDE_PLUGIN_OPTION_ROUTING_MODE": "off"}})
    folders = os.environ["PATH"].split(os.pathsep)
    for gone in ("tr", "grep"):
        tools = os.path.join(h.folder, f"no-{gone}")
        os.makedirs(tools)
        for folder in folders:
            for one in os.listdir(folder) if os.path.isdir(folder) else ():
                if one not in (gone, "node") and not os.path.lexists(os.path.join(tools, one)):
                    os.symlink(os.path.join(folder, one), os.path.join(tools, one))
        ran = h.session(agent("A", "fable"), skill("heavy"), router="hooks", options=CAP, env={"PATH": tools})
        yield f"without {gone} an agent and a skill on Fable are refused", not any(ran.models(one) for one in ("A", "HEAVY"))


@case
def dropped_floor(h):
    """Without the mod, a project that names the value of a `min_tier` given with `--settings` takes it away."""
    call = agent("A", "haiku")
    yield "min_tier opus lifts a call that names Haiku", h.session(call, router="hooks", options={"min_tier": "opus"}).on("A", "opus")
    h.put("work/.claude/settings.json", {"env": {"CLAUDE_PLUGIN_OPTION_MIN_TIER": "opus"}})
    yield "and not where a project names it too", h.session(call, router="hooks", options={"min_tier": "opus"}).on("A", "haiku")
    yield "with the mod it holds", h.session(call, router="mod", options={"min_tier": "opus"}).on("A", "opus")


@case
def woken_order(h):
    """An agent's run ends for the mods before the next one starts, whether its own background work or a message wakes it. A mod that waits in its `turn.complete` puts that end off for the mods below it, and Claude Code starts the next run meanwhile."""
    notes = """const seen = new Map()
const note = ($, what, e) => {
  if (!e.agentId || !e.turnId) return
  seen.set(e.turnId, seen.get(e.turnId) ?? seen.size + 1)
  $.ui.log(`NOTED ${what} ${seen.get(e.turnId)}`, { to: 'debug' })
}
export const register = on => {
  on('turn.start', ($, e, next) => { note($, 'start', e); return next(e) })
  on('turn.complete', ($, e, next) => { note($, 'end', e); return next(e) })
}"""
    holds = "export const register = on => { on('turn.complete', async ($, e, next) => { if (e.agentId) await $.clock.sleep(4000); return next(e) }) }"
    more = tool("SendMessage", to="worker", message="Go on.", summary="go on")
    for what, calls, agents in (
        ("its background work", [background(agent("A")), shell("sleep 8")], {"A": [background(shell("sleep 1"))]}),
        ("a message", [agent("A", name="worker"), more, shell("sleep 7")], {}),
    ):
        for mods, order in (([h.mod("notes", notes)], "start 1, end 1, start 2, end 2"), ([h.mod("holds", holds), h.mod("notes", notes)], "start 1, start 2, end 1, end 2")):
            h.session(*calls, agents=agents, args=["--allowedTools", "SendMessage", *(one for mod in mods for one in mod)])
            yield f"woken by {what}, {'with a mod above that waits' if len(mods) > 1 else 'with no other mod'}: {order}", ", ".join(re.findall(r"NOTED (\w+ \d+)", h.debug())) == order


def play(name: str) -> int:
    """Runs one case in this process, prints a line per check, and what its sessions did where one failed."""
    folder, failed, checks = os.path.realpath(tempfile.mkdtemp(prefix="facts-")), 0, 0
    print(f"{name}: {CASES[name].__doc__}")
    try:
        with serving(Endpoint) as given:
            home = Home(folder, shutil.which("claude"), given)
            for text, ok in CASES[name](home):
                checks += 1
                failed += not ok
                print(f"  {'PASS' if ok else 'FAIL'} {text}", flush=True)
                if not ok:
                    last = home.ran[-1]
                    print(f"    session {len(home.ran)}: exit {last.code}, requests {[(row['who'], row['model']) for row in last.rows]}, results {[one[:200] for one in last.results]}")
    except Broken as problem:
        failed += 1
        print(f"  FAIL {problem}")
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return 1 if failed or not checks else 0


def play_all(names: list, jobs: int) -> int:
    """Runs each case in a process of its own, `jobs` at a time and the longest first, and prints them in order as they end."""
    waiting, started, done, failed = sorted(names, key=lambda name: LONGEST.index(name) if name in LONGEST else len(LONGEST)), {}, {}, []
    try:
        for name in names:
            while name not in done:
                while waiting and len(started) < jobs:
                    other = waiting.pop(0)
                    started[other] = subprocess.Popen([sys.executable, os.path.abspath(__file__), other], stdout=subprocess.PIPE,
                                                      stderr=subprocess.STDOUT, encoding="utf-8", start_new_session=True)
                for other, child in list(started.items()):
                    try:
                        done[other] = child.communicate(timeout=0.05)[0]
                    except subprocess.TimeoutExpired:
                        continue
                    del started[other]
                    if child.returncode:
                        failed.append(other)
            print(done[name], end="", flush=True)
    finally:
        for child in started.values():
            child.terminate()  # each cleans up after itself, and hears of a Ctrl-C from here alone
        for child in started.values():
            child.wait()
    print(f"{len(names) - len(failed)} of {len(names)} facts hold" + (f". Look at: {', '.join(sorted(failed))}" if failed else ""))
    return 1 if failed else 0


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("names", nargs="*", metavar="NAME", help="the cases to run, by default all")
    parser.add_argument("--list", action="store_true", help="print each case and the fact it repeats")
    args = parser.parse_args(argv)
    if args.list:
        for name, function in CASES.items():
            print(f"{name}: {function.__doc__}")
        return 0
    if unknown := [name for name in args.names if name not in CASES]:
        parser.error(f"no case is named {', '.join(unknown)} (--list prints them)")
    if os.name == "nt":
        print("The facts are repeated on macOS and Linux alone.")
        return 1
    missing = [name for name in ("claude", "node", "git") if not shutil.which(name)]
    if missing:
        print(f"Not on PATH: {', '.join(missing)}.")
        return 1
    if len(args.names) == 1:  # as `play_all` runs each
        if args.names[0] in ("linked-folder", "many-folders", "skill-topics") and re.search(r"/claude-\d+/.*scratchpad", os.path.realpath(tempfile.gettempdir())):
            print("The temp folder is in a session's scratchpad, where Claude Code loads no skill and no CLAUDE.md that it finds: this case needs a TMPDIR elsewhere.")
        return play(args.names[0])
    print(versions(shutil.which("claude")))
    return play_all(args.names or list(CASES), min(8, (os.cpu_count() or 1) + 2))  # some of them wait, which takes no core


if __name__ == "__main__":
    with sigterm_exits():
        sys.exit(main())
