#!/usr/bin/env python3
"""Router overhead with no paid calls: hook wall time, the mod's handlers, and how what is kept grows.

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
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "model-router"
HOOK, GUARD = ((PLUGIN / "scripts" / name).as_posix() for name in ("hook.sh", "guard.sh"))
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
    "agent": CALL,
    "skill": {"tool_name": "Skill", "tool_input": {"skill": "simplify"}},
    "answered": {**CALL, "tool_response": {"status": "completed", "agentId": "a1", "resolvedModel": "claude-sonnet-5-6"}},
    "workflow": {"tool_name": "Workflow", "tool_input": {"script": "await agent('fix')"}, "tool_response": {}},
    "failed": {**CALL, "error": "API Error: 404 not_found_error: model: claude-fable-5-2"},
    "started": RUN,
    "stopped": {**RUN, "last_assistant_message": "done"},
    "stop": {"stop_hook_active": False},
}
GUARDED = ("prompt", "agent", "skill", "command")  # what guard.sh answers


def percentile(samples: list[float], share: float) -> float:
    """Nearest rank."""
    ordered = sorted(samples)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)]


def summary(samples: list[float], digits: int = 1, **labels) -> dict:
    return {**labels, "runs": len(samples), "p50_ms": round(percentile(samples, 0.5), digits),
            "p95_ms": round(percentile(samples, 0.95), digits), "max_ms": round(max(samples), digits)}


class Sandbox:
    """Throwaway data, home and project folders plus a 1 MB transcript; each Sandbox gets new folders, so a
        file a scanner holds open can't break the next run."""
    counter = itertools.count()

    def __init__(self, base: Path):
        self.root = base / f"box{next(self.counter)}"
        self.data = self.root / "home" / ".claude" / "plugins" / "data" / "model-router-bench"
        for folder in (self.data, self.root / "project" / ".git"):
            folder.mkdir(parents=True)
        self.transcript = self.root / "transcript.jsonl"
        row = json.dumps({"type": "assistant", "message": {"model": MODEL, "content": [{"type": "text", "text": "x" * 900}]}})
        self.transcript.write_text((row + "\n") * (1024 * 1024 // (len(row) + 1)), encoding="utf-8")

    def env(self, **more: str) -> dict:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "ANTHROPIC_", "MODEL_ROUTER_"))}
        return {**env, "HOME": str(self.root / "home"), "CLAUDE_PLUGIN_DATA": str(self.data), "CLAUDE_CODE_SESSION_ID": "bench",
                "CLAUDE_PROJECT_DIR": str(self.root / "project"), "CLAUDE_PLUGIN_OPTION_MAX_TIER": "opus", **more}

    def hook_input(self, event: str) -> str:
        return json.dumps({"session_id": "bench", "cwd": str(self.root / "project"), "prompt_id": "p1", "tool_use_id": "u1",
                           "model": MODEL, "effort": {"level": "high"}, "transcript_path": str(self.transcript),
                           "agent_transcript_path": str(self.transcript), **INPUTS[event]})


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
        warm = [timed(["sh", HOOK, event], box.hook_input(event), box.env()) for _ in range(runs)]
        shutil.rmtree(box.root, ignore_errors=True)
        rows += [summary(cold, command=event, phase="cold"), summary(warm, command=event, phase="warm")]
    return rows


def guard_latency(base: Path, runs: int) -> list[dict]:
    """guard.sh alone, as where there is no Node.js."""
    box = Sandbox(base / "hooks")
    rows = [summary([timed(["sh", GUARD, event, "missing"], box.hook_input(event), box.env()) for _ in range(runs)],
                    command=f"guard.sh {event}") for event in GUARDED]
    shutil.rmtree(box.root, ignore_errors=True)
    return rows


def in_node(runs: int, calls: int) -> dict:
    """The mod's handlers and the size of what is kept, by bench/overhead.ts."""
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
    with tempfile.TemporaryDirectory(prefix="model-router-bench-") as tmp:
        base = Path(tmp)
        report = {"machine": machine(), "runs": args.runs, "calls": args.calls, "floors": floors(base, args.runs),
                  "hooks": hook_latency(base, list(INPUTS), args.runs), "guard": guard_latency(base, args.runs)}
    inside = in_node(args.runs, args.calls)
    report["mod"] = [summary(samples, digits=3, command=name) for name, samples in inside["times"].items()]
    report["state"] = inside["state"]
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
