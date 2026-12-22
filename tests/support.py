from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "model-router"
SCRIPTS = PLUGIN / "scripts"
SCRIPT = SCRIPTS / "model-router.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

sys.path.insert(0, str(SCRIPTS))
from modelrouter import agents, allowlist, calls, cli, fallback, gates, health, hooks, intake, ladder, ledger, report, request, router, session, settings, spawn, store  # noqa: E402
from modelrouter import mod as modpath  # noqa: E402
from modelrouter import config as cfg  # noqa: E402
from modelrouter.config import Level  # noqa: E402
from modelrouter.registry import LevelSpec, Model, Rule  # noqa: E402

LOOKUP = "list the files under src"
BUILD = "implement the parser change"
HARD = "fix the auth migration across every service"
HAIKU = "claude-haiku-5-5"
# Multiplies every limit on how long work may take, for a loaded machine; docs/TESTING.md says how to set it.
SLOWDOWN = max(1.0, float(os.environ.get("MODEL_ROUTER_TEST_SLOWDOWN") or 1))
# Brackets deep enough that json.loads raises RecursionError on every supported Python: 3.9 stops near 1000, 3.13 near 10000
# and 3.15 near 200000. The pair is 2,000,000 bytes, under the 2 MiB settings limit.
TOO_DEEP = 1_000_000


def frontmatter(path: Path) -> dict:
    match = re.match(r"^---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
    assert match, f"{path} has no frontmatter"
    fields = {}
    for line in match.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            key, value = line.split(":", 1)
            value = value.strip()
            fields[key.strip()] = json.loads(value) if value.startswith('"') else value
    return fields


@contextlib.contextmanager
def held(path: Path, name: str | None = None):
    """Hold a state file's lock as another process would, with `name` written as its owner."""
    mine, store.owner = store.owner, name
    try:
        with store.locked(path):
            store.owner = mine
            yield
    finally:
        store.owner = mine


def tokens(model: str, output: int = 0, **counts: int) -> dict:
    return {"model": model, "input_tokens": counts.get("input", 0), "output_tokens": output,
            "cache_read_input_tokens": counts.get("cache_read", 0), "cache_creation_input_tokens": counts.get("cache_write", 0)}


def run_cli(name: str, hook_input: dict) -> tuple[int, str]:
    """A hook as the launcher runs it: JSON on stdin, and cli.main's exit code and what it printed."""
    stdin = io.TextIOWrapper(io.BytesIO(json.dumps(hook_input).encode()), encoding="utf-8")
    with mock.patch.object(sys, "stdin", stdin), redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
        return cli.main([name]), out.getvalue()


def run_hook(name: str, hook_input: dict) -> str:
    """What a hook printed, with cli.main catching what a handler raises."""
    return run_cli(name, hook_input)[1]


class Sandbox(unittest.TestCase):
    """A private data dir, Claude home and project for each test, and a clean environment."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.data, self.home, self.project = base / "data", base / "home", base / "project"
        self.home.mkdir()
        self.project.mkdir()
        self.env = {"CLAUDE_PLUGIN_DATA": str(self.data), "CLAUDE_CONFIG_DIR": str(self.home),
                    "CLAUDE_PROJECT_DIR": str(self.project), "CLAUDE_PLUGIN_ROOT": str(PLUGIN),
                    "AWS_CONFIG_FILE": str(base / "no-aws-config")}
        environment = mock.patch.dict(os.environ, self.env)
        environment.start()
        self.addCleanup(environment.stop)  # after every patch a test adds, since each puts back all it found
        for name in list(os.environ):
            if name.startswith(("CLAUDE_", "ANTHROPIC_", "EVAL_MODEL_ROUTER_", "DISABLE_PROMPT_CACHING", "AI_AGENT", "AWS_")) and name not in self.env:
                del os.environ[name]
        if sys.platform != "win32":
            # The launcher can keep bytecode in the real home, under a copy of this folder's path.
            import pwd
            mirror = Path(pwd.getpwuid(os.getuid()).pw_dir, ".cache", "model-router", "pycache", *base.resolve().parts[1:])
            self.addCleanup(shutil.rmtree, mirror, True)
        self.clock = time.time()
        store.set_clock(lambda: self.clock)

    def tearDown(self):
        store.set_clock(None)
        store.owner = None
        settings.given = frozenset()
        settings.hook_run = False
        self.tmp.cleanup()

    def advance(self, seconds: float) -> None:
        self.clock += seconds

    @contextlib.contextmanager
    def clock_at(self, when: float):
        """The state clock reads `when` inside the block."""
        before, self.clock = self.clock, when
        try:
            yield
        finally:
            self.clock = before

    def route_around(self, *names):
        for name in names:
            for _ in range(2):
                health.failed(name, "404 model not found")

    def options(self, **values):
        """Set plugin options, or any CLAUDE_ variable, for the rest of the test."""
        for key, value in values.items():
            os.environ[key if key.startswith("CLAUDE_") else f"CLAUDE_PLUGIN_OPTION_{key.upper()}"] = value

    def save_options(self, **options: str) -> None:
        """Options the user saved in /config, which a project's unreadable settings file can't replace."""
        configs = {"model-router@market": {"options": options}}
        (self.home / "settings.json").write_bytes(json.dumps({"pluginConfigs": configs}).encode("utf-8"))
        self.options(**options)

    def agent(self, name: str, model: str | None = None, folder: Path | None = None, extra: str = "",
              description: str = "does a job") -> None:
        folder = folder or self.project / ".claude" / "agents"
        folder.mkdir(parents=True, exist_ok=True)
        pin = f"model: {model}\n" if model else ""
        (folder / f"{name}.md").write_bytes(f"---\nname: {name}\ndescription: {description}\n{pin}{extra}---\nbody\n".encode("utf-8"))

    def session_on(self, model: str, session_id: str = "s1") -> None:
        session.record(session_id, model)

    def call(self, agent: str | None, prompt: str, session_id: str = "s1", **extra) -> dict:
        tool_input = {"prompt": prompt, **extra}
        if agent:
            tool_input["subagent_type"] = agent
        return {"session_id": session_id, "cwd": str(self.project), "tool_input": tool_input}

    def decide(self, agent: str | None, prompt: str, **extra) -> dict:
        hook_input = self.call(agent, prompt, **extra)
        snap = settings.Snapshot(hook_input)
        return router.decide(spawn.facts(hook_input, snap), snap.registry, snap.options)

    def pre(self, agent: str | None, prompt: str, **extra) -> dict | None:
        out = hooks.pre_agent(self.call(agent, prompt, **extra))
        return out["hookSpecificOutput"] if out else None

    def done(self, agent: str | None, prompt: str, ran_as: str, models_used: object = None, **extra) -> dict | None:
        """The agent call finished and Claude Code reports the model it ran on."""
        response = {"resolvedModel": ran_as, "status": "completed", "totalTokens": 1200}
        if models_used is not None:
            response["modelsUsed"] = models_used
        return hooks.post_agent({**self.call(agent, prompt, **extra), "tool_response": response})

    def launched(self, agent: str | None, prompt: str, ran_as: str, agent_id: str, **extra) -> None:
        """The agent call returned at once: the agent runs on in the background."""
        hooks.post_agent({**self.call(agent, prompt, **extra), "tool_response": {
            "resolvedModel": ran_as, "status": "async_launched", "agentId": agent_id}})

    def handback(self, message: str) -> str:
        """A copy of the handback transcript fixture with the delivered report replaced."""
        rows = [json.loads(line) for line in (FIXTURES / "subagent-handback.jsonl").read_text(encoding="utf-8").splitlines()]
        rows[0]["message"]["content"][0]["input"]["message"] = message
        path = Path(self.tmp.name) / f"handback-{abs(hash(message))}.jsonl"
        # Written as bytes so the fixture is the same UTF-8 text with LF line ends on every OS.
        path.write_bytes("".join(json.dumps(row) + "\n" for row in rows).encode("utf-8"))
        return str(path)

    def stopped(self, agent_id: str, answer: str | None = "src/a.py and src/b.py", transcript: str | None = None) -> None:
        """A subagent finished, as SubagentStop reports it."""
        hook_input = {"session_id": "s1", "agent_id": agent_id, "agent_type": "general-purpose"}
        if transcript:
            hook_input["agent_transcript_path"] = transcript
        hooks.agent_stopped(hook_input if answer is None else {**hook_input, "last_assistant_message": answer})

    def ledger(self) -> list[dict]:
        return ledger.read()

    def next_message(self) -> None:
        """Claude's next message comes seconds after this one: waiting rewrites are older."""
        self.advance(fallback.REFUSED_AFTER + 1)

    def override(self, value: dict, user: bool = False) -> None:
        folder = self.home if user else self.project / ".claude"
        folder.mkdir(exist_ok=True)
        (folder / "model-router.json").write_text(json.dumps(value), encoding="utf-8")

    def out(self, *argv: str) -> str:
        with redirect_stdout(io.StringIO()) as buf:
            cli.main(list(argv))
        return buf.getvalue()


class StopTranscripts(Sandbox):
    """A sandbox that writes main-session transcripts for the Stop check to read."""

    def setUp(self):
        super().setUp()
        self.n = 0

    def transcript(self, *rows: dict) -> str:
        self.n += 1
        path = Path(self.tmp.name) / f"main-{self.n}.jsonl"
        # Claude Code leaves U+2028 and U+0085 raw inside a string.
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        return str(path)

    def bash(self, command: str, tool_id: str = "toolu_1") -> dict:
        return {"type": "assistant", "timestamp": "2099-01-01T00:00:00Z", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": tool_id, "name": "Bash", "input": {"command": command}}]}}

    def result(self, text: object, tool_id: str = "toolu_1", error: bool = True) -> dict:
        return {"type": "user", "timestamp": "2099-01-01T00:00:01Z", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": tool_id, "is_error": error, "content": text}]}}


class SkillLineSandbox(Sandbox):
    """A sandbox that runs a skill's `!` line filled in the way Claude Code fills it."""

    SET = {"routing_mode": "off", "max_tier": "haiku", "verify_gate": "false"}

    def run_line(self, name: str, arguments: str = "", values: dict | None = None,
                 session_id: str | None = None) -> subprocess.CompletedProcess:
        text = (PLUGIN / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        line = re.search(r"^!`([^`]*)`|^```!\n(.*?)^```", text, re.M | re.S)
        line = line.group(1) or line.group(2)
        for key, value in (values or {}).items():
            line = line.replace("${user_config.%s}" % key, value)
        if session_id:
            line = line.replace("${CLAUDE_SESSION_ID}", session_id)
        line = (line.replace("$ARGUMENTS", arguments).replace("${CLAUDE_PLUGIN_ROOT}", PLUGIN.as_posix())
                .replace("${CLAUDE_PLUGIN_DATA}", self.data.as_posix()))
        return subprocess.run(["sh", "-c", line], capture_output=True, text=True, env={**os.environ})


def grader(path: Path) -> dict:
    """A grader's frontmatter, with its single-quoted YAML values unquoted."""
    return {k: v[1:-1].replace("''", "'") if v.startswith("'") else v for k, v in frontmatter(path).items()}


def passes(found: dict, run: dict) -> bool:
    """Whether `claude plugin eval` passes `run` (its calls as {"name", "input"}, files, last message and trace) on this grader.

    Patterns run with Python `re`, the eval's engine is JavaScript. CRLF is folded to LF under `m`, where JavaScript's `$` stops before a CR;
    `\\w`, `\\d` and `\\b` on non-ASCII text still differ, as do `.` (JavaScript's stops at a line or paragraph
    separator, Python's only at `\\n`) and a literal `\\n` in the pattern.
    """
    if found["type"] == "tool_used":
        count = sum(bool(re.search(found.get("input_match", ""), json.dumps(call.get("input"), separators=(",", ":"), ensure_ascii=False)))
                    for call in run.get("calls", []) if call.get("name") == found["tool"])
        return int(found.get("min", 1)) <= count <= int(found.get("max", count))
    target = found["target"]
    if target.startswith("{"):  # a file the run wrote: { source: file, path: P }
        text = run.get("files", {}).get(re.search(r"path: ([^ ,}]+)", target).group(1), "")
    else:
        text = run.get(target, "")
    flags = (re.I if "i" in found.get("flags", "") else 0) | (re.M if "m" in found.get("flags", "") else 0)
    if flags & re.M:
        text = text.replace("\r\n", "\n")
    if str(found.get("match")).startswith("count:"):
        return len(list(re.finditer(found["pattern"], text, flags))) == int(found["match"][6:])
    hit = re.search(found["pattern"], text, flags)
    return bool(hit) != (found.get("match") == "not_contains")


class FakeProc:
    """A Popen that hangs where `hangs` says: a hung call raises TimeoutExpired until it is killed (or forever)."""
    calls: list = []
    hangs: set = set()
    stubborn = False

    def __init__(self, argv, **kwargs):
        self.argv, self.kwargs, self.pid, self.returncode, self.killed = argv, kwargs, 4242, 0, False
        self.kind = "version" if "--version" in argv else "session"
        self.timeouts = []
        self.calls.append(self)

    def communicate(self, input=None, timeout=None):
        self.timeouts.append(timeout)
        if self.kind in self.hangs and (self.stubborn or not self.killed):
            raise subprocess.TimeoutExpired(self.argv, timeout, output=b"partial", stderr=None)
        return ("2.1.332 (Claude Code)" if self.kind == "version" and not self.killed else ""), ""

    def kill(self):
        self.killed = True
