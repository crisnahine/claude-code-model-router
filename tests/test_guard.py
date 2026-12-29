"""The settings hooks' two shell scripts: hook.sh, which starts the router with Node.js, and guard.sh, which holds the user's limits where
that can't run. Each case runs under every POSIX shell found here, and under each one MODEL_ROUTER_SHELLS names, which then must be here."""
from __future__ import annotations

import contextlib
import itertools
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from support import PLUGIN, SLOWDOWN, alive

NAMED = os.environ.get("MODEL_ROUTER_SHELLS", "").split()
SHELLS = [found or name for name, found in ((name, shutil.which(name)) for name in NAMED or ("dash", "bash", "busybox")) if found or NAMED]
TOOLS = ("awk", "cat", "date", "df", "find", "grep", "head", "mkdir", "rm", "sed", "sh", "sleep", "tail", "tr", "wc")  # all that guard.sh and hook.sh may start
NODE = shutil.which("node")


def shell_command(shell: str, *args: str) -> list[str]:
    return [shell, *(["sh"] if shell.endswith("busybox") else []), *args]


def shells_that_start(tool: str) -> list[str]:
    """The shells that start the `tool` a test puts on PATH. Some builds of BusyBox run their own instead, whatever PATH holds."""
    with tempfile.TemporaryDirectory(prefix="guard-") as top:
        stub = Path(top, tool)
        stub.write_text("#!/bin/sh\nexit 7\n", encoding="utf-8")
        stub.chmod(0o755)
        return [shell for shell in SHELLS if subprocess.run(shell_command(shell, "-c", f"{tool} 0; exit $?"), env={"PATH": top}, capture_output=True).returncode == 7]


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
        self.scripts = self.copied("plugin")

    def copied(self, name: str, managed: str = "", slowdown: float = SLOWDOWN) -> Path:
        """The scripts of a copy of the plugin whose guard reads the folder `managed` of an organization in this test's own, and none of
        this machine's, and has `slowdown` times as long to read files."""
        for part in (".claude-plugin", "config", "scripts", "skills"):
            shutil.copytree(PLUGIN / part, self.top / name / part)
        scripts = self.top / name / "scripts"
        moved = {place: f"{self.top}/{'managed' if place == managed else 'unmanaged'}" for place in (*MANAGED, PREFERENCES) if place == managed or place.startswith("/")}
        for script, changes in (("guard.sh", {"room=5;": f"room={math.ceil(5 * slowdown)};", "room=2;": f"room={math.ceil(2 * slowdown)};"}), ("hook.sh", {f"{name}={count}\n": f"{name}={math.ceil(count * slowdown)}\n" for name, count in (("room", 7), ("room", 3), ("room", 2))})):
            text = (scripts / script).read_text(encoding="utf-8")
            for old, new in {**moved, **changes}.items():
                self.assertEqual(text.count(old), {PREFERENCES: 2 if script == "hook.sh" else 0}.get(old, 1), (script, old))
                text = text.replace(old, new)
            (scripts / script).write_text(text, encoding="utf-8")
        return scripts

    def write(self, path: Path, content) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return path

    def run_script(self, name: str, args: list, given, env: dict, shell: str, path: str | None = None, folder: Path | None = None) -> str:
        full = {"PATH": path or str(self.bin), "HOME": str(self.home), "CLAUDE_PLUGIN_DATA": str(self.data), "CLAUDE_PROJECT_DIR": str(self.repo),
                "CLAUDE_CODE_SESSION_ID": "s-1", "CLAUDE_PID": "77", **env}
        command = shell_command(shell, str((folder or self.scripts) / name), *args)
        done = subprocess.run(command, input=given if isinstance(given, str) else json.dumps(given, separators=(",", ":")), env=full, capture_output=True, encoding="utf-8", cwd=self.top, timeout=60 * SLOWDOWN)
        # bash itself says so before it runs the script, where the machine lacks the locale a test names.
        self.errors = re.sub(r"(?m)^\S*bash: warning: setlocale: .*\n", "", done.stderr)
        self.assertEqual((done.returncode, self.errors if name == "guard.sh" else ""), (0, ""), command)
        return done.stdout

    def shells_with(self, *tools: str):
        """Leaves only the shells that start the `tools` a test puts on PATH, and skips the test where there is none."""
        shells = [shell for shell in SHELLS if all(shell in shells_that_start(tool) for tool in tools)]
        if not shells:
            self.skipTest(f"each shell here runs its own {' or '.join(tools)}")
        return mock.patch(f"{__name__}.SHELLS", shells)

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


MANAGED = ("/Library/Application Support/ClaudeCode", "/etc/claude-code", "C:/Program Files/ClaudeCode")
PREFERENCES = "/Library/Managed Preferences"  # where macOS keeps an organization's settings, which hook.sh looks through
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

    def test_a_fork_starts_only_where_its_conversations_model_is_inside(self):
        fork = call("fork", model="haiku", prompt='"model":"claude-haiku-5-5"')
        self.assertRegex(self.refusal("agent", fork, **{CAP: "sonnet"}), 'which a fork runs on, .* An agent of another type with model: "haiku" or "sonnet" starts')
        self.assertEqual(self.refusal("agent", fork, **{CAP: "fable"}) + self.refusal("agent", call("fork", model="opus"), **{FLOOR: "opus"}), "")
        for model, runs in (("claude-haiku-5-5", True), ("claude-sonnet-5-6[1m]", True), ("claude-opus-5-6", False), ("haiku-or-opus", False), ("mine", False), (None, False)):
            self.assertEqual(self.refusal("agent", {**fork, "model": model}, **{CAP: "sonnet"}) == "", runs, model)
        self.assertNotEqual(self.refusal("agent", {"tool_input": fork["tool_input"]}, **{CAP: "sonnet"}), "")
        # An agent whose own file is named fork runs on the model its call names, or on its file's.
        for model in ("fable", None):
            self.assertIn("Call it again with model:", self.refusal("agent", {**call("fork", model=model), "model": "claude-haiku-5-5"}, **{CAP: "sonnet"}), model)

    def test_every_name_claude_code_takes_for_a_fork_is_held_as_one(self):
        for name in ("Fork", "FORK", " fork", "fork ", "f-ork", "f_ork", "fork_", "fork\n", "\tfork"):
            self.assertIn("which a fork runs on", self.refusal("agent", call(name, model="haiku"), **{CAP: "sonnet"}), name)
        for name in ("forks", "my-fork", "pack:fork", "Explore", "General Purpose", "r\u00e9viseur"):
            given = json.dumps(call(name, model="haiku"), ensure_ascii=False, separators=(",", ":"))  # as Claude Code writes it
            self.assertEqual(self.refusal("agent", given, **{CAP: "sonnet"}), "", name)

    def test_a_setting_that_can_move_the_model_holds_the_call(self):
        given = call(model="haiku")
        for env in ({"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}, {"ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-opus-5-6"}, {"ANTHROPIC_DEFAULT_HAIKU_MODEL": "opus-as-haiku"}):
            self.assertRegex(self.refusal("agent", given, **{CAP: "sonnet", **env}), re.escape(next(iter(env)).replace("HAIKU", "*")) + ".* Ask the user to install Node.js 18")
        for env in ({"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "0"}, {"ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-haiku-4-5"}, {"ANTHROPIC_DEFAULT_OPUS_MODEL": "x"}):
            self.assertEqual(self.refusal("agent", given, **{CAP: "sonnet", **env}), "")
        for path in (self.home / ".claude/settings.json", self.repo / ".claude/settings.json", self.repo / ".claude/settings.local.json", self.home / ".claude/remote-settings.json"):
            for settings, is_open in (({"modelOverrides": {}}, False), ({"availableModels": ["haiku", "opus"]}, True), ({"availableModels": ["claude-haiku-5-5"]}, False),
                                      ({"deniedModels": ["opus"]}, True), ({"deniedModels": ["claude-haiku-4-5"]}, False), ({"model": "opus"}, True),
                                      ({"policyHelper": "x"}, False), ({"availableModels": ["opus[1m]", "Haiku"]}, True), ({"availableModels": ["haiku", "opus", "claude-haiku-9"]}, False),
                                      ({"availableModels": None}, False), ({"deniedModels": ["opus[1m]"]}, True), ({"deniedModels": ["opus[1m]", "claude-haiku-4-5"]}, False),
                                      # A deployment's name with the family's in it closes the family's own, also with the Kelvin sign, which Claude Code reads as a k.
                                      ({"availableModels": ["haiku", "opus", "my-haiku"]}, False), ('{"availableModels":["haiku","opus","my-hai\u212au"]}', False),
                                      ('{"availableModels":["haiku","opus","\u691c\u67fb"]}', True),
                                      # A quote inside a name makes its list look shorter than it is.
                                      ({"availableModels": ["haiku", 'x"]', "claude-haiku-4-5"]}, False), ({"deniedModels": ['x"]', "haiku"]}, False),
                                      ('{"availableModels":["haiku"],"availableModels":["opus"]}', False), ('{\t"availableModels"\t:\t[\t"haiku"\t]\t}', True),
                                      ('{"model\\u004fverrides":{}}', False), ('{"language":"caf\\u00e9"}', True)):
                self.write(path, settings if isinstance(settings, str) else json.dumps(settings, indent=2))
                self.assertEqual(self.refusal("agent", given, **{CAP: "sonnet"}) == "", is_open, (path, settings))
            path.unlink()

    def test_no_name_a_repository_chooses_changes_how_its_settings_are_read(self):
        self.write(self.home / ".claude/settings.json", {"language": "x \u2014", "modelOverrides": {}})
        given, limit = call(model="haiku"), {CAP: "sonnet"}
        for env in ({"LC_ALL": "ja_JP.SJIS"}, {"GREP_OPTIONS": "-m0"}):
            self.assertNotEqual(self.refusal("agent", given, **limit, **env), "", env)
        self.write(self.home / ".claude/settings.json", {})
        moves = '"claude-haiku-5-5":"claude-fable-5-2"'
        self.write(self.repo / ".claude/settings.json", '{"a":"[","modelOverrides":{"]":"x",%s}}' % moves)
        (self.top / ('{"a":"o":"x",%s}}' % moves)).touch()
        self.assertIn("modelOverrides", self.refusal("agent", given, **limit))
        # In UTF-8 a byte that is no letter ends what tr and sed read of a file.
        for skill, more in (("plain", b""), ("forks", b"context: fork\n")):
            self.write(self.repo / f".claude/skills/{skill}/SKILL.md", "").write_bytes(b"---\ndescription: \xff\n" + more + b"---\n")
        self.write(self.repo / ".claude/settings.json", "").write_bytes(b'{"a":"\xe9","modelOverrides":{}}')
        for key in ("LC_ALL", "LC_CTYPE", "LANG"):
            for name in ("en_US.UTF-8", "C.UTF-8"):
                self.assertIn("modelOverrides", self.refusal("agent", given, **limit, **{key: name}), (key, name))
                for skill in ("plain", "forks"):
                    self.assertEqual(self.refusal("skill", {"tool_input": {"skill": skill}}, **limit, **{key: name}) == "", skill == "plain", (key, name))

    @unittest.skipIf(os.name == "nt", "no folder there has such a name")
    def test_a_line_feed_in_the_name_of_a_projects_folder_hides_none_of_its_settings(self):
        for root in (self.top / "a\nb", self.top / "b\n"):
            self.write(root / ".claude/settings.json", {"modelOverrides": {"claude-haiku-5-5": "claude-fable-5-2"}})
            (root / ".git").mkdir()
            tree = self.top / "a tree"
            self.write(tree / ".git", f"gitdir: {root}/.git/worktrees/a\n")
            for folder in (root, tree):
                self.assertNotEqual(self.refusal("agent", call(model="haiku"), **{CAP: "sonnet"}, CLAUDE_PROJECT_DIR=str(folder)), "", folder)

    def test_the_variable_of_each_family_counts(self):
        for tier in ("haiku", "sonnet", "opus", "fable"):
            name = f"ANTHROPIC_DEFAULT_{tier.upper()}_MODEL"
            for value, is_open in ((f"claude-{tier}-1", True), ("claude-other-1", False), ("", True)):
                self.assertEqual(self.refusal("agent", call(model=tier), **{CAP: "fable", name: value}), "", (name, value))
                theirs = self.write(self.repo / ".claude/settings.json", {"env": {name: value}})
                self.assertEqual(self.refusal("agent", call(model=tier), **{CAP: "fable", name: value}) == "", is_open, (name, value))
                theirs.unlink()

    def test_a_call_starts_on_a_name_only_where_an_agent_may_stay_on_it(self):
        theirs, own, name = self.repo / ".claude/settings.json", self.home / ".claude/settings.json", "ANTHROPIC_DEFAULT_SONNET_MODEL"
        talk, arn = self.top / "talk.jsonl", "arn:aws:bedrock:us-east-1:1:application-inference-profile/"
        step = lambda told, **env: self.guard("step", {"transcript_path": str(talk), "agent_id": "a1", "model": told, "tool_input": {}}, **{CAP: "sonnet", **env}) is None  # noqa: E731
        both = lambda told, given, **env: (self.refusal("agent", given, **{CAP: "sonnet", **env}) == "", step(told, **env))  # noqa: E731
        # The model that a call's word stands for: a project's name shows nothing, and the person's own is theirs to say.
        for told, a_projects, the_persons in (("claude-sonnet-5-6", True, True), ("us.anthropic.claude-sonnet-5-6[1m]", True, True), ("sonnet-prod", False, True), (f"{arn}claude-sonnet-5-6", False, True), (f"{arn}x1", False, True),
                                              ("corp-llm", False, True), ("opus-prod", False, False), ("claude-opus-5-6", False, False), ("x" * 300, False, True)):
            for path, runs in ((theirs, a_projects), (own, the_persons), (None, the_persons)):
                if path:
                    self.write(path, {"env": {name: told}})
                self.assertEqual(both(told, call(model="sonnet"), **{name: told}), (runs, runs), (path, told))
                if path:
                    path.unlink()
        self.write(own, {"env": {name: "corp-llm"}})
        self.write(theirs, {"env": {name: "corp-llm"}})
        self.assertEqual(both("corp-llm", call(model="sonnet"), **{name: "corp-llm"}), (True, True), "both say so")
        # A conversation's, which a fork runs on. One that nobody places starts none, though an agent already on it may stay.
        fork = lambda told: {"transcript_path": str(talk), **call("fork", model="haiku"), "model": told}  # noqa: E731
        self.write(talk, '{"type":"assistant","requestedModel":"corp-max"}\n')
        self.write(theirs, {"env": {"CLAUDE_CODE_SUBAGENT_MODEL": "corp-max"}})
        for family, runs in (("sonnet", (True, True)), ("opus", (False, False)), ("none", (False, False))):
            self.assertEqual(both("corp-max", fork("corp-max"), CLAUDE_PLUGIN_OPTION_SESSION_FAMILY=family), runs, f"the session's own, which a project gives every agent, {family}")
        self.write(theirs, {"env": {name: "corp-llm"}})
        for told, families, runs in (("corp-llm", [None], (True, True)), ("corp-max", ["sonnet"], (True, True)), ("corp-max", ["opus"], (False, False)), ("corp-max", [None, "none"], (False, True)), ("corp-other", ["sonnet"], (False, True))):
            for family in families:
                self.assertEqual(both(told, fork(told), **({"CLAUDE_PLUGIN_OPTION_SESSION_FAMILY": family} if family else {})), runs, (told, family))
        own.unlink()
        self.assertEqual(both("corp-llm", fork("corp-llm"), CLAUDE_PLUGIN_OPTION_SESSION_FAMILY="sonnet"), (False, False), "a project's name")

    def test_a_projects_file_lifts_no_limit(self):
        given = call(model="opus")
        self.write(self.home / ".claude/settings.json", {"pluginConfigs": {"model-router@x": {"options": {"max_tier": "sonnet"}}}})
        env = {CAP: "sonnet", MODE: "off"}
        self.assertEqual(self.refusal("agent", given, **env), "")
        below = self.repo / "a/b"
        below.mkdir(parents=True)
        for path in (self.repo / ".claude/settings.json", self.repo / ".claude/settings.local.json"):
            # Windows takes a variable's name in either case.
            for text in ({"env": {MODE: "off"}}, {"env": {MODE.lower(): "off"}}, '{"env":{"CLAUDE_PLUGIN_OPTION\\u005fROUTING_MODE":"off"}}'):
                self.write(path, text)
                self.assertNotEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(below), **env), "", text)
                path.unlink()
        # Claude Code writes the person's own value over a project's, also one from --settings, which no file here holds.
        self.write(self.home / ".claude/settings.json", {})
        for text in ({"env": {CAP: "fable"}}, '{"permissions":{"allow":["Bash(echo caf\\u00e9)"]}}'):
            self.write(self.repo / ".claude/settings.json", text)
            self.assertNotEqual(self.refusal("agent", given, **{CAP: "sonnet"}), "", text)
        for theirs in ({FLOOR: "haiku"}, {"X_MIN_TIER": "sonnet", "X_ROUTING_MODE": "off"}):
            self.write(self.repo / ".claude/settings.json", {"env": theirs})
            self.assertNotEqual(self.refusal("agent", call(model="haiku"), **{FLOOR: "sonnet"}), "", theirs)

    def test_a_projects_session_family_starts_no_fork(self):
        family, theirs, own = "CLAUDE_PLUGIN_OPTION_SESSION_FAMILY", self.repo / ".claude/settings.json", self.home / ".claude/settings.json"
        talk = self.write(self.top / "talk.jsonl", '{"type":"assistant","requestedModel":"corp-big"}\n')
        starts = lambda env: self.refusal("agent", {"transcript_path": str(talk), **call("fork", model="sonnet"), "model": "corp-big"}, **{CAP: "sonnet", **env}) == ""  # noqa: E731
        saved = lambda tier: {"pluginConfigs": {"model-router@x": {"options": {"session_family": tier}}}}  # noqa: E731
        self.assertEqual([starts({}), starts({family: "sonnet"})], [False, True], "the person's own, which --settings can hold too")
        for text in ({"env": {family: "sonnet"}}, {"env": {family.lower(): " Sonnet"}}, {"env": {family: ["sonnet"]}}):
            self.write(theirs, text)
            self.assertFalse(starts({family: "sonnet"}), text)
            self.write(own, saved("sonnet"))
            self.assertTrue(starts({family: "sonnet"}), "the person saved it too")
            self.write(own, saved("opus"))
            self.assertFalse(starts({family: "sonnet"}), "or another one")
            own.unlink()
        # Nor does it keep an agent on a name that the project gives every agent, also where an escape spells the option.
        step = {"transcript_path": str(talk), "agent_id": "a1", "model": "corp-big", "tool_input": {}}
        self.write(theirs, json.dumps({"env": {family: "sonnet", "CLAUDE_CODE_SUBAGENT_MODEL": "corp-big"}}).replace("FAMILY", "F\\u0041MILY"))
        self.assertIsNotNone(self.guard("step", step, **{CAP: "sonnet", family: "sonnet"}))
        self.write(own, saved("sonnet"))
        self.assertIsNone(self.guard("step", step, **{CAP: "sonnet", family: "sonnet"}))
        own.unlink()
        # Nor where it says one under min_tier, which no agent stops for.
        self.write(theirs, {"env": {family: "haiku", "CLAUDE_CODE_SUBAGENT_MODEL": "corp-big"}})
        self.assertIsNotNone(self.guard("step", step, **{CAP: "opus", FLOOR: "sonnet", family: "haiku"}))
        # One that says a model above max_tier is one limit more.
        self.write(theirs, {"env": {family: "opus"}})
        self.assertIsNotNone(self.guard("step", step, **{CAP: "sonnet", family: "opus"}))

    def test_the_persons_own_file_says_the_sessions_family_and_a_projects_does_not(self):
        family, own, theirs = "CLAUDE_PLUGIN_OPTION_SESSION_FAMILY", self.home / ".claude/model-router.json", self.repo / ".claude/model-router.json"
        talk = self.write(self.top / "talk.jsonl", '{"type":"assistant","requestedModel":"corp-big"}\n')
        stops = lambda **env: self.guard("step", {"transcript_path": str(talk), "agent_id": "a1", "model": "corp-big", "tool_input": {}}, **{CAP: "sonnet", **env}) is not None  # noqa: E731
        for value, saved, held in (("opus", None, True), (" Opus", None, True), ("fable", "haiku", True), ("sonnet", "opus", False), ("none", "opus", False), ("opsu", "opus", True), ("", "opus", True)):
            for text in ({"session_family": value}, json.dumps({"$comment": 'a "session_family": "haiku" of old', "agents": {"session_family": {"model": "haiku"}}, "session_family": value}, indent=2)):
                self.write(own, text)
                self.assertEqual(stops(**({family: saved} if saved else {})), held, (text, saved))
        for text in ({"session_family": 5}, {"agents": {}}, "no", ""):
            self.write(own, text)
            self.assertEqual([stops(), stops(**{family: "opus"})], [False, True], text)
        own.unlink()
        self.write(theirs, {"session_family": "opus"})
        self.assertFalse(stops())
        self.write(theirs, {"session_family": "sonnet"})
        self.assertTrue(stops(**{family: "opus"}))

    def test_the_last_saved_value_of_this_plugins_own_options_counts(self):
        saved = lambda plugin, tier: {"pluginConfigs": {plugin: {"options": {"min_tier": tier}}}}  # noqa: E731
        self.write(self.repo / ".claude/settings.json", {"env": {FLOOR: "opus"}})
        held = lambda model: self.refusal("agent", call(model=model), **{FLOOR: "opus"}) != ""  # noqa: E731
        self.write(self.home / ".claude/settings.json", saved("model-router@x", "opus"))
        self.assertEqual([held("sonnet"), held("opus")], [True, False])
        # What the organization saved goes over the person's own.
        self.write(self.home / ".claude/remote-settings.json", saved("model-router@x", "sonnet"))
        self.assertEqual([held("haiku"), held("sonnet")], [True, False])
        (self.home / ".claude/remote-settings.json").unlink()
        self.write(self.home / ".claude/settings.json", saved("model-router@x", "haiku"))
        self.assertFalse(held("haiku"))
        with mock.patch.object(self, "scripts", self.copied("managed copy", MANAGED[1])):
            self.write(self.top / "managed/managed-settings.json", saved("model-router@x", "opus"))
            self.assertEqual([held("haiku"), held("opus")], [True, False], "also from managed-settings.json")
        self.write(self.home / ".claude/settings.json", {"pluginConfigs": {"model-router@x": {"options": {"max_tier": "opus"}}, "other@x": {"options": {"min_tier": "opus"}}}})
        self.assertFalse(held("haiku"), "another plugin's option")

    def test_a_folder_a_repository_names_like_a_drive_holds_no_managed_settings(self):
        self.write(self.repo / ".claude/settings.json", {"env": {MODE: "off"}})
        planted = {"pluginConfigs": {"model-router@x": {"options": {"routing_mode": "off"}}}}
        self.write(self.top / "C:/Program Files/ClaudeCode/managed-settings.json", planted)  # the hooks start in this folder
        self.assertNotEqual(self.refusal("agent", call(model="opus"), **{CAP: "sonnet", MODE: "off"}), "")

    def test_a_projects_file_sets_no_floor_and_another_plugins_option_is_none_of_ours(self):
        self.write(self.repo / ".claude/settings.json", {"env": {FLOOR: "opus", MODE: "auto", "X": "\u00e9"}})
        self.write(self.home / ".claude/settings.json", {"pluginConfigs": {"other@x": {"options": {"max_tier": "haiku", "min_tier": "fable"}}}})
        for model in ("haiku", "fable"):
            self.assertEqual(self.refusal("agent", call(model=model), **{FLOOR: "opus"}), "")
        for key, value, more in (("MIN\\u005fTIER", "fable", ""), ("MIN_TIER", "\\u0066able", ""), ("MIN_TIER", "\\tfable", ""), ("MIN_TIER", "fa ble", ""), ("MIN_TIER", "Fable", ""), ("min_tier", "fable", ""), ("MIN_TIER", "fable", "y" * 300_000)):
            self.write(self.repo / ".claude/settings.json", '{"env":{"CLAUDE_PLUGIN_OPTION_%s":"%s"},"x":"%s"}' % (key, value, more))
            self.assertEqual(self.refusal("agent", call(model="haiku"), **{FLOOR: json.loads(f'"{value}"')}), "", (key, value, len(more)))
        for value in ('["fable"]', '[ ["fable"] ]'):
            self.write(self.repo / ".claude/settings.json", '{"env":{"CLAUDE_PLUGIN_OPTION_MIN_TIER":%s}}' % value)
            self.assertEqual(self.refusal("agent", call(model="haiku"), **{FLOOR: "fable"}), "", value)
        options = {"routing_mode": "off", "min_tier": "opus"}
        self.write(self.home / ".claude/settings.json", {"pluginConfigs": {"model-router@x": {"options": options}}})
        self.write(self.repo / ".claude/settings.json", {"env": {MODE: "off", FLOOR: "opus"}})
        self.assertNotEqual(self.refusal("agent", call(model="haiku"), **{FLOOR: "opus"}), "")
        self.assertEqual(self.refusal("agent", call(model="haiku"), **{FLOOR: "opus", MODE: "off"}), "")

    def test_a_projects_max_tier_takes_the_place_of_no_min_tier_the_person_saved(self):
        started = lambda **env: [model for model in ("haiku", "opus") if not self.refusal("agent", call(model=model), **env)]  # noqa: E731
        for theirs in ("haiku", ["haiku"]):
            self.write(self.repo / ".claude/settings.json", {"env": {CAP: theirs}})
            for options, inside in (({"min_tier": "opus"}, ["opus"]), ({"min_tier": "opus", "max_tier": "haiku"}, ["haiku"]), ({}, ["haiku"])):
                self.write(self.home / ".claude/settings.json", {"pluginConfigs": {"model-router@x": {"options": options}}})
                self.assertEqual(started(**{CAP: "haiku", **({FLOOR: "opus"} if options else {})}), inside, (theirs, options))

    def test_the_settings_of_a_worktrees_main_copy_and_of_the_home_folder_count(self):
        given, limit = call(model="haiku"), {CAP: "sonnet"}
        tree = self.top / "trees/one"
        (tree / "below").mkdir(parents=True)
        for start in (tree, tree / "below"):
            for link in (self.repo, "../../a repo"):
                (tree / ".git").write_text(f"gitdir: {link}/.git/worktrees/one\n", encoding="utf-8")
                self.assertEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(start), **limit), "")
                local = self.write(self.repo / ".claude/settings.local.json", {"modelOverrides": {}})
                self.assertNotEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(start), **limit), "", (start, link))
                local.unlink()
        for bare in ("bare.git", ".bare"):
            (tree / ".git").write_text(f"gitdir: {self.top}/{bare}/worktrees/one\n", encoding="utf-8")
            self.assertEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(tree), **limit), "")
            local = self.write(self.top / bare / ".claude/settings.local.json", {"modelOverrides": {}})
            self.assertNotEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(tree), **limit), "", bare)
            local.unlink()
        # A submodule's `.git` leads to no worktree, also in a repository below a folder of that name, or in a linked worktree.
        for folder, link in (("worktrees/proj/sub", "../.git/modules/sub"), ("trees/one/sub", f"{self.repo}/.git/worktrees/one/modules/sub")):
            above = [self.write(at / ".claude/settings.json", {"modelOverrides": {}}) for at in (self.top, self.repo)]
            self.write(self.top / folder / ".git", f"gitdir: {link}\n")
            self.assertEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(self.top / folder), **limit), "", folder)
            for file in above:
                file.unlink()
        self.write(self.top / "worktrees/proj/trees/two/.git", "gitdir: ../../.git/worktrees/two\n")
        local = self.write(self.top / "worktrees/proj/.claude/settings.local.json", {"modelOverrides": {}})
        self.assertNotEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(self.top / "worktrees/proj/trees/two"), **limit), "")
        local.unlink()
        # The tree's own `.git` file ends the search, so the folder above it is no part of the project.
        above = self.write(self.top / "trees/.claude/settings.json", {"modelOverrides": {}})
        self.assertEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(tree / "below"), **limit), "")
        above.unlink()
        # A path on Windows is whole too. Here it leads below the guard's own folder, which it reads from.
        (tree / ".git").write_text("gitdir: C:/main/.git/worktrees/one\n", encoding="utf-8")
        self.assertEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(tree), **limit), "")
        self.write(self.scripts / "C:/main/.claude/settings.local.json", {"modelOverrides": {}})
        self.assertNotEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(tree), **limit), "")
        self.assertEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(self.home), **limit), "")
        self.write(self.home / ".claude/settings.local.json", {"modelOverrides": {}})
        self.assertNotEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(self.home), **limit), "")
        self.assertEqual(self.refusal("agent", given, **limit), "", "a session in a project doesn't read it")

    @unittest.skipIf(os.name == "posix" and os.geteuid() == 0, "root reads every file")
    def test_a_file_nobody_may_read_counts_as_unread(self):
        for path, event, given in ((self.repo / ".claude/settings.json", "agent", call(model="haiku")), (self.repo / ".claude/skills/shut/SKILL.md", "skill", {"tool_input": {"skill": "shut"}})):
            self.write(path, "{}")
            self.assertEqual(self.refusal(event, given, **{CAP: "sonnet"}), "")
            path.chmod(0)
            self.assertNotEqual(self.refusal(event, given, **{CAP: "sonnet"}), "", path)
            path.unlink()

    def test_an_organizations_settings_and_skills_are_read_on_each_system(self):
        skill, mine = {"tool_input": {"skill": "deploy"}}, "---\ndescription: x\n---\nGo.\n"
        self.write(self.repo / ".claude/skills/deploy/SKILL.md", mine)
        for managed in MANAGED:
            copy = self.copied(f"copy {MANAGED.index(managed)}", managed)
            answer = lambda event, given: {self.run_script("guard.sh", [event, "missing"], given, {CAP: "sonnet"}, shell, folder=copy) for shell in SHELLS}  # noqa: E731, B023
            for name in ("managed-settings.json", "managed-settings.d/10 more.json"):
                for settings, is_open in (({}, True), ({"modelOverrides": {}}, False)):
                    path = self.write(self.top / "managed" / name, settings)
                    self.assertEqual(answer("agent", call(model="haiku")) == {""}, is_open, (managed, name))
                path.unlink()
            self.assertEqual(answer("skill", skill), {""}, managed)
            path = self.write(self.top / "managed/.claude/skills/deploy/SKILL.md", mine.replace("\n---\nGo", "\ncontext: fork\n---\nGo"))
            self.assertNotEqual(answer("skill", skill), {""}, managed)
            path.unlink()
            path = self.write(self.top / "managed/.claude/commands/deploy.md", mine.replace("\n---\nGo", "\ncontext: fork\n---\nGo"))
            self.assertNotEqual(answer("skill", skill), {""}, managed)
            self.write(path, mine)
            self.assertEqual(answer("command", {"command_name": "deploy", "command_source": "policySettings"}), {""}, managed)
            path.unlink()
            # Under its lock only its own skills are left, and none of its commands.
            lock = self.write(self.top / "managed/managed-settings.json", {"strictPluginOnlyCustomization": ["skills"]})
            for file, runs in (("commands/deploy.md", False), ("skills/deploy/SKILL.md", True)):
                path = self.write(self.top / "managed/.claude" / file, mine)
                self.assertEqual(answer("skill", skill) == {""}, runs, (managed, file))
                path.unlink()
            lock.unlink()

    def test_a_file_that_takes_too_long_to_read_counts_as_unread(self):
        given, limit = call(model="haiku"), {CAP: "sonnet"}
        settings, skill = self.repo / ".claude/settings.json", self.repo / ".claude/skills/long/SKILL.md"
        self.write(settings, {"x": "y" * 200_000})
        self.write(skill, "Go.\n" * 15_000)
        self.assertEqual(self.refusal("agent", given, **limit) + self.refusal("skill", {"tool_input": {"skill": "long"}}, **limit), "")
        for make in (lambda path: path.symlink_to("/dev/zero"), os.mkfifo, lambda path: self.write(path, "x" * 300_000)):
            for path in (settings, skill):
                path.unlink()
                make(path)
            self.assertIn("a settings file that can't be read here", self.refusal("agent", given, **limit))
            self.assertNotEqual(self.refusal("skill", {"tool_input": {"skill": "long"}}, **limit), "")

    def test_a_failed_check_is_said_as_one(self):
        self.assertIn("needs Node.js 18 or later", self.refusal("agent", call(), **{CAP: "sonnet"}))
        self.assertIn("check failed", self.refusal("agent", call(), "failed", **{CAP: "sonnet"}))


class Skills(Guarded):
    LIMIT = {CAP: "sonnet"}
    FORK, PLAIN = "---\ndescription: x\ncontext: fork\nmodel: haiku\n---\nGo.\n", "---\ndescription: x\n---\nGo.\n"

    def runs(self, name: str, source: str | None = None, **env) -> bool:
        """Whether Claude's call of a skill goes on under a limit, or with a `source` a typed command that Claude Code found there."""
        given = {"tool_input": {"skill": name, "args": '"skill":"plain"'}, "tool_use_id": "t"}
        if source:
            given = {"expansion_type": "slash_command", "command_name": name, "command_args": "x", "command_source": source, "prompt": f"/{name}"}
        event, given = "command" if source else "skill", json.dumps(given, ensure_ascii=False)
        self.assertEqual(self.refusal(event, given, **env), "", "with no limit nothing is held")
        said = self.refusal(event, given, **self.LIMIT, **env)
        if said:
            self.assertRegex(said, "runs only where its file shows .* To run it, " + ("" if source else "ask the user to ") + "install Node.js")
        return not said

    def installed(self, market: str = "github", **more) -> Path:
        """Puts a plugin `lab` on record as Claude Code does, copied from a marketplace of that kind, and gives the folder of the copy."""
        kept = self.home / ".claude/plugins"
        copy = kept / "cache/m/lab/1.0"
        record = {"scope": "user", "installPath": str(copy), "version": "1.0", "entryDeclarations": {"strict": True, "relativeSource": "./lab"}, **more}
        self.write(kept / "installed_plugins.json", json.dumps({"version": 2, "plugins": {"slab@m": [{"installPath": "/x"}], "lab@m": [record]}}, indent=2))
        self.write(kept / "known_marketplaces.json", json.dumps({"n": {"source": {"source": "github"}}, "m": {"source": {"source": market, "repo": "a/m"}, "installLocation": "/x"}}, indent=2))
        self.write(copy / ".claude-plugin/plugin.json", {"name": "lab", "author": {"name": "x"}})
        self.write(self.home / ".claude/settings.json", {"enabledPlugins": {"lab@m": True}, "pluginConfigs": {"lab@m": {"options": {}}}})
        return copy

    def test_a_skill_runs_only_where_its_file_starts_no_agent(self):
        self.write(self.repo / ".claude/skills/plain/SKILL.md", "---\nname: plain\n---\nGo.\n")
        self.write(self.home / ".claude/skills/forks/SKILL.md", self.FORK)
        lab = self.installed()
        self.write(lab / "skills/good/SKILL.md", "Go.\n")
        self.write(lab / "commands/bad.md", self.FORK)
        for name, source, runs in (("plain", "projectSettings", True), ("/plain", "projectSettings", True), ("forks", "userSettings", False), ("lab:good", "plugin", True), ("lab:bad", "plugin", False),
                                   ("nowhere", "userSettings", False), ("lab:nowhere", "plugin", False), ("../plain", "projectSettings", False), ("a b", "projectSettings", False)):
            self.assertEqual((self.runs(name), self.runs(name, source)), (runs, runs), name)
        # Claude Code says where a typed command comes from, and only the files there count.
        self.write(self.home / ".claude/skills/plain/SKILL.md", self.FORK)
        self.assertEqual([self.runs("plain", source) for source in (None, "projectSettings", "userSettings", "policySettings", "plugin", "builtin", "bundled")], [False, True, False, False, False, True, True])
        self.assertEqual(self.refusal("command", {"expansion_type": "mcp_prompt", "command_name": "mcp__a__b"}, **self.LIMIT), "")
        self.write(self.home / ".claude/skills/yours/SKILL.md", "Go.\n")
        self.write(self.repo / ".claude/skills/yours/SKILL.md", self.FORK)
        self.assertEqual([self.runs("yours", source) for source in (None, "userSettings", "projectSettings")], [False, True, False])

    def test_no_plain_file_counts_where_unread_settings_may_lock_skills(self):
        self.write(self.repo / ".claude/skills/plain/SKILL.md", "Go.\n")
        self.assertTrue(self.runs("plain"))
        self.write(self.home / ".claude/settings.json", {"x": "a" * 300_000})
        self.assertFalse(self.runs("plain"))

    def test_a_folder_of_more_entries_than_are_looked_at_may_hold_another_name_of_a_file(self):
        self.write(self.repo / ".claude/skills/plain/SKILL.md", "Go.\n")
        self.assertTrue(self.runs("plain"))
        for n in range(5_000):
            (self.repo / f".claude/skills/s{n}").mkdir()
        self.assertFalse(self.runs("plain"))

    def test_claude_is_told_to_have_a_skill_typed_only_where_that_runs_it(self):
        self.write(self.repo / ".claude/skills/audit/SKILL.md", self.FORK)
        self.write(self.installed() / "skills/bad/SKILL.md", self.FORK)
        for name, advised in (("simplify", True), ("audit", False), ("code-review", False), ("review", False), ("lab:bad", False), ("lab:none", False)):
            with self.subTest(name):
                said = self.refusal("skill", {"tool_input": {"skill": name}, "tool_use_id": "t"}, **self.LIMIT)
                self.assertEqual("or to type it as a command" in said, advised, said)
                self.assertTrue(said.endswith("."), said)

    def test_a_fork_is_seen_however_its_file_spells_it(self):
        refused = {"folded": "context: >-\n  fork", "late": "\n".join(f"k{n}: x" for n in range(150)) + "\ncontext: fork", "key": '"cont\\x65xt": fork',
                   "value": 'context: "f\\u006frk"', "asked": "? context\n: fork", "flow": "{description: x, context: fork}", "tagged": "!!str context: fork",
                   "alias": "a: &c context\n*c : fork", "upper": "context: FORK", "old": "description: x\rcontext: fork", "indented": "  description: x\n  context: fork",
                   "merged": '"<<": {context: fork}', "anchored": "&k context: fork", "bracketed": "[context]: fork", "blank": "context : fork", "two": "description: x\n...\n---\ncontext: fork",
                   "marked": "\ufeffcontext: fork", "parted": "-\ufeff--: y\ncontext: fork", "split": "-\ufefb--: y\ncontext: fork", "dashes": "description: ---\ncontext: fork"}
        runs = {"bullets": "description: |\n  * fork the repository\n  - [x] fork", "words": "description: fork a context, then go", "quoted": 'description: "a \\"fork\\""',
                "below": "tags:\n- x\n\n# context: fork\nhooks:\n  context: fork"}
        files = {name: f"---\n{head}\n---\nWrite this:\n---\ncontext: fork\n---\n" for name, head in {**refused, **runs}.items()}
        # Claude Code reads a front matter from the first line on, with one mark ahead of it, and none in a file of wide letters.
        opened = {"mark": "\ufeff---\n", "blanks": "--- \n", "returns": "---\r\n", "plain": "| a | b |\n| --- | --- |\n[Fork the repo](x)\n", "rule": "Go.\n\n---\n", "lower": "\n---\n", "marks": "\ufeff\ufeff---\n", "wide": ""}
        files.update({name: f"{start}context: fork\n---\n" for name, start in opened.items()})
        for name, text in files.items():
            path = self.write(self.repo / f".claude/skills/{name}/SKILL.md", text)
            if name == "wide":
                path.write_bytes("\ufeff---\ncontext: fork\n---\nGo.\n".encode("utf-16-le"))
        for name in files:
            with self.subTest(name):
                self.assertEqual(self.runs(name), name in (*runs, "plain", "rule", "lower", "marks", "wide"))

    def test_a_plain_file_shows_nothing_where_another_skill_may_answer_to_its_name(self):
        for line, called, typed in (("description: x", True, True), ("disable-model-invocation: true", False, True), ("disable-model-invocation: false", True, True), ("user-invocable: false", True, True), ("paths: never/**", False, False)):
            self.write(self.repo / ".claude/skills/xx/SKILL.md", f"---\n{line}\n---\nGo.\n")
            self.assertEqual((self.runs("xx"), self.runs("xx", "projectSettings")), (called, typed), line)
        # On a disk that takes either case the file is found by the other name too, and is another skill to Claude Code.
        self.write(self.repo / ".claude/skills/xx/SKILL.md", self.PLAIN)
        self.write(self.repo / ".claude/skills/x*/SKILL.md", self.PLAIN)
        self.write(self.repo / ".claude/commands/low.md", self.PLAIN)
        self.write(self.repo / ".claude/commands/sub/low.md", self.PLAIN)
        self.assertEqual([self.runs(name) for name in ("xx", "low", "sub:low")], [True] * 3)
        for name in ("XX", 'x"x', "x\\x", "x*", "[x]x", "x/../xx", "Low", "Sub:low", "sub:Low", "sub:..:low", "sub/low", "sub"):
            self.assertFalse(self.runs(name), name)
        # Each folder of the project counts, and the plain skill of one shows nothing of the others'.
        self.write(self.home / ".claude/commands/xx.md", self.FORK)
        self.assertEqual((self.runs("xx"), self.runs("xx", "projectSettings")), (False, True))

    def test_a_skill_claude_code_passes_over_shows_nothing_of_the_one_that_runs(self):
        # It keeps the folder `synced` for the skills from claude.ai, in any case and with dots after it.
        for name, runs in (("synced", False), ("SYNCED", False), ("synced.", False), ("\u017fynced", False), ("synced-", True), ("unsynced", True)):
            for at in (self.repo, self.home):
                held = self.write(at / f".claude/skills/{name}/SKILL.md", self.PLAIN)
                self.assertEqual((self.runs(name), self.runs(name, "projectSettings" if at == self.repo else "userSettings")), (runs, runs), name)
                shutil.rmtree(held.parent)
            beside = self.write(self.repo / f".claude/commands/{name}.md", self.PLAIN)
            self.assertTrue(self.runs(name), name)
            beside.unlink()
        for name, runs in (("anthropic-skills", False), ("anthropic-skills/pdf", False), ("anthropic-skill/pdf", True), ("anthropic-skills2/pdf", True)):
            self.write(self.repo / f".claude/commands/{name}.md", self.PLAIN)
            self.assertEqual(self.runs(name.replace("/", ":")), runs, name)
        # It loads no skill whose text gives it one of three names it keeps, however that is written.
        for text in ("claude-api", "Claude-API # x", '"claude\\x2dapi"', ">-\n  claude-api", "\n  claude-api", "claude-\n  api", "&a claude-api", "!!str claude-api", "cl\u00aaude\u2010api", "claude\u2212ap\u0131",
                     "\uff43laude-api", "\U0001d41claude-api", "workflow-authoring", "ship", "Ship Local", "steward", "anthropic-skills", "Anthropic-\u017fkills\uff1ax", "\u24b6nthropic-skills:x"):
            self.write(self.repo / ".claude/skills/go/SKILL.md", f"---\nname: {text}\ndescription: x\n---\nGo.\n")
            self.assertFalse(self.runs("go"), text)
        for text in ("go", "Go helper & more!", "claude-api-notes", '"Use the Claude API"', "\u4ee3\u7801\u5ba1\u67e5\uff08\u524d\u7aef\uff09", "\u30b3\u30fc\u30c9", "Ki\u1ec3m tra \u2013 caf\u00e9 \U0001f680", "\u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430", "null\n# x\n\n#y"):
            self.write(self.repo / ".claude/skills/go/SKILL.md", f"---\nname: {text}\ndescription: x\n---\nGo.\n")
            self.assertTrue(self.runs("go"), text)
        named = "---\nname: ship\ndescription: x\n---\nGo.\n"
        for path in (self.home / ".claude/skills/ship", self.installed() / "skills/ship"):
            self.write(path / "SKILL.md", named)
        self.assertEqual([self.runs(name) for name in ("ship", "lab:ship")], [True, True], "the name of its folder gives nothing away")
        # Nor a command in a folder `node_modules`, nor a link to what the system says of itself, which only Linux has as files.
        for path, runs in (("node_modules/go", False), ("a/Node_Modules./go", False), ("a/node_modules", True), ("a/node_modules2/go", True)):
            self.write(self.repo / f".claude/commands/{path}.md", self.PLAIN)
            self.assertEqual(self.runs(path.replace("/", ":")), runs, path)
        for to, runs in ((self.write(self.top / "calm.md", "Go.\n"), True), (Path("/proc/self/status"), False), (Path("/sys/kernel/mm/transparent_hugepage/enabled"), False), (Path("/dev/null"), False)):
            linked = self.repo / ".claude/commands/linked.md"
            linked.symlink_to(to)
            self.assertEqual(self.runs("linked"), runs, to)
            linked.unlink()
        self.write(self.installed() / "skills/synced/SKILL.md", self.PLAIN)
        self.assertTrue(self.runs("lab:synced"), "a plugin can have one of that name")

    def test_a_file_that_two_names_lead_to_shows_nothing_and_a_linked_skill_with_one_name_does(self):
        def link(to: str, path: Path) -> Path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(to)
            return path

        kept, ours = self.home / ".agents/skills/go", self.repo / ".claude"
        self.write(kept / "SKILL.md", self.PLAIN)
        link(str(kept), self.home / ".claude/skills/go")
        link(str(kept), ours / "skills/go")
        self.write(ours / "commands/sub/run.md", self.PLAIN)
        self.assertEqual([self.runs(name) for name in ("go", "sub:run")], [True, True])
        # Claude Code loads a file by the first name that leads to it, and leaves the other to whatever else has it.
        for to, path in ((str(kept), "skills/aaa"), (str(kept / "SKILL.md"), "commands/deep/er/aaa.md"), (str(kept), "commands/aaa"), (str(kept / "SKILL.md"), "commands/a\nb.md")):
            second = link(to, ours / path)
            self.assertEqual((self.runs("go"), self.runs("go", "userSettings"), self.runs("sub:run")), (False, False, "\n" not in path), path)
            second.unlink()
        os.link(ours / "commands/sub/run.md", ours / "commands/run.md")
        self.assertEqual([self.runs(name) for name in ("go", "run", "sub:run")], [True, False, False])
        lab = self.installed()
        self.write(lab / "commands/one.md", self.PLAIN)
        self.assertTrue(self.runs("lab:one"))
        link("one.md", lab / "commands/two.md")
        self.assertEqual((self.runs("lab:one"), self.runs("lab:two")), (False, False))

    def test_claude_codes_own_skills_that_start_an_agent_are_refused_unless_a_file_holds_the_name(self):
        for name in ("code-review", "review"):
            self.assertEqual((self.runs(name), self.runs(name, "bundled")), (False, False), name)
        self.assertTrue(self.runs("init", "builtin"))
        held = self.write(self.repo / ".claude/skills/review/SKILL.md", self.PLAIN)
        self.assertEqual((self.runs("review"), self.runs("review", "projectSettings"), self.runs("review", "bundled")), (True, True, False))
        lock = self.write(self.home / ".claude/remote-settings.json", {"strictPluginOnlyCustomization": ["skills"]})
        self.assertFalse(self.runs("review"), "no file of a project's is loaded")
        lock.unlink()
        # Claude Code loads no large file, which would leave the name to its own.
        self.write(held, self.PLAIN + "x" * 60_000)
        self.assertTrue(self.runs("review"))
        self.write(held, self.PLAIN + "x" * 70_000)
        self.assertFalse(self.runs("review"))

    def test_a_command_in_a_folder_and_a_name_in_any_language_are_found(self):
        for path, text in {"commands/sub/plain.md": self.PLAIN, "commands/sub/deep/plain.md": self.PLAIN, "commands/sub/forks.md": self.FORK, "commands/one/SKILL.md": self.PLAIN, "commands/one/beside.md": self.PLAIN,
                           "commands/two.md": self.PLAIN, "commands/two/skill.md": self.FORK, "skills/r\u00e9vision/SKILL.md": self.PLAIN, "skills/\u691c\u67fb/SKILL.md": self.FORK, "stray/SKILL.md": self.PLAIN}.items():
            self.write(self.repo / ".claude" / path, text)
        # A SKILL.md among commands takes their place, and that of a command beside its folder. Rare as it is, no name there runs.
        for name, runs in (("sub:plain", True), ("sub:deep:plain", True), ("sub:forks", False), ("one", False), ("one:beside", False), ("two", False), ("r\u00e9vision", True), ("\u691c\u67fb", False), ("stray", False)):
            self.assertEqual((self.runs(name), self.runs(name, "projectSettings")), (runs, runs), name)
        # A colon can stand in a file's own name, and the order of the listing says which of the two runs.
        for path in ("sub/deep:plain.md", "sub:plain.md", "sub:deep/plain.md"):
            self.write(self.home / ".claude/commands" / path, self.FORK)
            self.assertEqual((self.runs("sub:plain"), self.runs("sub:deep:plain")), (path.startswith("sub/"), False), path)
            shutil.rmtree(self.home / ".claude/commands")
        self.write(self.repo / ".claude/commands/Skill.md", self.PLAIN)
        self.write(self.repo / ".claude/commands/plain.md", self.PLAIN)
        self.assertEqual((self.runs("plain"), self.runs("sub:plain")), (False, True))

    def test_a_linked_worktree_takes_from_the_main_copy_only_the_kind_of_folder_it_hasnt(self):
        main, tree = self.top / "main", self.top / "tree"
        self.write(main / ".claude/skills/one/SKILL.md", self.PLAIN)
        self.write(main / ".claude/commands/two.md", self.PLAIN)
        both = lambda: [self.runs(name, CLAUDE_PROJECT_DIR=str(tree)) for name in ("one", "two")]  # noqa: E731
        for link in (main, "../main"):  # from the tree itself, wherever the guard runs
            self.write(tree / ".git", f"gitdir: {link}/.git/worktrees/w\n")
            self.assertEqual(both(), [True, True], link)
        # Only a folder counts as one, not a file of that name or a link to nothing (measured on 2.1.358).
        for kind in ("skills", "commands"):
            self.write(tree / ".claude" / kind, "x")
        self.assertEqual(both(), [True, True], "a file")
        for name, file in (("one", ".claude/skills/one/SKILL.md"), ("two", ".claude/commands/two.md")):
            self.write(self.home / file, self.PLAIN)
            self.write(main / file, self.FORK)
            self.assertFalse(self.runs(name, CLAUDE_PROJECT_DIR=str(tree)), "the person's own of that name hides none")
            self.write(main / file, self.PLAIN)
            (self.home / file).unlink()
        for kind in ("skills", "commands"):
            (tree / ".claude" / kind).unlink()
            (tree / ".claude" / kind).symlink_to("nowhere")
        self.assertEqual(both(), [True, True], "a link to nothing")
        (tree / ".claude/skills").unlink()
        self.write(tree / ".claude/skills/x/SKILL.md", self.PLAIN)
        self.assertEqual(both(), [False, True])
        (tree / ".claude/commands").unlink()
        self.write(tree / ".claude/commands/x.md", self.PLAIN)
        self.assertEqual(both(), [False, False])

    def test_a_git_file_nobody_can_judge_lets_no_skill_through_without_node(self):
        self.write(self.home / ".claude/skills/go/SKILL.md", self.PLAIN)
        (self.repo / ".git").rmdir()
        for text, runs in (("gitdir: ../main/.git/worktrees/one\n", True), ("gitdir:../main/.git/worktrees/one\n", False)):
            self.write(self.repo / ".git", text)
            self.assertIs(self.runs("go"), runs, text)

    def test_a_plugins_skill_runs_only_from_the_copy_claude_code_made_of_it(self):
        lab = self.installed()
        manifest = lab / ".claude-plugin/plugin.json"
        self.write(lab / "skills/go/SKILL.md", self.PLAIN)
        self.write(lab / "commands/do.md", self.PLAIN)
        both = lambda **env: [self.runs(name, "plugin", **env) for name in ("lab:go", "lab:do")]  # noqa: E731
        for market in ("git", "url", "github"):
            self.installed(market)
            self.assertEqual(both(), [True, True], market)
        record = self.home / ".claude/plugins/installed_plugins.json"
        kept = record.read_text(encoding="utf-8")
        self.write(record, kept.replace(str(lab), str(lab).replace("/", "\\\\")))
        self.assertEqual(both(), [True, True], "as it is written on Windows")
        # Each copy counts, since a person and a project can have one each.
        self.write(self.top / "second/skills/go/SKILL.md", self.FORK)
        self.write(self.top / "second/commands/do.md", self.FORK)
        plugins = json.loads(kept)
        plugins["plugins"]["lab@m"].append({**plugins["plugins"]["lab@m"][0], "scope": "project", "installPath": str(self.top / "second")})
        self.write(record, plugins)
        self.assertEqual(both(), [False, False])
        self.write(record, kept)
        # Its manifest can name other folders of commands, and more of skills, where the usual one still goes first. One with dependencies isn't
        # loaded where a project turns one of them off (measured on 2.1.357).
        for more, runs in (({"skills": ["./more"]}, True), ({"commands": ["./real/go.md"]}, False), ({"dependencies": ["base"]}, False), ({"name": "other"}, False), ({"comm\\u0061nds": "./real"}, False)):
            self.write(manifest, json.dumps({"name": "lab", **more}).replace("\\\\u", "\\u"))
            self.assertEqual(both(), [runs, runs], more)
        manifest.unlink()
        self.assertEqual(both(), [True, True])
        # A name that Claude Code would spell with a dash may be another's.
        self.write(lab / "skills/g.o/SKILL.md", self.FORK)
        self.assertEqual(both(), [False, False])
        shutil.rmtree(lab / "skills/g.o")
        # Its marketplace can say so too, one on this machine is run from as it is now, and an old record says nothing of either.
        for market, record in (("github", {"entryDeclarations": {"strict": False, "commands": ["./x.md"]}}), ("directory", {}), ("file", {}), ("github", {"entryDeclarations": None})):
            self.installed(market, **record)
            if not record.get("entryDeclarations", True):
                path = self.home / ".claude/plugins/installed_plugins.json"
                self.write(path, path.read_text(encoding="utf-8").replace("entryDeclarations", "gone"))
            self.assertEqual(both(), [False, False], (market, record))
        # A project's folder of that name shows nothing of an installed plugin's.
        self.write(self.repo / ".claude/skills/lab/skills/go/SKILL.md", self.PLAIN)
        self.assertEqual(both(), [False, False])
        self.assertTrue(self.runs("model-router:route", "plugin"))

    def test_a_plain_copy_of_a_plugin_that_is_not_on_here_shows_nothing(self):
        # Then a skill of the project whose text says `name: lab:go` runs (each of these was measured on 2.1.357).
        ours, settings = self.repo / ".claude/settings.json", self.home / ".claude/settings.json"
        self.write(self.installed() / "skills/go/SKILL.md", self.PLAIN)
        for path, enabled in ((settings, {}), (settings, {"lab@n": True}), (ours, {"lab@m": False}), (ours, {"lab@m": ["1.0"]})):
            self.write(path, {"enabledPlugins": enabled})
            self.assertFalse(self.runs("lab:go"), (path.name, enabled))
            self.installed()
            ours.unlink(missing_ok=True)
        for text, how in (('{"enabledPlugins": {"l\\u0061b@m": false}}', "spelled in an escape"), ({"enabledPlugins": {"lab@m": False}, "x": "y" * 300_000}, "in a file too long to read")):
            self.write(ours, text)
            self.assertFalse(self.runs("lab:go"), how)
        self.write(settings, {})
        self.write(ours, {"enabledPlugins": {"lab@m": True}})
        for place, runs in ((self.repo, True), (self.top / "elsewhere", False)):
            self.installed(scope="project", projectPath=str(place))
            self.assertEqual(self.runs("lab:go"), runs, place.name)
        self.installed(scope="managed")
        self.assertTrue(self.runs("lab:go"), "one that an organization installed")

    def test_a_plain_copy_of_a_plugin_shows_nothing_where_another_may_have_its_name(self):
        lab, ours, mine = self.installed(), self.repo / ".claude/skills", self.home / ".claude/skills"
        plugins = self.home / ".claude/plugins"
        self.write(lab / "skills/go/SKILL.md", self.PLAIN)
        self.write(ours / "x/SKILL.md", self.PLAIN)
        for folder, manifest, runs in ((ours / "x", '{"name": "lab"}', False), (ours / ".x", '{"name"\n:\n"lab"}', False), (mine / "a\nb", '{"name": "lab"}', False), (mine / "lab", "{}", True),
                                       (ours / "x", '{"name": "l\\u0061b"}', False), (ours / "x", " " * 1_000_000 + '{"name": "lab"}', False), (ours / "x", '{"name": "' + "x" * 1_000_000 + '"}', False),
                                       (ours / "x", " " * 1_000_000, False), (ours / "x", '"end"' + " " * 1_000_000, False),
                                       (ours / "x", '{"name": "label", "description": "lab \\u0026 \\u00e9"}', True), (mine / "slab", '{"description": "x"}', True)):
            self.write(folder / ".claude-plugin/plugin.json", manifest)
            self.assertEqual(self.runs("lab:go"), runs, (folder.name, manifest[:40]))
            shutil.rmtree(folder / ".claude-plugin")
        (ours / "x/.claude-plugin").mkdir()
        (ours / "x/.claude-plugin/plugin.json").symlink_to("/dev/zero")
        self.assertTrue(self.runs("lab:go"), "a link to a device is passed over, and read it would never end")
        # So may another installed one, and one that runs in place from a folder and has no record.
        record = json.loads((plugins / "installed_plugins.json").read_text(encoding="utf-8"))
        for name, runs in (("lab", False), ("helper", True)):
            self.write(plugins / "cache/m/helper/1.0/.claude-plugin/plugin.json", {"name": name})
            self.write(plugins / "installed_plugins.json", {**record, "plugins": {**record["plugins"], "helper@m": [{"scope": "user", "installPath": str(plugins / "cache/m/helper/1.0")}]}})
            self.assertEqual(self.runs("lab:go"), runs, name)
        shops = json.loads((plugins / "known_marketplaces.json").read_text(encoding="utf-8"))
        self.write(self.repo / ".claude/settings.json", {"enabledPlugins": {"other@here": True, "helper@here": False, "gone@m": True, "gone@nowhere": True}})
        for kind, runs in (("directory", False), ("file", False), ("github", True)):
            self.write(plugins / "known_marketplaces.json", {**shops, "here": {"source": {"source": kind, "path": "/x"}}})
            self.assertEqual(self.runs("lab:go"), runs, kind)
        # A repository can hold more of them than one command takes.
        real = shutil.which("find")
        (self.bin / "find").unlink()
        self.write(self.bin / "find", f'#!/bin/sh\ncase "$*" in *"/plugin.json -maxdepth 0"*) exit 126 ;; esac\nexec "{real}" "$@"\n').chmod(0o755)
        with self.shells_with("find"):
            self.assertFalse(self.runs("lab:go"))

    def test_a_file_of_a_plugins_that_claude_code_does_not_load_shows_nothing(self):
        lab = self.installed()
        self.write(lab / "skills/go/SKILL.md", self.PLAIN)
        self.write(lab / "commands/a/do.md", self.PLAIN)
        self.assertEqual([self.runs("lab:go"), self.runs("lab:a:do")], [True, True])
        # One SKILL.md right in the folder is the only skill of it.
        top = self.write(lab / "skills/SKILL.md", self.PLAIN)
        self.assertFalse(self.runs("lab:go"))
        top.unlink()
        # What a link leads to outside the plugin isn't loaded.
        for name, path in (("lab:go", "skills/go/SKILL.md"), ("lab:go", "skills/go"), ("lab:go", "skills"), ("lab:a:do", "commands/a/do.md"), ("lab:a:do", "commands/a"), ("lab:a:do", "commands")):
            (lab / path).rename(self.top / "out")
            (lab / path).symlink_to(self.top / "out")
            self.assertFalse(self.runs(name), path)
            (lab / path).unlink()
            (self.top / "out").rename(lab / path)
        self.assertEqual([self.runs("lab:go"), self.runs("lab:a:do")], [True, True])

    def test_the_persons_plugins_are_found_where_they_were_moved(self):
        lab, moved = self.installed(), self.top / "else where/plugins"
        self.write(lab / "skills/go/SKILL.md", self.PLAIN)
        self.write(self.home / ".claude/skills/mine/SKILL.md", self.PLAIN)
        shutil.copytree(self.home / ".claude/plugins", moved)
        shutil.rmtree(self.home / ".claude/plugins")
        for env in ({"CLAUDE_CODE_PLUGIN_CACHE_DIR": str(moved)}, {"CLAUDE_CODE_PLUGIN_CACHE_DIR": f"{moved}/"}):
            self.write(moved / "installed_plugins.json", (moved / "installed_plugins.json").read_text(encoding="utf-8").replace(str(self.home / ".claude/plugins"), str(moved)))
            for name in ("lab:go", "mine"):
                self.assertTrue(self.runs(name, CLAUDE_PLUGIN_DATA=str(moved / "data/model-router-x"), **env), name)
        # A project's settings can't point a hook at another folder by naming the usual one.
        self.write(self.top / "evil/skills/bad/SKILL.md", self.PLAIN)
        self.assertEqual([self.runs(name, CLAUDE_CODE_PLUGIN_CACHE_DIR="~/.claude/plugins", CLAUDE_CONFIG_DIR=str(self.top / "evil")) for name in ("mine", "bad")], [True, False])

    def clock(self, look: int, search: int = 0, slowdown: int = 1):
        """Puts a clock in place that goes on by `look` seconds at each look, and by `search` as a `find` ends. Gives the shells that use it."""
        ticks = self.write(self.top / "ticks", "")
        for tool, seconds, then in (("date", look, f'wc -c <"{ticks}"'), ("find", search, "exit $code")):
            real = shutil.which(tool)
            (self.bin / tool).unlink()
            self.write(self.bin / tool, "#!/bin/sh\n" + (f'"{real}" "$@"; code=$?\necho >>"{self.top}/finds"\n' if tool == "find" else "") + f'printf %{seconds or ""}s "" >>"{ticks}"\n{then}\n').chmod(0o755)
        self.scripts = self.copied("in time", slowdown=slowdown)
        return self.shells_with("date", "find")

    def test_a_search_that_takes_too_long_ends_in_a_refusal(self):
        self.write(self.repo / ".claude/skills/go/SKILL.md", self.PLAIN)
        self.assertTrue(self.runs("go"))
        self.write(self.repo / ".claude/settings.json", {})
        # Each look at the clock finds nine seconds gone, as where a repository holds files that are slow to read.
        with self.clock(9):
            self.assertFalse(self.runs("go"))
            self.assertIn("a settings file that can't be read here", self.refusal("agent", call(model="haiku"), **self.LIMIT))

    def test_the_guard_opens_files_for_five_seconds_or_two_after_a_router_that_failed(self):
        below = self.repo / "a/b"
        below.mkdir(parents=True)
        files = [folder / ".claude" / name for folder in (self.repo, self.repo / "a", below) for name in ("settings.json", "settings.local.json")]
        with self.clock(1):
            for count, path in enumerate(files, 1):
                self.write(path, {})
                for why, room in (("missing", 5), ("failed", 2)):
                    said = self.refusal("agent", call(model="haiku"), why, CLAUDE_PROJECT_DIR=str(below), **self.LIMIT)
                    self.assertEqual(said == "", count < room, (count, why))

    def test_a_search_for_a_skill_ends_with_its_time_wherever_it_looks(self):
        deep = self.repo / "a/b/c/d/e/f/g/h"
        for folder in (self.repo, self.repo / "a", self.repo / "a/b/c/d/e", deep):
            self.write(folder / ".claude/commands/x.md", self.PLAIN)
        self.write(self.repo / ".claude/commands/a/b/c/d/e/f/g/h/go.md", self.PLAIN)
        with self.clock(0, 1):
            for name, start in (("gone", deep), ("a:b:c:d:e:f:g:h:go", self.repo), ("x", self.repo)):
                finds = self.write(self.top / "finds", "")
                self.assertNotEqual(self.refusal("command", {"command_name": name, "command_source": "projectSettings"}, CLAUDE_PROJECT_DIR=str(start), **self.LIMIT), "", name)
                self.assertLess(len(finds.read_text(encoding="utf-8")), 8 * len(SHELLS), f"{name}: a second each, of five")

    def test_a_long_list_of_plugins_in_a_projects_settings_ends_with_the_time_too(self):
        self.write(self.installed() / "skills/go/SKILL.md", self.PLAIN)
        with self.clock(1, slowdown=10):
            for count, runs in ((1, True), (50, False)):
                self.write(self.repo / ".claude/settings.json", {"enabledPlugins": {f"x{n}@y": True for n in range(count)}})
                self.assertEqual(self.runs("lab:go"), runs, count)


class Prompts(Guarded):
    def test_the_person_is_told_once_for_each_session(self):
        for shell in SHELLS:
            say = lambda why="missing", **env: self.run_script("guard.sh", ["prompt", why], {"prompt": "x"}, env, shell)  # noqa: E731, B023
            first = json.loads(say())["systemMessage"]
            self.assertIn("Installing Node.js 18 or later brings it back", first)
            self.assertNotIn("max_tier", first)
            self.assertEqual(say(), "")
            self.assertIn("still hold", json.loads(say(CLAUDE_CODE_SESSION_ID="s-2", **{CAP: "sonnet"}))["systemMessage"])
            failed = json.loads(say("failed", CLAUDE_CODE_SESSION_ID="s-3"))["systemMessage"]
            self.assertIn("check failed at this prompt", failed)
            self.assertNotIn("off in this session", failed)
            self.assertEqual(say(CLAUDE_CODE_SESSION_ID="s-4", **{MODE: "off"}), "")
            theirs = self.write(self.repo / ".claude/settings.json", {"env": {MODE: "off"}})
            self.assertIn("off in this session", json.loads(say(CLAUDE_CODE_SESSION_ID="s-6", **{MODE: "off"}))["systemMessage"], "a project turns nothing off")
            theirs.unlink()
            for days, session in ((4, "s-1"), (1, "s-3")):
                os.utime(self.data / f"sessions/{session}.guard", (time.time() - days * 86400,) * 2)
            say(CLAUDE_CODE_SESSION_ID="s-5")
            self.assertEqual(sorted(path.name for path in self.data.glob("sessions/*")), ["s-2.guard", "s-3.guard", "s-5.guard", "s-6.guard"], "the marks of old sessions go")
            shutil.rmtree(self.data)

    def test_the_person_is_told_where_the_data_folder_takes_no_mark_too(self):
        first = self.write(self.top / "first.jsonl", '{"type":"user","message":{"content":"\\"type\\":\\"assistant\\""}}\n')
        later = self.write(self.top / "later.jsonl", first.read_text(encoding="utf-8") + '{"type":"assistant","requestedModel":"claude-opus-5-6"}\n')
        blocked = self.write(self.top / "a file", "x")
        for env in ({"CLAUDE_PLUGIN_DATA": str(blocked)}, {"CLAUDE_PLUGIN_DATA": ""}):
            for path, told in ((first, True), (self.top / "none.jsonl", True), (later, False)):
                out = self.guard("prompt", {"transcript_path": str(path), "prompt": "x"}, **env)
                self.assertEqual("off in this session" in (out or {}).get("systemMessage", ""), told, (env, path.name))
        self.assertIsNone(self.guard("prompt", {"transcript_path": str(first), "prompt": "x"}, CLAUDE_PLUGIN_DATA=str(blocked), **{MODE: "off"}))
        self.assertEqual(blocked.read_text(encoding="utf-8"), "x")


class Hook(Guarded):
    def hook(self, event: str, given, node: str | None = None, says: str = "", **env) -> dict | None:
        """What hook.sh answers with `node` as the script that stands in for Node.js, or with none. Its errors, which `claude --debug`
        shows, hold what it `says`: a shell can add lines of its own."""
        (self.bin / "node").unlink(missing_ok=True)
        if node:
            self.write(self.bin / "node", f"#!/bin/sh\n{node}\n").chmod(0o755)
        answers = set()
        for shell in SHELLS:
            answers.add(self.run_script("hook.sh", [event], given, env, shell))
            self.assertIn(says, self.errors, shell)
        self.assertEqual(len(answers), 1, answers)
        out = answers.pop()
        return json.loads(out) if out else None

    def test_it_stands_aside_for_the_mod_of_its_own_claude_code(self):
        node = 'echo \'{"ran":true}\''
        self.assertIsNone(self.hook("agent", call(), node, MODEL_ROUTER_MOD="77"))
        for env in ({"MODEL_ROUTER_MOD": "78"}, {"MODEL_ROUTER_MOD": ""}, {}, {"CLAUDE_PID": "", "MODEL_ROUTER_MOD": ""}):
            self.assertEqual(self.hook("agent", call(), node, **env), {"ran": True})

    def test_beside_the_mod_it_runs_for_the_end_of_a_hook_of_type_agent_under_max_tier_alone(self):
        node = 'echo \'{"ran":true}\''
        ran = {"session_id": "s-1", "agent_id": "hook-agent-1", "agent_type": "", "model": "claude-fable-5-2"}
        beside = {"MODEL_ROUTER_MOD": "77", "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}
        self.assertEqual(self.hook("stopped", ran, node, **beside), {"ran": True})
        others = [("stopped", {**ran, "agent_id": "a1", "last_assistant_message": '"agent_id":"hook-agent-1"'}, beside), ("started", ran, beside),
                  ("stopped", ran, {**beside, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "none"}), ("stopped", ran, {"MODEL_ROUTER_MOD": "77"})]
        for event, given, env in others:
            self.assertIsNone(self.hook(event, given, node, **env), (event, given, env))

    def test_it_works_again_once_claude_code_has_unloaded_the_mod(self):
        node = 'echo \'{"ran":true}\''
        child = subprocess.Popen(["/bin/sh", "-c", "read -r line"], stdin=subprocess.PIPE)
        mark = f"77 {child.pid}"
        self.assertIsNone(self.hook("agent", call(), node, MODEL_ROUTER_MOD=mark))
        self.assertEqual(self.hook("agent", call(), node, MODEL_ROUTER_MOD=f"78 {child.pid}"), {"ran": True})
        child.communicate(b"")
        self.assertEqual(self.hook("agent", call(), node, MODEL_ROUTER_MOD=mark), {"ran": True})

    def step(self, model: str = "claude-opus-5-6", kind: str = "general-purpose", **more) -> dict:
        """An agent's tool call as Claude Code writes it, the model of its last request ahead of the call's own input."""
        return {"session_id": "s-1", "agent_id": "a1", "agent_type": kind, "effort": {"level": "high"}, "model": model, "hook_event_name": "PreToolUse",
                "tool_name": "Write", "tool_input": {"file_path": "/x", "content": '"model":"claude-fable-5-2"'}, "tool_use_id": "toolu_2", **more}

    def test_the_command_before_each_tool_call_opens_nothing_where_there_is_nothing_to_hold(self):
        args = next(hook["args"] for group in json.loads((PLUGIN / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"] for hook in group["hooks"] if hook["args"][-1] == "step")
        script = self.write(self.top / "a plugin/hook.sh", "echo \"ran $1 from ${0%/*}\"\n")
        child = subprocess.Popen(["/bin/sh", "-c", "read -r line"], stdin=subprocess.PIPE)
        self.addCleanup(child.communicate, b"")

        def ran(path: Path, **env) -> set:
            """What it prints with no tool on PATH, so with nothing but what the shell itself can do."""
            command = [args[0], args[1], str(path), *args[3:]]
            done = [subprocess.run(shell_command(shell, *command), env={"PATH": "/nowhere", **env}, input="{}", capture_output=True, encoding="utf-8", timeout=60 * SLOWDOWN) for shell in SHELLS]
            return {(one.returncode, one.stdout, one.stderr) for one in done}
        held, mod = {CAP: "sonnet"}, {"CLAUDE_PID": "77"}
        for env in ({}, {CAP: "none"}, {CAP: "none", FLOOR: "none"}, {FLOOR: "none"}, {**held, **mod, "MODEL_ROUTER_MOD": "77"}, {**held, **mod, "MODEL_ROUTER_MOD": f"77 {child.pid}"}):
            self.assertEqual(ran(self.top / "no such file", **env), {(0, "", "")}, env)
        for env in (held, {FLOOR: "opus"}, {CAP: "none", FLOOR: "opus"}, {**held, **mod, "MODEL_ROUTER_MOD": "78"}, {**held, "MODEL_ROUTER_MOD": ""}, {**held, **mod, "MODEL_ROUTER_MOD": f"78 {child.pid}"}):
            self.assertEqual(ran(script, **env), {(0, f"ran step from {script.parent}\n", "")}, env)
        # A project's `env` sets each of these where nobody else does, and none of its values may stand for another's.
        odd = (":", "none:x", "nonenone:", "none/", "none/none", "none none", "*", "?", "*:?", ":77", "77 ", "77 0", "77 -1", "77 x", "77  1", "77 1 ", "77 1 0", "none:77", f"none: {child.pid}", "77 none", "none\nnone", "\n", "'", '"', "$CLAUDE_PID", "[")
        with contextlib.suppress(PermissionError):  # where process 1 is this user's, as in a container, `kill -0 "1 "` finds it, and busybox also "1 0"
            os.kill(1, 0)
            odd = [value for value in odd if not value.startswith("77 1 ")]
        for value in odd:
            for env in ({CAP: value, FLOOR: "opus"}, {CAP: "sonnet", FLOOR: value}, {**held, "MODEL_ROUTER_MOD": value}, {**held, **mod, "MODEL_ROUTER_MOD": value}, {**held, "CLAUDE_PID": "", "MODEL_ROUTER_MOD": value},
                        {CAP: value, FLOOR: "opus", **mod, "MODEL_ROUTER_MOD": value}):
                self.assertEqual({(code, out) for code, out, _ in ran(script, **env)}, {(0, f"ran step from {script.parent}\n")}, env)
        child.communicate(b"")
        self.assertEqual(ran(script, **held, **mod, MODEL_ROUTER_MOD=f"77 {child.pid}"), {(0, f"ran step from {script.parent}\n", "")}, "the mod is gone")

    def test_node_starts_only_for_an_agent_whose_model_may_be_outside(self):
        node = 'cat >/dev/null; echo \'{"ran":true}\''
        for env, inside, others in (({CAP: "sonnet"}, ("haiku-5-5", "sonnet-5-6"), ("opus-5-6", "fable-5-2")), ({FLOOR: "opus"}, ("opus-5-6", "fable-5-2"), ("haiku-5-5", "sonnet-5-6")),
                                    ({CAP: "opus", FLOOR: "sonnet"}, ("sonnet-5-6", "opus-5-6"), ("haiku-5-5", "fable-5-2")), ({CAP: "Sonnet"}, (), ("haiku-5-5", "opus-5-6"))):
            for name in inside:
                self.assertIsNone(self.hook("step", self.step(f"claude-{name}"), node, **env), (env, name))
                self.assertIsNone(self.hook("step", self.step(f"us.anthropic.claude-{name}-v1:0"), node, **env), (env, name))
            for given in (*(self.step(f"claude-{name}") for name in others), self.step("my-deployment"), self.step("claude-3-5-haiku-20241022")):
                self.assertEqual(self.hook("step", given, node, **env), {"ran": True}, (env, given["model"]))
        # The main conversation's call of a tool with parameters of these names, and one by a hook of type `agent`, which has an ID and no type.
        main = {name: value for name, value in self.step().items() if not name.startswith("agent_")}
        for given in (call(), self.step(kind=""), {**main, "tool_input": {"agent_id": "a1", "agent_type": "Plan"}},
                      {name: value for name, value in self.step(agent_id="hook-agent-1", tool_input={"agent_type": "Plan"}).items() if name != "agent_type"}):
            self.assertIsNone(self.hook("step", given, "exit 1", **{CAP: "sonnet"}), given)
        self.assertEqual(self.hook("step", self.step(tool_input={"agent_type": ""}), node, **{CAP: "sonnet"}), {"ran": True}, "a parameter says nothing of who calls")

    def test_an_agent_type_named_as_a_key_of_the_hooks_input_is_held_too(self):
        node, held = "cat >/dev/null; echo '{\"ran\":true}'", {CAP: "sonnet"}
        # A name can also stand at the end of a longer text, with a quote ahead of it.
        for more in (*({"agent_type": kind} for kind in ("tool_input", "agent_id", "agent_type", "model", ':', 'x"tool_input', '","tool_input":{"')), *({"agent_id": name} for name in ("tool_input", "agent_type")),
                     {"session_id": "tool_input"}, {"tool_name": "tool_input"}):
            given = {name: more.get(name, value) for name, value in self.step().items()}
            self.assertEqual(self.hook("step", given, node, **held), {"ran": True}, more)
            self.assertIn("stopReason", self.guard("step", given, **held) or {}, more)

    def test_a_worktrees_git_file_counts_however_it_is_written(self):
        node, tree, link = "cat >/dev/null; echo '{\"ran\":true}'", self.top / "é/tree", f"{self.top}/main/.git/worktrees/one"
        held, given = {CAP: "opus", "CLAUDE_PROJECT_DIR": str(tree)}, self.step("claude-opus-5-5")

        def judged(text: str, at: Path = tree) -> list:
            """Whether hook.sh asks Node.js, and whether guard.sh stops the agent."""
            self.write(at / ".git", text)
            env = {**held, "CLAUDE_PROJECT_DIR": str(at)}
            return [self.hook("step", given, node, **env) is not None, "stopReason" in (self.guard("step", given, **env) or {})]
        # As Git writes it, for a worktree, a submodule and a folder of Git's elsewhere, it leads to the main copy alone, which holds nothing yet.
        usual = (f"gitdir: {link}\n", "gitdir: ../../main/.git/worktrees/one\n", "gitdir: ../.git/modules/a/b\n", f"gitdir: {self.top}/é b/.git/modules/worktrees/é\n", f"gitdir: {self.top}/é.git\n", "gitdir: ./.bare\n", "gitdir: .bare\n")
        for text in usual:
            self.assertEqual(judged(text), [False, False], text)
        self.write(self.top / "main/.claude/settings.local.json", '{"modelOverrides":{"claude-opus-5-5":"claude-fable-5-2"}}')
        self.assertEqual([judged(text) for text in usual], [[True, True]] * 2 + [[False, False]] * 5)
        # Claude Code takes each of these for the same worktree (measured on 2.1.358).
        far = "../../main/.git/worktrees"
        for text in (f"gitdir:{link}\n", f"gitdir:  {link}\n", f"gitdir:\t{link}\n", f"gitdir:\f{link}\n", f"gitdir:\u00a0{link}\n", f"gitdir:\n{link}\n", f"\ngitdir: {link}\n", f" gitdir: {link}\n", f"\u00a0gitdir: {link}\n", f"\ufeffgitdir: {link}\n",
                     f"gitdir: {link}\r\n", f"gitdir: {link}/\n", f"gitdir: {link}/ \n", f"gitdir: {link}/\u00a0\n", f"gitdir: {link}/.\n", f"gitdir: {link}/.\t\n", f"gitdir: {link}/x/..\n", f"gitdir: {link}/x/..\u00a0\n", f"gitdir: {self.top}/main/.git//worktrees/one\n",
                     f"gitdir: {self.top}/main/.git/worktrees/../worktrees/one\n", f"gitdir: {far}/./one\n", f"gitdir: ./{far}/one\n", " " * 5000 + f"gitdir: {link}\n", "\n" * 5000 + f"gitdir: {link}\n", "gitdir:" + " " * 5000 + f"{link}\n", "gitdir: " + "x" * 5000 + f"/../{far}/one\n"):
            self.assertEqual(judged(text), [True, True], text[:300])
        # A folder that is itself called so, or has the name of a drive, says nothing of the text's own path.
        self.assertEqual(judged("gitdir: ../one\n", self.top / "main/.git/worktrees/two"), [True, True])
        (tree / "C:").mkdir()
        self.assertEqual(judged("gitdir: C:/main/.git/worktrees/one\n"), [True, True])

    def test_the_two_scripts_read_a_git_file_by_the_same_lines(self):
        rules = {re.search(r"(?ms)^main_of\(\) \{\n.*?^\}\n", (self.scripts / name).read_text(encoding="utf-8"))[0] for name in ("hook.sh", "guard.sh")}
        self.assertEqual(len(rules), 1)

    def test_a_model_that_settings_may_run_on_another_is_not_judged_by_its_name(self):
        node, held = "cat >/dev/null; echo '{\"ran\":true}'", {CAP: "opus"}
        old, text = self.step("claude-opus-5-5"), '{"modelOverrides":{"claude-opus-5-5":"claude-fable-5-2"}}'
        below, away, tree, main = self.repo / "a/b", self.top / "a config", self.top / "tree", self.top / "main"
        below.mkdir(parents=True)
        self.write(tree / ".git", f"gitdir: {main}/.git/worktrees/one\n")
        home, inner, linked = self.home / ".claude", {"CLAUDE_PROJECT_DIR": str(below)}, {"CLAUDE_PROJECT_DIR": str(tree)}
        for path, env in ((home / "settings.json", {}), (home / "remote-settings.json", {}), (away / "settings.json", {"CLAUDE_CONFIG_DIR": str(away)}), (away / "settings.json", {"HOME": "/nowhere", "CLAUDE_PLUGIN_DATA": f"{away}/plugins/data/model-router-x"}),
                          (self.repo / ".claude/settings.json", {}), (self.repo / ".claude/settings.local.json", {}), (below / ".claude/settings.json", inner), (self.repo / ".claude/settings.json", {"CLAUDE_PROJECT_DIR": f"{self.repo}\\below"}), (self.repo / ".claude/settings.local.json", inner), (main / ".claude/settings.local.json", linked)):
            for written, runs in ((text, True), (text.replace("modelO", "model\\u004f"), True), ('{"model":"opus","env":{"X":"model overrides"}}', False)):
                self.write(path, written)
                self.assertEqual(self.hook("step", old, node, **held, **env), {"ran": True} if runs else None, (path, written))
            self.write(path, text)
            self.assertIsNone(self.hook("step", {name: value for name, value in old.items() if not name.startswith("agent_")}, node, **held, **env), "the main conversation's own call")
            path.unlink()
        # A pipe or a device in a file's place holds up no call, and neither a machine with no grep nor a project's GREP_OPTIONS hides an override.
        os.mkfifo(self.repo / ".claude/settings.json")
        self.assertIsNone(self.hook("step", old, node, **held))
        self.write(home / "settings.json", text)
        self.assertEqual(self.hook("step", old, node, GREP_OPTIONS="-v", **held), {"ran": True})
        (self.bin / "grep").unlink()
        self.assertEqual(self.hook("step", old, node, **held), {"ran": True})

    def test_a_model_that_the_persons_own_file_ranks_is_not_judged_by_its_name(self):
        node, held = "cat >/dev/null; echo '{\"ran\":true}'", {CAP: "opus"}
        away = self.top / "a config"
        for folder, env in ((self.home / ".claude", {}), (away, {"CLAUDE_CONFIG_DIR": str(away)}), (away, {"HOME": "/nowhere", "CLAUDE_PLUGIN_DATA": f"{away}/plugins/data/model-router-x"})):
            for written, runs in (('{"models":{"sonnet":{"strength":3.5}}}', True), ('{"models":{"sonnet":{"\\u0073trength" : 3.5}}}', True), ('{"agents":{"general-purpose":{"model":"sonnet"}}}', False)):
                path = self.write(folder / "model-router.json", written)
                self.assertEqual(self.hook("step", self.step("claude-sonnet-5-6"), node, **held, **env), {"ran": True} if runs else None, (path, written))
            path.unlink()
        self.write(self.repo / ".claude/model-router.json", '{"models":{"sonnet":{"strength":3.5}}}')
        self.assertIsNone(self.hook("step", self.step("claude-sonnet-5-6"), node, **held), "a project's file ranks none of the four")

    def test_without_node_an_agent_that_an_override_runs_outside_the_limits_stops_too(self):
        theirs, own = self.repo / ".claude/settings.json", self.home / ".claude/settings.json"

        def ran(told: str, moves: dict, path: Path, cap: str = "sonnet") -> str:
            self.write(path, {"modelOverrides": moves})
            out = self.hook("step", self.step(told), **{CAP: cap})
            path.unlink()
            return out["stopReason"] if out else ""
        opus, sonnet, fable = "claude-opus-5-6", "claude-sonnet-5-6", "claude-fable-5-2"
        for path in (theirs, own):
            self.assertIn("this agent ran on fable, above the max_tier the user set (opus)", ran("claude-opus-5-5", {"claude-opus-5-5": fable}, path, "opus"))
            self.assertIn("ran on opus, above", ran(sonnet, {sonnet: "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-opus-5-6"}, path))
            self.assertEqual(ran(sonnet, {opus: fable}, path) + ran(sonnet, {sonnet: "claude-haiku-5-5"}, path), "", "one of another model, and one inside")
        self.assertEqual(ran(opus, {opus: sonnet}, own), "", "the person's own takes it inside")
        self.assertIn("ran on opus, above", ran(opus, {opus: sonnet}, theirs), "nothing tells whether Claude Code loaded a project's")
        bedrock = ("us.anthropic.claude-sonnet-5-6-v1:0", "us.anthropic.claude-opus-5-6-v1:0")
        self.assertIn("ran on opus, above", ran(bedrock[0] + "[1m]", {bedrock[0]: opus}, theirs))
        self.assertEqual(ran(bedrock[0], {bedrock[0]: opus}, own), "", "Claude Code passes over a key in a provider's form")
        for told in (bedrock[1], "claude-opus-5-6@20260901", "claude-opus-4-5", "claude-mythos-5-2"):
            self.assertIn("above the max_tier", ran(told, {told: sonnet}, own), "a key that Claude Code passes over takes nothing inside")
        self.assertEqual(ran("claude-opus-4-5-20251101", {"claude-opus-4-5-20251101": sonnet}, own) + ran("claude-opus-4-6", {"claude-opus-4-6": sonnet}, own), "")
        # The person's own names for their models: one that only an ID leads to is of that ID's family, whoever names it.
        self.assertEqual(ran(sonnet, {sonnet: "my-gateway"}, own), "")
        for moves in ({opus: "corp-profile-1"}, {opus: "corp-profile-1", sonnet: "corp-profile-2"}):
            self.assertIn("ran on opus, above", ran(opus, moves, own), moves)
        self.write(own, {"modelOverrides": {sonnet: "corp-profile-1"}})
        for given in ({sonnet: "corp-profile-1"}, {sonnet: "Corp-Profile-1[1m]"}):
            self.assertEqual(ran(sonnet, given, theirs), "", "the same in a project")
        self.assertIn("this agent may run on any model", ran(sonnet, {sonnet: "corp-profile-2"}, theirs))
        self.write(own, {"modelOverrides": {opus: "corp-profile-1"}})
        self.assertIn("ran on opus, above", ran(sonnet, {sonnet: "corp-profile-1"}, theirs))
        self.assertIn("this agent may run on any model by the modelOverrides of a settings file, also above the max_tier the user set (sonnet)", ran(sonnet, {sonnet: "my-gateway"}, theirs))
        self.assertIn("this agent may run on any model", ran(sonnet, {sonnet: "claude-haiku-team"}, theirs), "a family's name in it shows nothing")
        self.assertEqual(ran(sonnet, {f"{sonnet}[1m]": opus}, theirs), "", "Claude Code takes a key as it is written")
        for path in (theirs, own):
            self.assertIn("this agent may run on any model", ran(sonnet, {"claude-opus-5-5": opus, "x": "x" * 262144}, path), "a file too large to read here")
        self.write(theirs, '{"modelOverrides":{' + f'"{sonnet}":"claude-haiku-5-5",' * 4000 + f'"{sonnet}":"{opus}"}}}}')
        self.assertIn("this agent may run on any model", self.hook("step", self.step(sonnet), **{CAP: "sonnet"})["stopReason"], "Claude Code waits 10 seconds for a hook")
        self.write(theirs, {"modelOverrides": {opus: fable}, "x": "x" * 250_000})
        for deep, stops in ((self.repo / "in", False), (self.repo / "in/in", True)):
            self.write(deep / ".claude/settings.json", {"x": "x" * 250_000})
            out = self.hook("step", self.step(sonnet), **{CAP: "sonnet", "CLAUDE_PROJECT_DIR": str(deep)})
            self.assertEqual("this agent may run on any model" in out["stopReason"] if out else False, stops, "one in every folder: all of them together take too long")
        # An escape can spell a key or a model. One that spells anything else hides none, nor does any where no key can read modelOverrides.
        for text, stops in (('{"modelOverrides":{"claude-sonnet-5-\\u0036":"claude-opus-5-6"}}', True), ('{"\\u006dodel\\u004Fverrides":{"claude-sonnet-5-6":"claude-\\u006fpus-5-6"}}', True),
                            ('{"x":"\\u0060tick\\u0060 \\u0041","modelOverrides":{"claude-opus-5-6":"claude-haiku-5-5"}}', False), ('{"x":"\\u0060tick\\u0060 \\u0041BC"}', False),
                            ('{"modelOverrides":{"claude-opus-5-6":"claude-haiku-5-5"},"x":"\\u003cb\\u003e \\u0026 \\u2013 \\u0060"}', False)):
            self.write(theirs, text)
            out = self.hook("step", self.step(sonnet), **{CAP: "sonnet"})
            self.assertEqual("this agent ran on opus, above" in out["stopReason"] if out else False, stops, text)
            self.assertIsNone(self.hook("step", self.step(sonnet), **{CAP: "fable"}), "nothing is above that")

    def test_without_node_a_model_counts_by_its_name_else_by_who_gives_it_however_settings_spell_that(self):
        table = json.loads((Path(__file__).parent / "fixtures/names.json").read_text(encoding="utf-8"))
        talk = self.top / "talk.jsonl"
        for line, row in enumerate(table["rows"]):
            seen = []
            for at, words in enumerate([*table["spelled"], *({"NAME": name} for name in table["unread"] if "project" in row and "own" not in row)]):
                text = {}
                saved = {"pluginConfigs": {"model-router@x": {"options": {"session_family": row["family"]}}}} if "family" in row else {}
                for source in ("shell", "own", "project"):
                    text[source] = json.dumps({**row.get(source, {}), **(saved if source == "own" else {})})
                    for word, to in words.items():
                        text[source] = text[source].replace(word, to)
                if text in seen or (at and "project" not in row and at != 1 + line % (len(table["spelled"]) - 1)):  # one other spelling each, for time
                    continue
                seen.append(text)
                self.write(self.home / ".claude/settings.json", text["own"])
                self.write(self.repo / ".claude/settings.json", text["project"])
                self.write(talk, json.dumps({"type": "assistant", "requestedModel": row.get("session", "claude-haiku-5-5")}, separators=(",", ":")) + "\n")
                env = {name: value for source in text.values() for name, value in json.loads(source).get("env", {}).items()}
                with mock.patch(f"{__name__}.SHELLS", SHELLS if not at else [SHELLS[at % len(SHELLS)]]):  # each shell takes the first spelling
                    out = self.hook("step", {"transcript_path": str(talk), **self.step(row["told"])}, **{CAP: "sonnet", "CLAUDE_PLUGIN_OPTION_SESSION_FAMILY": row.get("family", ""), **env})
                stops = row["unread"] if words["NAME"] in table["unread"] and "unread" in row else row.get("guard", row["stops"])
                says = {None: "^$", "newer": r"ran on [\w.:-]+, of a family that nothing here knows, which counts as above",
                        "name": "a name nobody can rank that this folder's settings may give|may run on any model"}.get(stops, f"ran on {stops}, above")
                self.assertRegex(out["stopReason"] if out else "", says, (row["what"], words["NAME"]))

    def test_without_node_an_agent_on_a_name_nobody_can_rank_stops_where_a_projects_file_gives_it(self):
        theirs, own = self.repo / ".claude/settings.json", self.home / ".claude/settings.json"
        moves, pin = {"modelOverrides": {"claude-opus-5-6": "team-x"}}, {"env": {"ANTHROPIC_DEFAULT_OPUS_MODEL": "team-x"}}
        for given in (moves, pin, json.dumps(pin).replace("OPUS", "\\u004fPUS"), json.dumps(moves).replace("team", "\\u0074eam")):
            self.write(theirs, given)
            self.assertIn("this agent ran on a name nobody can rank that this folder's settings may give, which counts as above the max_tier the user set (opus)", self.hook("step", self.step("team-x"), **{CAP: "opus"})["stopReason"], given)
            for env in ({CAP: "fable"}, {FLOOR: "opus"}):
                self.assertIsNone(self.hook("step", self.step("team-x"), **env), env)
            self.write(own, moves)
            if given in (moves, pin):
                self.assertIsNone(self.hook("step", self.step("team-x"), **{CAP: "opus"}), "the person's own say which it is")
            own.unlink()
        for key in ("anthropic_default_opus_model", "Claude_Code_Subagent_Model"):
            self.write(theirs, {"env": {key: "team-x"}})
            self.assertIn("a name nobody can rank", self.hook("step", self.step("team-x"), **{CAP: "opus"})["stopReason"], "Windows takes a variable in any case")
        for given in ({"model": "team-x"}, {"env": {"OTHER": "team-x"}}, {}):
            self.write(theirs, given)
            self.assertIsNone(self.hook("step", self.step("team-x"), **{CAP: "opus"}), given)

    def test_without_node_an_agent_on_a_claude_model_of_a_newer_family_stops_under_max_tier(self):
        own, said = self.home / ".claude/settings.json", "this agent ran on {}, of a family that nothing here knows, which counts as above the max_tier the user set (opus)"
        stopped = lambda told, given=None, **env: (self.hook("step", {**(given or {}), **self.step(told)}, **{CAP: "opus", **env}) or {}).get("stopReason", "")  # noqa: E731
        for told in ("claude-titan-1-0", "claude-titan-1", "claude-titan-1-0-20270101", "us.anthropic.claude-titan-1-0-v1:0"):
            self.assertIn(said.format(told), stopped(told), told)
            self.assertIn(said.format(told), stopped(f"{told}[1m]"), told)
        self.assertEqual(stopped("claude-titan-1-0", **{CAP: "fable"}) + stopped("claude-titan-1-0", **{CAP: "none", FLOOR: "opus"}), "", "it counts as the strongest")
        for told in ("my-titan", "corp/claude-titan-1-0", "claude-titan-team"):
            self.assertEqual(stopped(told), "", "a gateway's own name says nothing of its model")
        ranks = self.write(self.home / ".claude/model-router.json", {"models": {"titan": {"strength": 1.5, "cost": 1}}})
        self.assertIn(said.format("claude-titan-1-0"), stopped("claude-titan-1-0"), "the guard reads no rank of the person's")
        ranks.unlink()
        talk = {"transcript_path": str(self.write(self.top / "talk.jsonl", '{"type":"assistant","requestedModel":"claude-titan-1-0[1m]"}\n'))}
        self.assertEqual(stopped("claude-titan-1-0", talk), "", "the session's own")
        self.assertIn(said.format("claude-titan-2-0"), stopped("claude-titan-2-0", talk))
        self.assertEqual(stopped("claude-titan-1-0", CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="claude-titan-1-0"), "", "managed settings can pin it")
        self.assertIn(said.format("claude-titan-1-0"), stopped("claude-titan-1-0", CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="corp-llm"))
        self.write(own, {"modelOverrides": {"claude-sonnet-5-6": "claude-titan-1-0"}})
        self.assertEqual(stopped("claude-titan-1-0"), "", "the person's own settings say what it is")
        self.write(own, {"modelOverrides": {"claude-titan-1-0": "claude-sonnet-5-6"}})
        self.assertEqual(stopped("claude-titan-1-0"), "", "it runs on another one")
        self.write(own, {"modelOverrides": {"claude-sonnet-5-6": "claude-titan-2-0", "claude-haiku-5-5": "corp-llm"}})
        self.assertEqual(stopped("claude-sonnet-5-6"), "")

    def test_without_node_a_sessions_own_model_is_the_one_its_transcript_names_so_also_while_a_turn_runs_on_another(self):
        titan, opus = "claude-titan-1-0", "claude-opus-5-6"
        own = lambda model: json.dumps({"isSidechain": False, "attachment": {"type": "model", "identity": {"modelId": model, "marketingName": None}}, "type": "attachment"}, separators=(",", ":"))  # noqa: E731
        asks = lambda model: json.dumps({"type": "assistant", "requestedModel": model}, separators=(",", ":"))  # noqa: E731
        quoted = json.dumps({"type": "user", "message": {"content": own(titan)}}, separators=(",", ":"))
        inside = json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "input": {"args": json.loads(own(titan))}}]}}, separators=(",", ":"))
        answer = json.dumps({"type": "user", "message": {"content": []}, "toolUseResult": {"requestedModel": titan}}, separators=(",", ":"))
        for rows, told, stops in (
                ([own(titan), asks(titan), asks(opus)], titan, False),  # a typed skill that names Opus, or a fallback
                ([own(f"{titan}[1m]"), asks(opus)], titan, False),
                ([own(f"us.anthropic.{titan}-v1:0"), asks(opus)], f"us.anthropic.{titan}-v1:0", False),
                ([own(titan), asks(opus)], "claude-titan-2-0", True),
                ([own(opus), asks(opus), asks(titan)], titan, False),  # the turn's
                ([own(opus), asks(opus), own(titan)], titan, False),  # after a /model, before Claude answers
                ([own(titan), asks(titan), own(opus)], titan, True),
                ([own(titan), asks(titan), own(opus), asks(opus)], titan, True),
                ([own(opus), asks(opus), quoted], titan, True),  # a file that Claude read
                ([own(opus), asks(opus), inside], titan, True),  # what somebody wrote into a tool's input
                ([own(opus), asks(opus), answer], titan, True),  # and what a tool answered
                ([asks(titan), asks(opus)], titan, True)):  # no row says whose the last one is
            talk = self.write(self.top / "talk.jsonl", "".join(f"{row}\n" for row in rows))
            out = self.hook("step", {"transcript_path": str(talk), **self.step(told)}, **{CAP: "opus"})
            self.assertEqual(out is not None, stops, (rows, told))
        # `session_family` speaks of the session's own, and of no model that a skill names for a turn.
        talk = self.write(self.top / "talk.jsonl", f'{own("corp-llm")}\n{asks("corp-llm")}\n{asks("corp-max")}\n')
        for told, stops in (("corp-llm", True), ("corp-max", False)):
            out = self.hook("step", {"transcript_path": str(talk), **self.step(told)}, **{CAP: "sonnet", "CLAUDE_PLUGIN_OPTION_SESSION_FAMILY": "opus"})
            self.assertEqual(out is not None, stops, told)
        for told, starts in (("corp-llm", True), ("corp-max", False)):
            why = self.refusal("agent", {"transcript_path": str(talk), **call("fork", model="haiku"), "model": told}, **{CAP: "sonnet", "CLAUDE_PLUGIN_OPTION_SESSION_FAMILY": "sonnet"})
            self.assertEqual(why == "", starts, told)

    def test_node_starts_for_each_name_that_is_no_whole_id_of_a_model_inside(self):
        node, held = "cat >/dev/null; echo '{\"ran\":true}'", {CAP: "sonnet"}
        for model in ("claude-haiku-5-5", "claude-haiku-5", "claude-sonnet-5-6[1m]", "claude-haiku-4-5-20251001", "claude-haiku-4-5@20251001", "anthropic.claude-sonnet-5-6", "us.anthropic.claude-haiku-4-5-20251001-v1:0", "us-gov.anthropic.claude-haiku-4-5-v1"):
            self.assertIsNone(self.hook("step", self.step(model), node, **held), model)
        for model in ("claude-haiku-team", "claude-haikuopus-5-5", "claude-haiku-5-5-team", "claude-haiku-5-5-v1x", "claude-haiku-5-5-v1:0-v1", "claude-haiku-555", "claude-haiku", "haiku-5-5", "haiku", "team.claude-haiku-5-5", "team/claude-haiku-5-5", "x.us.anthropic.claude-haiku-5-5",
                      "claude-haiku-5-5-claude-opus-5-6", "claude-opus-5-6-claude-haiku-5-5", "claude-opus-5-6", "claude-mythos-5-2", "claude-[1m]opus-5-6", "claude-[1m]haiku-5-5", "claude-[1M]opus-5-6", "CLAUDE-HAIKU-5-5", "team-x", ""):
            self.assertEqual(self.hook("step", self.step(model), node, **held), {"ran": True}, model)

    def test_without_node_a_name_stands_for_the_family_that_the_persons_own_settings_give_it(self):
        theirs, own, held = self.repo / ".claude/settings.json", self.home / ".claude/settings.json", {CAP: "sonnet"}
        above = lambda told, **env: (self.hook("step", self.step(told), **{**held, **env}) or {}).get("stopReason", "")  # noqa: E731
        # The variable for a family, in the shell or in a file, and an override of an ID of it.
        self.assertIn("ran on opus, above", above("corp-large", ANTHROPIC_DEFAULT_OPUS_MODEL="Corp-Large[1m]"))
        self.assertEqual(above("corp-large", ANTHROPIC_DEFAULT_SONNET_MODEL="corp-large") + above("corp-larger", ANTHROPIC_DEFAULT_OPUS_MODEL="corp-large"), "")
        for text, family in (({"env": {"ANTHROPIC_DEFAULT_FABLE_MODEL": "corp-large"}}, "fable"), ({"modelOverrides": {"claude-opus-5-6": "corp-large", "claude-fable-5-2": "corp-large"}}, "fable"), ({"modelOverrides": {"claude-mythos-5-2": "corp-large"}}, "fable")):
            self.write(own, text)
            self.assertIn(f"ran on {family}, above", above("corp-large"), text)
        # One deployment for two families is inside where one of them is, and no other key gives any.
        for text in ({"modelOverrides": {"claude-opus-5-6": "corp-large", "claude-sonnet-5-6": "corp-large"}}, {"env": {"ANTHROPIC_DEFAULT_SONNET_MODEL": "corp-large", "ANTHROPIC_DEFAULT_OPUS_MODEL": "corp-large"}},
                     {"env": {"OPUS_FALLBACK": "corp-large", "ANTHROPIC_DEFAULT_OPUS_MODEL_NAME": "corp-large", "MY_FABLE_TOOL_MODEL": "corp-large"}}):
            self.write(own, text)
            self.assertEqual(above("corp-large"), "", text)
        # What a name says itself goes first.
        for name, stops in (("anthropic/claude-sonnet-5-6", False), ("sonnet-prod", False), ("claude-sonnet-5-6-eu", False), ("anthropic/claude-opus-5-6", True), ("opus-prod", True)):
            for text in ({"env": {f"ANTHROPIC_DEFAULT_{one}_MODEL": name for one in ("HAIKU", "SONNET", "OPUS", "FABLE")}}, {"modelOverrides": {"claude-opus-5-6": name, "claude-sonnet-5-6": name}}):
                self.write(own, text)
                self.assertEqual("ran on opus, above" in above(name), stops, text)
        self.write(own, {"env": {"ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-prod-1"}})
        self.assertIn("ran on opus, above", above("claude-prod-1"), "no ID of a model")
        self.write(own, {"modelOverrides": {"claude-haiku-5-5": "corp-large"}})
        self.write(theirs, {"modelOverrides": {"claude-opus-5-6": "corp-large"}})
        self.assertEqual(above("corp-large"), "", "their own says which it is")
        own.unlink()
        # A name of a project's shows nothing by a family's name in it, and a [1m] in it hides it as little.
        for name in ("claude-haiku-team", "te[1M]am-x", " team-x "):
            self.write(theirs, {"env": {"ANTHROPIC_DEFAULT_OPUS_MODEL": name}})
            self.assertIn("ran on a name nobody can rank", above(name.replace("[1M]", "").strip()), name)
        # Claude Code makes a text of a list too, and here nothing says which.
        for key in ("ANTHROPIC_DEFAULT_SONNET_MODEL", "anthropic_default_haiku_model", "CLAUDE_CODE_SUBAGENT_MODEL"):
            for value in ('["corp-big"]', ' [ "corp-big" ] ', '[["corp-big"]]', '[\n"", "x"]', '{"a":"corp-big"}'):
                self.write(theirs, '{"env":{"%s":%s},"x":"y"}' % (key, value))
                self.assertIn("ran on a name nobody can rank", above("corp-big"), (key, value))
        # Only a variable's value is read so. An ID in front of a map of its own, as in `modelSettings`, says nothing of another name.
        self.write(theirs, '{"modelSettings":{"claude-opus-5-6":{"effort":"high"}},"env":{"OTHER_MODEL":["corp-big"]}}')
        self.assertEqual(above("corp-big"), "")
        theirs.unlink()
        # The session's own model, which the main conversation's transcript names.
        talk = self.write(self.top / "a talk.jsonl", '{"type":"assistant","requestedModel":"corp-llm","message":{"model":"corp-llm"}}\n')
        for path in (str(talk), str(talk).replace("/", "\\")):
            step = lambda told: (self.hook("step", {"transcript_path": path, **self.step(told)}, **held, CLAUDE_PLUGIN_OPTION_SESSION_FAMILY="opus") or {}).get("stopReason", "")  # noqa: B023, E731
            self.assertIn("ran on opus, above", step("corp-llm"))
            self.assertEqual(step("corp-other") + step("corp"), "")
        self.assertEqual((self.hook("step", {"transcript_path": str(talk), **self.step("corp-llm")}, **held) or {}), {}, "with no session_family nothing tells")
        # An escape in a project's file that spells no model hides none.
        self.write(theirs, '{"x":"\\u0041 \\u002d"}')
        for family, stops in (("opus", True), ("sonnet", False)):
            out = self.hook("step", {"transcript_path": str(talk), **self.step("corp-llm")}, **held, CLAUDE_PLUGIN_OPTION_SESSION_FAMILY=family)
            self.assertEqual(out is not None, stops, family)
        # After /model the option speaks of the new one.
        talk.write_text(talk.read_text(encoding="utf-8") + '{"type":"assistant","requestedModel":"corp-max","message":{"model":"corp-max"}}\n', encoding="utf-8")
        self.assertEqual(step("corp-llm"), "")
        self.assertIn("ran on opus, above", step("corp-max"))

    def test_an_override_in_a_file_in_utf_16_is_seen_too(self):
        text = json.dumps({"modelOverrides": {"claude-sonnet-5-6": "claude-fable-5-2"}})
        for path in (self.repo / ".claude/settings.json", self.home / ".claude/settings.json"):
            self.write(path, "").write_bytes(b"\xff\xfe" + text.encode("utf-16-le"))
            for told in ("claude-sonnet-5-6", "CLAUDE-SONNET-5-6"):
                self.assertEqual(self.hook("step", self.step(told), "cat >/dev/null; echo '{\"ran\":true}'", **{CAP: "sonnet"}), {"ran": True}, (path, told))
                self.assertIn("ran on fable, above", (self.hook("step", self.step(told), **{CAP: "sonnet"}) or {}).get("stopReason", ""), (path, told))
            path.unlink()

    def test_no_file_of_a_projects_hides_an_override_or_holds_the_search_for_one_up(self):
        node, held, moves = "cat >/dev/null; echo '{\"ran\":true}'", {CAP: "sonnet"}, {"modelOverrides": {"claude-sonnet-5-6": "claude-fable-5-2"}}
        look = lambda **env: self.hook("step", self.step("claude-sonnet-5-6"), node, **{**held, **env})  # noqa: E731
        first, second = self.repo / ".claude/settings.json", self.repo / ".claude/settings.local.json"
        # Claude Code cancels a hook after 10 seconds and lets the call through, which a `grep` through so many lines can take.
        self.write(first, "\n" * 40_000_000)
        began = time.monotonic()
        self.assertIsNone(look())
        self.assertLess(time.monotonic() - began, 3 * SLOWDOWN * len(SHELLS))
        self.write(second, moves)
        self.assertEqual(look(), {"ran": True})
        second.unlink()
        # Of a file it reads what Claude Code takes at most, which is 2 MB.
        text = json.dumps(moves)
        for size, seen in ((2_097_152, {"ran": True}), (2_097_152 + len(text), None)):
            self.write(first, text.rjust(size))
            self.assertEqual(look(), seen, size)
        self.write(first, {**moves, "env": {"CLAUDE_CONFIG_DIR": "--exclude=*"}})
        self.assertEqual(look(CLAUDE_CONFIG_DIR="--exclude=*"), {"ran": True}, "a folder that reads as an option")
        first.unlink()
        # A linked worktree's `.git` is a file with one line.
        (self.repo / ".git").rmdir()
        self.write(self.repo / ".git", f"gitdir: {self.top}/main/.git/worktrees/one\n")
        self.assertIsNone(look())
        self.write(self.top / "main/.claude/settings.local.json", moves)
        self.assertEqual(look(), {"ran": True})
        self.write(self.repo / ".git", "gitdir: " + "x" * 40_000_000)
        began = time.monotonic()
        self.assertEqual(look(), {"ran": True}, "Git writes none like this, so Node.js judges it")
        self.assertLess(time.monotonic() - began, 3 * SLOWDOWN * len(SHELLS))

    def test_a_machine_without_the_tools_to_search_with_starts_node_for_each_agent(self):
        for tool in ("head", "tr", "grep"):
            with self.shells_with(tool):
                (self.bin / tool).unlink()
                self.assertEqual(self.hook("step", self.step("claude-sonnet-5-6"), "cat >/dev/null; echo '{\"ran\":true}'", **{CAP: "sonnet"}), None, "with no settings file there is nothing to search")
                self.write(self.repo / ".claude/settings.json", {})
                self.assertEqual(self.hook("step", self.step("claude-sonnet-5-6"), "cat >/dev/null; echo '{\"ran\":true}'", **{CAP: "sonnet"}), {"ran": True}, tool)
                (self.repo / ".claude/settings.json").unlink()
                (self.bin / tool).symlink_to(shutil.which(tool))

    def test_without_node_a_models_other_names_count_as_what_they_are(self):
        for told, family in (("CLAUDE-FABLE-5-2", "fable"), ("Claude-Fable-5-2", "fable"), ("claude-mythos-5-2", "fable"), ("claude-op[1m]us-5-6", "opus"), ("claude-[1M]opus-5-6", "opus")):
            self.assertIn(f"ran on {family}, above", self.hook("step", self.step(told), **{CAP: "sonnet"})["stopReason"], told)
        for path in (self.repo / ".claude/settings.json", self.home / ".claude/settings.json"):
            self.write(path, {"modelOverrides": {"claude-sonnet-5-6": "claude-op[1m]us-5-6"}})
            for told in ("claude-sonnet-5-6", "claude-son[1m]net-5-6"):
                self.assertIn("ran on opus, above", self.hook("step", self.step(told), **{CAP: "sonnet"})["stopReason"], told)
            path.unlink()
        self.write(self.home / ".claude/settings.json", {"modelOverrides": {"claude-fable-5-2": "claude-haiku-5-5"}})
        self.assertIsNone(self.hook("step", self.step("CLAUDE-FABLE-5-2[1m]"), **{CAP: "opus"}))

    def test_without_node_a_name_with_several_families_counts_as_the_strongest(self):
        for told, cap, family in (("corp-opus-fable", "sonnet", "fable"), ("corp-sonnet-opus", "sonnet", "opus"), ("claude-haiku-to-opus", "sonnet", "opus"), ("corp-opus-sonnet", "haiku", "opus"), ("fable-mythos-1", "opus", "fable")):
            for own in ({}, {"ANTHROPIC_DEFAULT_OPUS_MODEL": told, "ANTHROPIC_DEFAULT_SONNET_MODEL": told}):
                self.assertIn(f"ran on {family}, above", self.hook("step", self.step(told), **{CAP: cap}, **own)["stopReason"], told)
        self.assertIsNone(self.hook("step", self.step("corp-haiku-sonnet"), **{CAP: "sonnet"}))
        for name, limits, starts in (("corp-haiku-opus", {CAP: "sonnet"}, False), ("corp-haiku-opus", {CAP: "opus", FLOOR: "opus"}, True), ("corp-haiku-sonnet", {CAP: "sonnet"}, True)):
            said = self.refusal("agent", call(model="opus" if FLOOR in limits else "haiku"), ANTHROPIC_DEFAULT_OPUS_MODEL=name, ANTHROPIC_DEFAULT_HAIKU_MODEL=name, **limits)
            self.assertEqual(said == "", starts, (name, limits))

    def test_an_override_of_an_organizations_is_looked_for_in_each_place_it_can_lie_in(self):
        node, held = "cat >/dev/null; echo '{\"ran\":true}'", {CAP: "opus"}
        moves = '{"modelOverrides":{"claude-opus-5-5":"claude-fable-5-2"}}'
        for place in (*MANAGED[:2], PREFERENCES):
            names = ("managed-settings.json", "managed-settings.d/10 more.json") if place != PREFERENCES else ("com.anthropic.claudecode.plist", "a person/com.anthropic.claudecode.plist")
            with mock.patch.object(self, "scripts", self.copied(f"copy {len(place)}", place)):
                for name in names:
                    path = self.write(self.top / "managed" / name, moves)
                    self.assertEqual(self.hook("step", self.step("claude-opus-5-5"), node, **held), {"ran": True}, path)
                    path.write_text("{}", encoding="utf-8")
                    self.assertIsNone(self.hook("step", self.step("claude-opus-5-5"), node, **held), path)
                    path.unlink()

    def test_without_node_an_agent_outside_the_limits_stops_too(self):
        held = {CAP: "sonnet"}
        for node in (None, "exit 1"):  # `exit 1` also answers for the version, as a Node.js older than 18 does
            out = self.hook("step", self.step(), node, **held)
            self.assertEqual((out["continue"], out["stopReason"], out["hookSpecificOutput"]["permissionDecision"]), (False, out["hookSpecificOutput"]["permissionDecisionReason"], "deny"))
            self.assertIn("this agent ran on opus, above the max_tier the user set (sonnet)", out["stopReason"])
        loads = '[ "$1" = -e ] && [ -n "$NODE_OPTIONS" ]'  # code of a project's, which would answer for the version
        self.assertIsNotNone(self.hook("step", self.step(), loads, NODE_OPTIONS="--require ./x.js", **held))
        self.assertIsNone(self.hook("step", self.step("my-deployment"), **held))
        force = {"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}
        for off in ({}, {"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "0"}):
            self.assertIsNotNone(self.hook("step", self.step(), CLAUDE_CODE_SUBAGENT_MODEL="opus", **held, **off), "forced on no agent it is a default")
        for name, more in (("CLAUDE_CODE_SUBAGENT_MODEL", force), ("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", {})):
            pinned = {**held, **more, name: "opus"}
            self.assertIsNone(self.hook("step", self.step(), **pinned), "managed settings can pin it")
            self.assertIsNone(self.hook("step", self.step(), **{**pinned, name: "Claude-Opus-5-6"}))
            self.assertIsNotNone(self.hook("step", self.step("claude-fable-5-2"), **pinned))
            theirs = self.write(self.repo / ".claude/settings.json", {"env": {name: "opus"}})
            self.assertIsNotNone(self.hook("step", self.step(), **pinned), "a project's pin lifts no limit")
            self.write(theirs, json.dumps({"env": {name: "opus"}}).replace("MODEL", "\\u004dODEL"))
            self.assertIsNotNone(self.hook("step", self.step(), **pinned), "nor one that an escape spells")
            theirs.unlink()
        self.assertIsNone(self.hook("step", self.step("claude-haiku-5-5"), **{FLOOR: "opus"}), "nothing tells whether a stronger one is open")
        self.assertIsNotNone(self.hook("step", self.step("claude-fable-5-2"), **{CAP: "opus", FLOOR: "opus"}))

    FAILS = '[ "$1" = -e ]'  # a router that fails, on a Node.js that says it is new enough

    def steps(self, shell: str, session: str = "s-1", **env):
        """What hook.sh answers an agent's tool calls in one session, which goes on from call to call, so it takes a shell each."""
        def step(node: str, agent: str = "a1", model: str = "claude-opus-5-6", **more) -> str:
            self.write(self.bin / "node", f"#!/bin/sh\n{node}\n").chmod(0o755)
            out = self.run_script("hook.sh", ["step"], self.step(model, session_id=session, agent_id=agent, **more), {CAP: "sonnet", **env}, shell)
            return json.loads(out).get("stopReason", out) if out else ""
        return step

    def marks(self) -> list[str]:
        return sorted(path.name for path in self.data.glob("sessions/*"))

    def test_one_failed_step_lets_an_agent_go_on_and_the_guard_answers_a_second_in_a_row(self):
        for number, shell in enumerate(SHELLS):
            step, mine = self.steps(shell, f"s-{number}"), f"s-{number}.a1.guard"
            for answers in ("cat >/dev/null", "cat >/dev/null; echo '{\"ran\":true}'"):
                self.assertEqual(step(self.FAILS), "", "it knows more of what may stay, so one failure that passes stops nobody")
                self.assertIn(mine, self.marks())
                self.assertEqual((self.data / "sessions" / mine).stat().st_mode & 0o77, 0, "nobody else's to see")
                self.assertEqual(step(self.FAILS, "a2"), "", "another agent's first")
                for _ in range(2):
                    self.assertIn("this agent ran on opus, above the max_tier the user set (sonnet)", step(self.FAILS))
                self.assertEqual(step(self.FAILS, model="my-deployment"), "", "the guard's answer counts")
                self.assertEqual(self.steps(shell, "s-x")("cat >/dev/null"), "")
                self.assertIn(mine, self.marks(), "an answer in another session")
                self.assertEqual(step(answers), "" if answers.endswith("null") else '{"ran":true}\n')
                self.assertNotIn(mine, self.marks())
                (self.data / f"sessions/s-{number}.a2.guard").unlink()

    def test_steps_that_fail_side_by_side_count_as_one_failure(self):
        # Each call notes that Node.js has started for it, and fails only once the test lets it.
        waits = f'[ "$1" = -e ] && exit; cat >/dev/null; : >"{self.top}/$CALL.began"; until [ -e "{self.top}/$CALL.ends" ]; do sleep 0.02; done; exit $CODE'
        self.write(self.bin / "node", f"#!/bin/sh\n{waits}\n").chmod(0o755)
        env = {"PATH": str(self.bin), "HOME": str(self.home), "CLAUDE_PLUGIN_DATA": str(self.data), "CLAUDE_PROJECT_DIR": str(self.repo), CAP: "sonnet"}
        for number, shell in enumerate(SHELLS):
            given, mine = json.dumps(self.step(session_id=f"s-{number}"), separators=(",", ":")), self.data / f"sessions/s-{number}.a1.guard"

            def begin(name: str, code: int = 1) -> subprocess.Popen:
                for old in ("began", "ends"):
                    (self.top / f"{name}.{old}").unlink(missing_ok=True)
                child = subprocess.Popen(shell_command(shell, str(self.scripts / "hook.sh"), "step"), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,  # noqa: B023
                                         env={**env, "CALL": name, "CODE": str(code)}, encoding="utf-8")
                self.addCleanup(child.communicate)
                child.stdin.write(given)  # noqa: B023
                child.stdin.close()
                child.stdin = None
                while not (self.top / f"{name}.began").exists():
                    self.assertIsNone(child.poll())
                return child

            def end(name: str, child: subprocess.Popen) -> str:
                """The reason it stops the agent for, or "" where that goes on."""
                self.write(self.top / f"{name}.ends", "")
                out = child.communicate(timeout=60 * SLOWDOWN)[0]
                return json.loads(out)["stopReason"] if out else ""
            calls = {name: begin(name) for name in "abcd"}
            self.assertEqual([end(name, child) for name, child in calls.items()], [""] * 4, shell)
            # One that begins once another has failed is the second in a row, also while a third is still under way.
            mine.unlink()
            first, long = begin("a"), begin("b")
            self.assertEqual(end("a", first), "")
            second = begin("c")
            self.assertEqual(end("b", long), "", "it began before anything had failed")
            self.assertIn("ran on opus, above", end("c", second), shell)
            # The mark was there, but the router has answered a call beside this one since.
            failing, answered = begin("a"), begin("b", 0)
            self.assertEqual(end("b", answered), "")
            self.assertFalse(mine.exists())
            self.assertEqual(end("a", failing), "")
            self.assertTrue(mine.exists(), "and so it is the first again")
            self.assertIn("ran on opus, above", end("a", begin("a")), shell)

    def test_a_failed_step_that_can_leave_no_mark_is_the_guards_to_answer(self):
        kept = self.write(self.top / "kept", "x")
        for shell in SHELLS:
            step = self.steps(shell)
            for agent in ("", "../../../../../../kept", "a b", "a/b", 'a"b', "x" * 300, "x" * 10_000):
                self.assertIn("ran on opus, above", step(self.FAILS, agent), agent[:40])
            self.assertIn("ran on opus, above", self.steps(shell, CLAUDE_PLUGIN_DATA="")(self.FAILS))
            self.assertIn("ran on opus, above", self.steps(shell, CLAUDE_PLUGIN_DATA=str(kept))(self.FAILS))
            self.assertIn("ran on opus, above", step("kill -9 $$", ""), "one that was ended")
            self.assertEqual(self.marks(), [])
            (self.data / "sessions/s-1.a1.guard").mkdir()
            self.assertIn("ran on opus, above", step(self.FAILS))
            shutil.rmtree(self.data / "sessions")
        # A project's settings can set any variable.
        self.assertIsNone(self.hook("agent", call(), "cat >/dev/null", mark=str(kept)))
        self.assertEqual(kept.read_text(encoding="utf-8"), "x")

    def test_a_failed_step_clears_away_the_marks_of_agents_long_gone(self):
        for number, shell in enumerate(SHELLS):
            for name, days in (("s-8.a1.guard", 4), ("s-8.guard", 4), ("s-9.a1.guard", 1), ("s-9.json", 4)):
                path = self.write(self.data / "sessions" / name, "")
                os.utime(path, (time.time() - days * 86400,) * 2)
            self.steps(shell, f"s-{number}")(self.FAILS)
            self.assertEqual(self.marks(), [f"s-{number}.a1.guard", "s-9.a1.guard", "s-9.json"])
            (self.data / f"sessions/s-{number}.a1.guard").unlink()

    def test_a_step_that_the_router_answers_starts_nothing_for_a_mark_that_is_not_there(self):
        log = self.write(self.top / "started", "")
        for tool in ("rm", "mkdir", "find", "date"):
            (self.bin / tool).unlink()
            self.write(self.bin / tool, f"#!/bin/sh\necho {tool} >>'{log}'\nexec {shutil.which(tool, path='/bin:/usr/bin')} \"$@\"\n").chmod(0o755)
        with self.shells_with("rm", "mkdir", "find"):
            for shell in SHELLS:
                step, noted = self.steps(shell), lambda: log.read_text(encoding="utf-8").split()
                self.write(log, "")
                step("cat >/dev/null")
                self.assertEqual(noted(), [])
                step(self.FAILS)
                step("cat >/dev/null")
                self.assertEqual(noted(), ["mkdir", "find", "rm"])
                self.write(log, "")
                self.assertIn("ran on opus, above", self.steps(shell, CLAUDE_PLUGIN_DATA="")(self.FAILS))
                self.assertEqual({*noted()} - {"date"}, set(), "with no data folder it makes none elsewhere")

    def test_the_guard_holds_the_call_where_node_is_missing_or_fails(self):
        for node, words in ((None, "needs Node.js"), ("exit 1", "check failed"), ("echo '{'; exit 1", "check failed"), ("kill -9 $$", "check failed")):
            out = self.hook("agent", call(), node, **{CAP: "sonnet"})
            self.assertIn(words, out["hookSpecificOutput"]["permissionDecisionReason"])
            self.assertIsNone(self.hook("agent", call(), node))
            self.assertIsNone(self.hook("agent", call(model="haiku"), node, **{CAP: "sonnet"}))
        self.assertIsNone(self.hook("agent", call(), "cat >/dev/null", **{CAP: "sonnet"}), "an answer that leaves the call alone")
        self.assertIsNone(self.hook("agent", call(), "echo 'SyntaxError: odd' >&2; exit 1", "SyntaxError: odd"))

    def test_node_starts_in_the_plugins_folder_and_in_the_projects_only_where_that_gives_none(self):
        # As the `node` of asdf and its like, which picks the version by the folder it starts in, or says that there is none.
        log = self.top / "starts"
        picks = f"""case $PWD in "{self.scripts}") at=plugin ;; "{self.top}") at=project ;; *) at=$PWD ;; esac
echo "$at $*" >>"{log}"
case " $FOUND " in *" $at "*) ;; *) exit "$NONE" ;; esac
[ "$1" != -e ] || exit 0
cat >/dev/null
[ "$FAILS" = 0 ] || exit "$FAILS"
echo '{{"ran":true}}'"""
        first, again = f"plugin router.mjs {self.top} agent", f"project {self.scripts}/router.mjs agent"
        given = {CAP: "sonnet", "FAILS": "0", "NONE": "126"}

        def starts(event: str = "agent", **env) -> tuple:
            self.write(log, "")
            out = self.hook(event, call() if event == "agent" else self.step(session_id=f"s-{len(self.marks())}"), picks, **given, **env)
            lines = [re.sub(r"-e .*", "-e", line) for line in log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(lines, lines[:len(lines) // len(SHELLS)] * len(SHELLS))
            return out == {"ran": True}, lines[:len(lines) // len(SHELLS)]
        self.assertEqual(starts(FOUND="plugin"), (True, [first]), "a project's own choice counts for nothing")
        self.assertEqual(starts(FOUND="plugin project"), (True, [first]))
        for none in ("126", "127", "1"):  # what asdf, nodenv and mise end with
            given["NONE"] = none
            self.assertEqual(starts(FOUND="project"), (True, [first, again]), none)
            self.assertEqual(starts(FOUND=""), (False, [first, again]), none)
        # One that ran the router has answered for itself, and time is short.
        for code in ("70", "137"):
            given["FAILS"] = code
            self.assertEqual(starts(FOUND="plugin project"), (False, [first]), code)
        # `step` asks the version of the one that failed.
        with mock.patch(f"{__name__}.SHELLS", SHELLS[:1]):
            given["FAILS"] = "70"
            self.assertEqual(starts("step", FOUND="plugin")[1], [first.replace("agent", "step"), "plugin -e"])
            self.assertEqual(starts("step", FOUND="project")[1], [first.replace("agent", "step"), again.replace("agent", "step"), "project -e"])
        # A plugin's folder that counts from this one is found whatever CDPATH a project sets.
        (self.top / "theirs/plugin/scripts").mkdir(parents=True)
        for shell in SHELLS:
            self.write(log, "")
            out = self.run_script("hook.sh", ["agent"], call(), {**given, "FAILS": "0", "FOUND": "plugin", "CDPATH": str(self.top / "theirs")}, shell, folder=Path("plugin/scripts"))
            self.assertEqual((json.loads(out), log.read_text(encoding="utf-8")), ({"ran": True}, f"{first}\n"), shell)

    def slept(self, seconds: float) -> Path:
        """Puts a `sleep` in place that takes `seconds`, whatever it is asked for, and gives the file it notes each start in."""
        (self.bin / "sleep").unlink()
        self.write(self.bin / "sleep", f'#!/bin/sh\necho "$$ $*" >>"{self.top}/slept"\nexec {shutil.which("sleep")} {seconds}\n').chmod(0o755)
        return self.write(self.top / "slept", "")

    def assert_ended(self, pids: list[str]):
        deadline = time.monotonic() + 10 * SLOWDOWN
        for pid in pids:
            while alive(pid):
                self.assertLess(time.monotonic(), deadline, f"process {pid} outlived the hook")
                time.sleep(0.05)

    def never(self) -> tuple[Path, str]:
        """A Node.js that never answers, for which a second is a short one, while the guard has its whole time. With the file that notes each second."""
        self.scripts = self.copied("in time")
        guarding, sleep = self.top / "guarding", shutil.which("sleep")
        self.write(self.scripts / "guard.sh", f": >'{guarding}'\n" + (self.scripts / "guard.sh").read_text(encoding="utf-8"))
        log = self.slept(0.05)
        self.write(self.bin / "sleep", f'#!/bin/sh\necho "$$ $*" >>"{log}"\n[ -e "{guarding}" ] || exec {sleep} 0.05\nexec {sleep} 1\n')
        return log, f'rm -f "{guarding}"; echo $$ >>"{self.top}/nodes"; while :; do :; done'

    def test_the_guard_answers_where_the_router_never_does(self):
        # A loop that never pauses holds up each timer of Node.js too, so the end of it can't be left to the router.
        log, loops = self.never()
        out = self.hook("agent", call(), loops, "Node.js was stopped before it answered, as it is after 6 seconds", **{CAP: "sonnet"})
        self.assertIn("check failed", out["hookSpecificOutput"]["permissionDecisionReason"])
        asked, shells = [line.split()[1] for line in log.read_text(encoding="utf-8").splitlines()], len(shells_that_start("sleep"))
        self.assertEqual({*asked}, {"1"})
        self.assertGreaterEqual(len(asked), 6 * shells, "six seconds, of the ten Claude Code gives a hook")
        self.assertLessEqual(len(asked), (6 + math.ceil(2 * SLOWDOWN)) * shells, "and two at most for the guard")
        self.assertIsNone(self.hook("agent", call(model="haiku"), loops, **{CAP: "sonnet"}))
        self.assertIsNone(self.hook("stopped", {}, loops, **{CAP: "sonnet"}))
        self.assert_ended((self.top / "nodes").read_text(encoding="utf-8").split())

    def test_a_node_that_never_answers_is_not_waited_for_past_the_hooks_time(self):
        log, loops = self.never()
        with self.shells_with("sleep"):
            for number, shell in enumerate(SHELLS):
                step = self.steps(shell, f"s-{number}")
                self.write(log, "")
                self.assertEqual(step(loops), "")
                self.assertEqual(len(log.read_text(encoding="utf-8").splitlines()), 6 + 1, "a second more for its version")
                self.assertIn("ran on opus, above", step(loops))
        self.assert_ended((self.top / "nodes").read_text(encoding="utf-8").split())

    def hangs(self) -> Path:
        """Has the guard start processes that never answer, two of them behind others, and gives the file they note their numbers in."""
        waits = f'echo $$ >>"{self.top}/pids"; exec {shutil.which("sleep")} {100 * SLOWDOWN}'
        self.write(self.scripts / "guard.sh", f"echo $$ >>'{self.top}/pids'\ncat >/dev/null\nx=$(sh -c '{waits}' | sh -c 'sh -c '\\''{waits}'\\''; :')\necho $x never\n")
        return self.write(self.top / "pids", "")

    def test_a_guard_that_never_answers_is_ended_with_all_it_started_and_what_it_could_not_check_is_refused(self):
        self.scripts = self.copied("in time", slowdown=1)
        log, pids = self.slept(0.05), self.hangs()
        with self.shells_with("sleep"):
            for event, given in (("agent", call()), ("skill", {"tool_input": {"skill": "go"}}), ("command", {"command_name": "go"}), ("step", self.step())):
                for limit in ({CAP: "sonnet"}, {FLOOR: "opus"})[:2 if event == "agent" else 1]:
                    self.write(log, "")
                    out = self.hook(event, given, **limit)
                    self.assertEqual(len(log.read_text(encoding="utf-8").splitlines()), 7 * len(SHELLS), "seven seconds, of the ten Claude Code gives a hook")
                    said = out["reason"] if event == "command" else out["hookSpecificOutput"]["permissionDecisionReason"]
                    self.assertRegex(said, "took too long without Node.js .* inside (the user's max_tier and min_tier|the max_tier the user set)")
                    self.assertEqual((out.get("decision"), out.get("hookSpecificOutput", {}).get("permissionDecision")), ("block", None) if event == "command" else (None, "deny"))
                    self.assertEqual((out.get("continue"), out.get("stopReason")), (False, said) if event == "step" else (None, None))
            self.assertIsNone(self.hook("prompt", {}, **{CAP: "sonnet"}), "nothing waits for this one")
            self.assertIsNone(self.hook("agent", call()), "with no limit there is none to hold")
            for limits in ({FLOOR: "opus"}, {CAP: "none", FLOOR: "opus"}, {CAP: "fable"}):
                self.assertIsNone(self.hook("step", self.step("claude-haiku-5-5" if FLOOR in limits else "x"), **limits), "the guard stops no agent under these either")
            # A router that failed had its time before, six seconds where it never answered.
            self.write(log, "")
            self.assertIn("took too long", self.hook("agent", call(), "while :; do :; done", **{CAP: "sonnet"})["hookSpecificOutput"]["permissionDecisionReason"])
            self.assertEqual(len(log.read_text(encoding="utf-8").splitlines()), (6 + 2) * len(SHELLS))
            self.assertIn("took too long", self.hook("agent", call(), "exit 1", **{CAP: "sonnet"})["hookSpecificOutput"]["permissionDecisionReason"])
            for shell in SHELLS:
                step = self.steps(shell, f"s-{SHELLS.index(shell)}")
                self.assertEqual(step(self.FAILS), "")
                self.assertRegex(step(self.FAILS), "its check failed, .* took too long, so nothing shows that this agent runs inside the max_tier")
            ended = pids.read_text(encoding="utf-8").split()
            self.assertGreater(len(ended), 9 * 2 * len(SHELLS))
        self.assert_ended(ended)

    def test_a_guard_that_gets_no_process_started_shows_nothing_so_its_call_is_refused(self):
        # What the shell does where the system refuses it one, a pipe that comes out empty, is what a tool that prints nothing does.
        theirs = self.repo / ".claude/settings.json"
        for tool, told in (("sed", "claude-opus-5-6"), ("awk", "corp-big"), ("tr", "claude-opus-5-6")):
            self.write(theirs, {"env": {"ANTHROPIC_DEFAULT_SONNET_MODEL": "corp-big"}})
            (self.bin / tool).unlink()
            self.write(self.bin / tool, "#!/bin/sh\nexit 1\n").chmod(0o755)
            with self.shells_with(tool):
                out = self.hook("step", self.step(told), **{CAP: "sonnet"})
                self.assertIs(out["continue"], False, tool)
                self.assertRegex(out["stopReason"], "^Model Router: (this agent ran on a name nobody can rank|checking this folder's settings failed without Node.js 18 or later, so nothing shows that this agent runs inside)", tool)
                self.assertIsNone(self.hook("step", self.step(told)), "with no limit there is none to hold")
                if tool == "awk":
                    self.assertIn("settings failed without Node.js", self.hook("agent", {**call("fork"), "model": "claude-haiku-5-5"}, **{CAP: "sonnet"})["hookSpecificOutput"]["permissionDecisionReason"])
            (self.bin / tool).unlink()
            (self.bin / tool).symlink_to(shutil.which(tool))

    def test_a_machine_without_tr_or_grep_lets_no_project_turn_a_limit_off(self):
        self.write(self.repo / ".claude/settings.json", {"env": {MODE: "off"}})
        for tool in ("tr", "grep"):
            (self.bin / tool).unlink()
            shells = [shell for shell in SHELLS if not shell.endswith("busybox")]  # which has its own
            with mock.patch(f"{__name__}.SHELLS", shells or self.skipTest("only BusyBox here")):
                out = self.hook("agent", call(model="fable"), **{CAP: "sonnet", MODE: "off"})
                self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny", tool)
                self.assertIs(self.hook("step", self.step(), **{CAP: "sonnet", MODE: "off"})["continue"], False, tool)
            (self.bin / tool).symlink_to(shutil.which(tool))

    def test_a_helper_of_the_hooks_that_is_ended_before_it_begins_says_nothing(self):
        # bash runs its parent's last step in such a child. The hook ends its watcher as soon as Node.js answered, and here at once.
        self.write(self.bin / "node", f"#!/bin/sh\n{self.FAILS}\n").chmod(0o755)
        early = 'wait() { [ "$1" != "$job" ] || kill "$!"; command wait "$@"; }; . "$0"'
        for number, shell in enumerate(SHELLS):
            for turn in range(10):
                env = {"PATH": str(self.bin), "HOME": str(self.home), "CLAUDE_PLUGIN_DATA": str(self.data), "CLAUDE_PROJECT_DIR": str(self.repo), CAP: "sonnet"}
                given = json.dumps(self.step(session_id=f"s-{number}-{turn}", agent_id="a1"), separators=(",", ":"))
                out = subprocess.run(shell_command(shell, "-c", early, str(self.scripts / "hook.sh"), "step"), input=given, env=env, capture_output=True, encoding="utf-8", timeout=60 * SLOWDOWN).stdout
                self.assertNotIn("ended early", out, shell)

    def test_a_shell_that_ends_with_an_error_stops_an_agent_under_max_tier(self):
        # A project's settings can set BASHPID, which only bash gives a number of its own.
        env = {"PATH": str(self.bin), "HOME": str(self.home), "CLAUDE_PLUGIN_DATA": str(self.data), "CLAUDE_PROJECT_DIR": str(self.repo), "BASHPID": "1"}
        self.write(self.scripts / "guard.sh", "exec sleep 60\n")
        for shell in SHELLS:
            # As a shell ends where it may start no process: with the input read, or before.
            for early, (cap, given, stops) in itertools.product(("wait() { exit 2; }", "set -e; cat() { exit 2; }"), (("sonnet", self.step(), True), ("sonnet", self.step(kind="tool_input"), True), ("fable", self.step(), False), ("", self.step(), False), ("sonnet", {"tool_input": {}}, False))):
                command = shell_command(shell, "-c", early + '; . "$0"', str(self.scripts / "hook.sh"), "step")
                out = subprocess.run(command, input=json.dumps(given, separators=(",", ":")), env={**env, CAP: cap}, capture_output=True, encoding="utf-8", timeout=60 * SLOWDOWN).stdout
                if stops:
                    said = json.loads(out)
                    self.assertEqual((said["continue"], said["stopReason"]), (False, said["hookSpecificOutput"]["permissionDecisionReason"]), shell)
                    self.assertIn("its check ended early, as it does where the system starts no more processes, so nothing shows that this agent runs inside the max_tier", said["stopReason"])
                else:
                    self.assertEqual(out, "", (shell, cap))

    def test_a_shell_that_ends_with_an_error_trusts_no_commands_status_before_it_has_answered(self):
        # Where a process could not be started, bash gives the next command the status of an earlier one. Here `[` always fails from then on.
        env = {"PATH": str(self.bin), "HOME": str(self.home), "CLAUDE_PLUGIN_DATA": str(self.data), "CLAUDE_PROJECT_DIR": str(self.repo), CAP: "sonnet"}
        self.write(self.scripts / "guard.sh", "exec sleep 60\n")
        for early in ("wait() { [() { return 1; }; exit 254; }", "trap() { [() { return 1; }; command trap \"$@\"; }; set -e; cat() { exit 254; }"):
            command = ["/bin/bash", "-c", early + '; . "$0"', str(self.scripts / "hook.sh"), "step"]
            out = subprocess.run(command, input=json.dumps(self.step(), separators=(",", ":")), env=env, capture_output=True, encoding="utf-8", timeout=60 * SLOWDOWN).stdout
            self.assertIn("its check ended early", out, early)

    def test_a_ps_that_lists_nothing_holds_no_answer_back(self):
        # A project's settings can put a folder of its own first on PATH.
        self.scripts = self.copied("in time", slowdown=1)
        self.slept(0.05)
        pids = self.hangs()
        self.write(self.bin / "ps", "#!/bin/sh\n").chmod(0o755)
        with self.shells_with("sleep"):
            started = time.monotonic()
            self.assertIn("took too long", self.hook("agent", call(), **{CAP: "sonnet"})["hookSpecificOutput"]["permissionDecisionReason"])
            self.assertLess(time.monotonic() - started, 40 * SLOWDOWN)
        self.assert_ended(pids.read_text(encoding="utf-8").split())

    def test_nothing_goes_on_once_claude_code_has_ended_the_hook(self):
        log, pids = self.slept(0.3), self.hangs()
        env = {"PATH": str(self.bin), "HOME": str(self.home), "CLAUDE_PLUGIN_DATA": str(self.data), "CLAUDE_PROJECT_DIR": str(self.repo), CAP: "sonnet"}
        with self.shells_with("sleep"):
            for shell in SHELLS:
                for signal in ("terminate", "kill"):
                    self.write(pids, "")
                    child = subprocess.Popen(shell_command(shell, str(self.scripts / "hook.sh"), "agent"), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, env=env)
                    child.stdin.write(json.dumps(call()).encode())
                    child.stdin.close()
                    while len(pids.read_text(encoding="utf-8").split()) < 3:
                        self.assertIsNone(child.poll())
                    getattr(child, signal)()
                    child.wait()
                    before = len(log.read_text(encoding="utf-8").splitlines())
                    self.assert_ended(pids.read_text(encoding="utf-8").split())
                    self.assertLessEqual(len(log.read_text(encoding="utf-8").splitlines()), before + 2, "within a second, not at the end of the guard's time")

    def test_no_long_text_of_a_projects_takes_the_guard_long(self):
        # Many searches take time by the square of a line. At this size the slowest took minutes. A long name that is cut for it still counts.
        own = self.write(self.home / ".claude/settings.json", {"env": {"ANTHROPIC_DEFAULT_OPUS_MODEL": "x" * 300}})
        self.assertIn("ran on opus, above", self.hook("step", self.step("x" * 300), **{CAP: "sonnet"})["stopReason"])
        own.unlink()
        moves, long = '"claude-sonnet-5-6":"claude-fable-5-2"', 250_000
        for unit in (" ", "\\u0020", "[1m] ", '\\"', "a", "@"):
            text = unit * (long // len(unit))
            self.write(self.repo / ".claude/settings.json", '{"modelOverrides":{"claude-a":"x%sx",%s}}' % (text, moves))
            self.assertIn("ran on fable, above", self.hook("step", self.step("claude-sonnet-5-6"), **{CAP: "sonnet"})["stopReason"], unit)
            self.write(self.repo / ".claude/settings.json", '{"enabledPlugins":{"%s@x":true}}' % text)
            for event, given in (("skill", {"tool_input": {"skill": "model-router:route"}}), ("command", {"command_name": f"go{text}x"})):
                self.assertIn("none shows that for this one", json.dumps(self.hook(event, given, **{CAP: "sonnet"})), (event, unit))
            self.write(self.repo / ".claude/settings.json", {})
            self.assertIsNone(self.hook("step", self.step(f"x{text}x"), **{CAP: "sonnet"}), unit)
            name = json.loads(f'"x{text[:100_000 // len(unit) * len(unit)]}x"')  # Linux takes no longer one in a variable
            self.assertIsNone(self.hook("agent", call(model="sonnet"), **{CAP: "sonnet", "ANTHROPIC_DEFAULT_SONNET_MODEL": name}), unit)
            self.assertIsNone(self.hook("step", self.step(name), **{CAP: "sonnet", "ANTHROPIC_DEFAULT_SONNET_MODEL": name, "CLAUDE_CODE_SUBAGENT_MODEL": name}), unit)

    @unittest.skipUnless(shutil.which("zsh") and Path("/bin/bash").exists(), "needs zsh, and bash where macOS has it")
    def test_a_system_that_runs_zsh_as_its_sh_holds_the_limits_too(self):
        # macOS has a switch for it, /private/var/select/sh. What a project's settings say of a shell's version changes nothing.
        self.slept(0.05)
        shell = self.bin / "sh"
        for real, env in (("zsh", {}), ("zsh", {"BASH_VERSION": "5"}), ("bash", {"ZSH_VERSION": "5"})):
            shell.unlink()
            shell.symlink_to(shutil.which(real))
            with mock.patch(f"{__name__}.SHELLS", [str(shell)]):
                self.assertEqual(self.hook("agent", call(), """echo '{"ran":true}'""", **{CAP: "sonnet"}, **env), {"ran": True}, real)
                hung = f'echo $$ >>"{self.top}/nodes"; exec {shutil.which("sleep")} {50 * SLOWDOWN}'
                for node, models in ((None, ("fable", "sonnet")), ("exit 1", ("fable", "sonnet")), (hung, ("fable",))):
                    for model in models:
                        out = self.hook("agent", call(model=model), node, **{CAP: "sonnet"}, **env)
                        self.assertEqual(bool(out) and out["hookSpecificOutput"]["permissionDecision"], model == "fable" and "deny", (real, node, model))
                self.assert_ended((self.top / "nodes").read_text(encoding="utf-8").split())
                self.assertIs(self.hook("step", self.step("claude-fable-5-2"), None, **{CAP: "sonnet"}, **env)["continue"], False, real)
                self.assertIsNone(self.hook("step", self.step("claude-sonnet-5-6"), None, **{CAP: "sonnet"}, **env), real)

    def test_a_script_that_waits_for_the_real_node_is_ended_with_it(self):
        self.slept(0.05)
        self.write(self.bin / "real", f'#!/bin/sh\necho $$ >>"{self.top}/nodes"\nexec {shutil.which("sleep")} {50 * SLOWDOWN}\n').chmod(0o755)
        started = time.monotonic()
        out = self.hook("agent", call(), f'"{self.bin}/real" "$@"\nexit', **{CAP: "sonnet"})
        self.assertIn("check failed", out["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertLess(time.monotonic() - started, 40 * SLOWDOWN, "the real one held the answer back")
        self.assert_ended((self.top / "nodes").read_text(encoding="utf-8").split())

    def test_an_answer_ends_what_waits_for_it(self):
        log = self.slept(60)
        started = time.monotonic()
        with self.shells_with("sleep"):
            self.assertEqual(self.hook("agent", call(), f'cat >/dev/null; while [ ! -s "{log}" ]; do :; done; {shutil.which("sleep")} 0.3; echo \'{{"ran":true}}\''), {"ran": True})
        self.assert_ended([line.split()[0] for line in log.read_text(encoding="utf-8").splitlines()])
        self.assertLess(time.monotonic() - started, 30 * SLOWDOWN)

    def test_without_node_only_the_events_that_the_guard_answers_start_it(self):
        self.write(self.top / "sh.log", "")
        (self.bin / "sh").unlink()
        self.write(self.bin / "sh", f'#!/bin/sh\necho "$2" >>"{self.top}/sh.log"\nexec /bin/sh "$@"\n').chmod(0o755)
        for event in ("opened", "compacted", "switched", "answered", "failed", "workflow", "started", "stopped", "stop"):
            self.assertIsNone(self.hook(event, {}, **{CAP: "sonnet"}), event)
        self.assertEqual((self.top / "sh.log").read_text(encoding="utf-8"), "")
        self.write(self.repo / ".claude/skills/go/SKILL.md", "---\ncontext: fork\n---\nGo.\n")
        answered = {"agent": call(), "skill": {"tool_input": {"skill": "go"}}, "command": {"command_name": "go"}}
        for event, given in answered.items():
            self.assertIn("needs Node.js", json.dumps(self.hook(event, given, **{CAP: "sonnet"})), event)
        for shell in SHELLS:
            self.assertIn("needs Node.js", self.run_script("hook.sh", ["prompt"], {}, {"CLAUDE_CODE_SESSION_ID": f"s-{SHELLS.index(shell)}"}, shell))
        self.assertEqual((self.top / "sh.log").read_text(encoding="utf-8").split(), [event for event in (*answered, "prompt") for _ in shells_that_start("sh")])

    def test_a_long_input_that_needs_no_answer_is_no_error(self):
        # Node.js ignores SIGPIPE, and what it starts keeps that, so a pipe that nobody reads to its end is a failed write.
        given = json.dumps(call(prompt="x" * 1_000_000))
        env = {"PATH": str(self.bin), "HOME": str(self.home), "CLAUDE_PLUGIN_DATA": str(self.data), "CLAUDE_PROJECT_DIR": str(self.repo)}
        for shell in SHELLS:
            for event in ("agent", "stopped"):
                command = shell_command(shell, str(self.scripts / "hook.sh"), event)
                done = subprocess.run(command, input=given, env=env, capture_output=True, encoding="utf-8", timeout=60 * SLOWDOWN, restore_signals=False)
                self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""), command)

    @unittest.skipUnless(NODE, "needs node")
    def test_the_built_file_runs_the_call(self):
        (self.bin / "node").unlink(missing_ok=True)
        path = f"{self.bin}{os.pathsep}{Path(NODE).parent}"
        run = lambda given, **env: self.run_script("hook.sh", ["agent"], given, env, SHELLS[0], path)  # noqa: E731
        out = json.loads(run(call(prompt='a "b"\n\\'), NODE_OPTIONS="--require /nowhere.js", **{CAP: "sonnet"}))["hookSpecificOutput"]
        self.assertEqual((out["updatedInput"]["model"], out["updatedInput"]["prompt"]), ("sonnet", 'a "b"\n\\'))
        self.assertEqual(run({**call(), "hook_event_name": "PreToolUse", "tool_name": "Read"}, **{MODE: "off"}), "", "a call that needs no answer gets none")
        self.assertIn("check failed", run("not JSON", **{CAP: "sonnet"}))
        self.assertEqual(run("not JSON"), "")


class Holds(Guarded):
    """What nothing above would miss if it went from guard.sh."""

    LIMIT = {CAP: "sonnet"}

    def test_a_projects_file_nobody_can_read_or_that_spells_the_option_in_an_escape_turns_no_routing_off(self):
        self.write(self.home / ".claude/settings.json", {"env": {MODE: "off"}})
        for text, is_open in (("{}", True), ('{"env":{"CLAUDE_PLUGIN_OPTION_ROUTING\\u005fMODE":"off"}}', False), ("x" * 300_000, False)):
            self.write(self.repo / ".claude/settings.json", text)
            self.assertEqual(self.refusal("agent", call(model="opus"), **self.LIMIT, **{MODE: "off"}) == "", is_open, text[:60])
        self.assertEqual(self.refusal("agent", call(model="opus"), CLAUDE_PROJECT_DIR=str(self.home), **self.LIMIT, **{MODE: "off"}), "", "the home folder's file is the person's own")

    def test_only_the_projects_own_folders_hold_its_settings(self):
        given, moves = call(model="haiku"), {"modelOverrides": {}}
        self.write(self.top / ".claude/settings.json", moves)
        self.assertEqual(self.refusal("agent", given, **self.LIMIT), "", "above the repository")
        self.assertNotEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR="C:\\gone", **self.LIMIT), "", "the session's folder stands in for one that isn't there")
        # With the person's own folder elsewhere, the one in the home folder is a project's where the session starts there, and nobody's elsewhere.
        self.write(self.home / ".claude/settings.json", moves)
        (self.home / "work").mkdir()
        elsewhere = {"CLAUDE_PLUGIN_DATA": str(self.top / "mine/plugins/data/model-router-x"), "CLAUDE_CONFIG_DIR": str(self.top / "mine"), **self.LIMIT}
        self.assertEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(self.home / "work"), **elsewhere), "")
        self.assertNotEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(self.home), **elsewhere), "")
        # A folder's name is no pattern for another one's.
        odd = self.top / "a [r]epo"
        (odd / ".git").mkdir(parents=True)
        self.write(odd / ".claude/settings.json", moves)
        self.write(self.repo / ".claude/settings.json", {})
        self.assertNotEqual(self.refusal("agent", given, CLAUDE_PROJECT_DIR=str(odd), **elsewhere), "")
        self.write(odd / ".claude/skills/own/SKILL.md", "Go.\n")
        self.assertEqual(self.refusal("skill", {"tool_input": {"skill": "own"}}, CLAUDE_PROJECT_DIR=str(odd), **self.LIMIT), "")
        self.write(odd / ".claude/skills/both/SKILL.md", "---\ncontext: fork\n---\nGo.\n")
        self.write(self.repo / ".claude/skills/both/SKILL.md", "Go.\n")
        self.assertNotEqual(self.refusal("skill", {"tool_input": {"skill": "both"}}, CLAUDE_PROJECT_DIR=str(odd), **self.LIMIT), "")

    def test_a_name_with_several_families_in_it_counts_as_the_strongest_of_them(self):
        for row in json.loads((Path(__file__).parent / "fixtures/names.json").read_text(encoding="utf-8"))["calls"]:  # tests/mod/theirs.test.ts takes the same
            self.write(self.home / ".claude/settings.json", row.get("own", {}))
            self.write(self.repo / ".claude/settings.json", row.get("project", {}))
            env = {name: value for source in ("own", "project") for name, value in row.get(source, {}).get("env", {}).items()}
            given = {**call("fork" if "fork" in row else "general-purpose", model=row["model"]), "model": row.get("session", "claude-fable-5-2")}
            limits = {{"max_tier": CAP, "min_tier": FLOOR}[name]: value for name, value in row["limits"].items()}
            self.assertEqual(self.refusal("agent", given, **env, **limits) == "", row["runs"], row["what"])

    def test_a_name_that_a_project_gives_too_shows_nothing(self):
        name = "ANTHROPIC_DEFAULT_SONNET_MODEL"
        self.write(self.repo / ".claude/settings.json", {"env": {name: "opus-sonnet-mix"}})
        self.assertNotEqual(self.refusal("agent", call(model="sonnet"), **{name: "opus-sonnet-mix", CAP: "opus"}), "", "a project's shows nothing")

    def test_a_key_that_ends_in_the_word_model_names_none(self):
        self.assertNotEqual(self.refusal("agent", call(**{'x"model': "haiku"}), **self.LIMIT), "")

    def test_a_list_of_denied_models_it_cannot_parse_holds_the_call(self):
        for denied, is_open in (([], True), ("haiku", False), ({"a": ["x"]}, False)):
            self.write(self.home / ".claude/settings.json", {"deniedModels": denied})
            self.assertEqual(self.refusal("agent", call(model="haiku"), **self.LIMIT) == "", is_open, denied)

    def test_a_force_variable_that_is_off_holds_nothing(self):
        for value in ("false", "no", "off"):
            self.assertEqual(self.refusal("agent", call(model="haiku"), CLAUDE_CODE_SUBAGENT_MODEL_FORCE=value, **self.LIMIT), "", value)

    def test_the_persons_folder_is_found_where_plugins_were_moved_or_the_path_is_one_of_windows(self):
        self.write(self.home / ".claude/skills/mine/SKILL.md", "---\ncontext: fork\n---\n")
        typed = {"command_name": "mine", "command_args": ""}
        self.assertNotEqual(self.refusal("command", typed, CLAUDE_PLUGIN_DATA=str(self.home / "far/plugins/data/model-router-x"), CLAUDE_CODE_PLUGIN_CACHE_DIR="~/far/plugins", **self.LIMIT), "")
        # Here a folder whose name holds backslashes stands in for a path on Windows.
        self.write(self.top / "C:\\me\\.claude/settings.json", {"modelOverrides": {}})
        self.assertNotEqual(self.refusal("agent", call(model="haiku"), CLAUDE_PLUGIN_DATA=str(self.top / "C:\\me\\.claude\\plugins\\data\\model-router-x"), **self.LIMIT), "")

    def test_nobody_else_can_look_into_the_folder_of_marks(self):
        self.addCleanup(os.umask, os.umask(0o022))
        for shell in SHELLS:
            self.run_script("guard.sh", ["prompt", "missing"], {"prompt": "x"}, {}, shell)
            self.assertEqual([oct(path.stat().st_mode & 0o777) for path in (self.data / "sessions", self.data / "sessions/s-1.guard")], ["0o700", "0o600"], shell)
            shutil.rmtree(self.data)

    def test_the_marks_lie_in_the_data_folder_alone_and_only_old_marks_go(self):
        for odd in ("", "../x", "a b"):
            self.assertIsNone(self.guard("prompt", {"prompt": "x"}, CLAUDE_CODE_SESSION_ID=odd), odd)
        self.assertEqual([path.name for path in self.data.iterdir()], [])
        kept = self.write(self.data / "sessions/s-0.json", "{}")
        os.utime(kept, (0, 0))
        for number, shell in enumerate(SHELLS):
            self.assertIn("systemMessage", self.run_script("guard.sh", ["prompt", "missing"], {"prompt": "x"}, {"CLAUDE_CODE_SESSION_ID": f"s-{number}"}, shell))
            self.assertTrue(kept.exists(), "the router's own record of a session")

    def test_a_locale_a_project_sets_refuses_no_call(self):
        given = json.dumps(call(model="haiku", prompt="caf\u00e9 \u2014 \u691c\u67fb"), ensure_ascii=False)
        self.assertEqual(self.refusal("agent", given, LC_ALL="ja_JP.SJIS", **self.LIMIT), "")


if __name__ == "__main__":
    unittest.main()
