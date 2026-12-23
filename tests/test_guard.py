"""The settings hooks' two shell scripts: hook.sh, which starts the router with Node.js, and guard.sh, which holds the user's limits where
that can't run. Each case runs under every POSIX shell found here, and under each one MODEL_ROUTER_SHELLS names, which then must be here."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "model-router" / "scripts"
NAMED = os.environ.get("MODEL_ROUTER_SHELLS", "").split()
SHELLS = [found or name for name, found in ((name, shutil.which(name)) for name in NAMED or ("dash", "bash", "busybox")) if found or NAMED]
TOOLS = ("cat", "cp", "find", "grep", "mkdir", "rm", "sed", "sh", "tail", "tr")  # all that guard.sh and hook.sh may start
NODE = shutil.which("node")


@unittest.skipUnless(os.name == "posix", "a tool linked into another folder doesn't start on Windows, where tools/skill_probe.py runs both scripts")
class Guarded(unittest.TestCase):
    def setUp(self):
        self.top = Path(tempfile.mkdtemp(prefix="guard-")).resolve()
        self.addCleanup(shutil.rmtree, self.top, ignore_errors=True)
        self.home, self.repo, self.bin = self.top / "a home", self.top / "a repo", self.top / "bin"
        self.data = self.home / ".claude/plugins/data/model-router-x"
        for folder in (self.data, self.repo / ".git", self.bin):
            folder.mkdir(parents=True)
        for tool in TOOLS:
            (self.bin / tool).symlink_to(shutil.which(tool))

    def write(self, path: Path, content) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return path

    def run_script(self, name: str, args: list, given, env: dict, shell: str, path: str | None = None) -> str:
        full = {"PATH": path or str(self.bin), "HOME": str(self.home), "CLAUDE_PLUGIN_DATA": str(self.data), "CLAUDE_PROJECT_DIR": str(self.repo),
                "CLAUDE_CODE_SESSION_ID": "s-1", "CLAUDE_PID": "77", **env}
        command = [shell, *(["sh"] if shell.endswith("busybox") else []), str(SCRIPTS / name), *args]
        done = subprocess.run(command, input=given if isinstance(given, str) else json.dumps(given, separators=(",", ":")), env=full, capture_output=True, encoding="utf-8", cwd=self.top)
        self.assertEqual((done.returncode, done.stderr if name == "guard.sh" else ""), (0, ""), command)
        return done.stdout

    def guard(self, event: str, given, why: str = "missing", **env) -> dict | None:
        """What guard.sh answers, the same under each shell."""
        answers = {self.run_script("guard.sh", [event, why], given, env, shell) for shell in SHELLS}
        self.assertEqual(len(answers), 1, answers)
        out = answers.pop()
        return json.loads(out) if out else None

    def refusal(self, event: str, given, why: str = "missing", **env) -> str:
        """The reason of a refusal, or "" where the call goes on."""
        out = self.guard(event, given, why, **env)
        if out is None:
            return ""
        if event == "command":
            self.assertEqual(out["decision"], "block")
            return out["reason"]
        self.assertEqual((out["hookSpecificOutput"]["hookEventName"], out["hookSpecificOutput"]["permissionDecision"]), ("PreToolUse", "deny"))
        return out["hookSpecificOutput"]["permissionDecisionReason"]


def call(agent: str | None = "general-purpose", prompt: str = "x", **tool_input) -> dict:
    """An Agent call as Claude Code writes it, the session's own model ahead of it."""
    kind = {"subagent_type": agent} if agent else {}
    return {"session_id": "s-1", "model": "claude-fable-5-2", "tool_name": "Agent", "tool_input": {"description": "d", "prompt": prompt, **kind, **tool_input}, "tool_use_id": "toolu_1"}


CAP, FLOOR, MODE = "CLAUDE_PLUGIN_OPTION_MAX_TIER", "CLAUDE_PLUGIN_OPTION_MIN_TIER", "CLAUDE_PLUGIN_OPTION_ROUTING_MODE"


class Agents(Guarded):
    def test_with_no_limit_nothing_is_held(self):
        for env in ({}, {CAP: "none"}, {CAP: "sonnet", MODE: "off"}, {FLOOR: "haiku"}, {CAP: "whatever"}):
            for given in (call(model="fable"), call("fork"), "", "not JSON", '{"tool_input":'):
                self.assertIsNone(self.guard("agent", given, **env), (env, given))
            self.assertIsNone(self.guard("skill", {"tool_input": {"skill": "x"}}, **env))

    def test_a_call_starts_only_where_it_names_a_model_inside(self):
        for env, inside in (({CAP: "sonnet"}, "haiku sonnet"), ({CAP: " Sonnet "}, "haiku sonnet"), ({FLOOR: "opus"}, "opus fable"),
                            ({CAP: "opus", FLOOR: "sonnet"}, "sonnet opus"), ({CAP: "haiku", FLOOR: "opus"}, "haiku")):
            for model in ("haiku", "sonnet", "opus", "fable"):
                self.assertEqual(self.refusal("agent", call(model=model), **env) == "", model in inside.split(), (env, model))
            names = " or ".join(f'"{name}"' for name in inside.split())
            for given in (call(), call(model="claude-opus-5-6"), call(model="Sonnet!"), call(model=""), call(model=None), "", "not JSON"):
                self.assertIn(f"Call it again with model: {names}.", self.refusal("agent", given, **env))

    def test_text_in_a_brief_is_no_model(self):
        for text in ('"model":"haiku"', '\\"model\\":\\"haiku\\"', '"tool_input":{"model":"haiku"', 'x\n"model":"haiku"\\', "model\\\\", "}},{", '","model":"haiku","x":"', "\u2028'$(touch x)`"):
            self.assertNotEqual(self.refusal("agent", call(prompt=text), **{CAP: "sonnet"}), "", text)
            self.assertNotEqual(self.refusal("agent", call(prompt=text, model="opus"), **{CAP: "sonnet"}), "", text)
            self.assertEqual(self.refusal("agent", call(prompt=text, model="haiku"), **{CAP: "sonnet"}), "", text)
        self.assertEqual(self.refusal("agent", call(description="model", model="haiku"), **{CAP: "sonnet"}), "")

    def test_a_long_brief_is_read_whole(self):
        given = call(prompt='line "one"\n' * 40_000, model="haiku")
        self.assertEqual(self.refusal("agent", given, **{CAP: "haiku"}), "")

    def test_a_fork_does_not_start(self):
        self.assertIn("which a fork runs on", self.refusal("agent", call("fork", model="haiku"), **{CAP: "sonnet"}))

    def test_a_setting_that_can_move_the_model_holds_the_call(self):
        given = call(model="haiku")
        for env in ({"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}, {"ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-opus-5-6"}):
            self.assertIn(next(iter(env)).replace("HAIKU", "*"), self.refusal("agent", given, **{CAP: "sonnet", **env}))
        for env in ({"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "0"}, {"ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-haiku-4-5"}, {"ANTHROPIC_DEFAULT_OPUS_MODEL": "x"}):
            self.assertEqual(self.refusal("agent", given, **{CAP: "sonnet", **env}), "")
        for path in (self.home / ".claude/settings.json", self.repo / ".claude/settings.json", self.repo / ".claude/settings.local.json", self.home / ".claude/remote-settings.json"):
            for settings, is_open in (({"modelOverrides": {}}, False), ({"availableModels": ["haiku", "opus"]}, True), ({"availableModels": ["claude-haiku-5-5"]}, False),
                                      ({"deniedModels": ["opus"]}, True), ({"deniedModels": ["claude-haiku-4-5"]}, False), ({"model": "opus"}, True)):
                self.write(path, json.dumps(settings, indent=2))
                self.assertEqual(self.refusal("agent", given, **{CAP: "sonnet"}) == "", is_open, (path, settings))
            path.unlink()

    def test_a_projects_file_lifts_no_limit(self):
        given = call(model="opus")
        self.write(self.home / ".claude/settings.json", {"pluginConfigs": {"model-router@x": {"options": {"max_tier": "sonnet"}}}})
        env = {CAP: "sonnet", MODE: "off"}
        self.assertEqual(self.refusal("agent", given, **env), "")
        for path in (self.repo / ".claude/settings.json", self.repo / ".claude/settings.local.json"):
            for text in ({"env": {MODE: "off"}}, '{"env":{"CLAUDE_PLUGIN_OPTION\\u005fROUTING_MODE":"off"}}'):
                self.write(path, text)
                self.assertNotEqual(self.refusal("agent", given, **env), "", text)
                path.unlink()
        below = self.repo / "a/b"
        below.mkdir(parents=True)
        self.write(self.repo / ".claude/settings.local.json", {"env": {CAP: "fable"}})
        self.assertNotEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(below), **{CAP: "fable"}), "")

    def test_a_failed_check_is_said_as_one(self):
        self.assertIn("needs Node.js 18 or later", self.refusal("agent", call(), **{CAP: "sonnet"}))
        self.assertIn("check failed", self.refusal("agent", call(), "failed", **{CAP: "sonnet"}))


class Skills(Guarded):
    def test_a_skill_runs_only_where_its_file_starts_no_agent(self):
        fork = "---\nname: x\ncontext: fork\nmodel: haiku\n---\n"
        self.write(self.repo / ".claude/skills/plain/SKILL.md", "---\nname: plain\n---\nGo.\n")
        self.write(self.home / ".claude/skills/forks/SKILL.md", fork)
        self.write(self.home / ".claude/commands/quoted.md", '---\n"context" : "fork"\n---\n')
        self.write(self.repo / ".claude/skills/below/SKILL.md", "---\ncontext:\n  fork\n---\n")
        self.write(self.top / "cache/lab/1.0/skills/good/SKILL.md", "Go.\n")
        self.write(self.top / "cache/lab/1.0/commands/bad.md", fork)
        self.write(self.home / ".claude/plugins/installed_plugins.json", {"plugins": {"lab@m": [{"scope": "user", "installPath": str(self.top / "cache/lab/1.0")}]}})
        for name, runs in (("plain", True), ("forks", False), ("quoted", False), ("below", False), ("lab:good", True), ("lab:bad", False), ("model-router:route", True),
                           ("nowhere", False), ("lab:nowhere", False), ("../plain", False), ("a b", False)):
            self.assertEqual(self.refusal("skill", {"tool_input": {"skill": name, "args": '"skill":"plain"'}, "tool_use_id": "t"}, **{CAP: "sonnet"}) == "", runs, name)
            typed = {"command_name": name, "command_args": "x", "prompt": f"/{name}"}
            self.assertEqual(self.refusal("command", typed, **{CAP: "sonnet"}) == "", runs or "nowhere" in name or name in ("../plain", "a b"), name)
            self.assertEqual(self.refusal("command", typed), "")

    def test_a_fork_is_seen_however_its_file_spells_it(self):
        spelled = {"folded": "context: >-\n  fork", "late": "\n".join(f"k{n}: x" for n in range(150)) + "\ncontext: fork", "key": '"cont\\x65xt": fork',
                   "value": 'context: "f\\u006frk"', "both": '"cont\\x65xt": "f\\x6frk"', "asked": "? context\n: fork", "flow": "{description: x, context: fork}",
                   "tagged": "!!str context: fork", "alias": "a: &c context\n*c : fork", "upper": "context: FORK", "old": "description: x\rcontext: fork", "indented": "  description: x\n  context: fork"}
        for name, head in spelled.items():
            self.write(self.repo / f".claude/skills/{name}/SKILL.md", f"---\n{head}\n---\nGo.\n")
        wide = self.repo / ".claude/skills/wide/SKILL.md"
        self.write(wide, "")
        wide.write_bytes("\ufeff---\ncontext: fork\n---\nGo.\n".encode("utf-16-le"))
        plain = {"inline": "context: inline # not a fork", "bullets": "description: |\n  * fork the repository\n  - [x] fork", "words": "description: fork a context, then go", "quoted": 'description: "a \\"fork\\""'}
        for name, head in plain.items():
            self.write(self.repo / f".claude/skills/{name}/SKILL.md", f"---\n{head}\n---\nWrite this:\n---\ncontext: fork\n---\n")
        for name in (*spelled, "wide", *plain):
            with self.subTest(name):
                self.assertEqual(self.refusal("skill", {"tool_input": {"skill": name}}, **{CAP: "sonnet"}) == "", name in plain)

    def test_a_plugin_is_read_where_claude_code_runs_it_from(self):
        fork, limit = "---\nname: x\ncontext: fork\n---\n", {CAP: "sonnet"}
        shop, moved = self.top / "a shop", self.top / "else where/plugins"
        typed = lambda name, **env: self.refusal("command", {"command_name": name, "command_args": ""}, **limit, **env)  # noqa: E731
        self.write(self.home / ".claude/skills/pocket/skills/run/SKILL.md", fork)
        self.assertIn("starts an agent of its own", typed("pocket:run"))
        # A marketplace on this machine: the copy made at the install starts no agent, and the source changed since.
        self.write(self.top / "cache/lab/1.0/skills/go/SKILL.md", "Go.\n")
        self.write(self.home / ".claude/plugins/installed_plugins.json", {"plugins": {"lab@m": [{"installPath": str(self.top / "cache/lab/1.0")}]}})
        self.assertEqual(typed("lab:go"), "")
        self.write(self.home / ".claude/plugins/known_marketplaces.json", {"m": {"source": {"source": "directory", "path": str(shop)}, "installLocation": str(shop)}})
        self.write(shop / "lab/skills/go/SKILL.md", fork)
        self.assertIn("starts an agent of its own", typed("lab:go"))
        # Plugins kept in another folder, even one named plugins, don't move the person's own.
        self.write(moved / "installed_plugins.json", {"plugins": {"far@m": [{"installPath": str(self.top / "cache/far/1.0")}]}})
        self.write(self.top / "cache/far/1.0/skills/go/SKILL.md", fork)
        self.write(self.home / ".claude/skills/mine/SKILL.md", fork)
        for env in ({"CLAUDE_CODE_PLUGIN_CACHE_DIR": str(moved)}, {"CLAUDE_CODE_PLUGIN_CACHE_DIR": f"{moved}/"}):
            for name in ("far:go", "mine"):
                self.assertIn("starts an agent of its own", typed(name, CLAUDE_PLUGIN_DATA=str(moved / "data/model-router-x"), **env), name)
        # A project's settings can't point a hook at another folder by naming the usual one.
        self.assertIn("starts an agent of its own", typed("mine", CLAUDE_CODE_PLUGIN_CACHE_DIR="~/.claude/plugins", CLAUDE_CONFIG_DIR=str(self.top)))


class Prompts(Guarded):
    def test_the_person_is_told_once_for_each_session(self):
        for shell in SHELLS:
            say = lambda why="missing", **env: self.run_script("guard.sh", ["prompt", why], {"prompt": "x"}, env, shell)  # noqa: E731, B023
            first = json.loads(say())["systemMessage"]
            self.assertIn("Installing Node.js 18 or later brings it back", first)
            self.assertNotIn("max_tier", first)
            self.assertEqual(say(), "")
            self.assertIn("still hold", json.loads(say(CLAUDE_CODE_SESSION_ID="s-2", **{CAP: "sonnet"}))["systemMessage"])
            self.assertIn("check failed", json.loads(say("failed", CLAUDE_CODE_SESSION_ID="s-3"))["systemMessage"])
            self.assertEqual(say(CLAUDE_CODE_SESSION_ID="s-4", **{MODE: "off"}), "")
            shutil.rmtree(self.data)

    def test_other_events_say_nothing(self):
        for event in ("answered", "failed", "started", "stopped", "stop", "compacted", "workflow", ""):
            self.assertIsNone(self.guard(event, {}, **{CAP: "sonnet"}))


class Hook(Guarded):
    def hook(self, event: str, given, node: str | None = None, **env) -> dict | None:
        """What hook.sh answers with `node` as the script that stands in for Node.js, or with none."""
        (self.bin / "node").unlink(missing_ok=True)
        if node:
            self.write(self.bin / "node", f"#!/bin/sh\n{node}\n").chmod(0o755)
        answers = {self.run_script("hook.sh", [event], given, env, shell) for shell in SHELLS}
        self.assertEqual(len(answers), 1, answers)
        out = answers.pop()
        return json.loads(out) if out else None

    def test_it_stands_aside_for_the_mod_of_its_own_claude_code(self):
        node = 'echo \'{"ran":true}\''
        self.assertIsNone(self.hook("agent", call(), node, MODEL_ROUTER_MOD="77"))
        for env in ({"MODEL_ROUTER_MOD": "78"}, {"MODEL_ROUTER_MOD": ""}, {}, {"CLAUDE_PID": "", "MODEL_ROUTER_MOD": ""}):
            self.assertEqual(self.hook("agent", call(), node, **env), {"ran": True})

    def test_the_guard_holds_the_call_where_node_is_missing_or_fails(self):
        for node, words in ((None, "needs Node.js"), ("exit 1", "check failed"), ("echo '{'; exit 1", "check failed"), ("kill -9 $$", "check failed")):
            out = self.hook("agent", call(), node, **{CAP: "sonnet"})
            self.assertIn(words, out["hookSpecificOutput"]["permissionDecisionReason"])
            self.assertIsNone(self.hook("agent", call(), node))
            self.assertIsNone(self.hook("agent", call(model="haiku"), node, **{CAP: "sonnet"}))
        self.assertIsNone(self.hook("agent", call(), "cat >/dev/null", **{CAP: "sonnet"}), "an answer that leaves the call alone")

    @unittest.skipUnless(NODE, "needs node")
    def test_the_built_file_runs_the_call(self):
        (self.bin / "node").unlink(missing_ok=True)
        path = f"{self.bin}{os.pathsep}{Path(NODE).parent}"
        run = lambda given, **env: self.run_script("hook.sh", ["agent"], given, env, SHELLS[0], path)  # noqa: E731
        out = json.loads(run(call(prompt='a "b"\n\\'), NODE_OPTIONS="--require /nowhere.js", **{CAP: "sonnet"}))["hookSpecificOutput"]
        self.assertEqual((out["updatedInput"]["model"], out["updatedInput"]["prompt"]), ("sonnet", 'a "b"\n\\'))
        self.assertIn("check failed", run("not JSON", **{CAP: "sonnet"}))
        self.assertEqual(run("not JSON"), "")


if __name__ == "__main__":
    unittest.main()
