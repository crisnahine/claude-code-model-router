"""Runs headless Claude Code sessions with a copy of the plugin that loads no mod, as where a company blocks mods, against a
local endpoint that plays the model, and fails unless the settings hooks routed and refused what they should. No model is
called and nothing is spent.

Under `max_tier` opus the model starts an agent that names Fable, then calls skills that fork: one on Haiku, one on Fable, a
`--plugin-dir` plugin's and a personal one that holds its name over a nested one. The bundled `simplify`, which doesn't fork,
runs with no refusal and no agent. A second session sets no limit, a third has no Node.js on PATH, where guard.sh holds the
limit alone, a fourth is at xhigh, where an agent on its model goes out at high, and a fifth runs above its limit, where the
bundled skills that fork are refused. Run from the repository root, with `claude` on PATH: python3 tools/skill_probe.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

from headless import run_limited, session_env, sigterm_exits, throwaway, versions
from live_probe import PLUGIN, LocalEndpoint, events, results, says, serving, session, start, verdict

GO = "SKILL-PROBE-GO"
REFUSED = "Model Router"
SESSION_TIMEOUT = 120  # seconds for one session
LIMIT, LOW = ({"pluginConfigs": {"model-router@inline": {"options": {"max_tier": model}}}} for model in ("opus", "sonnet"))
READ = "apps/web/index.txt"  # reading it loads the nested skills beside it
seen: list = []
steps: list = []


def fork(mark: str, model: str) -> str:
    return f"---\ndescription: A forked probe skill\ncontext: fork\nmodel: {model}\n---\nSay {mark}.\n"


def tool_use(name: str, outcome: str) -> dict:
    """The call for one step: a file to read, `agent:MODEL` for an agent that names that model, or a skill."""
    if name.startswith("agent:"):
        model = name.split(":")[1]
        call = start("general-purpose", f"Say PROBE-{model.upper()}-BODY.")
        return {**call, "input": {**call["input"], "model": model}}
    if outcome == "read":
        return {"type": "tool_use", "name": "Read", "input": {"file_path": name}}
    return {"type": "tool_use", "name": "Skill", "input": {"skill": name}}


def answer(body: dict) -> tuple[str, dict]:
    """Who is asking, and the model's next message for it: the main conversation makes the call of each of `steps` in turn."""
    if GO not in json.dumps(body["messages"][0]):  # the main conversation's own calls hold an agent's prompt too
        return "agent:" + re.search(r"Say (PROBE-[A-Z-]+-BODY)", json.dumps(body["messages"]))[1], says("Done.")
    done = len(results(body))
    return "main", tool_use(*steps[done]) if done < len(steps) else says("All done.")


class Endpoint(LocalEndpoint):
    def do_POST(self) -> None:
        body = self.body()
        who, block = answer(body)
        seen.append({"who": who, "model": body["model"], "effort": body.get("output_config", {}).get("effort"), "results": results(body) if who == "main" else []})
        self.send(events(body["model"], block, len(seen)))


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
    that model, and at an effort where it names one, run with no refusal and no agent, or be refused."""
    read = (os.path.join(work, *READ.split("/")), "read")
    return [
        ("Node.js", LIMIT, True, [read, ("agent:fable", "opus"), ("light", "haiku"), ("heavy", "refused"), ("probe-extra:near", "haiku"),
                                  ("dual", "haiku"), ("simplify", "runs")]),
        ("No limit", {}, True, [("heavy", "fable")]),
        ("No Node.js", LIMIT, False, [("agent:fable", "refused"), ("agent:opus", "opus"), ("light", "refused"), ("simplify", "refused")]),
        ("At xhigh", {"effortLevel": "xhigh"}, True, [("agent:opus", "opus at high")]),
        ("Above the limit", LOW, True, [("code-review", "refused"), ("review", "refused"), ("light", "haiku"), ("simplify", "runs")]),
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
        ran = [row for row in seen if row["who"].startswith(mark)]
        refused = result is not None and REFUSED in result
        if outcome == "refused":
            lines[f"{name} was refused by the router"] = refused and not ran
        elif outcome == "runs":
            lines[f"{name} ran with no refusal and no agent"] = result is not None and not refused and not ran
        else:
            model, _, effort = outcome.partition(" at ")
            lines[f"{name} ran its agent on {outcome}"] = not refused and bool(ran) and all(
                model in row["model"] and effort in ("", row.get("effort")) for row in ran)
    return lines


def recorded(config: str) -> int:
    """The Agent calls the settings hooks have on record for the config folder's session."""
    return sum(json.loads(path.read_text(encoding="utf-8")).get("book", {}).get("tally", {}).get("calls", 0)
               for path in Path(config).glob("plugins/data/model-router*/sessions/*.json"))


def run_session(claude: str, given: dict, home: str, paths: dict, number: int, label: str, settings: dict, has_node: bool, calls: list) -> int:
    """One session in its own config folder; returns the exit code."""
    seen.clear()
    steps[:] = calls
    config = os.path.join(home, f"config-{number}")
    env = session_env(home, config, given)
    if not has_node:
        env["PATH"] = without_node(env["PATH"])
        if not shutil.which("sh", path=env["PATH"]):
            print(f"{label}: skipped, since `sh` stands beside Node.js here")
            return int("CI" in os.environ)  # a skip in CI would pass with guard.sh never run
    argv = session(claude, GO, "--allowedTools", "Agent", "Skill", "Read", "--plugin-dir", paths["copy"], "--plugin-dir", paths["extra"],
                   "--settings", json.dumps(settings))
    done, timed_out = run_limited(argv, SESSION_TIMEOUT, cwd=paths["work"], env=env)
    wanted = sum(name.startswith("agent:") for name, _ in calls) if has_node else 0
    lines = {**checked(calls), f"the settings hooks have {wanted} Agent call(s) on record": recorded(config) == wanted,
             "no mod kept anything": not list(Path(config).glob("plugins/store/model-router*"))}
    return verdict(label, done, timed_out, lines, "requests: " + json.dumps(seen)[:5000])


def main(argv: list = ()) -> int:
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    claude = shutil.which("claude")
    if not claude:
        print("claude is not on PATH")
        return 2
    print(versions(claude))
    with serving(Endpoint) as given, throwaway(given) as (home, _, _):
        paths = build(home, len(sessions("")))
        codes = [run_session(claude, given, home, paths, number, *session) for number, session in enumerate(sessions(paths["work"]))]
    return 1 if any(codes) else 0


if __name__ == "__main__":
    with sigterm_exits():
        sys.exit(main(sys.argv[1:]))
