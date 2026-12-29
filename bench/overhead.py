#!/usr/bin/env python3
"""Router overhead with no paid calls: hook wall time, the mod's handlers, how what is kept grows, and the length of what Claude reads.

    python3 bench/overhead.py [--runs 30] [--calls 1000] [--json]

Every run uses throwaway data, config and project folders, so the real plugin state is never read or written. The plugin
makes no network call. Needs Node.js, and 22.15 or later for the mod's part (bench/overhead.ts).
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "model-router"
HOOK = (PLUGIN / "scripts" / "hook.sh").as_posix()
MODEL = "claude-opus-5-6"
CALL = {"tool_name": "Agent", "tool_input": {"subagent_type": "general-purpose", "description": "Fix the retry helper",
                                             "prompt": "Implement the retry helper in src/http.py and add a unit test"}}
RUN = {"agent_id": "a1", "agent_type": "general-purpose"}
# Hook input for each event hook.sh takes, from the documented fields (https://code.claude.com/docs/en/hooks.md);
# hook_input() adds the common ones.
INPUTS = {
    "opened": {"source": "startup"},
    "compacted": {"source": "compact"},
    "switched": {"from_model": "claude-sonnet-5-6", "to_model": MODEL, "source": "command"},
    "prompt": {"prompt": "fix the race condition in the payments service"},
    "command": {"command_name": "simplify"},
    "step": {**RUN, "model": MODEL, "tool_name": "Read", "tool_input": {"file_path": "README.md"}},
    "agent": CALL,
    "skill": {"tool_name": "Skill", "tool_input": {"skill": "simplify"}},
    "answered": {**CALL, "tool_response": {"status": "completed", "agentId": "a1", "resolvedModel": "claude-sonnet-5-6"}},
    "stages": {"tool_name": "Workflow", "tool_input": {"script": "await agent('fix')"}},
    "message": {"tool_name": "SendMessage", "tool_input": {"to": "a1", "message": "go on"}},
    "workflow": {"tool_name": "Workflow", "tool_input": {"script": "await agent('fix')"}, "tool_response": {}},
    "failed": {**CALL, "error": "API Error: 404 not_found_error: model: claude-fable-5-2"},
    "started": RUN,
    "stopped": {**RUN, "last_assistant_message": "done"},
    "stop": {"stop_hook_active": False},
}
GUARDED = ("prompt", "agent", "skill", "command", "step")  # what hook.sh starts guard.sh for: `step` only where the agent's model isn't plainly inside
TOOLS = ("awk", "cat", "date", "df", "find", "grep", "head", "mkdir", "rm", "sed", "sh", "sleep", "tail", "tr", "wc")  # all that the two start


def percentile(samples: list[float], share: float) -> float:
    """Nearest rank."""
    ordered = sorted(samples)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)]


def summary(samples: list[float], digits: int = 1, **labels) -> dict:
    return {**labels, "runs": len(samples), "p50_ms": round(percentile(samples, 0.5), digits),
            "p95_ms": round(percentile(samples, 0.95), digits), "max_ms": round(max(samples), digits)}


class Sandbox:
    """Throwaway data and home folders, a Git repository as the project, and a 1 MB transcript; each Sandbox gets new folders, so a
        file a scanner holds open can't break the next run."""
    counter = itertools.count()

    def __init__(self, base: Path):
        self.root = base / f"box{next(self.counter)}"
        self.data = self.root / "home" / ".claude" / "plugins" / "data" / "model-router-bench"
        self.data.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(self.root / "project")], check=True, env=self.env())
        self.transcript = self.root / "transcript.jsonl"
        self.transcript.write_text(self.log(1024 * 1024), encoding="utf-8")

    def log(self, size: int) -> str:
        """An agent's tool calls with their results, in rows shaped as Claude Code writes them, up to `size` characters."""
        project, rows, length = self.root / "project", [], 0
        first = datetime.now(timezone.utc) - timedelta(hours=1)
        for n in itertools.count():
            at = (first + timedelta(seconds=n)).isoformat()
            name, given = (("Read", {"file_path": f"{project}/src/part{n % 40}.py"}), ("Edit", {"file_path": f"{project}/src/part{n % 40}.py"}),
                           ("Bash", {"command": "python3 -m unittest"}))[n % 3]
            rows += [json.dumps({"type": "assistant", "timestamp": at, "cwd": str(project), "effort": "medium", "message": {
                         "model": "claude-sonnet-5-6", "content": [{"type": "tool_use", "id": f"toolu_{n}", "name": name, "input": given}]}}),
                     json.dumps({"type": "user", "timestamp": at, "cwd": str(project), "message": {
                         "content": [{"type": "tool_result", "tool_use_id": f"toolu_{n}", "content": "x" * 2400}]}})]
            length += len(rows[-1]) + len(rows[-2]) + 2
            if length >= size:
                return "\n".join(rows) + "\n"

    def env(self, **more: str) -> dict:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "ANTHROPIC_", "MODEL_ROUTER_"))}
        return {**env, "HOME": str(self.root / "home"), "CLAUDE_PLUGIN_DATA": str(self.data), "CLAUDE_CODE_SESSION_ID": "bench",
                "CLAUDE_PROJECT_DIR": str(self.root / "project"), "CLAUDE_PLUGIN_OPTION_MAX_TIER": "opus", **more}

    def hook_input(self, event: str, run: int = 0) -> str:
        """`run` tells one agent's stop from another's: of an agent that stopped before, only the later rows are read.

        With no space after a colon or a comma, as Claude Code writes it: hook.sh reads a `step` as text."""
        return json.dumps({"session_id": "bench", "cwd": str(self.root / "project"), "prompt_id": "p1", "tool_use_id": "u1",
                           "model": MODEL, "effort": {"level": "high"}, "transcript_path": str(self.transcript),
                           "agent_transcript_path": str(self.transcript), **INPUTS[event],
                           **({"agent_id": f"b{run}"} if event == "stopped" else {})}, separators=(",", ":"))


def timed(argv: list[str], given: str = "", env: dict | None = None) -> float:
    started = time.perf_counter()
    # With a timeout and no pipe, subprocess polls with a growing sleep, which adds up to 20 ms to a reading.
    run = subprocess.run(argv, input=given, env=env, capture_output=True, text=True, timeout=60)
    elapsed = (time.perf_counter() - started) * 1000
    # hook.sh answers for a router that failed, so an error shows on stderr alone.
    if run.returncode != 0 or run.stderr:
        raise RuntimeError(f"{' '.join(argv)} exited {run.returncode}: {run.stderr.strip()}")
    return elapsed


def floors(base: Path, runs: int) -> list[dict]:
    """What no hook can go under: one start of sh and Node.js, and hook.sh where the plugin's mod runs, which ends at once."""
    box = Sandbox(base / "hooks")
    aside = box.env(CLAUDE_PID="4242", MODEL_ROUTER_MOD="4242")
    rows = [summary([timed(["sh", "-c", "node -e 0"]) for _ in range(runs + 1)][1:], command="sh and Node.js, nothing run"),
            summary([timed(["sh", HOOK, "agent"], box.hook_input("agent"), aside) for _ in range(runs + 1)][1:],
                    command="hook.sh beside the mod")]
    shutil.rmtree(box.root, ignore_errors=True)
    return rows


def hook_latency(base: Path, events: list[str], runs: int) -> list[dict]:
    """Cold is no state, as on a session's first hook, and warm is the same session's later hooks."""
    rows = []
    for event in events:
        cold = []
        for _ in range(runs):
            box = Sandbox(base / "hooks")
            cold.append(timed(["sh", HOOK, event], box.hook_input(event), box.env()))
            shutil.rmtree(box.root, ignore_errors=True)
        box = Sandbox(base / "hooks")
        for before in ("prompt", "agent", "answered"):
            timed(["sh", HOOK, before], box.hook_input(before), box.env())
        warm = [timed(["sh", HOOK, event], box.hook_input(event, run), box.env()) for run in range(runs)]
        shutil.rmtree(box.root, ignore_errors=True)
        rows += [summary(cold, command=event, phase="cold"), summary(warm, command=event, phase="warm")]
    return rows


def without_node(base: Path) -> str:
    """A PATH with no Node.js, which can lie in one folder with the tools of the system."""
    if os.name != "posix":
        return os.pathsep.join(folder for folder in os.environ["PATH"].split(os.pathsep) if not shutil.which("node", path=folder))
    tools = base / "tools"
    tools.mkdir()
    for name in TOOLS:
        (tools / name).symlink_to(shutil.which(name))
    return str(tools)


def guard_latency(base: Path, runs: int) -> list[dict]:
    """hook.sh where there is no Node.js: the events guard.sh answers, and one of the others."""
    box = Sandbox(base / "hooks")
    env = box.env(PATH=without_node(base))
    rows = [summary([timed(["sh", HOOK, event], box.hook_input(event), env) for _ in range(runs)],
                    command=f"{event}, no Node.js") for event in (*GUARDED, "stopped")]
    shutil.rmtree(box.root, ignore_errors=True)
    return rows


def in_node(runs: int, calls: int) -> dict:
    """The mod's handlers, the size of what is kept and the length of each text, by bench/overhead.ts."""
    run = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", str(ROOT / "bench" / "overhead.ts"), str(max(runs, 200)), str(calls)],
                         capture_output=True, text=True, timeout=600)
    if run.returncode != 0:
        raise RuntimeError(f"bench/overhead.ts needs Node.js 22.15 or later: {run.stderr.strip()[-600:]}")
    return json.loads(run.stdout)


def machine() -> dict:
    def version(*argv: str) -> str | None:
        try:
            return subprocess.run(argv, capture_output=True, text=True, timeout=20).stdout.strip() or None
        except (OSError, subprocess.SubprocessError):
            return None

    return {"platform": platform.platform(), "machine": platform.machine(), "cpus": os.cpu_count(),
            "node": version("node", "--version"), "claude_code": version("claude", "--version")}


def table(rows: list[dict], columns: tuple) -> str:
    lines = [" | ".join(columns), " | ".join("-" * len(c) for c in columns)]
    lines += [" | ".join(str(row.get(c, "")) for c in columns) for row in rows]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=int, default=30, help="runs per hook and phase (default 30)")
    parser.add_argument("--calls", type=int, default=1000, help="routed calls to play before what is kept is measured (default 1000)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of tables")
    args = parser.parse_args()
    if args.runs < 1 or args.calls < 1:
        parser.error("--runs and --calls must be at least 1")
    if not shutil.which("node"):
        parser.error("no node on PATH: the timings need Node.js 22.15 or later")
    with tempfile.TemporaryDirectory(prefix="model-router-bench-") as tmp:
        base = Path(tmp)
        report = {"machine": machine(), "runs": args.runs, "calls": args.calls, "floors": floors(base, args.runs),
                  "hooks": hook_latency(base, list(INPUTS), args.runs), "guard": guard_latency(base, args.runs)}
    inside = in_node(args.runs, args.calls)
    report["mod"] = [summary(samples, digits=3, command=name) for name, samples in inside["times"].items()]
    report.update({key: inside[key] for key in ("state", "transcript", "texts")})
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print("Machine: " + ", ".join(f"{k} {v}" for k, v in report["machine"].items()))
    print(f"\nSettings hooks, wall time per call (ms), {args.runs} runs each\n")
    print(table([*report["floors"], *report["hooks"], *report["guard"]], ("command", "phase", "p50_ms", "p95_ms", "max_ms")))
    print("\nThe mod's handlers in Node.js (ms)\n")
    print(table(report["mod"], ("command", "p50_ms", "p95_ms", "max_ms")))
    print(f"\nWhat is kept after {args.calls} calls, and after three times as many (bytes)\n")
    print(table(report["state"], ("file", "bytes_after", "bytes_after_thrice", "bounded")))
    print("\nWhat {turns} turns with one agent each add to the transcript: {bytes} bytes".format(**report["transcript"]))
    print("\nWhat Claude reads of the router (characters)\n")
    print(table([{"text": name, "characters": length} for name, length in report["texts"].items()], ("text", "characters")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
