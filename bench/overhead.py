#!/usr/bin/env python3
"""Router overhead with no paid calls: hook wall time, the mod path, and state growth.

    python3 bench/overhead.py [--runs 30] [--calls 1000] [--json]

Every run uses throwaway CLAUDE_PLUGIN_DATA, CLAUDE_CONFIG_DIR and project folders, so the
real plugin state is never read or written. The plugin makes no network call. Standard
library only.
"""
from __future__ import annotations

import argparse
import collections
import contextlib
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
LAUNCHER = (PLUGIN / "scripts" / "model-router.sh").as_posix()
BRIEFS = ("list the files under src and summarize what each one does",
          "implement the retry helper in src/http.py and add a unit test",
          "fix the race condition in the payments service across all services and find the root cause")
MODEL_IDS = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5",
             "fable": "claude-fable-5-2"}
SESSION_MODEL = "claude-opus-5-5"
USAGE = {"model": "claude-sonnet-5-5", "input_tokens": 12000, "output_tokens": 800,
         "cache_read_input_tokens": 40000, "cache_creation_input_tokens": 2000}
MODEL_ERROR = "API Error: 404 not_found_error: model: claude-fable-5-2"  # matches health.MODEL_ERROR

# Hook input per settings hook command, from the documented fields
# (https://code.claude.com/docs/en/hooks.md); hook_input() adds the common ones.
HOOK_INPUTS = {
    "session-start": {"hook_event_name": "SessionStart", "source": "startup", "model": SESSION_MODEL},
    "user-prompt": {"hook_event_name": "UserPromptSubmit", "prompt": BRIEFS[2]},
    "pre-agent": {"hook_event_name": "PreToolUse", "tool_name": "Agent",
                  "tool_input": {"subagent_type": "general-purpose", "description": "fix", "prompt": BRIEFS[1]}},
    "pre-skill": {"hook_event_name": "PreToolUse", "tool_name": "Skill", "tool_input": {"skill": "simplify"}},
    "post-agent": {"hook_event_name": "PostToolUse", "tool_name": "Agent",
                   "tool_input": {"subagent_type": "general-purpose", "description": "fix", "prompt": BRIEFS[1]},
                   "tool_response": {"resolvedModel": "claude-sonnet-5-5", "status": "completed"}},
    "post-workflow": {"hook_event_name": "PostToolUse", "tool_name": "Workflow", "tool_input": {"script": "await agent('fix')"}},
    "post-edit": {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": "src/app.py"}},
    "agent-failed": {"hook_event_name": "PostToolUseFailure", "tool_name": "Agent",
                     "tool_input": {"subagent_type": "general-purpose", "prompt": BRIEFS[0]}, "error": MODEL_ERROR},
    "agent-started": {"hook_event_name": "SubagentStart", "agent_id": "a1", "agent_type": "general-purpose"},
    "agent-stopped": {"hook_event_name": "SubagentStop", "agent_id": "a1", "agent_type": "general-purpose",
                      "last_assistant_message": "done"},
    "handing-back": {"hook_event_name": "PreToolUse", "tool_name": "SubagentHandback", "agent_id": "a1",
                     "tool_input": {"message": "done"}},
    "stop": {"hook_event_name": "Stop", "stop_hook_active": False},
    "model-switch": {"hook_event_name": "PostModelSwitch", "to_model": "claude-sonnet-5-5"},
}
# What the mod's ask() sends (hooks/router.ts), through the same launcher.
MOD_INPUTS = {
    "mod-start": {},
    "mod-spawn": {"parent_model": SESSION_MODEL, "kind": "subagent",
                  "tool_input": {"subagent_type": "general-purpose", "prompt": BRIEFS[1], "description": "fix"}},
    "mod-usage": {"agent_id": "a1", "subagent_type": "general-purpose", "models": [USAGE], "cost": {"usd": 0.05}},
}
# Files the simulation must have written, or the run didn't exercise their path.
STATE_FILES = ("ledger.jsonl", "state.json", "allowlist.json")
_TOP_KEYS = ("prompt", "text")


def percentile(samples: list[float], share: float) -> float:
    """Nearest rank."""
    ordered = sorted(samples)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)]


def summary(samples: list[float], digits: int = 1, **labels) -> dict:
    return {**labels, "runs": len(samples), "p50_ms": round(percentile(samples, 0.5), digits),
            "p95_ms": round(percentile(samples, 0.95), digits), "max_ms": round(max(samples), digits)}


def vary(payload: dict, run: int) -> dict:
    """The same call with a different brief each run, so repeats aren't read as refused rewrites."""
    payload = dict(payload)
    for key in _TOP_KEYS:
        if key in payload:
            payload[key] = f"{payload[key]} (run {run})"
    if "prompt" in payload.get("tool_input", {}):
        payload["tool_input"] = {**payload["tool_input"], "prompt": f"{payload['tool_input']['prompt']} (run {run})"}
    return payload


CLAUDE_PID: str | None = None  # set by claude_stand_in


@contextlib.contextmanager
def claude_stand_in(base: Path):
    """A process for CLAUDE_PID, as a session has, so each hook reads a start time, arguments and environment as it does in
    one. None on Windows, where the plugin reads none of them."""
    global CLAUDE_PID
    if os.name == "nt":
        yield
        return
    link = base / "bin" / "claude"
    link.parent.mkdir()
    link.symlink_to(sys.executable)
    # It reads stdin until the bench closes it, so it ends with the bench, a killed one included.
    stand_in = subprocess.Popen([str(link), "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
    CLAUDE_PID = str(stand_in.pid)
    try:
        yield
    finally:
        CLAUDE_PID = None
        stand_in.kill()
        stand_in.wait()
        stand_in.stdin.close()


class Sandbox:
    """Throwaway data, home and project folders plus a 1 MB transcript; each Sandbox gets new folders, so a
        file a scanner holds open can't break the next run."""
    counter = itertools.count()

    def __init__(self, base: Path):
        self.base = base
        self.root = self.base / f"box{next(self.counter)}"
        for name in ("data", "home", "project"):
            (self.root / name).mkdir(parents=True)
        self.transcript = self.root / "transcript.jsonl"
        row = json.dumps({"type": "assistant", "message": {"model": SESSION_MODEL, "content": [
            {"type": "text", "text": "x" * 900}]}})
        self.transcript.write_text((row + "\n") * (1024 * 1024 // (len(row) + 1)), encoding="utf-8")

    def env(self) -> dict:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "ANTHROPIC_"))}
        env.update({"CLAUDE_PLUGIN_DATA": str(self.root / "data"), "CLAUDE_CONFIG_DIR": str(self.root / "home"),
                    "CLAUDE_PROJECT_DIR": str(self.root / "project"), "CLAUDE_PLUGIN_ROOT": str(PLUGIN)})
        if CLAUDE_PID:
            env["CLAUDE_PID"] = CLAUDE_PID
        return env

    def hook_input(self, payload: dict) -> str:
        return json.dumps({"session_id": "bench", "cwd": str(self.root / "project"),
                           "transcript_path": str(self.transcript), **payload})


def run_command(box: Sandbox, command: str, payload: dict) -> float:
    started = time.perf_counter()
    run = subprocess.run(["sh", LAUNCHER, command], input=box.hook_input(payload), env=box.env(),
                         capture_output=True, text=True, timeout=60)
    elapsed = (time.perf_counter() - started) * 1000
    if run.returncode != 0:
        raise RuntimeError(f"{command} exited {run.returncode}: {run.stderr.strip()}")
    return elapsed


def seed(box: Sandbox) -> None:
    """One session's worth of state, so warm hooks find what a real session leaves behind."""
    for command in ("session-start", "user-prompt", "pre-agent", "post-agent", "post-edit"):
        run_command(box, command, HOOK_INPUTS[command])


def hook_latency(base: Path, inputs: dict, runs: int) -> list[dict]:
    """Cold is no state, as on a session's first hook (bytecode an earlier hook wrote is still used, since the
        launcher's -I ignores every PYTHON* variable, so the first hook after an install is slower), and warm is a seeded
        session in place, as on every later hook."""
    rows = []
    for command, payload in inputs.items():
        cold = []
        for i in range(runs):
            box = Sandbox(base / "hooks")
            cold.append(run_command(box, command, vary(payload, i)))
            shutil.rmtree(box.root, ignore_errors=True)
        box = Sandbox(base / "hooks")
        seed(box)
        warm = [run_command(box, command, vary(payload, i)) for i in range(runs)]
        shutil.rmtree(box.root, ignore_errors=True)
        rows += [summary(cold, command=command, phase="cold"), summary(warm, command=command, phase="warm")]
    return rows


# The launcher's own loop (scripts/model-router.sh) with no router code after it.
FLOOR = ("for py in python3 python; do if command -v \"$py\" >/dev/null 2>&1; then "
         "\"$py\" -I -c pass; code=$?; [ \"$code\" -eq 87 ] || exit \"$code\"; fi; done; exit 1")


def python_floor(runs: int) -> dict:
    """sh and one interpreter start, as the launcher runs them: the floor under every hook."""
    samples = []
    for _ in range(runs + 1):
        started = time.perf_counter()
        # With a timeout and no pipe, subprocess polls with a growing sleep, which adds up to 20 ms to a reading.
        subprocess.run(["sh", "-c", FLOOR], check=True, timeout=60, capture_output=True)
        samples.append((time.perf_counter() - started) * 1000)
    return summary(samples[1:], command="launcher with no router code (floor)", phase="warm")


def disk_scan(runs: int) -> dict:
    """The file scan `agent-stopped` makes after an agent's shell command (`gates._scan`), over this repository's
    working tree with no file changed since the command started."""
    if str(PLUGIN / "scripts") not in sys.path:
        sys.path.insert(0, str(PLUGIN / "scripts"))
    from modelrouter import gates
    files = len(gates._scan(ROOT, 0.0, math.inf))
    samples = []
    for _ in range(runs + 1):
        since = time.time()
        started = time.perf_counter()
        gates._scan(ROOT, since, since)
        samples.append((time.perf_counter() - started) * 1000)
    return summary(samples[1:], command=f"agent-stopped scan of this repository ({files} records)", phase="warm")


def lock_rows(spawn_locks: dict) -> list[dict]:
    """Locks a spawn took, averaged over the simulated spawns of each path, and per state file."""
    rows = []
    for mod, spawns in spawn_locks.items():
        files = collections.Counter(name for locks in spawns for name in locks)
        rows.append({"path": "mod" if mod else "fallback", "spawns": len(spawns),
                     "per_spawn": round(sum(files.values()) / len(spawns), 2) if spawns else 0,
                     "files": {name: round(count / len(spawns), 2) for name, count in sorted(files.items())}})
    return rows

# Kept a file per Claude Code process, and per transcript for the marks, so the rows name the pattern.
SKILL_FILES = {"folder-records": "folder-records-<pid>.json", "transcript-marks": "transcript-marks-<pid>-<digest>.json",
               "refused-skills": "refused-skills-<pid>.json"}
SKILL = "---\nname: {0}\ndescription: d\ncontext: fork\nmodel: {1}\n---\nbody\n"


@contextlib.contextmanager
def stand_ins(count: int):
    """Live processes to stand for Claude Code ones, each with its own start time."""
    procs = [subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
             for _ in range(count)]
    try:
        yield [str(proc.pid) for proc in procs]
    finally:
        for proc in procs:
            proc.kill()
            proc.wait()
            proc.stdin.close()


def skill_files(base: Path, name: str, steps: int, offset: int, pids: list[str], tops: int, agents: int,
                logs: int | None, watch: dict | None = None) -> None:
    """Skill calls through the real hooks, one nested skill for each step, above the session's model. The Skill hook
    refuses it with no limit set (`refused-skills`) and judges it again after the file changed, reading the transcript
    and the transcripts of `agents` subagents (`transcript-marks`). A session start under a limit then records the
    start folder, where a top folder was swapped for a new one (`folder-records`). Steps go to the processes in turn,
    over `logs` transcripts, or a new one each with None."""
    from modelrouter import hooks, store
    project = base / name / "project"
    (project / ".git").mkdir(parents=True, exist_ok=True)
    for n in range(tops if offset == 0 else 0):
        (project / f"top{n}").mkdir(exist_ok=True)
    os.environ.update({"CLAUDE_PLUGIN_DATA": str(base / name / "data"), "CLAUDE_PROJECT_DIR": str(project)})
    session = {"session_id": "s1", "cwd": str(project)}
    for i in range(offset, offset + steps):
        os.environ["CLAUDE_PID"] = pids[i % len(pids)]
        log = base / name / f"t{i if logs is None else i % logs}.jsonl"
        if not log.exists():
            log.write_text(json.dumps({"type": "assistant", "message": {"content": []}}) + "\n", encoding="utf-8")
            (log.parent / log.stem / "subagents").mkdir(parents=True)
            for n in range(agents):
                (log.parent / log.stem / "subagents" / f"agent-{n}.jsonl").write_text("{}\n", encoding="utf-8")
        skill = project / "apps" / f"p{i}" / ".claude" / "skills" / f"s{i}"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(SKILL.format(f"s{i}", "fable"), encoding="utf-8")
        shutil.rmtree(project / "apps" / f"p{i - 6}", ignore_errors=True)  # so a start's chains don't grow with the run
        shutil.rmtree(project / f"top{i}", ignore_errors=True)
        (project / f"top{i + tops}").mkdir()
        call = {**session, "tool_name": "Skill", "tool_input": {"skill": f"s{i}"}, "transcript_path": str(log)}
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
        hooks.session_start({**session, "source": "startup", "model": SESSION_MODEL})
        hooks.pre_skill(call)
        (skill / "SKILL.md").write_text(SKILL.format(f"s{i}", "haiku"), encoding="utf-8")
        hooks.pre_skill(call)
        os.environ["CLAUDE_PLUGIN_OPTION_MAX_TIER"] = "opus"
        hooks.session_start({**session, "source": "startup", "model": SESSION_MODEL})
        if watch is not None:
            sizes: dict[str, int] = {}
            for p in store.data_dir().iterdir():
                if p.suffix == ".json":
                    family = next((f for f in SKILL_FILES if p.name.startswith(f"{f}-")), p.name)
                    sizes[family] = sizes.get(family, 0) + p.stat().st_size
            for file, size in sizes.items():
                watch[file] = max(watch.get(file, 0), size)
    os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)


def skill_rows(base: Path, calls: int) -> tuple[list[dict], dict[str, bool]]:
    """The three files the Skill hook keeps for a Claude Code process: their size for one process at every cap, and whether
    each stays bounded with the caps lowered and the run carried past them twice."""
    if os.name == "nt":  # the plugin keeps none of them there
        return [], {}
    from modelrouter import skills, store
    rows: list[dict] = []
    with stand_ins(1) as pids:
        steps = max(skills.KEPT_REFUSED, skills.KEPT_RECORDS) + 6
        skill_files(base, "skills-caps", steps, 0, pids, skills.START_FOLDERS, skills.LOAD_FILES, 1)
        data = base / "skills-caps" / "data"
        largest = {family: max(data.glob(f"{family}-*.json"), key=lambda p: p.stat().st_size) for family in SKILL_FILES}
        kept = {family: json.loads(path.read_text(encoding="utf-8")) for family, path in largest.items()}
        reached = {"folder-records": len(kept["folder-records"]["records"]) == skills.KEPT_RECORDS,
                   "transcript-marks": len(kept["transcript-marks"]["files"]) == skills.LOAD_FILES + 1,
                   "refused-skills": len(kept["refused-skills"]["files"]) == skills.KEPT_REFUSED}
    rows = [{"file": SKILL_FILES[family], "bytes_after": path.stat().st_size, "at_caps": reached[family]}
            for family, path in largest.items()]
    caps = {(skills, "KEPT_REFUSED"): 4, (skills, "KEPT_RECORDS"): 4, (skills, "START_FOLDERS"): 3,
            (skills, "LOAD_FILES"): 3, (store, "KEEP_ENTRIES"): 5}
    saved = {key: getattr(*key) for key in caps}
    verdict = {}
    rounds = max(40, calls // 5)
    for module, name in caps:
        setattr(module, name, caps[module, name])
    try:
        with stand_ins(8) as pids:
            first: dict = {}
            skill_files(base, "skills-bound", rounds, 0, pids, 3, 3, None, first)
            second: dict = {}
            skill_files(base, "skills-bound", 2 * rounds, rounds, pids, 3, 3, None, second)
    finally:
        for (module, name), value in saved.items():
            setattr(module, name, value)
    for family, shown in SKILL_FILES.items():
        verdict[shown] = family in first and second.get(family, 0) <= first[family] * 1.25 + 256
    return rows, verdict


def in_process(base: Path, calls: int, runs: int):
    """Imports the runtime against a throwaway data dir, times one routing decision, and
    simulates routed calls with the real hook functions to see how state grows and how many
    state locks a spawn takes."""
    box = Sandbox(base / "inproc")
    for key in [k for k in os.environ if k.startswith(("CLAUDE_", "ANTHROPIC_"))]:
        del os.environ[key]
    os.environ.update(box.env())
    sys.pycache_prefix = str(box.root / "pycache")
    sys.path.insert(0, str(PLUGIN / "scripts"))
    from modelrouter import agents, hooks, router, settings, spawn, store
    from modelrouter import mod as modpath

    project = str(box.root / "project")
    taken: list[str] = []
    spawn_locks: dict[bool, list[list[str]]] = {False: [], True: []}
    real_locked = store.locked

    @contextlib.contextmanager
    def counting(path: Path, *args):
        taken.append(path.name)
        with real_locked(path, *args):
            yield

    decide = []
    for i in range(max(runs, 100)):
        hook_input = {"session_id": "bench", "cwd": project,
                      "tool_input": {"subagent_type": "general-purpose", "prompt": f"{BRIEFS[i % 3]} ({i})"}}
        agents.begin_run()  # as each hook runs, so a run's folder walks are shared
        started = time.perf_counter()
        try:
            snap = settings.Snapshot(hook_input)
            router.decide(spawn.facts(hook_input, snap), snap.registry, snap.options)
            decide.append((time.perf_counter() - started) * 1000)
        finally:
            agents.end_run()

    def layers(session: str) -> dict:
        """The settings layers the mod sends, varied per session so each stores its own."""
        allowed = ["haiku", "sonnet", "opus", "fable"][: 2 + int(session[1:]) % 3]
        return {"user": {"availableModels": allowed}, "project": {}}

    def routed_call(session: str, i: int, mod: bool) -> None:
        # As Claude makes them: each call names a model and has a description of its own.
        tool_input = {"subagent_type": "general-purpose", "prompt": f"{BRIEFS[i % 3]} (call {i})",
                      "model": ("haiku", "sonnet", "opus")[i % 3], "description": f"task {i}"}
        call = {"session_id": session, "cwd": project, "tool_input": tool_input}
        before = len(taken)
        if mod:
            model = (modpath.spawn({**call, "parent_model": SESSION_MODEL, "kind": "subagent",
                                    "settings": layers(session)}) or {}).get("model")
        else:
            out = hooks.pre_agent(call)
            model = ((out or {}).get("hookSpecificOutput") or {}).get("updatedInput", {}).get("model")
        spawn_locks[mod].append(taken[before:])
        ran_as = MODEL_IDS.get(model or "", SESSION_MODEL)  # the model it was routed to, never a substitute
        if i % 4 == 3:  # a background agent: launched now, finished when it stops
            hooks.post_agent({**call, "tool_response": {"resolvedModel": ran_as, "status": "async_launched",
                                                        "agentId": f"bg{i}"}})
            hooks.agent_stopped({"session_id": session, "agent_id": f"bg{i}", "agent_type": "general-purpose",
                                 "last_assistant_message": "done"})
        else:
            hooks.post_agent({**call, "tool_response": {"resolvedModel": ran_as, "status": "completed"}})
        if i % 50 == 49:
            hooks.agent_failed({**call, "error": MODEL_ERROR})
        modpath.usage({"session_id": session, "agent_id": f"a{i}", "subagent_type": "general-purpose",
                       "models": [{**USAGE, "model": ran_as}], "cost": {"usd": 0.05}})

    def sizes() -> dict:
        return {p.name: p.stat().st_size for p in store.data_dir().iterdir()
                if p.is_file() and not p.name.endswith((".lock", ".flock"))}

    def simulate(n: int, per_session: int, offset: int = 0, watch: dict | None = None) -> None:
        """Even sessions take the fallback path, odd ones the mod path."""
        for i in range(offset, offset + n):
            number = i // per_session
            session, mod = f"s{number}", number % 2 == 1
            if i % per_session == 0 or i == offset:
                hooks.session_start({"session_id": session, "cwd": project, "source": "startup",
                                     "model": SESSION_MODEL})
                if mod:
                    modpath.start({"session_id": session, "settings": layers(session)})
                hooks.user_prompt({"session_id": session, "cwd": project, "prompt": BRIEFS[i % 3]})
            routed_call(session, i, mod)
            if i % 5 == 0:
                hooks.post_edit({"session_id": session, "cwd": project,
                                 "tool_input": {"file_path": f"{project}/src/f{i}.py"}})
            if watch is not None:
                for name, size in sizes().items():
                    watch[name] = max(watch.get(name, 0), size)

    store.locked = counting
    try:
        simulate(calls, per_session=20)
    finally:
        store.locked = real_locked
    grown = sizes()
    locks = lock_rows(spawn_locks)

    # Lower every cap and run past them twice (one call per session, then one long session) and compare each round's peak size,
    # so a file trimmed by halving isn't judged by where its saw-tooth stands.
    caps = {(store, "LEDGER_MAX_BYTES"): 16 * 1024, (store, "KEEP_ENTRIES"): 5, (store, "KEPT_RECORDS"): 10}
    saved = {key: getattr(*key) for key in caps}
    verdict: dict = {}
    for per_session, rounds in ((1, max(40, calls // 5)), (10 ** 9, max(50, calls // 5))):
        os.environ["CLAUDE_PLUGIN_DATA"] = str(base / f"bound{per_session}")
        for (module, name), value in caps.items():
            setattr(module, name, value)
        try:
            first: dict = {}
            simulate(rounds, per_session, watch=first)
            second: dict = {}
            simulate(2 * rounds, per_session, offset=rounds, watch=second)
        finally:
            for (module, name), value in saved.items():
                setattr(module, name, value)
        for name in set(first) | set(second):
            before, after = first.get(name, 0), second.get(name, 0)
            # Slack scaled to the file, so a file of tiny entries still shows its growth.
            verdict[name] = verdict.get(name, True) and after <= before * 1.25 + 256
    os.environ["CLAUDE_PLUGIN_DATA"] = str(box.root / "data")
    os.environ.pop("CLAUDE_PID", None)
    skill_state, skill_verdict = skill_rows(base, calls)

    state = [{"file": name, "bytes_after": grown.get(name, 0),
              "bytes_per_1000_calls": round(grown.get(name, 0) * 1000 / calls),
              "bounded": verdict.get(name, "not exercised")}
             for name in sorted(set(grown) | set(verdict) | set(STATE_FILES))]
    state += [{**row, "bytes_per_1000_calls": None, "bounded": skill_verdict.get(row["file"], "not exercised")}
              for row in skill_state]
    label = "config.load + spawn.facts + router.decide (in process)"
    return summary(decide, digits=2, command=label, phase="warm"), state, locks


NODE_BENCH = r"""
import { registerHooks } from 'node:module'
// router.ts imports its siblings with no extension, as Claude Code's mod loader wants, and Node resolves none that way.
registerHooks({
  resolve(specifier, context, next) {
    try {
      return next(specifier, context)
    } catch (error) {
      if (!/^\.{1,2}\/.*\/?[^./]+$/.test(specifier)) throw error
      return next(`${specifier}.ts`, context)
    }
  },
})
const { register } = await import(%(router)s)
const runs = %(runs)d
const pick = JSON.stringify({ model: 'haiku', effort: 'low', reason: 'lookup subtask', level: 'complex' })
const hooks = {}
const on = (event, ...rest) => { hooks[event] = rest.pop(); return { catch: () => {} } }
const kept = new Map()
// The engine's state store is kept in memory, so its own cost isn't timed; settings reads fail, as they aren't timed either.
const $ = { plugin: { root: '/plugin' },
  session: { model: async () => 'claude-opus-5-5', id: async () => 'bench', cwd: async () => '/project',
             info: async () => ({ transcriptPath: '' }) },
  state: { get: async ({ key }) => ({ value: kept.get(key)?.value, version: kept.get(key)?.version ?? 0 }),
           set: async ({ key }, value, options) => {
             const now = kept.get(key)?.version ?? 0
             if (options?.ifVersion !== undefined && options.ifVersion !== now) return { isSet: false, version: now }
             kept.set(key, { value: JSON.parse(JSON.stringify(value)), version: now + 1 })
             return { isSet: true, version: now + 1 }
           } },
  settings: { read: async () => { throw new Error('not timed') } },
  clock: { after: (ms, fn) => { const id = setTimeout(fn, ms); return { cancel: () => clearTimeout(id) } } },
  process: { hookEnv: async () => ({ CLAUDE_CODE_SESSION_ID: 'bench' }),
             run: async () => ({ exitCode: 0, stdout: pick, stderr: '' }) } }
register(on, {})
const same = (e) => e
const ms = (f) => async () => { const t = performance.now(); await f(); return performance.now() - t }
async function drain(gen) { let r = await gen.next(); while (!r.done) r = await gen.next() }
async function* model() { yield { kind: 'text', text: 'hi' }; return { done: true } }
const spawn = (engine) => hooks['agent.spawn'](engine, { prompt: 'p', subagentType: 'general-purpose' },
                                               (e) => ({ ...e, agentId: 'a1' }))
// One untimed spawn through a watched engine: the handlers' own catches would hide a call the stub lacks.
const missing = new Set()
const watch = (o, path) => new Proxy(o, { get(t, k) {
  if (typeof k === 'string' && k !== 'then' && !(k in t)) missing.add(`${path}.${k}`)
  return t[k] && typeof t[k] === 'object' ? watch(t[k], `${path}.${k}`) : t[k]
} })
const ran = await spawn(watch($, '$'))
if (missing.size || ran?.model !== 'haiku') {
  console.error(`the timed path didn't run as in a session: missing ${[...missing].join(', ') || 'nothing'}, model ${ran?.model}`)
  process.exit(1)
}
const cases = {
  'agent.spawn': ms(() => spawn($)),
  'turn.start': ms(() => hooks['turn.start']($, { turnId: 't1', text: 'fix the auth migration' }, same)),
  'turn.step': ms(() => drain(hooks['turn.step']($, { turnId: 't1', effort: 'medium' }, model))),
}
const out = {}
for (const [name, f] of Object.entries(cases)) {
  for (let i = 0; i < 20; i++) await f()
  const samples = []
  for (let i = 0; i < runs; i++) samples.push(await f())
  out[name] = samples
}
console.log(JSON.stringify(out))
"""


def mod_handlers(base: Path, runs: int) -> list[dict]:
    """The router.ts handlers alone, with the runtime's answer returned at once: the mod's own
    cost on top of the mod-* command it runs."""
    skipped = {"command": "router.ts handlers", "phase": "warm", "runs": 0, "p50_ms": None, "p95_ms": None}
    node = shutil.which("node")
    if not node:
        return [{**skipped, "skipped": "node not on PATH"}]
    script = base / "mod_bench.mjs"
    script.write_text(NODE_BENCH % {"router": json.dumps((PLUGIN / "hooks" / "router.ts").as_uri()),
                                    "runs": max(runs, 200)}, encoding="utf-8")
    run = subprocess.run([node, "--experimental-strip-types", "--no-warnings", str(script)],
                         capture_output=True, text=True, timeout=120)
    if run.returncode != 0:
        lines = run.stderr.strip().splitlines()
        return [{**skipped, "skipped": lines[-1] if lines else "node failed"}]
    return [summary(samples, digits=3, command=f"router.ts {name}", phase="warm")
            for name, samples in json.loads(run.stdout).items()]


def machine() -> dict:
    def version(*argv: str) -> str | None:
        try:
            return subprocess.run(argv, capture_output=True, text=True, timeout=20).stdout.strip() or None
        except (OSError, subprocess.SubprocessError):
            return None

    return {"platform": platform.platform(), "machine": platform.machine(), "cpus": os.cpu_count(),
            "python": platform.python_version(), "node": version("node", "--version"),
            "claude_code": version("claude", "--version")}


def table(rows: list[dict], columns: tuple) -> str:
    lines = [" | ".join(columns), " | ".join("-" * len(c) for c in columns)]
    lines += [" | ".join(str(row.get(c, "")) for c in columns) for row in rows]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=int, default=30, help="runs per hook and phase (default 30)")
    parser.add_argument("--calls", type=int, default=1000, help="routed calls to simulate (default 1000)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of tables")
    args = parser.parse_args()
    if args.runs < 1 or args.calls < 1:
        parser.error("--runs and --calls must be at least 1")
    host = machine()  # before the environment is pointed at throwaway folders
    with tempfile.TemporaryDirectory(prefix="model-router-bench-") as tmp, claude_stand_in(Path(tmp)):
        base = Path(tmp)
        floor = python_floor(args.runs)
        hook_rows = hook_latency(base, HOOK_INPUTS, args.runs)
        mod_rows = hook_latency(base, MOD_INPUTS, args.runs)
        decide_row, state, locks = in_process(base, args.calls, args.runs)
        mod_rows += [decide_row, disk_scan(args.runs), *mod_handlers(base, args.runs)]
    report = {"machine": host, "runs": args.runs, "calls": args.calls, "floor": floor,
              "hooks": hook_rows, "mod": mod_rows, "state": state, "locks": locks}
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print("Machine: " + ", ".join(f"{k} {v}" for k, v in host.items()))
    print(f"\nSettings hooks, wall time per call (ms), {args.runs} runs each\n")
    print(table([floor, *hook_rows], ("command", "phase", "p50_ms", "p95_ms", "max_ms")))
    print("\nMod path (ms)\n")
    print(table(mod_rows, ("command", "phase", "p50_ms", "p95_ms", "max_ms")))
    print(f"\nState locks a spawn takes, averaged over {args.calls} routed calls\n")
    print(table([{**row, "files": ", ".join(f"{k} {v}" for k, v in row["files"].items())} for row in locks],
                ("path", "spawns", "per_spawn", "files")))
    print(f"\nState after {args.calls} routed calls\n")
    print(table(state, ("file", "bytes_after", "bytes_per_1000_calls", "at_caps", "bounded")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
