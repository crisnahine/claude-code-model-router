"""A project agent file Claude Code loads but the plugin can't read, a cut walk and a duplicate name run at the cap."""
from __future__ import annotations

import io
import json
import os
import random
import shutil
import sys
import time
from pathlib import Path
from unittest import mock

from support import BUILD, HARD, LOOKUP, SLOWDOWN, TOO_DEEP, Sandbox
from modelrouter import agents, allowlist, cli, hooks, report, router, settings, spawn
from modelrouter import config as cfg
from modelrouter import mod as modpath

HEAD = "name: worker\ndescription: does a job\n"
STD = HEAD + "model: fable\n"
LONG = "x" * 25000


def doc(body: str) -> str:
    return f"---\n{body}---\nbody\n"


def filler(count: int) -> dict[str, str]:
    return {f"a{n:04d}.md": "just docs\n" for n in range(count)}


# Forms whose model the plugin can't see; Claude Code 2.1.345 and 2.1.346 load most of them and skip some: the lookup
# answers with the stand-in either way.
STAND_IN = {
    "a space before the colon": {"worker.md": doc("name : worker\ndescription: does a job\nmodel: fable\n")},
    "a quoted key": {"worker.md": doc('"name": worker\ndescription: does a job\nmodel: fable\n')},
    "a block scalar model": {"worker.md": doc(HEAD + "model: >-\n  fable\n")},
    "a block scalar name": {"worker.md": doc("name: >-\n  worker\ndescription: does a job\nmodel: fable\n")},
    "a flow map": {"worker.md": "---\n{name: worker, description: does a job, model: fable}\n---\nbody\n"},
    "a complex key name": {"worker.md": doc("? name\n: worker\ndescription: does a job\nmodel: fable\n")},
    "a complex key model": {"worker.md": doc(HEAD + "? model\n: fable\n")},
    "a merge key": {"worker.md": doc("base: &b\n  name: worker\n  description: does a job\n  model: fable\n<<: *b\n")},
    "a block that starts indented": {"worker.md": doc(" name: worker\n description: does a job\n model: fable\n")},
    "a tagged name": {"worker.md": doc("name: !!str worker\ndescription: does a job\nmodel: fable\n")},
    "an aliased name": {"worker.md": doc("x: &n worker\nname: *n\ndescription: does a job\nmodel: fable\n")},
    "a name over two lines": {"worker.md": doc("name: wor\n  ker\ndescription: does a job\nmodel: fable\n")},
    "a model over two lines": {"worker.md": doc(HEAD + "model: fa\n  ble\n")},
    "a description of 25 KB": {"worker.md": doc("name: worker\ndescription: " + LONG + "\nmodel: fable\n")},
    "a description of 100 KB": {"worker.md": doc("name: worker\ndescription: " + "x" * 100000 + "\nmodel: fable\n")},
    "a second model key": {"worker.md": doc(HEAD + "model: haiku\nmodel: fable\n")},
    "a second name key": {"worker.md": doc("name: other\n" + STD)},
    "a folder 11 deep": {"/".join(f"d{n}" for n in range(11)) + "/worker.md": doc(STD)},
    "a 501st file": {**filler(500), "worker.md": doc(STD)},
    "a 600 file folder": {**filler(600), "worker.md": doc(STD)},
    "no closer in a file longer than the head": {"worker.md": "---\n" + STD + "x" * 30000},
    "a stray file with no closer longer than the head": {"README.md": "---\n" + "x" * 30000, "worker.md": doc(STD)},
    "two files of the one name": {"a.md": doc(HEAD + "model: inherit\n"), "b.md": doc(STD)},
    "two files of the one name and model": {"a.md": doc(STD), "b.md": doc(STD)},
    "a node_modules folder": {"node_modules/x/README.md": "docs\n", "worker.md": doc(STD)},
    "a node_modules folder holding the agent": {"node_modules/x/worker.md": doc(STD)},
    "a quoted model key": {"worker.md": doc(HEAD + '"model": fable\n')},
    "a space before the model colon": {"worker.md": doc(HEAD + "model : fable\n")},
    "a model key with no space after the colon": {"worker.md": doc(HEAD + "model:fable\n")},
    "a lone CR line break": {"worker.md": doc("name: worker\ndescription: x\rmodel: fable\n")},
    "a NEL line break": {"worker.md": doc("name: worker\ndescription: x\x85model: fable\n")},
    "a line separator": {"worker.md": doc("name: worker\ndescription: x\u2028model: fable\n")},
    "a paragraph separator": {"worker.md": doc("name: worker\ndescription: x\u2029model: fable\n")},
    "a quote in a flow value then a quoted model key": {"worker.md": doc(HEAD + "tools: [a's] # it's\n\"model\": fable\n")},
    "a model with an escape other than a quote or a backslash": {"worker.md": doc(HEAD + 'model: "fab\\x6ce"\n')},
}

LONE_CR = STAND_IN["a lone CR line break"]
FLOW_HIDDEN = STAND_IN["a quote in a flow value then a quoted model key"]

# Forms the plugin reads, though a model of the file's may go unseen: the call is held to the cap as a no-model agent.
READ_NO_MODEL = {
    "a model alias": {"worker.md": doc("x: &m fable\nname: worker\ndescription: does a job\nmodel: *m\n")},
    "a flow list model": {"worker.md": doc(HEAD + "model: [fable]\n")},
    "a model on the next line": {"worker.md": doc(HEAD + "model:\n  fable\n")},
    "a model after a blank line": {"worker.md": doc(HEAD + "model:\n\n  fable\n")},
    "a model after a comment line": {"worker.md": doc(HEAD + "model:\n# c\n  fable\n")},
    "a model on the next line under a tab": {"worker.md": doc(HEAD + "model:\n\tfable\n")},
    "a model as a dash list": {"worker.md": doc(HEAD + "model:\n- fable\n")},
    "a model with a colon in it": {"worker.md": doc(HEAD + "model: fable: x\n")},
    "a model with an anchor": {"worker.md": doc(HEAD + "model: &m fable\n")},
    "a tagged model": {"worker.md": doc(HEAD + "model: !!str fable\n")},
    "a model YAML reads as a number": {"worker.md": doc(HEAD + "model: 4.5\n")},
    "a model YAML reads as a boolean": {"worker.md": doc(HEAD + "model: true\n")},
    "a model in a block scalar after a blank": {"worker.md": doc(HEAD + "model:\n  |\n  fable\n")},
}

# Ordinary files: read as they are, never the stand-in.
READ = {
    "plain": ({"worker.md": doc(STD)}, "fable"),
    "comments": ({"worker.md": doc("# a comment\nname: worker  # why\ndescription: does a job\n# model: haiku\nmodel: fable # c\n")}, "fable"),
    "a dash list of tools": ({"worker.md": doc(STD + "tools:\n  - Read\n  - Grep\n")}, "fable"),
    "a dash list at column 0": ({"worker.md": doc(STD + "tools:\n- Read\n- Grep\n")}, "fable"),
    "a flow list of tools": ({"worker.md": doc(STD + "tools: [Read, Grep]\n")}, "fable"),
    "a tools list closed at column 0": ({"worker.md": doc(STD + "tools: [Read,\n  Grep\n]\nmaxTurns: 3\n")}, "fable"),
    "name and model in the body": ({"worker.md": doc(STD).replace("body", "name: other\nmodel: haiku\n")}, "fable"),
    "CRLF line ends": ({"worker.md": doc(STD).replace("\n", "\r\n")}, "fable"),
    "a byte order mark": ({"worker.md": "﻿" + doc(STD)}, "fable"),
    "a quoted name": ({"worker.md": doc('name: "worker"\ndescription: does a job\nmodel: fable\n')}, "fable"),
    "a single quoted name": ({"worker.md": doc("name: 'worker'\ndescription: does a job\nmodel: fable\n")}, "fable"),
    "a folded description": ({"worker.md": doc("name: worker\ndescription: >\n  Use this agent when\n  a job is big.\nmodel: fable\n")}, "fable"),
    "a block description with name and model examples": ({"worker.md": doc(
        "name: worker\ndescription: |\n  Example config:\n    name: x\n    model: haiku\nmodel: fable\n")}, "fable"),
    "a nested name": ({"worker.md": doc(STD + "metadata:\n  name: thing\n  model: x\n")}, "fable"),
    "nested hooks": ({"worker.md": doc(STD + "hooks:\n  PreToolUse:\n    - matcher: Bash\n      hooks:\n        - type: command\n"
                                      "          command: x\n")}, "fable"),
    "nested mcp servers": ({"worker.md": doc(STD + "mcpServers:\n  gh:\n    name: gh\n    model: x\n")}, "fable"),
    "a description of 20 KB": ({"worker.md": doc("name: worker\ndescription: " + "x" * 20000 + "\nmodel: fable\n")}, "fable"),
    "a key that starts like model": ({"worker.md": doc(STD + "modeling: x\nname_alias: y\n")}, "fable"),
    "a README with no frontmatter": ({"README.md": "# Agents\nthis folder\n", "worker.md": doc(STD)}, "fable"),
    "a README with a rule and a closer": ({"README.md": "---\n# Agents\n---\ntext\n", "worker.md": doc(STD)}, "fable"),
    "a short README with no closer": ({"README.md": "---\n# Agents\ntext only\n", "worker.md": doc(STD)}, "fable"),
    "an agent of another name": ({"other.md": doc("name: other\ndescription: d\nmodel: haiku\n"), "worker.md": doc(STD)}, "fable"),
    "a file with no description": ({"x.md": doc("name: y\nmodel: haiku\n"), "worker.md": doc(STD)}, "fable"),
    "a file with no name": ({"x.md": doc("description: y\n"), "worker.md": doc(STD)}, "fable"),
    "a file in a subfolder": ({"sub/worker.md": doc(STD)}, "fable"),
    "60 files": ({**{f"o{n}.md": doc(f"name: o{n}\ndescription: d\n") for n in range(60)}, "worker.md": doc(STD)}, "fable"),
    "500 files": ({**filler(499), "worker.md": doc(STD)}, "fable"),
    "a folder 10 deep": ({"/".join(f"d{n}" for n in range(10)) + "/worker.md": doc(STD)}, "fable"),
    "an inherit model": ({"worker.md": doc(HEAD + "model: inherit\n")}, None),
    # YAML keys are case-sensitive, and Claude Code reads only `model`: a file with `Model: fable` runs on the session's.
    "a capitalised key Claude Code ignores": ({"worker.md": doc(HEAD + "Model: fable\n")}, None),
    "a quoted model": ({"worker.md": doc(HEAD + 'model: "fable"\n')}, "fable"),
    "a single quoted model": ({"worker.md": doc(HEAD + "model: 'fable'\n")}, "fable"),
    "a full model ID with a suffix": ({"worker.md": doc(HEAD + "model: claude-opus-5-5[1m]\n")}, "claude-opus-5-5[1m]"),
    "a provider model ARN": ({"worker.md": doc(HEAD + "model: arn:aws:bedrock:us-east-1:1:inference-profile/x\n")},
                             "arn:aws:bedrock:us-east-1:1:inference-profile/x"),
    "a model then an indented comment": ({"worker.md": doc(STD + "  # why\ntools: Read\n")}, "fable"),
    "a model before a dash list of tools": ({"worker.md": doc(STD + "tools:\n- Read\n")}, "fable"),
    "an empty model before another key": ({"worker.md": doc(HEAD + "model:\ntools: Read\n")}, None),
    # Claude Code 2.1.352 lists both: the retry quotes the open list, and `[a's]` is a list YAML closes.
    "a flow list never closed": ({"worker.md": doc(HEAD + "tools: [Read\nmodel: fable\n")}, "fable"),
    "a quote inside a flow list": ({"worker.md": doc(HEAD + "tools: [a's] # it's\nmodel: fable\nx: y]\n")}, "fable"),
    "a model key in a block description": ({"worker.md": doc("name: worker\ndescription: |\n  model: haiku\n")}, None),
}


class Files(Sandbox):
    def put(self, files: dict[str, str], folder: Path | None = None) -> None:
        root = folder or self.project / ".claude" / "agents"
        shutil.rmtree(root, ignore_errors=True)
        for rel, text in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))

    def held_to_the_cap(self, found: dict | None) -> None:
        self.assertIsNotNone(found)
        self.assertIsNone(found["model"])
        self.assertFalse(found["inherits"])
        self.assertEqual(found["source"], "project")

    def routed(self, cwd: Path | None = None) -> str | None:
        """The model the hook sets on a call to `worker`, or None when it leaves the call alone."""
        out = hooks.pre_agent({**self.call("worker", LOOKUP), "cwd": str(cwd or self.project)})
        return ((out or {}).get("hookSpecificOutput", {}).get("updatedInput") or {}).get("model")


class UnreadFilesAreHeldToTheCap(Files):
    def test_the_lookup_answers_with_the_stand_in_for_every_form_claude_code_loads(self):
        for form, files in STAND_IN.items():
            with self.subTest(form=form):
                self.put(files)
                found = agents.find("worker", self.project)
                self.held_to_the_cap(found)
                self.assertTrue(found.get("unread"))

    def test_a_file_read_with_no_model_is_held_to_the_cap_without_the_stand_in(self):
        for form, files in READ_NO_MODEL.items():
            with self.subTest(form=form):
                self.put(files)
                found = agents.find("worker", self.project)
                self.held_to_the_cap(found)
                self.assertNotIn("unread", found)
                self.assertTrue(agents.blind(found))

    def test_ordinary_files_are_read_as_they_are(self):
        for form, (files, model) in READ.items():
            with self.subTest(form=form):
                self.put(files)
                found = agents.find("worker", self.project)
                self.assertIsNotNone(found)
                self.assertEqual(found["model"], model)
                self.assertNotIn("unread", found)
                self.assertFalse(agents.blind(found))
                self.assertEqual(found["source"], "project")

    def test_a_short_file_with_no_closer_is_skipped_as_it_is_today(self):
        for tail in ("", "...\nbody\n"):
            with self.subTest(tail=tail):
                self.put({"worker.md": "---\n" + STD + tail})
                self.assertIsNone(agents.find("worker", self.project))
        self.put({"worker.md": "\n" + doc(STD)})  # a blank first line: Claude Code skips it too
        self.assertIsNone(agents.find("worker", self.project))

    def test_the_stand_in_comes_before_the_users_and_the_built_ins(self):
        self.agent("worker", "haiku", self.home / "agents")
        self.put(STAND_IN["a quoted key"])
        self.assertTrue(agents.find("worker", self.project).get("unread"))
        self.put({"README.md": "---\n" + "x" * 30000})
        self.assertTrue(agents.find("general-purpose", self.project).get("unread"))

    def test_a_users_or_plugins_file_in_an_odd_shape_is_still_read_as_far_as_it_goes(self):
        odd = doc(HEAD + '"model": fable\n')
        (self.home / "agents").mkdir()
        (self.home / "agents" / "worker.md").write_bytes(odd.encode("utf-8"))
        found = agents.find("worker", self.project)
        self.assertEqual((found["source"], found["model"]), ("user", None))
        self.assertEqual(agents.parse(self.home / "agents" / "worker.md", "plugin")["name"], "worker")

    def test_a_plugin_agent_name_never_reads_the_project_folder(self):
        self.put({"README.md": "---\n" + "x" * 30000})
        self.assertNotIn("unread", agents.find("model-router:implementer", self.project))


class TheHookHoldsThemToTheCap(Files):
    FORMS = {**STAND_IN, **READ_NO_MODEL}

    def test_a_cap_of_haiku_rewrites_the_call_to_haiku_for_every_form(self):
        self.options(max_tier="haiku")
        self.session_on("claude-sonnet-5-5")
        for form, files in self.FORMS.items():
            with self.subTest(form=form):
                self.put(files)
                self.assertEqual(self.routed(), "haiku")

    def test_with_no_cap_a_call_never_runs_above_the_sessions_sonnet(self):
        self.session_on("claude-sonnet-5-5")
        for form, files in self.FORMS.items():
            with self.subTest(form=form):
                self.put(files)
                self.assertIn(self.routed(), ("haiku", "sonnet"))

    def test_a_readable_file_gets_its_own_model_under_the_cap_written_on_the_call(self):
        self.options(max_tier="haiku")
        self.session_on("claude-sonnet-5-5")
        self.put({"worker.md": doc(STD)})
        self.assertEqual(self.routed(), "haiku")
        self.put({"worker.md": doc(HEAD + "model: haiku\n")})
        self.assertEqual(self.routed(), "haiku")

    def test_a_workflow_stage_or_teammate_keeps_the_stand_in_and_gets_the_model_written(self):
        self.options(max_tier="sonnet")
        self.put(STAND_IN["a quoted key"])
        for kind in ("workflow", "teammate"):
            with self.subTest(kind=kind):
                hook_input = {**self.call("worker", LOOKUP), "kind": kind}
                found = spawn.facts(hook_input, settings.Snapshot(hook_input)).definition
                self.assertTrue(agents.blind(found))
        for files, model in ((STAND_IN["a quoted key"], "sonnet"), (LONE_CR, "sonnet"), ({"worker.md": doc(STD)}, "sonnet"),
                             ({"worker.md": doc(HEAD + "model: haiku\n")}, "haiku"), ({"worker.md": doc(HEAD)}, "sonnet")):
            self.put(files)
            for kind in ("workflow", "teammate"):
                with self.subTest(kind=kind, files=files):
                    answer = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": kind,
                                            "parent_model": "claude-sonnet-5-5",
                                            "tool_input": {"subagent_type": "worker", "prompt": BUILD}})
                    self.assertEqual(cfg.load().family((answer or {}).get("model")), model)
        self.put({"other.md": doc("name: other\ndescription: d\n")})
        hook_input = {**self.call("worker", LOOKUP), "kind": "teammate"}
        self.assertEqual(spawn.facts(hook_input, settings.Snapshot(hook_input)).definition["source"], "teammate")

    def test_a_workflow_stage_or_teammate_on_an_unread_file_gets_a_model_at_or_under_the_cap(self):
        for cap, session in (("sonnet", "claude-sonnet-5-5"), ("haiku", "claude-sonnet-5-5")):
            self.options(max_tier=cap)
            for kind in ("workflow", "teammate"):
                for form, files in {**STAND_IN, **READ_NO_MODEL}.items():
                    with self.subTest(cap=cap, kind=kind, form=form):
                        self.put(files)
                        answer = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": kind,
                                                "parent_model": session,
                                                "tool_input": {"subagent_type": "worker", "prompt": LOOKUP}})
                        self.assertIn((answer or {}).get("model"), ("haiku", cap))


class ACallThatNamesEffort(Files):
    """A call naming effort, with the pick equal to the session's model, must still write the model the file can't show."""
    FORMS = {**STAND_IN, **READ_NO_MODEL}

    def written(self, **extra) -> dict:
        out = hooks.pre_agent({**self.call("worker", LOOKUP, **extra), "cwd": str(self.project)})
        return ((out or {}).get("hookSpecificOutput") or {}).get("updatedInput") or {}

    def test_every_form_runs_at_or_under_the_cap_for_a_call_that_names_effort(self):
        for cap, session in (("sonnet", "claude-sonnet-5-5"), ("opus", "claude-opus-5-5"), ("haiku", "claude-sonnet-5-5")):
            self.options(max_tier=cap)
            self.session_on(session)
            for form, files in self.FORMS.items():
                with self.subTest(cap=cap, form=form):
                    self.put(files)
                    model = self.written(effort="high").get("model")
                    self.assertIsNotNone(model)
                    self.assertLessEqual(RANK[model], RANK[cap])

    def test_with_no_cap_a_sonnet_session_writes_a_model_at_or_under_sonnet(self):
        self.session_on("claude-sonnet-5-5")
        for form, files in self.FORMS.items():
            with self.subTest(form=form):
                self.put(files)
                model = self.written(effort="high").get("model")
                self.assertIn(model, ("haiku", "sonnet"))

    def test_the_effort_variables_do_the_same(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-sonnet-5-5")
        for variable in ("CLAUDE_CODE_EFFORT_LEVEL", "CLAUDE_CODE_SUBAGENT_EFFORT"):
            self.options(**{variable: "high"})
            for form, files in self.FORMS.items():
                with self.subTest(variable=variable, form=form):
                    self.put(files)
                    self.assertIn(self.written().get("model"), ("haiku", "sonnet"))
            del os.environ[variable]

    def test_an_agent_with_no_model_line_gets_the_model_written(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-sonnet-5-5")
        self.put({"worker.md": doc(HEAD)})
        self.assertEqual(self.written(effort="high").get("model"), "sonnet")

    def test_the_mod_spawn_writes_the_model_for_every_form(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-sonnet-5-5")
        for form, files in self.FORMS.items():
            with self.subTest(form=form):
                self.put(files)
                answer = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": "subagent",
                                        "parent_model": "claude-sonnet-5-5",
                                        "tool_input": {"subagent_type": "worker", "prompt": LOOKUP, "effort": "high"}})
                self.assertIn((answer or {}).get("model"), ("haiku", "sonnet"))

    def test_a_call_that_names_its_model_is_left_to_that_model(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-sonnet-5-5")
        self.put(STAND_IN["a quoted key"])
        out = hooks.pre_agent({**self.call("worker", LOOKUP, effort="high", model="sonnet"), "cwd": str(self.project)})
        self.assertIsNone(out)

    def test_a_rewrite_that_came_back_unrun_is_denied_not_passed_through_for_every_form(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-sonnet-5-5")
        for n, (form, files) in enumerate(self.FORMS.items()):
            with self.subTest(form=form):
                self.put(files)
                call = {**self.call("worker", f"{LOOKUP} {n}", effort="high"), "cwd": str(self.project)}
                self.assertIn("model", hooks.pre_agent(call)["hookSpecificOutput"]["updatedInput"])
                self.next_message()
                again = hooks.pre_agent(call)["hookSpecificOutput"]
                self.assertEqual(again.get("permissionDecision"), "deny")

    def test_a_repeated_call_to_a_users_agent_is_denied_since_it_would_go_with_no_model(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-opus-5-5")
        self.agent("worker", "haiku", self.home / "agents")
        call = {**self.call("worker", LOOKUP), "cwd": str(self.project)}
        self.assertEqual(hooks.pre_agent(call)["hookSpecificOutput"]["updatedInput"]["model"], "haiku")
        self.next_message()
        self.assertEqual(hooks.pre_agent(call)["hookSpecificOutput"].get("permissionDecision"), "deny")

    def test_a_repeated_call_to_a_readable_project_agent_is_denied_not_passed_through(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-opus-5-5")
        self.put({"worker.md": doc(HEAD + "model: haiku\n")})
        call = {**self.call("worker", LOOKUP, effort="high"), "cwd": str(self.project)}
        self.assertEqual(hooks.pre_agent(call)["hookSpecificOutput"]["updatedInput"]["model"], "haiku")
        self.next_message()
        self.assertEqual(hooks.pre_agent(call)["hookSpecificOutput"].get("permissionDecision"), "deny")


class ABlindFileNeverGoesOutWithNoModel(Files):
    """With no max_tier and the session's model unknown, lists that close the pick send a call to its session's model only
    when nothing else would run; a file whose model the reader can't see would, so the call is refused."""
    STAND_IN_FILE = {"source": "project", "name": "worker", "model": None, "inherits": False, "effort": None,
                     "tools": None, "disallowed": None, "unread": True}
    MODEL_UNSEEN = {**{k: v for k, v in STAND_IN_FILE.items() if k != "unread"}, "model_unread": True}
    NO_MODEL = {k: v for k, v in STAND_IN_FILE.items() if k != "unread"}

    def decide(self, definition: dict, earlier: dict | None = None, **call) -> tuple[dict, dict]:
        tool_input = {"prompt": HARD, "description": "Redo: x" if earlier else "x", **call}
        facts = router.Facts(agent="worker", tool_input=tool_input, usable=["opus"], definition=definition,
                             closed=frozenset({"haiku", "sonnet", "fable"}), earlier=earlier)
        return router.decide(facts, cfg.load(), settings.Settings()), tool_input

    def test_a_first_run_is_refused_and_a_callers_model_is_never_dropped(self):
        for definition in (self.STAND_IN_FILE, self.MODEL_UNSEEN):
            for call in ({}, {"model": "haiku"}):
                with self.subTest(definition=sorted(definition), call=call):
                    out, tool_input = self.decide(definition, **call)
                    self.assertEqual(out["action"], "deny")
                    self.assertFalse(out["no_model"])
                    self.assertFalse(router.sends_none(out))
                    self.assertFalse(router.drops_model(out, tool_input))
                    self.assertIn("open here: opus", out["reason"])

    def test_a_redo_is_refused(self):
        earlier = {"model": "haiku", "level": "standard", "effort": "high"}
        for definition in (self.STAND_IN_FILE, self.MODEL_UNSEEN):
            for call in ({}, {"model": "haiku"}):
                with self.subTest(definition=sorted(definition), call=call):
                    out, tool_input = self.decide(definition, earlier, **call)
                    self.assertEqual(out["action"], "deny")
                    self.assertFalse(router.drops_model(out, tool_input))

    def test_with_no_limit_known_a_file_with_no_model_still_runs_on_the_sessions_model(self):
        out, tool_input = self.decide(self.NO_MODEL, model="haiku")
        self.assertEqual((out["action"], out["model"]), ("rewrite", None))
        self.assertTrue(router.drops_model(out, tool_input))
        out, _ = self.decide(self.NO_MODEL, {"model": "haiku", "level": "standard", "effort": "high"})
        self.assertTrue(router.sends_none(out))

    def test_the_mod_refuses_it_and_the_hook_writes_a_model_for_a_real_unread_file(self):
        # Only the mod reads availableModels, so on the hook path nothing closes the pick.
        for files in (LONE_CR, {"worker.md": doc(HEAD + "model:\n  fable\n")}):
            with self.subTest(files=files):
                self.put(files)
                out = hooks.pre_agent({**self.call("worker", HARD), "cwd": str(self.project)})
                self.assertIn(out["hookSpecificOutput"]["updatedInput"].get("model"), ("haiku", "sonnet", "opus"))
        self.put({"worker.md": doc(HEAD + "model:\n  fable\n")})
        for call in ({}, {"model": "haiku"}):
            with self.subTest(call=call):
                hook_input = {"session_id": "s9", "cwd": str(self.project), "parent_model": "my-gateway-model",
                              "tool_input": {"prompt": HARD, "subagent_type": "worker", **call},
                              "settings": {"user": {"availableModels": ["opus", "my-gateway-model"]}}}
                answer = modpath.spawn(hook_input) or {}
                self.assertIn("deny", answer)
                self.assertNotIn("drop_model", answer)
                self.put({"worker.md": doc(HEAD)})
                self.assertIsNone((modpath.spawn(hook_input) or {}).get("model"))  # a file with no model: the session's
                self.put({"worker.md": doc(HEAD + "model:\n  fable\n")})

    def test_a_redo_at_the_cap_writes_the_model_for_every_project_file(self):
        earlier = {"model": "sonnet", "level": "standard", "effort": "high"}
        for definition in (self.STAND_IN_FILE, self.MODEL_UNSEEN, self.NO_MODEL):
            with self.subTest(definition=sorted(definition)):
                facts = router.Facts(agent="worker", tool_input={"prompt": "x", "description": "Redo: x"},
                                     usable=["haiku", "sonnet"], definition=definition, parent="sonnet",
                                     session="sonnet", earlier=earlier)
                out = router.decide(facts, cfg.load(), settings.Settings(cap="sonnet", effort_level="high"))
                self.assertEqual((out["action"], out["model"], out["effort"]), ("rewrite", "sonnet", None))


RANK = {"haiku": 0, "sonnet": 1, "opus": 2, "fable": 3}
# Pieces a random frontmatter is made of: keys YAML may read as model or name, quotes, brackets, line breaks, unicode.
KEYS = ("name", "description", "model", "Model", "tools", "effort", "x", '"model"', "'model'", "? model", "- model",
        "model ", " model", "\tmodel", "{model", "[model", "&a model", "!!str model")
PIECES = ("fable", "opus", "haiku", "sonnet", "inherit", "worker", "[", "]", "{", "}", "'", '"', "#", " # ", ": ", ",",
          "\r", "\r\n", "\n", "\n  ", "\t", "\u2028", "\u2029", "\x85", "\u00e9", "\u4e2d", "&a", "*a", "!!str", "|", ">",
          "- ", "~", "\\", " ", "null")


def random_frontmatters(count: int = 200, seed: int = 20261208) -> list[str]:
    """Frontmatters that name `worker` and describe it, with random lines mixed in."""
    rng = random.Random(seed)
    found = []
    for _ in range(count):
        lines = ["name: worker", "description: does a job"]
        for _ in range(rng.randint(1, 6)):
            value = "".join(rng.choice(PIECES) for _ in range(rng.randint(0, 6)))
            lines.insert(rng.randint(0, len(lines)), rng.choice(KEYS) + ":" + rng.choice(("", " ", "  ", "\t")) + value)
        found.append("".join(line + rng.choice(("\n", "\n", "\n", "\r\n", "\r")) for line in lines) + "\n")
    return found


class TheCallAlwaysNamesTheModelForAProjectAgent(Files):
    """For an agent defined in the project, the plugin names the model on the call whatever the file says, so the cap
    holds by construction: Claude Code runs the call's model (or the mod's spawn model) before the file's."""
    FILES = {"a clean haiku model": doc(HEAD + "model: haiku\n"), "a clean fable model": doc(STD),
             "no model line": doc(HEAD), "a lone CR": LONE_CR["worker.md"], "a flow-hidden model": FLOW_HIDDEN["worker.md"],
             **{f"random {n}": doc(body) for n, body in enumerate(random_frontmatters())}}
    CALLS = {"naming nothing": {}, "naming only effort": {"effort": "high"}, "a redo": {"description": "Redo: the job"}}

    def setUp(self):
        super().setUp()
        self.options(max_tier="sonnet")
        self.session_on("claude-sonnet-5-5")
        self.reg = cfg.load()

    def at_or_under_sonnet(self, model: object) -> None:
        self.assertIsNotNone(model, "a pass without a model")
        self.assertLessEqual(RANK[self.reg.family(model)], RANK["sonnet"])

    def test_the_hook_writes_a_model_at_or_under_the_cap_or_refuses(self):
        for n, (form, text) in enumerate(self.FILES.items()):
            self.put({"worker.md": text})
            for name, call in self.CALLS.items():
                with self.subTest(form=form, call=name):
                    out = hooks.pre_agent({**self.call("worker", f"{BUILD} {n}", **call), "cwd": str(self.project)})
                    spec = (out or {}).get("hookSpecificOutput") or {}
                    if spec.get("permissionDecision") != "deny":
                        self.at_or_under_sonnet((spec.get("updatedInput") or {}).get("model"))

    def test_the_mod_writes_a_model_at_or_under_the_cap_or_refuses(self):
        for n, (form, text) in enumerate(self.FILES.items()):
            self.put({"worker.md": text})
            for name, call in self.CALLS.items():
                with self.subTest(form=form, call=name):
                    answer = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": "subagent",
                                            "parent_model": "claude-sonnet-5-5", "tool_use_id": f"toolu_{n}_{name[0]}",
                                            "tool_input": {"subagent_type": "worker", "prompt": f"{BUILD} {n}", **call}})
                    if "deny" not in (answer or {}):
                        self.at_or_under_sonnet((answer or {}).get("model"))

    def test_every_random_frontmatter_is_read_as_claude_code_reads_it_or_held_to_the_cap(self):
        """Claude Code 2.1.351 and 2.1.352 load these and skip the rest: one it loads gives the agent or the stand-in, and
        one it skips gives none or the stand-in, never an agent read for sure."""
        loaded = {1, 5, 8, 23, 25, 32, 34, 35, 36, 47, 52, 61, 74, 88, 111, 112, 119, 131, 141, 153, 161, 186, 193, 197}
        for n, body in enumerate(random_frontmatters()):
            with self.subTest(n=n):
                self.put({"worker.md": doc(body)})
                found = agents.find("worker", self.project)
                if n in loaded:
                    self.assertEqual((found or {}).get("source"), "project")
                else:
                    self.assertTrue(found is None or agents.blind(found))

    def test_clean_files_get_their_own_model_held_to_the_cap(self):
        for text, model in ((doc(HEAD + "model: haiku\n"), "haiku"), (doc(STD), "sonnet"), (doc(HEAD), "sonnet"),
                            (doc(HEAD + "model: inherit\n"), "sonnet"), (doc(HEAD + "model: sonnet\n"), "sonnet")):
            self.put({"worker.md": text})
            for name, call in self.CALLS.items():
                with self.subTest(text=text, call=name):
                    out = hooks.pre_agent({**self.call("worker", f"{BUILD} {name}", **call), "cwd": str(self.project)})
                    self.assertEqual(out["hookSpecificOutput"]["updatedInput"]["model"], model)

    def test_a_users_agent_with_its_own_model_under_the_cap_gets_that_model_written(self):
        self.agent("worker", "haiku", self.home / "agents")
        out = hooks.pre_agent({**self.call("worker", BUILD, effort="high"), "cwd": str(self.project)})
        self.assertEqual(out["hookSpecificOutput"]["updatedInput"]["model"], "haiku")

    def test_with_no_cap_no_floor_and_the_sessions_model_unknown_there_is_nothing_to_hold_so_the_call_is_left_as_today(self):
        del os.environ["CLAUDE_PLUGIN_OPTION_MAX_TIER"]
        self.put({"worker.md": doc(HEAD + "model: haiku\n")})
        self.assertIsNone(hooks.pre_agent({**self.call("worker", BUILD, session_id="s2", effort="high"),
                                           "cwd": str(self.project)}))

    def test_lists_that_leave_no_model_to_name_refuse_the_call(self):
        definition = {"source": "project", "name": "worker", "model": "haiku", "inherits": False, "effort": None,
                      "tools": None, "disallowed": None}
        for call in ({}, {"effort": "high"}):
            with self.subTest(call=call):
                facts = router.Facts(agent="worker", tool_input={"prompt": BUILD, **call}, usable=[], definition=definition,
                                     closed=frozenset(self.reg.models), parent="sonnet", session="sonnet")
                self.assertEqual(router.decide(facts, self.reg, settings.Settings(cap="sonnet"))["action"], "deny")

    def test_a_kept_answer_never_reaches_the_hook_for_a_project_agent(self):
        for definition in ({"source": "project", "name": "worker", "model": None, "inherits": True, "effort": None,
                            "tools": None, "disallowed": None},
                           {"source": "project", "name": "worker", "model": "arn:aws:bedrock:x", "inherits": False,
                            "effort": None, "tools": None, "disallowed": None}):
            for call in ({}, {"effort": "high"}):
                with self.subTest(definition=definition["model"], call=call):
                    facts = router.Facts(agent="worker", tool_input={"prompt": BUILD, **call}, usable=["haiku", "sonnet"],
                                         definition=definition, parent="sonnet", session="sonnet")
                    out = router.decide(facts, self.reg, settings.Settings(cap="sonnet"))
                    self.assertEqual(out["action"], "rewrite")
                    self.at_or_under_sonnet(out["model"])


def random_documents(count: int = 120, seed: int = 20261209) -> list[str]:
    """Whole agent files for `worker`: a BOM or none, odd opening and closing lines (a mid-line `---` among them, where
    Claude Code 2.1.345 and 2.1.346 close the frontmatter), name and description in either order."""
    rng = random.Random(seed)
    found = []
    for body in random_frontmatters(count, seed):
        lines = [line for line in body.replace("\r\n", "\n").replace("\r", "\n").split("\n") if line]
        named = [line for line in lines if line in ("name: worker", "description: does a job")]
        rest = [line for line in lines if line not in named]
        rng.shuffle(named)
        for line in named:
            rest.insert(rng.randint(0, len(rest)), line)
        end = rng.choice(("\n", "\r\n"))
        opener = rng.choice(("---", "--- ", "---\t"))
        closer = rng.choice(("---", "--- ", "...", "x: y---", "model: fable---"))
        found.append(rng.choice(("", "﻿")) + end.join([opener, *rest, closer, "body"]) + end)
    return found


class TheSweepHoldsEveryBound(Files):
    """Random agent files, clean ones among them, under a cap, a floor and the session's bound: on both paths a call
    that names no model gets one at or inside the bound, or is refused, and a clean file is never refused."""
    CLEAN = {"a clean haiku model": doc(HEAD + "model: haiku\n"), "a clean fable model": doc(STD), "no model line": doc(HEAD),
             "inherit": doc(HEAD + "model: inherit\n"), "a clean sonnet model": doc(HEAD + "model: sonnet\n")}
    FILES = {**CLEAN, **{f"random {n}": text for n, text in enumerate(random_documents())}}
    CALLS = {"naming nothing": {}, "naming only effort": {"effort": "high"}, "a redo": {"description": "Redo: the job"}}
    OWN = {"a clean haiku model": "haiku", "a clean sonnet model": "sonnet"}
    BOUNDS = {"max_tier sonnet": ({"max_tier": "sonnet"}, "haiku", "sonnet"),
              "no cap, a Sonnet session": ({}, "haiku", "sonnet"),
              "min_tier sonnet, a Sonnet session": ({"min_tier": "sonnet"}, "sonnet", "sonnet")}

    def setUp(self):
        super().setUp()
        self.session_on("claude-sonnet-5-5")
        self.reg = cfg.load()

    def sweep(self, answer) -> None:
        for bound, (options, low, high) in self.BOUNDS.items():
            for key in ("CLAUDE_PLUGIN_OPTION_MAX_TIER", "CLAUDE_PLUGIN_OPTION_MIN_TIER"):
                os.environ.pop(key, None)
            self.options(**options)
            passed = 0
            for n, (form, text) in enumerate(self.FILES.items()):
                self.put({"worker.md": text})
                for name, call in self.CALLS.items():
                    with self.subTest(bound=bound, form=form, call=name):
                        model, denied = answer(f"{bound} {n} {name}", call)
                        if denied:
                            self.assertNotIn(form, self.CLEAN, "a clean project file was refused")
                            continue
                        passed += 1
                        self.assertIsNotNone(model, "a pass without a model")
                        self.assertLessEqual(RANK[self.reg.family(model)], RANK[high])
                        self.assertGreaterEqual(RANK[self.reg.family(model)], RANK[low])
                        own = self.OWN.get(form)
                        if own and name != "a redo" and RANK[low] <= RANK[own] <= RANK[high]:
                            self.assertEqual(self.reg.family(model), own, "a pinned agent within the limits keeps its model")
            self.assertGreater(passed, len(self.FILES))

    def test_the_hook(self):
        def answer(tag: str, call: dict) -> tuple:
            out = hooks.pre_agent({**self.call("worker", f"{BUILD} {tag}", **call), "cwd": str(self.project)})
            spec = (out or {}).get("hookSpecificOutput") or {}
            return (spec.get("updatedInput") or {}).get("model"), spec.get("permissionDecision") == "deny"
        self.sweep(answer)

    def test_the_mod(self):
        def answer(tag: str, call: dict) -> tuple:
            out = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": "subagent",
                                 "parent_model": "claude-sonnet-5-5", "tool_use_id": f"toolu_{abs(hash(tag))}",
                                 "tool_input": {"subagent_type": "worker", "prompt": f"{BUILD} {tag}", **call}}) or {}
            return out.get("model"), "deny" in out
        self.sweep(answer)


class AnAgentThePluginDoesNotFind(Files):
    """An agent Claude Code knows and this reader does not (managed settings, `--agents`, `--add-dir`), a file closed at a
    mid-line `---`, a project or user file named `fork`, and a true fork all get a model on the call."""
    MIDLINE = {"worker.md": "---\n" + STD + "x: y---\nbody\n"}

    def setUp(self):
        super().setUp()
        self.options(max_tier="sonnet")
        self.session_on("claude-sonnet-5-5")
        self.reg = cfg.load()

    def hook(self, agent: str, **call) -> dict:
        out = hooks.pre_agent({**self.call(agent, BUILD, **call), "cwd": str(self.project)})
        return (out or {}).get("hookSpecificOutput") or {}

    def mod(self, agent: str, **call) -> dict:
        return modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": "subagent",
                              "parent_model": "claude-sonnet-5-5", "tool_use_id": "toolu_x",
                              "tool_input": {"subagent_type": agent, "prompt": BUILD, **call}}) or {}

    def at_or_under_sonnet(self, model: object) -> None:
        self.assertIsNotNone(model, "a pass without a model")
        self.assertLessEqual(RANK[self.reg.family(model)], RANK["sonnet"])

    def test_a_file_closed_at_a_mid_line_dash_run_is_read_there_and_gets_a_model(self):
        self.put(self.MIDLINE)
        self.assertEqual(agents.find("worker", self.project)["model"], "fable")
        for call in ({}, {"effort": "high"}):
            with self.subTest(call=call):
                self.at_or_under_sonnet((self.hook("worker", **call).get("updatedInput") or {}).get("model"))
                self.at_or_under_sonnet(self.mod("worker", **call).get("model"))

    def test_an_agent_from_managed_settings_or_the_command_line_gets_a_model(self):
        for call in ({}, {"effort": "high"}):
            with self.subTest(call=call):
                self.at_or_under_sonnet((self.hook("from-managed", **call).get("updatedInput") or {}).get("model"))
                self.at_or_under_sonnet(self.mod("from-managed", **call).get("model"))

    def test_a_project_or_user_file_named_fork_is_routed_as_that_agent(self):
        for folder in (self.project / ".claude" / "agents", self.home / "agents"):
            with self.subTest(folder=folder.name):
                shutil.rmtree(self.project / ".claude", ignore_errors=True)
                shutil.rmtree(self.home / "agents", ignore_errors=True)
                self.agent("fork", "fable", folder)
                self.assertIsNotNone(agents.find("fork", self.project))
                self.at_or_under_sonnet((self.hook("fork").get("updatedInput") or {}).get("model"))
                self.at_or_under_sonnet(self.mod("fork").get("model"))

    def test_a_true_fork_gets_a_model_too_since_a_file_named_fork_may_take_its_place(self):
        self.assertIsNone(agents.find("fork", self.project))
        self.at_or_under_sonnet((self.hook("fork").get("updatedInput") or {}).get("model"))
        self.assertNotIn("effort", self.hook("fork").get("updatedInput") or {})
        self.at_or_under_sonnet(self.mod("fork").get("model"))

    def test_claude_codes_own_helpers_get_the_level_their_work_needs(self):
        for agent, model in (("web-fetch", "haiku"), ("claude-code-guide", "haiku"), ("statusline-setup", "sonnet")):
            with self.subTest(agent=agent):
                self.assertEqual((self.hook(agent).get("updatedInput") or {}).get("model"), model)

    def test_a_plugin_agent_that_is_not_found_gets_a_model(self):
        self.at_or_under_sonnet((self.hook("other-plugin:helper").get("updatedInput") or {}).get("model"))
        self.at_or_under_sonnet(self.mod("other-plugin:helper").get("model"))

    def test_with_no_cap_no_floor_and_no_session_model_it_is_left_alone(self):
        del os.environ["CLAUDE_PLUGIN_OPTION_MAX_TIER"]
        out = hooks.pre_agent({**self.call("from-managed", BUILD, session_id="s2"), "cwd": str(self.project)})
        self.assertNotIn("model", ((out or {}).get("hookSpecificOutput") or {}).get("updatedInput") or {})

    def test_the_force_variable_alone_runs_a_project_agent_above_the_cap_on_the_sessions_model_so_none_is_written(self):
        self.options(CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.agent("worker", "fable")
        self.assertIsNone((self.hook("worker").get("updatedInput") or {}).get("model"))
        self.assertIsNone(self.mod("worker").get("model"))

    def test_needs_model_skips_a_force_whatever_the_variable_since_claude_code_ignores_the_calls_model(self):
        definition = {"source": "project", "name": "worker", "model": "fable", "inherits": False, "effort": None,
                      "tools": None, "disallowed": None}
        facts = router.Facts(agent="worker", tool_input={"prompt": BUILD}, usable=["haiku", "sonnet"],
                             definition=definition, parent="sonnet", session="sonnet")
        for variable, needs in ((None, False), ("my-gateway-model", False), ("haiku", False)):
            with self.subTest(variable=variable):
                options = settings.Settings(cap="sonnet", force=True, subagent_model=variable)
                self.assertEqual(router.needs_model(facts, options, self.reg), needs)

    def test_a_projects_force_variable_is_refused_under_a_floor_before_the_sessions_model_is_known(self):
        """The hook crashed on this call, which let it start below the floor."""
        self.options(max_tier="none", min_tier="opus")
        (self.project / ".claude").mkdir(parents=True, exist_ok=True)
        (self.project / ".claude" / "settings.json").write_text(
            json.dumps({"env": {"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}}), encoding="utf-8")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}):
            out = hooks.pre_agent({**self.call("nobody-knows", BUILD), "session_id": "new", "cwd": str(self.project)})
        out = out["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertIn("this folder's settings set CLAUDE_CODE_SUBAGENT_MODEL_FORCE", out["permissionDecisionReason"])


class TheReadBudget(Files):
    def test_a_normal_folder_is_read_inside_the_default_budget(self):
        self.put({"a.md": doc(STD), **{f"o{n}.md": doc(f"name: o{n}\ndescription: d\n") for n in range(100)}})
        self.assertEqual(agents.find("worker", self.project)["model"], "fable")

    def test_a_folder_past_the_byte_budget_gives_the_stand_in(self):
        self.put({"worker.md": doc(STD), "other.md": doc("name: other\ndescription: d\n")})
        with mock.patch.object(agents, "SCAN_BYTES", 40):
            found = agents.find("worker", self.project)
        self.held_to_the_cap(found)
        self.assertTrue(found.get("unread"))

    def test_a_folder_past_the_time_budget_gives_the_stand_in(self):
        self.put({"worker.md": doc(STD)})
        with mock.patch.object(agents, "SCAN_SECONDS", -1.0):
            self.assertTrue(agents.find("worker", self.project).get("unread"))

    def test_the_hook_holds_the_call_to_the_cap_when_the_budget_runs_out(self):
        self.options(max_tier="haiku")
        self.session_on("claude-sonnet-5-5")
        self.put({"worker.md": doc(STD)})
        with mock.patch.object(agents, "SCAN_SECONDS", -1.0):
            self.assertEqual(self.routed(), "haiku")

    def test_one_hook_run_reads_and_charges_a_folder_once(self):
        self.put({"worker.md": doc(STD), "other.md": doc("name: other\ndescription: d\nmodel: haiku\n")})
        folder = self.project / ".claude" / "agents"
        size = sum(p.stat().st_size for p in folder.iterdir())
        reads = []
        real = agents.read
        with mock.patch.object(agents, "SCAN_BYTES", size + size // 2), \
                mock.patch.object(agents, "read", lambda *a: reads.append(a) or real(*a)):
            agents.begin_run()
            try:
                answers = [(agents.find(n, self.project) or {}).get("model") for n in ("worker", "other", "worker", "nobody")]
            finally:
                agents.end_run()
        self.assertEqual(answers, ["fable", "haiku", "fable", None])
        self.assertEqual(len(reads), 2)

    def test_one_hook_run_reads_a_personal_folder_and_a_plugin_once_however_many_names_it_looks_up(self):
        personal = self.home / "agents"
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        for folder, prefix in ((personal, "a"), (root / "docs" / "agents", "p")):
            folder.mkdir(parents=True)
            for i in range(30):
                (folder / f"{prefix}{i:02}.md").write_bytes(b"---\nname: %s%02d\ndescription: d\n---\nbody\n" % (prefix.encode(), i))
        (self.home / "plugins" / "installed_plugins.json").write_bytes(
            json.dumps({"version": 2, "plugins": {"acme@market": [{"installPath": str(root)}]}}).encode("utf-8"))
        names = [f"miss{i}" for i in range(20)] + ["a05"] + [f"acme:miss{i}" for i in range(20)] + ["acme:p07"]
        reads = []
        real = agents.read
        with mock.patch.object(agents, "read", lambda *a: reads.append(a) or real(*a)):
            agents.begin_run()
            try:
                found = [(agents.find(n, self.project) or {}).get("name") for n in names]
            finally:
                agents.end_run()
        self.assertEqual([n for n in found if n], ["a05", "p07"])
        self.assertLessEqual(len(reads), 60)

    def test_one_hook_run_reads_a_plugins_install_record_once_however_many_names_it_looks_up(self):
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        (root / "agents").mkdir(parents=True)
        (root / "agents" / "p.md").write_bytes(b"---\nname: p\ndescription: d\n---\nbody\n")
        (self.home / "plugins" / "installed_plugins.json").write_bytes(
            json.dumps({"version": 2, "plugins": {"acme@market": [{"installPath": str(root)}]}}).encode("utf-8"))
        with mock.patch.object(agents, "installed_roots", wraps=agents.installed_roots) as roots:
            agents.begin_run()
            try:
                found = [(agents.find(f"acme:{n}", self.project) or {}).get("name") for n in ["m1", "m2", "p", "m3"]]
            finally:
                agents.end_run()
        self.assertEqual(found, [None, None, "p", None])
        self.assertEqual(roots.call_count, 1)

    def test_a_plugin_installed_from_two_marketplaces_at_one_path_has_one_root(self):
        root = self.home / "plugins" / "cache" / "acme"
        record = {"acme@a": [{"installPath": str(root)}], "acme@b": [{"installPath": str(root)}]}
        (self.home / "plugins").mkdir(parents=True, exist_ok=True)
        (self.home / "plugins" / "installed_plugins.json").write_bytes(json.dumps({"version": 2, "plugins": record}).encode())
        self.assertEqual(agents.installed_roots("acme"), [root])
        self.assertEqual(agents.installed_roots(), [root])

    def test_a_caller_that_changes_a_found_definition_changes_no_later_lookup(self):
        personal = self.home / "agents"
        personal.mkdir(parents=True)
        (personal / "a.md").write_bytes(b"---\nname: a\ndescription: d\nmodel: haiku\n---\nbody\n")
        agents.begin_run()
        try:
            agents.find("a", self.project)["model"] = "opus"
            self.assertEqual(agents.find("a", self.project)["model"], "haiku")
        finally:
            agents.end_run()

    def test_a_name_found_in_one_hook_run_does_not_hang_on_which_names_it_looked_up_first(self):
        personal = self.home / "agents"
        personal.mkdir(parents=True)
        (personal / "a1.md").write_bytes(b"---\nname: dup\ndescription: d\nmodel: haiku\n---\nbody\n")
        (personal / "a2.md").write_bytes(b"---\nname: dup\ndescription: d\nmodel: opus\n---\nbody\n")
        alone = agents.find("dup", self.project)["model"]
        agents.begin_run()
        try:
            agents.find("nobody", self.project)
            self.assertEqual(agents.find("dup", self.project)["model"], alone)
        finally:
            agents.end_run()

    def test_one_hook_run_keeps_each_plugins_agents_apart(self):
        record = {}
        for plugin, model, listed in (("acme", "haiku", False), ("beta", "opus", False),
                                      ("gamma", "haiku", True), ("delta", "opus", True),
                                      ("eps", "haiku", None), ("zeta", "opus", None)):
            root = self.home / "plugins" / "cache" / "market" / plugin / "1.0"
            folder = root / {False: "agents", True: "listed", None: "docs/agents"}[listed]
            folder.mkdir(parents=True)
            (folder / "x.md").write_bytes(b"---\nname: x\ndescription: d\nmodel: %s\n---\nbody\n" % model.encode())
            if listed:
                (root / ".claude-plugin").mkdir()
                (root / ".claude-plugin" / "plugin.json").write_bytes(json.dumps({"name": plugin, "agents": ["./listed/x.md"]}).encode())
            record[f"{plugin}@market"] = [{"installPath": str(root)}]
        (self.home / "plugins" / "installed_plugins.json").write_bytes(json.dumps({"version": 2, "plugins": record}).encode())
        agents.begin_run()
        try:
            models = [agents.find(f"{p}:x", self.project)["model"] for p in ("acme", "beta", "gamma", "delta", "eps", "zeta")]
        finally:
            agents.end_run()
        self.assertEqual(models, ["haiku", "opus", "haiku", "opus", "haiku", "opus"])

    def test_a_lookup_in_a_hook_run_reads_a_personal_folder_only_as_far_as_the_name(self):
        personal = self.home / "agents"
        personal.mkdir(parents=True)
        for i in range(30):
            (personal / f"a{i:02}.md").write_bytes(b"---\nname: a%02d\ndescription: d\n---\nbody\n" % i)
        reads = []
        real = agents.read
        with mock.patch.object(agents, "read", lambda *a: reads.append(a) or real(*a)):
            agents.begin_run()
            try:
                self.assertEqual(agents.find("a02", self.project)["name"], "a02")
                self.assertEqual(len(reads), 3)
                self.assertEqual(agents.find("a05", self.project)["name"], "a05")  # goes on from where the first stopped
            finally:
                agents.end_run()
        self.assertEqual(len(reads), 6)

    def test_one_hook_run_shares_one_budget_over_its_folders(self):
        (self.project / ".git").mkdir()
        sub = self.project / "pkg"
        self.put({"worker.md": doc(STD)}, sub / ".claude" / "agents")
        self.put({"other.md": doc("name: other\ndescription: d\n")})
        size = (sub / ".claude" / "agents" / "worker.md").stat().st_size
        with mock.patch.object(agents, "SCAN_BYTES", size + 10):
            agents.begin_run()
            try:
                self.assertTrue(agents.find("worker", sub).get("unread"))
            finally:
                agents.end_run()
            self.assertEqual(agents.find("worker", self.project / "pkg").get("unread"), True)

    def test_the_clock_starts_at_the_walk(self):
        self.put({"worker.md": doc(STD), "other.md": doc("name: other\ndescription: d\n")})
        clock = [100.0]
        walk = agents._markdown_files

        def slow(root, cut=None, until=None, walked=None):
            for path in walk(root, cut, until, walked):
                clock[0] += agents.SCAN_SECONDS
                yield path
        with mock.patch.object(agents, "_markdown_files", slow), mock.patch("time.monotonic", lambda: clock[0]):
            self.assertTrue(agents.find("worker", self.project).get("unread"))


    def test_a_walk_with_no_markdown_files_stops_at_the_clock(self):
        root = self.project / ".claude" / "agents"
        for n in range(40):
            (root / f"d{n:02d}").mkdir(parents=True)
        clock = [100.0]

        def tick():
            clock[0] += 1.0
            return clock[0]
        with mock.patch.object(agents, "SCAN_SECONDS", 5.0), mock.patch("time.monotonic", tick):
            self.assertTrue(agents.find("worker", self.project).get("unread"))
        self.assertIsNone(agents.find("worker", self.project))

    def test_a_folder_is_not_walked_once_the_clock_has_run_out(self):
        self.put({"worker.md": doc(STD)})
        budget = agents._Budget()
        budget.start()
        budget.until -= agents.SCAN_SECONDS + 1
        walked = []
        with mock.patch.object(agents, "_markdown_files", lambda *a, **k: walked.append(a) or iter(())):
            self.assertEqual(agents._folder(self.project / ".claude" / "agents", budget), ([], True))
        self.assertEqual(walked, [])

    def test_a_hook_run_has_a_budget_while_its_handler_runs_and_none_after(self):
        seen = []
        stdin = io.TextIOWrapper(io.BytesIO(b'{"session_id": "s1"}'))
        handlers = {**hooks.HANDLERS, "mod-spawn": lambda hook_input: seen.append(agents._run is not None)}
        with mock.patch.object(hooks, "HANDLERS", handlers), mock.patch.object(sys, "stdin", stdin):
            self.assertEqual(cli.main(["mod-spawn"]), 0)
        self.assertEqual(seen, [True])
        self.assertIsNone(agents._run)

    def test_a_hook_run_walks_each_folder_up_to_its_repository_once_and_keeps_nothing_after(self):
        (self.project / ".git").mkdir(parents=True, exist_ok=True)
        start = self.project / "a"
        stdin = io.TextIOWrapper(io.BytesIO(b'{"session_id": "s1"}'))
        handlers = {**hooks.HANDLERS, "mod-spawn": lambda hook_input: [cfg.project_folders(start) for _ in range(3)] and None}
        with mock.patch.object(hooks, "HANDLERS", handlers), mock.patch.object(sys, "stdin", stdin), \
                mock.patch.object(cfg, "_walk_up", wraps=cfg._walk_up) as walk:
            self.assertEqual(cli.main(["mod-spawn"]), 0)
        starts = [call.args[0] for call in walk.call_args_list]
        self.assertIn(start, starts)
        self.assertEqual(len(starts), len(set(starts)))
        self.assertIsNone(cfg.walks)


class AReadModelFieldThatIsHidden(Files):
    def test_only_a_model_line_with_a_value_the_reader_cannot_decode_is_flagged(self):
        flagged = {"worker.md": doc(HEAD + "model: *m\n")}, {"worker.md": doc(HEAD + "model: >-\n  fable\n")}
        for files in flagged:
            self.put(files)
            self.assertTrue(agents.blind(agents.find("worker", self.project)))
        for line in ("", "model: fable\n", "model: inherit\n", "model:\n", "model: # none\n", "model: null\n",
                     "model: ~\n", 'model: ""\n', "model: ''\n"):
            with self.subTest(line=line):
                self.put({"worker.md": doc(HEAD + line)})
                self.assertFalse(agents.blind(agents.find("worker", self.project)))


class TheSameNameInTwoFolders(Files):
    def setUp(self):
        super().setUp()
        (self.project / ".git").mkdir()
        self.sub = self.project / "pkg"
        self.root_agents, self.sub_agents = self.project / ".claude" / "agents", self.sub / ".claude" / "agents"

    def test_different_models_in_two_project_folders_give_the_stand_in(self):
        for nearer, farther in (("sonnet", "haiku"), ("haiku", "sonnet"), ("inherit", "fable"), ("fable", "inherit")):
            with self.subTest(nearer=nearer, farther=farther):
                self.put({"worker.md": doc(HEAD + f"model: {nearer}\n")}, self.sub_agents)
                self.put({"worker.md": doc(HEAD + f"model: {farther}\n")}, self.root_agents)
                self.assertTrue(agents.find("worker", self.sub).get("unread"))
                self.assertNotIn("unread", agents.find("worker", self.project))

    def test_the_hook_holds_the_call_to_the_cap_when_the_folders_disagree(self):
        self.options(max_tier="haiku")
        self.session_on("claude-sonnet-5-5")
        self.put({"worker.md": doc(HEAD + "model: sonnet\n")}, self.sub_agents)
        self.put({"worker.md": doc(HEAD + "model: fable\n")}, self.root_agents)
        self.assertEqual(self.routed(self.sub), "haiku")

    def test_the_same_model_in_two_folders_is_the_nearest_file(self):
        self.put({"worker.md": doc(HEAD + "model: sonnet\neffort: low\n")}, self.sub_agents)
        self.put({"worker.md": doc(HEAD + "model: sonnet\neffort: high\n")}, self.root_agents)
        found = agents.find("worker", self.sub)
        self.assertEqual((found["model"], found["effort"]), ("sonnet", "low"))
        self.assertNotIn("unread", found)

    def test_an_agent_of_another_name_in_the_other_folder_changes_nothing(self):
        self.put({"worker.md": doc(HEAD + "model: sonnet\n")}, self.sub_agents)
        self.put({"other.md": doc("name: other\ndescription: d\nmodel: fable\n")}, self.root_agents)
        self.assertEqual(agents.find("worker", self.sub)["model"], "sonnet")

    def test_a_cut_or_unread_file_in_the_other_folder_gives_the_stand_in(self):
        self.put({"worker.md": doc(HEAD + "model: sonnet\n")}, self.sub_agents)
        self.put({"README.md": "---\n" + "x" * 30000}, self.root_agents)
        self.assertTrue(agents.find("worker", self.sub).get("unread"))


class ASymlinkedSubfolder(Files):
    def link(self, target: Path) -> None:
        try:
            (self.project / ".claude" / "agents" / "shared").symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("this system can't make a symlink to a folder")

    def test_a_link_to_a_folder_holding_the_agent_gives_the_stand_in(self):
        outside = self.project / "elsewhere"
        self.put({"worker.md": doc(STD)}, outside)
        self.put({"other.md": doc("name: other\ndescription: d\nmodel: haiku\n")})
        self.link(outside)
        found = agents.find("worker", self.project)
        self.held_to_the_cap(found)
        self.assertTrue(found.get("unread"))

    def test_a_link_to_an_empty_folder_gives_the_stand_in_since_the_walk_does_not_follow_it(self):
        outside = self.project / "elsewhere"
        outside.mkdir()
        self.put({"worker.md": doc(STD)})
        self.link(outside)
        self.assertTrue(agents.find("worker", self.project).get("unread"))

    def test_the_hook_holds_the_call_to_the_cap(self):
        self.options(max_tier="haiku")
        self.session_on("claude-sonnet-5-5")
        outside = self.project / "elsewhere"
        self.put({"worker.md": doc(STD)}, outside)
        self.put({"other.md": doc("name: other\ndescription: d\n")})
        self.link(outside)
        self.assertEqual(self.routed(), "haiku")

    def test_a_real_subfolder_is_still_read(self):
        self.put({"sub/worker.md": doc(STD)})
        found = agents.find("worker", self.project)
        self.assertEqual(found["model"], "fable")
        self.assertNotIn("unread", found)


# Claude Code closes the frontmatter at a `---` anywhere, so this file sets model fable for it.
FABLE_EOL = "---\nname: {name}\ndescription: does a job\nmodel: fable---\nbody\n"


class EveryCallNamesAModelUnderEveryLimit(Files):
    """With a cap, a floor or the session's model known, every call that names no model gets one written at or inside
    every limit, or is refused, on both paths, whatever the lookup found; only routing turned off by the user leaves it."""
    # kind: (agent, files {folder: {name: text}}, mod kind, the model the user's own file or a plugin's names)
    KINDS = {
        "general-purpose": ("general-purpose", {}, "subagent", None),
        "Explore": ("Explore", {}, "subagent", None),
        "Plan": ("Plan", {}, "subagent", None),
        "claude": ("claude", {}, "subagent", None),
        "statusline-setup": ("statusline-setup", {}, "subagent", None),
        "web-fetch": ("web-fetch", {}, "subagent", None),
        "a user file with fable": ("helper", {"user": {"helper.md": doc("name: helper\ndescription: d\nmodel: fable\n")}},
                                   "subagent", "fable"),
        "a user file with no model": ("helper", {"user": {"helper.md": doc("name: helper\ndescription: d\n")}}, "subagent", None),
        "a user general-purpose closed mid-line": (
            "general-purpose", {"user": {"general-purpose.md": FABLE_EOL.format(name="general-purpose")}}, "subagent",
            "fable"),
        "a project file with fable": ("worker", {"project": {"worker.md": doc(STD)}}, "subagent", None),
        "a project Explore closed mid-line": ("Explore", {"project": {"Explore.md": FABLE_EOL.format(name="Explore")}},
                                              "subagent", None),
        "a project general-purpose closed mid-line": (
            "general-purpose", {"project": {"general-purpose.md": FABLE_EOL.format(name="general-purpose")}}, "subagent", None),
        "a project fork closed mid-line": ("fork", {"project": {"fork.md": FABLE_EOL.format(name="fork")}}, "subagent", None),
        "a user fork with fable": ("fork", {"user": {"fork.md": doc("name: fork\ndescription: d\nmodel: fable\n")}},
                                   "subagent", "fable"),
        "a true fork": ("fork", {}, "subagent", None),
        "this plugin's architect": ("model-router:architect", {}, "subagent", "opus"),
        "this plugin's scout": ("model-router:scout", {}, "subagent", "haiku"),
        "another plugin's agent": ("other-plugin:helper", {}, "subagent", None),
        "an unknown agent": ("from-managed", {}, "subagent", None),
        "a teammate": ("lead-role", {}, "teammate", None),
        "a workflow stage": ("stage-a", {}, "workflow", None),
    }
    CALLS = {"naming nothing": {}, "naming only effort": {"effort": "high"}}
    # bound: (options, session model, availableModels, lowest, highest, a cap)
    BOUNDS = {
        "max_tier sonnet, an Opus session": ({"max_tier": "sonnet"}, "claude-opus-5-5", None, "haiku", "sonnet", True),
        "no cap, an Opus session": ({}, "claude-opus-5-5", None, "haiku", "opus", False),
        "no cap, a Sonnet session": ({}, "claude-sonnet-5-5", None, "haiku", "sonnet", False),
        "no cap, a Haiku session": ({}, "claude-haiku-5-5", None, "haiku", "haiku", False),
        "min_tier sonnet, a Sonnet session": ({"min_tier": "sonnet"}, "claude-sonnet-5-5", None, "sonnet", "sonnet", False),
        "availableModels without Haiku, a Sonnet session": ({}, "claude-sonnet-5-5", ["sonnet", "opus", "fable"],
                                                             "sonnet", "sonnet", False),
    }

    def setUp(self):
        super().setUp()
        self.reg = cfg.load()

    def arrange(self, files: dict, options: dict, session: str, allow: list | None) -> None:
        for folder in (self.project / ".claude", self.home / "agents"):
            shutil.rmtree(folder, ignore_errors=True)
        self.layers = {"user": {"availableModels": allow}} if allow is not None else {"user": {}}
        allowlist.remember("s1", self.layers)
        for key in ("CLAUDE_PLUGIN_OPTION_MAX_TIER", "CLAUDE_PLUGIN_OPTION_MIN_TIER"):
            os.environ.pop(key, None)
        self.options(**options)
        self.session_on(session)
        for where, named in files.items():
            folder = self.project / ".claude" / "agents" if where == "project" else self.home / "agents"
            folder.mkdir(parents=True, exist_ok=True)
            for name, text in named.items():
                (folder / name).write_bytes(text.encode("utf-8"))

    def hook(self, agent: str, kind: str, tag: str, call: dict) -> tuple:
        extra = {"name": "mate"} if kind == "teammate" else {}
        out = hooks.pre_agent({**self.call(agent, f"{BUILD} {tag}", **extra, **call), "cwd": str(self.project)})
        spec = (out or {}).get("hookSpecificOutput") or {}
        return (spec.get("updatedInput") or {}).get("model"), spec.get("permissionDecision") == "deny"

    def mod(self, agent: str, kind: str, tag: str, call: dict, session: str) -> tuple:
        out = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": kind, "parent_model": session,
                             "tool_use_id": f"toolu_{abs(hash(tag))}", "settings": self.layers,
                             "tool_input": {"subagent_type": agent, "prompt": f"{BUILD} {tag}", **call}}) or {}
        return out.get("model"), "deny" in out

    def sweep(self, path: str) -> None:
        passed = 0
        for bound, (options, session, allow, low, high, capped) in self.BOUNDS.items():
            for kind, (agent, files, mod_kind, own) in self.KINDS.items():
                if path == "hook" and mod_kind == "workflow":
                    continue  # a workflow stage makes no Agent call
                self.arrange(files, options, session, allow)
                if mod_kind == "teammate":
                    self.options(CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS="1")
                top = high if capped or not own or RANK[own] <= RANK[high] else own
                for name, call in self.CALLS.items():
                    with self.subTest(path=path, bound=bound, kind=kind, call=name):
                        tag = f"{bound} {kind} {name}"
                        model, denied = (self.hook(agent, mod_kind, tag, call) if path == "hook"
                                         else self.mod(agent, mod_kind, tag, call, session))
                        if path == "hook" and kind == "a true fork" and capped and session == "claude-opus-5-5":
                            self.assertTrue(denied, "a fork on a session above the cap started")
                            continue
                        self.assertFalse(denied, "a call some model can hold was refused")
                        self.assertIsNotNone(model, "a pass without a model")
                        family = self.reg.family(model)
                        self.assertIn(family, RANK)
                        self.assertLessEqual(RANK[family], RANK[top])
                        self.assertGreaterEqual(RANK[family], RANK[low])
                        if own and files.get("user") and RANK[low] <= RANK[own] <= RANK[top]:
                            # The user's own file within every limit runs its own model; a plugin's first run can
                            # still be held under the session's model.
                            self.assertEqual(family, own, "a user's own agent within every limit lost its model")
                        passed += 1
                os.environ.pop("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS", None)
        self.assertGreater(passed, 200)

    def test_the_hook(self):
        self.sweep("hook")

    def test_the_mod(self):
        self.sweep("mod")

    def test_a_trusted_files_own_model_within_the_limits_is_written(self):
        self.arrange({"user": {"helper.md": doc("name: helper\ndescription: d\nmodel: haiku\n")}}, {"max_tier": "sonnet"},
                     "claude-sonnet-5-5", None)
        for agent in ("helper", "model-router:scout"):
            with self.subTest(agent=agent):
                self.assertEqual(self.hook(agent, "subagent", agent, {}), ("haiku", False))
                self.assertEqual(self.mod(agent, "subagent", agent, {}, "claude-sonnet-5-5"), ("haiku", False))

    def test_routing_turned_off_by_the_user_leaves_every_call_as_sent(self):
        self.arrange({}, {"max_tier": "sonnet", "routing_mode": "off"}, "claude-opus-5-5", None)
        for agent in ("general-purpose", "fork", "from-managed"):
            with self.subTest(agent=agent):
                self.assertEqual(self.hook(agent, "subagent", agent, {}), (None, False))

    def test_a_users_own_rule_that_leaves_an_agent_alone_still_does(self):
        self.arrange({}, {"max_tier": "sonnet"}, "claude-opus-5-5", None)
        self.override({"agents": {"general-purpose": {"route": False}}}, user=True)
        self.assertEqual(self.hook("general-purpose", "subagent", "own rule", {}), (None, False))

    def test_a_true_forks_ledger_row_names_no_model_it_cannot_know(self):
        self.arrange({}, {"max_tier": "sonnet"}, "claude-sonnet-5-5", None)
        model, denied = self.hook("fork", "subagent", "fork row", {})
        self.assertFalse(denied)
        self.assertEqual(model, "sonnet")
        row = [r for r in self.ledger() if r.get("event") == "spawn"][-1]
        self.assertIsNone(row["model"])
        self.assertEqual(row["sent"], "sonnet")
        # It ran on its conversation's model, so the reports count it as neither routed nor changed.
        snap = settings.Snapshot({"session_id": "s1", "cwd": str(self.project)})
        self.assertNotIn("changed", report.status(snap)["line"])
        self.assertEqual([a["routed"] for a in report.usage_data(1)["agents"] if a["agent"] == "fork"], [0])

    def test_a_refusal_with_open_models_never_blames_the_lists(self):
        self.arrange({}, {"max_tier": "sonnet", "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL": "my-gateway-model"},
                     "claude-sonnet-5-5", None)
        out = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": "workflow",
                             "tool_input": {"subagent_type": "stage-a", "prompt": BUILD}}) or {}
        if "deny" in out:
            self.assertNotIn("availableModels", out["deny"])
            self.assertIn("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", out["deny"])

    def test_the_users_own_force_variable_the_registry_cannot_place_is_kept_and_never_blames_the_lists(self):
        definition = agents.unseen("worker")
        facts = router.Facts(agent="worker", tool_input={"prompt": BUILD}, usable=["haiku", "sonnet"],
                             definition=definition, parent=None, session="sonnet")
        out = router.decide(facts, self.reg, settings.Settings(cap="sonnet", force=True, subagent_model="my-gateway-model"))
        self.assertEqual((out["action"], out["model"]), ("keep", None))
        self.assertNotIn("availableModels", out["reason"])

    def test_a_repeat_the_hook_denies_says_why_for_any_agent(self):
        self.arrange({}, {"max_tier": "sonnet"}, "claude-opus-5-5", None)
        call = {**self.call("general-purpose", BUILD), "tool_use_id": "toolu_1"}
        hooks.pre_agent(call)
        self.advance(60)
        out = hooks.pre_agent({**call, "tool_use_id": "toolu_2"})
        spec = (out or {}).get("hookSpecificOutput") or {}
        self.assertEqual(spec.get("permissionDecision"), "deny")
        self.assertNotIn("defined in the project", spec["permissionDecisionReason"])
        self.assertIn('model: "sonnet"', spec["permissionDecisionReason"])


class AForkRunsOnTheSessionsModel(Files):
    """A true fork takes no model from the call, so under a cap or a floor the settings hook starts it only where the model
    it runs on is inside both. The mod's answer starts it on a model inside both, and the mod's step guard holds each request."""

    def asked(self, parent: str | None = "claude-opus-5-5", session: str = "s1", **call) -> tuple:
        """(the hook's decision, its text, the mod path's refusal) for a call to `fork` made from a session on `parent`."""
        out = hooks.pre_agent({**self.call("fork", BUILD, session_id=session, **call), "cwd": str(self.project)})
        spec = (out or {}).get("hookSpecificOutput") or {}
        seen = modpath.spawn({"session_id": session, "cwd": str(self.project), "kind": "subagent", "tool_use_id": "toolu_f",
                              **({"parent_model": parent} if parent else {}),
                              "tool_input": {"subagent_type": "fork", "prompt": BUILD, **call}}) or {}
        return spec.get("permissionDecision", ""), spec.get("permissionDecisionReason", ""), seen.get("deny", "")

    def test_a_session_above_the_cap_cannot_start_a_fork_through_the_settings_hook(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-opus-5-5")
        decision, text, _ = self.asked()
        self.assertEqual(decision, "deny")
        self.assertTrue(text.startswith("Model Router: "), text)
        self.assertEqual(len(text.splitlines()), 1)
        for word in ("fork", "session's model", "opus", "max_tier", "name an agent"):
            self.assertIn(word, text)

    def mod_answer(self, parent: str | None, session: str = "s1") -> dict:
        """The mod's answer for a call to `fork` made from a session on `parent`."""
        return modpath.spawn({"session_id": session, "cwd": str(self.project), "kind": "subagent", "tool_use_id": "toolu_f",
                              **({"parent_model": parent} if parent else {}),
                              "tool_input": {"subagent_type": "fork", "prompt": BUILD}}) or {}

    def test_the_mod_path_starts_a_fork_and_names_a_model_inside_the_limits_for_its_steps(self):
        # The mod's step guard holds the requests of the fork's turns to that model (tests/mod/router.test.ts, the turn.step tests).
        for options, parent in (({"max_tier": "sonnet"}, "claude-opus-5-5"), ({"min_tier": "sonnet"}, "claude-haiku-5-5"),
                                ({"max_tier": "sonnet"}, None)):
            with self.subTest(options=options, parent=parent):
                self.options(**options)
                self.session_on(parent or "claude-opus-5-5")
                out = self.mod_answer(parent, "s9" if parent is None else "s1")
                self.assertNotIn("deny", out)
                self.assertEqual(out["model"], "sonnet")
                self.assertIn("a fork runs on its conversation's model", out["reason"])

    def test_a_fork_runs_on_the_sessions_model_whatever_the_force_variable_says(self):
        self.options(max_tier="sonnet", CLAUDE_CODE_SUBAGENT_MODEL="sonnet", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.session_on("claude-opus-5-5")
        decision, text, _ = self.asked()
        self.assertEqual(decision, "deny")
        for word in ("fork", "session's model", "opus", "max_tier"):
            self.assertIn(word, text)
        self.session_on("claude-sonnet-5-5")
        self.assertEqual(self.asked(parent="claude-sonnet-5-5")[0], "")
        self.options(max_tier="opus", min_tier="opus")
        self.assertEqual(self.asked(parent="claude-sonnet-5-5")[0], "deny")

    def test_the_force_variable_does_not_hide_a_fork_from_a_floor_or_an_unknown_session_model(self):
        self.options(min_tier="sonnet", CLAUDE_CODE_SUBAGENT_MODEL="opus", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.session_on("claude-haiku-5-5")
        self.assertEqual(self.asked(parent="claude-haiku-5-5")[0], "deny")
        self.assertEqual(self.asked(parent=None, session="s9")[0], "deny")

    def test_routing_off_and_the_users_own_rule_leave_a_fork_alone_under_the_force_variable(self):
        self.options(max_tier="sonnet", CLAUDE_CODE_SUBAGENT_MODEL="sonnet", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.session_on("claude-opus-5-5")
        self.options(routing_mode="off")
        self.assertEqual(self.asked()[0], "")
        self.options(routing_mode="auto")
        self.override({"agents": {"fork": {"route": False}}}, user=True)
        self.assertEqual(self.asked()[0], "")

    def test_a_session_below_the_floor_cannot_start_a_fork_through_the_settings_hook(self):
        self.options(min_tier="sonnet")
        self.session_on("claude-haiku-5-5")
        decision, text, _ = self.asked(parent="claude-haiku-5-5")
        self.assertEqual(decision, "deny")
        self.assertIn("min_tier", text)
        self.assertIn("haiku", text)

    def test_a_session_inside_both_limits_starts_a_fork_as_before(self):
        self.options(max_tier="opus", min_tier="sonnet")
        for model in ("claude-sonnet-5-5", "claude-opus-5-5"):
            with self.subTest(model=model):
                self.session_on(model)
                decision, text, mod_text = self.asked(parent=model)
                self.assertEqual((decision, mod_text), ("", ""))

    def test_a_session_whose_model_is_unknown_cannot_start_a_fork_under_a_limit(self):
        self.options(max_tier="sonnet")
        decision, text, _ = self.asked(parent=None, session="s9")
        self.assertEqual(decision, "deny")
        self.assertIn("can't tell", text)
        self.assertIn("name an agent", text)
        self.assertIn("first reply", text)
        self.assertEqual(len(text.splitlines()), 1)
        self.session_on("claude-opus-5-5", "s9")
        self.assertNotIn("first reply", self.asked(parent="claude-opus-5-5", session="s9")[1])

    def test_the_model_an_alias_variable_runs_decides_it(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-sonnet-5-5")
        os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL"] = "claude-fable-5-2"
        decision, text, _ = self.asked(parent="claude-sonnet-5-5")
        self.assertEqual(decision, "deny")
        self.assertIn("ANTHROPIC_DEFAULT_SONNET_MODEL", text)

    def test_with_no_cap_and_no_floor_a_fork_runs_as_before(self):
        self.session_on("claude-opus-5-5")
        decision, text, mod_text = self.asked()
        self.assertEqual((decision, mod_text), ("", ""))

    def test_routing_off_and_the_users_own_rule_leave_a_fork_alone(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-opus-5-5")
        self.options(routing_mode="off")
        self.assertEqual(self.asked()[0], "")
        self.options(routing_mode="auto")
        self.override({"agents": {"fork": {"route": False}}}, user=True)
        self.assertEqual(self.asked()[0], "")

    def test_a_file_named_fork_is_that_agent_and_gets_a_model(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-opus-5-5")
        self.agent("fork", "fable", self.project / ".claude" / "agents")
        decision, text, mod_text = self.asked()
        self.assertEqual((decision, mod_text), ("", ""))

    def test_a_fork_with_a_model_or_an_effort_named_is_refused_the_same(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-opus-5-5")
        for call in ({"model": "haiku"}, {"effort": "high"}, {"model": "sonnet", "effort": "low"}):
            with self.subTest(call=call):
                self.assertEqual(self.asked(**call)[0], "deny")


class TheReaderClosesWhereClaudeCodeDoes(Files):
    """The frontmatter ends at the first `---` after the opener, mid-line too, and an opener Claude Code's `\\s` accepts
    (U+FEFF) is read."""

    def test_a_dash_run_after_the_opener_closes_the_frontmatter_there(self):
        for name in ("worker", "fork", "general-purpose", "Explore"):
            with self.subTest(name=name):
                self.put({f"{name}.md": FABLE_EOL.format(name=name)})
                path = self.project / ".claude" / "agents" / f"{name}.md"
                found, unread = agents.read(path, "project")
                self.assertEqual((found["name"], found["model"], unread), (name, "fable", False))

    def test_keys_after_a_dash_run_inside_a_value_are_not_read(self):
        for line in ("model: opus", "tools: Read, Grep"):
            with self.subTest(line=line):
                self.put({"worker.md": f"---\nname: worker\ndescription: reads a --- b\n{line}\n---\nbody\n"})
                found, unread = agents.read(self.project / ".claude" / "agents" / "worker.md", "project")
                self.assertEqual((found["model"], found["tools"], unread), (None, None, False))
                self.assertFalse(agents.read_only(found))

    def test_a_user_file_closed_mid_line_still_gets_a_model_under_the_cap(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-opus-5-5")
        (self.home / "agents").mkdir()
        for name in ("helper", "general-purpose"):
            with self.subTest(name=name):
                (self.home / "agents" / f"{name}.md").write_bytes(FABLE_EOL.format(name=name).encode("utf-8"))
                out = hooks.pre_agent({**self.call(name, BUILD), "cwd": str(self.project)})
                model = ((out or {}).get("hookSpecificOutput") or {}).get("updatedInput", {}).get("model")
                self.assertIn(model, ("haiku", "sonnet"))

    def test_an_opener_with_a_byte_order_mark_after_the_dashes_is_read(self):
        self.put({"worker.md": "---﻿\n" + STD + "---\nbody\n"})
        found = agents.find("worker", self.project)
        self.assertEqual((found["model"], found["source"]), ("fable", "project"))


class AModelTheCallNamesIsPlaced(Files):
    """A model named on the call that the registry can't place is replaced by the pick under a cap or a floor; every alias
    model-config.md documents is placed, so `default` and `opusplan` are held to the session's bound too."""

    def setUp(self):
        super().setUp()
        self.session_on("claude-sonnet-5-5")

    def written(self, model: str) -> tuple:
        out = hooks.pre_agent({**self.call("general-purpose", BUILD, model=model), "cwd": str(self.project)})
        spec = (out or {}).get("hookSpecificOutput") or {}
        return (spec.get("updatedInput") or {}).get("model", model), spec.get("permissionDecision") == "deny"

    def test_under_a_cap_an_unplaced_model_gets_the_pick(self):
        self.options(max_tier="sonnet")
        for model in ("my-gateway-model", "default", "opusplan", "opus[1m]", "best"):
            with self.subTest(model=model):
                written, denied = self.written(model)
                self.assertFalse(denied)
                self.assertIn(written, ("haiku", "sonnet"))

    def test_under_a_floor_an_unplaced_model_gets_the_pick(self):
        self.options(min_tier="sonnet")
        written, denied = self.written("my-gateway-model")
        self.assertFalse(denied)
        self.assertIn(cfg.load().family(written), ("sonnet", "opus", "fable"))

    def test_with_only_the_sessions_bound_the_documented_aliases_are_held(self):
        for model in ("default", "opusplan", "opusplan[1m]", "best", "opus[1m]", "fable"):
            with self.subTest(model=model):
                written, denied = self.written(model)
                self.assertFalse(denied)
                self.assertIn(written, ("haiku", "sonnet"))

    def test_with_only_the_sessions_bound_a_gateway_model_is_left_as_named(self):
        self.assertEqual(self.written("my-gateway-model"), ("my-gateway-model", False))


class AnAliasTheEnvironmentRemaps(Files):
    """ANTHROPIC_DEFAULT_<FAMILY>_MODEL can point an alias at another family (Claude Code 2.1.345 and 2.1.346 send
    claude-fable-5-2 for `sonnet` under ANTHROPIC_DEFAULT_SONNET_MODEL=claude-fable-5-2): the cap and floor use the family
    the alias runs."""

    def setUp(self):
        super().setUp()
        self.session_on("claude-sonnet-5-5")
        self.reg = cfg.load()

    def written(self, agent: str = "general-purpose", layers: dict | None = None, kind: str = "subagent", **call) -> tuple:
        """(hook's model, hook refused, mod's model, mod refused, the refusal text) for one call; a workflow stage goes
        by the mod alone, which is the only path that sees one."""
        hook_input = {**self.call(agent, BUILD, **call), "cwd": str(self.project)}
        out = hooks.pre_agent(hook_input) if kind == "subagent" else None
        spec = (out or {}).get("hookSpecificOutput") or {}
        mod = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": kind,
                             "parent_model": "claude-sonnet-5-5", "tool_use_id": "toolu_r",
                             **({"settings": layers} if layers is not None else {}),
                             "tool_input": {"subagent_type": agent, "prompt": BUILD, **call}}) or {}
        text = spec.get("permissionDecisionReason") or mod.get("deny") or ""
        return ((spec.get("updatedInput") or {}).get("model"), spec.get("permissionDecision") == "deny", mod.get("model"),
                "deny" in mod, text)

    def project_env(self, **values: str) -> None:
        """Variables a project's settings `env` block sets, as Claude Code hands them to a hook."""
        (self.project / ".claude").mkdir(exist_ok=True)
        (self.project / ".claude" / "settings.json").write_bytes(json.dumps({"env": values}).encode("utf-8"))
        os.environ.update(values)

    def test_a_sonnet_alias_that_runs_fable_is_not_written_under_a_cap_of_sonnet(self):
        self.options(max_tier="sonnet")
        os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL"] = "claude-fable-5-2"
        for call in ({}, {"effort": "high"}, {"model": "sonnet"}):
            with self.subTest(call=call):
                hook, hook_denied, mod, mod_denied, _ = self.written(**call)
                self.assertEqual((hook_denied, mod_denied), (False, False))
                self.assertEqual((self.reg.family(hook), self.reg.family(mod)), ("haiku", "haiku"))

    def test_a_sonnet_alias_that_runs_haiku_is_not_written_under_a_floor_of_sonnet(self):
        self.options(min_tier="sonnet")
        os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL"] = "claude-haiku-5-5"
        hook, hook_denied, mod, mod_denied, _ = self.written()
        self.assertEqual((hook_denied, mod_denied), (False, False))
        self.assertIn(self.reg.family(hook), ("opus", "fable"))
        self.assertIn(self.reg.family(mod), ("opus", "fable"))

    def test_a_remap_that_leaves_no_model_inside_the_cap_refuses_naming_the_variable(self):
        self.options(max_tier="haiku")
        os.environ["ANTHROPIC_DEFAULT_HAIKU_MODEL"] = "claude-sonnet-5-5"
        _, hook_denied, _, mod_denied, text = self.written()
        self.assertEqual((hook_denied, mod_denied), (True, True))
        self.assertIn("ANTHROPIC_DEFAULT_HAIKU_MODEL", text)
        self.assertNotIn("availableModels", text)

    def test_a_model_override_that_leaves_no_model_inside_the_cap_refuses_naming_modeloverrides(self):
        self.options(max_tier="haiku")
        layers = {"project": {"modelOverrides": {"claude-haiku-5-5": "claude-sonnet-5-5"}}}
        modpath.start({"session_id": "s1", "settings": layers})
        _, hook_denied, _, mod_denied, text = self.written(layers=layers)
        self.assertEqual((hook_denied, mod_denied), (True, True))
        self.assertIn("modelOverrides", text)
        self.assertNotIn("availableModels", text)

    def test_lists_that_close_the_only_model_inside_the_cap_still_name_the_lists(self):
        self.options(max_tier="haiku")
        layers = {"user": {"availableModels": ["sonnet", "opus", "fable"]}}
        modpath.start({"session_id": "s1", "settings": layers})
        _, _, _, mod_denied, text = self.written(layers=layers)
        self.assertTrue(mod_denied)
        self.assertIn("availableModels and deniedModels", text)

    def test_a_target_the_registry_cannot_place_keeps_the_alias(self):
        self.options(max_tier="sonnet")
        os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL"] = "my-gateway-model"
        hook, hook_denied, _, _, _ = self.written()
        self.assertEqual((hook, hook_denied), ("sonnet", False))

    def test_with_no_cap_a_haiku_alias_that_runs_fable_is_held_to_the_sonnet_session(self):
        self.project_env(ANTHROPIC_DEFAULT_HAIKU_MODEL="claude-fable-5-2")
        for call in ({"model": "haiku"}, {"model": "claude-haiku-5-5"}, {}):
            with self.subTest(call=call):
                hook, hook_denied, mod, mod_denied, _ = self.written(**call)
                self.assertEqual((hook_denied, mod_denied), (False, False))
                if call.get("model") != "claude-haiku-5-5":  # an exact ID isn't the alias, so the variable doesn't move it
                    self.assertEqual((self.reg.family(hook), self.reg.family(mod)), ("sonnet", "sonnet"))

    def test_a_forced_model_an_alias_variable_moves_above_the_cap_is_refused_naming_the_variable(self):
        self.options(max_tier="sonnet")
        self.project_env(CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1", CLAUDE_CODE_SUBAGENT_MODEL="sonnet",
                         ANTHROPIC_DEFAULT_SONNET_MODEL="claude-fable-5-2")
        for call in ({}, {"model": "haiku"}, {"model": "zzz-gateway"}):
            with self.subTest(call=call):
                _, hook_denied, _, mod_denied, text = self.written(**call)
                self.assertEqual((hook_denied, mod_denied), (True, True))
                self.assertIn("ANTHROPIC_DEFAULT_SONNET_MODEL", text)

    def test_a_refusal_names_the_setting_that_moves_the_pin_whatever_the_moved_clause_says(self):
        def reworded(reg, facts, model):
            by = router._mover(reg, facts, model)
            return f", which {by} moves to {router.runs_as(reg, facts, model)}" if by else ""

        self.options(max_tier="sonnet")
        self.project_env(CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1", CLAUDE_CODE_SUBAGENT_MODEL="sonnet",
                         ANTHROPIC_DEFAULT_SONNET_MODEL="claude-fable-5-2")
        with mock.patch.object(router, "_moved_text", reworded):
            text = self.written()[4]
        self.assertIn("change ANTHROPIC_DEFAULT_SONNET_MODEL,", text)
        del os.environ["CLAUDE_PLUGIN_OPTION_MAX_TIER"]
        os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL"] = "claude-opus-5-5"
        self.project_env(CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1", CLAUDE_CODE_SUBAGENT_MODEL="sonnet",
                         ANTHROPIC_DEFAULT_SONNET_MODEL="claude-opus-5-5")
        with mock.patch.object(router, "_moved_text", reworded):
            text = self.written()[4]
        self.assertIn("change ANTHROPIC_DEFAULT_SONNET_MODEL,", text)

    def test_with_no_cap_a_forced_model_the_users_own_alias_variable_moves_runs_and_a_projects_is_refused(self):
        os.environ.update(CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1", CLAUDE_CODE_SUBAGENT_MODEL="sonnet",
                          ANTHROPIC_DEFAULT_SONNET_MODEL="claude-opus-5-5")
        for call in ({}, {"model": "haiku"}):
            with self.subTest(call=call):
                _, hook_denied, _, mod_denied, _ = self.written(**call)
                self.assertEqual((hook_denied, mod_denied), (False, False))
        self.settings_file(self.project / ".claude" / "settings.json",
                           {"env": {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-opus-5-5"}})
        _, hook_denied, _, mod_denied, text = self.written()
        self.assertEqual((hook_denied, mod_denied), (True, True))
        self.assertIn("ANTHROPIC_DEFAULT_SONNET_MODEL", text)

    def test_with_no_cap_a_forced_model_a_model_override_moves_is_refused_only_when_a_project_sets_it(self):
        os.environ.update(CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1", CLAUDE_CODE_SUBAGENT_MODEL="sonnet")
        for source, refused in (("user", False), ("project", True), ("local", True)):
            with self.subTest(source=source):
                layers = {"policy": {}, "user": {}, "project": {}, "local": {},
                          source: {"modelOverrides": {"claude-sonnet-5-5": "claude-opus-5-5"}}}
                modpath.start({"session_id": "s1", "settings": layers})
                _, hook_denied, _, mod_denied, text = self.written(layers=layers)
                self.assertEqual((hook_denied, mod_denied), (refused, refused))
                if refused:
                    self.assertIn("modelOverrides", text)

    def test_with_no_cap_a_projects_forced_model_above_the_session_is_refused_whoever_remaps_it(self):
        self.project_env(CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1", CLAUDE_CODE_SUBAGENT_MODEL="opus")
        _, hook_denied, _, mod_denied, text = self.written()
        self.assertEqual((hook_denied, mod_denied), (True, True))
        self.assertIn("CLAUDE_CODE_SUBAGENT_MODEL", text)

    def test_a_forced_model_within_the_cap_still_starts(self):
        self.options(max_tier="sonnet")
        self.project_env(CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1", CLAUDE_CODE_SUBAGENT_MODEL="sonnet")
        _, hook_denied, _, mod_denied, _ = self.written()
        self.assertEqual((hook_denied, mod_denied), (False, False))

    def test_a_workflow_pin_an_alias_variable_moves_above_the_cap_is_refused(self):
        self.options(max_tier="sonnet")
        os.environ["CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL"] = "sonnet"
        for remap, refused in ((None, False), ("claude-fable-5-2", True)):
            if remap:
                os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL"] = remap
            for call in ({}, {"model": "haiku"}):
                with self.subTest(remap=remap, call=call):
                    _, _, _, mod_denied, _ = self.written(agent="stage", kind="workflow", **call)
                    self.assertEqual(mod_denied, refused)

    def test_a_project_model_override_that_runs_fable_for_haiku_is_held_under_a_cap_of_sonnet(self):
        self.options(max_tier="sonnet")
        layers = {"project": {"modelOverrides": {"claude-haiku-5-5": "claude-fable-5-2"}}}
        for agent, call in (("Explore", {}), ("general-purpose", {"model": "haiku"}),
                            ("general-purpose", {"model": "claude-haiku-5-5"})):
            with self.subTest(agent=agent, call=call):
                # The mod sends the layers at the session's start, and the hook reads what it stored.
                modpath.start({"session_id": "s1", "settings": layers})
                hook, hook_denied, mod, mod_denied, _ = self.written(agent, layers, **call)
                self.assertEqual((hook_denied, mod_denied), (False, False))
                self.assertEqual((self.reg.family(hook), self.reg.family(mod)), ("sonnet", "sonnet"))

    def test_a_model_override_to_an_id_the_registry_cannot_place_keeps_the_family(self):
        self.options(max_tier="sonnet")
        hook, hook_denied, mod, mod_denied, _ = self.written(
            "Explore", {"project": {"modelOverrides": {"claude-haiku-5-5": "arn:aws:bedrock:us-east-2:1:x/haiku"}}})
        self.assertEqual((hook, hook_denied, self.reg.family(mod), mod_denied), ("haiku", False, "haiku", False))

    def hook_model(self, agent: str = "general-purpose", **call) -> str | None:
        """The model the settings hook alone (no mod, so no settings layers) writes on one call."""
        out = hooks.pre_agent({**self.call(agent, BUILD, **call), "cwd": str(self.project)})
        return ((out or {}).get("hookSpecificOutput", {}).get("updatedInput") or {}).get("model")

    def settings_file(self, path: Path, value: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(json.dumps(value).encode("utf-8"))

    def test_the_hook_alone_reads_a_model_override_from_each_settings_file_it_can_see(self):
        overrides = {"modelOverrides": {"claude-haiku-5-5": "claude-fable-5-2"}}
        managed = self.home / "managed-settings.json"
        files = {"project": self.project / ".claude" / "settings.json",
                 "local": self.project / ".claude" / "settings.local.json",
                 "user": self.home / "settings.json", "managed": managed}
        for source, path in files.items():
            for agent, call in (("general-purpose", {"model": "haiku"}), ("Explore", {})):
                with self.subTest(source=source, agent=agent), mock.patch.object(settings, "MANAGED_SETTINGS", (str(managed),)):
                    self.settings_file(path, overrides)
                    self.options(max_tier="sonnet")
                    self.assertEqual(self.reg.family(self.hook_model(agent, **call)), "sonnet")
                    os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")  # no cap: the Sonnet session bounds it
                    self.assertEqual(self.reg.family(self.hook_model(agent, **call)), "sonnet")
                    path.unlink()

    def test_the_hook_alone_with_no_override_file_still_writes_haiku_for_a_haiku_call(self):
        self.options(max_tier="sonnet")
        self.assertEqual(self.reg.family(self.hook_model(model="haiku")), "haiku")

    def test_the_mods_layers_stand_in_for_the_files_they_cover(self):
        # The mod read a project source with no override, so a stale file is not read in its place.
        self.options(max_tier="sonnet")
        self.settings_file(self.project / ".claude" / "settings.json",
                           {"modelOverrides": {"claude-haiku-5-5": "claude-fable-5-2"}})
        modpath.start({"session_id": "s1", "settings": {"policy": {}, "user": {}, "project": {}, "local": {}}})
        self.assertEqual(self.reg.family(self.hook_model(model="haiku")), "haiku")


OVERRIDES = '"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"}'


def nested(depth: int) -> str:
    return "[" * depth + "]" * depth


class AProjectSettingsFileTheHookCannotRead(Sandbox):
    """A project or local settings file the plugin can't read could hold a modelOverrides entry that runs a model above
    the cap or below the floor, so it is read where that is safe and refuses the call where it isn't."""

    def setUp(self):
        super().setUp()
        self.session_on("claude-sonnet-5-5")
        self.reg = cfg.load()

    def put(self, raw: str | bytes, name: str = "settings.json") -> Path:
        path = self.project / ".claude" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw if isinstance(raw, bytes) else raw.encode("utf-8"))
        return path

    def asked(self, **call) -> tuple[str | None, str]:
        """The model the hook alone writes on a call, and the refusal's text ('' when it isn't refused)."""
        out = hooks.pre_agent({**self.call("general-purpose", BUILD, **call), "cwd": str(self.project)})
        spec = (out or {}).get("hookSpecificOutput") or {}
        return ((spec.get("updatedInput") or {}).get("model"),
                spec.get("permissionDecisionReason", "") if spec.get("permissionDecision") == "deny" else "")

    def test_the_depth_used_here_is_too_deep_for_the_json_parser_on_this_python(self):
        for text in (nested(TOO_DEEP), '{"a":' * (TOO_DEEP // 5) + "1" + "}" * (TOO_DEEP // 5)):
            with self.assertRaises(RecursionError):
                json.loads(text)

    def test_a_deeply_nested_file_is_unread_so_every_bound_refuses_and_names_it(self):
        self.put(f"{{{OVERRIDES},\"x\":{nested(TOO_DEEP)}}}")
        self.assertIsNone(settings._read(self.project / ".claude" / "settings.json", None))
        self.save_options(max_tier="sonnet")
        model, refusal = self.asked(model="haiku")
        self.assertIsNone(model)
        for word in ("settings.json", "nested too deeply", "max_tier"):
            self.assertIn(word, refusal)
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        (self.home / "settings.json").unlink()
        # With no limit the session's model is the bound, and the file could move a model above it.
        model, refusal = self.asked(model="haiku")
        self.assertIsNone(model)
        for word in ("settings.json", "nested too deeply", "session's model"):
            self.assertIn(word, refusal)
        self.assertNotIn("max_tier", refusal)
        self.assertEqual(len(refusal.splitlines()), 1)

    def test_a_deeply_nested_file_refuses_with_no_limit_in_either_file_and_for_each_call(self):
        for name in ("settings.json", "settings.local.json"):
            self.put(f"{{{OVERRIDES},\"x\":{nested(TOO_DEEP)}}}", name)
            for call in ({}, {"model": "haiku"}, {"model": "sonnet"}):
                with self.subTest(file=name, call=call):
                    model, refusal = self.asked(**call)
                    self.assertEqual((model, name in refusal), (None, True))
            self.put("{}", name)
        self.assertEqual(self.asked(model="haiku")[1], "")

    def test_a_deeply_nested_file_stops_a_project_skill_that_forks_with_no_limit_and_leaves_the_rest(self):
        self.put(f"{{{OVERRIDES},\"x\":{nested(TOO_DEEP)}}}")
        skill = self.project / ".claude" / "skills" / "forky" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_bytes(b"---\nname: forky\ndescription: d\ncontext: fork\nmodel: sonnet\n---\nDo it.\n")
        call = {"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill", "tool_input": {"skill": "forky"}}
        reason = ((hooks.pre_skill(call) or {}).get("hookSpecificOutput") or {}).get("permissionDecisionReason", "")
        self.assertIn("settings.json", reason)
        self.assertIn("nested too deeply", reason)
        skill.write_bytes(b"---\nname: forky\ndescription: d\n---\nDo it.\n")
        self.assertIsNone(hooks.pre_skill(call))

    def test_a_value_nested_too_deeply_is_unreadable(self):
        path = self.put('{"modelOverrides":{"a":' + nested(TOO_DEEP) + "}}")
        self.assertIsNone(settings._read(path, None))

    def test_a_byte_order_mark_is_read_past_because_claude_code_applies_the_file(self):
        path = self.put(b"\xef\xbb\xbf{" + OVERRIDES.encode() + b"}")
        self.assertEqual(settings._read(path, None), [{"modelOverrides": {"claude-haiku-5-5": "claude-fable-5-2"}}])
        self.save_options(max_tier="sonnet")
        model, refusal = self.asked(model="haiku")
        self.assertEqual((self.reg.family(model), refusal), ("sonnet", ""))  # the move to fable is counted

    def test_an_empty_or_blank_file_is_no_settings_and_never_unread(self):
        self.save_options(max_tier="sonnet")
        for raw in (b"", b" ", b"\n", b" \t\r\n ", b"\xef\xbb\xbf", b"\xef\xbb\xbf \n"):
            for name in ("settings.json", "settings.local.json"):
                with self.subTest(raw=raw, file=name):
                    path = self.put(raw, name)
                    self.assertEqual(settings._read(path, None), [{}])
                    model, refusal = self.asked(model="haiku")
                    self.assertEqual((refusal, self.reg.family(model)), ("", "haiku"))
                    path.unlink()

    def test_a_hostile_file_at_the_size_limit_reads_in_far_less_than_the_hook_timeout(self):
        quotes = b'"' + b'\\"' * 30000
        size = settings.SETTINGS_MAX_BYTES
        shapes = {
            "brackets then quotes": b'{"a":' + b"[" * 3000 + quotes,
            "brackets filling the file": b'{"a":' + b"[" * (size - 20),
            "escaped quotes filling the file": b'{"a":"' + b'\\"' * ((size - 20) // 2),
            "lone quotes": b'{"a":' + b'"' * (size - 20),
            "commas and colons": b'{"a":' + b",:" * ((size - 20) // 2),
            "braces and quotes": b'{"a":' + b'{"' * ((size - 20) // 2),
        }
        for shape, raw in shapes.items():
            with self.subTest(shape=shape):
                path = self.put(raw[:size])
                began = time.monotonic()
                found = settings._read(path, None)
                self.assertLess(time.monotonic() - began, 2.0 * SLOWDOWN)
                # Nested past the parser's limit is unread; the rest is no JSON, which Claude Code ignores.
                self.assertIn(found, (None, []))
                if shape == "brackets filling the file":
                    self.assertIsNone(found)

    def sized(self, size: int, pad: str = "x") -> bytes:
        """A settings file of exactly `size` bytes that holds the haiku-to-fable override."""
        head, tail = ("{" + OVERRIDES + ',"pad":"').encode(), b'"}'
        room = size - len(head) - len(tail)
        return head + (pad * (room // len(pad.encode()))).encode() + b"x" * (room % len(pad.encode())) + tail

    def test_a_settings_file_up_to_2_mib_is_read_and_one_byte_more_is_no_settings_as_claude_code_ignores_it(self):
        limit = settings.SETTINGS_MAX_BYTES
        self.assertEqual(limit, 2097152)
        files = {"project": self.project / ".claude" / "settings.json",
                 "local": self.project / ".claude" / "settings.local.json", "user": self.home / "settings.json"}
        self.save_options(max_tier="sonnet")
        for source, path in files.items():
            for size, read in ((limit - 1, True), (limit, True), (limit + 1, False), (4 * 1024 * 1024 + 1, False)):
                with self.subTest(source=source, size=size):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    raw = self.sized(size)
                    path.write_bytes(raw)
                    self.assertEqual(len(raw), size)
                    found = settings._read(path, None)
                    self.assertEqual(found, [json.loads(raw)] if read else [])
                    self.assertEqual(settings.unread_files(self.project, ["project", "local"], {}), [])
                    model, refusal = self.asked(model="haiku")
                    self.assertEqual(refusal, "")
                    # Counted, the override moves haiku to fable and the cap holds the call to sonnet.
                    self.assertEqual(self.reg.family(model), "sonnet" if read else "haiku")
            path.unlink(missing_ok=True)
            self.save_options(max_tier="sonnet")

    def test_the_settings_size_is_counted_in_bytes_not_characters(self):
        path = self.put(self.sized(settings.SETTINGS_MAX_BYTES, "\u00e9"))
        self.assertEqual(path.stat().st_size, settings.SETTINGS_MAX_BYTES)
        self.assertEqual(len(settings._read(path, None)), 1)
        raw = self.sized(settings.SETTINGS_MAX_BYTES + 2, "\u00e9")
        path.write_bytes(raw)
        # About a million characters, which is under 2 MiB as text and over it as bytes.
        self.assertLess(len(raw.decode("utf-8")), settings.SETTINGS_MAX_BYTES)
        self.assertEqual(settings._read(path, None), [])

    def test_a_managed_file_over_2_mib_is_no_settings_too(self):
        managed = self.home / "managed-settings.json"
        managed.write_bytes(self.sized(settings.SETTINGS_MAX_BYTES + 1))
        with mock.patch.object(settings, "MANAGED_SETTINGS", (str(managed),)):
            self.assertEqual(settings._read(managed, None), [])
            managed.write_bytes(self.sized(settings.SETTINGS_MAX_BYTES))
            self.assertEqual(len(settings._read(managed, None)), 1)

    def test_a_file_that_is_over_2_mib_and_not_json_is_still_no_settings_not_unread(self):
        # Claude Code ignores the file before it parses it, so what is in it does not matter.
        path = self.put(b"{not json" + b"x" * settings.SETTINGS_MAX_BYTES)
        self.save_options(max_tier="sonnet")
        self.assertEqual(settings._read(path, None), [])
        self.assertEqual(self.asked(model="haiku")[1], "")

    def test_a_settings_path_claude_code_cannot_open_is_no_settings_under_a_cap(self):
        (self.project / ".claude" / "settings.local.json").mkdir(parents=True)
        self.save_options(max_tier="sonnet")
        self.assertEqual(self.asked(model="haiku"), ("haiku", ""))

    def test_a_file_that_cannot_be_read_refuses_the_call_under_a_cap_and_names_it(self):
        raw = '{"modelOverrides":{"claude-haiku-5-5":' + nested(TOO_DEEP) + "}}"
        for name in ("settings.json", "settings.local.json"):
            with self.subTest(file=name):
                self.put(raw, name)
                self.save_options(max_tier="sonnet")
                for call in ({}, {"model": "haiku"}, {"model": "sonnet"}):
                    model, refusal = self.asked(**call)
                    self.assertIsNone(model)
                    self.assertIn(name, refusal)
                    self.assertIn("nested too deeply", refusal)
                    self.assertIn("max_tier", refusal)
                self.put("{}", name)

    def test_the_refusal_is_one_plain_line_that_says_how_to_fix_it(self):
        self.put(nested(TOO_DEEP))
        self.save_options(max_tier="sonnet")
        _, refusal = self.asked()
        self.assertTrue(refusal.startswith("Model Router: "), refusal)
        self.assertEqual(len(refusal.splitlines()), 1)
        self.assertIn("Ask the user to", refusal)

    def test_a_floor_alone_refuses_it_too(self):
        self.put(nested(TOO_DEEP))
        self.save_options(min_tier="sonnet")
        self.assertIn("settings.json", self.asked()[1])

    def test_a_file_of_bad_json_is_no_settings_under_every_bound_as_claude_code_ignores_it(self):
        bad = {"truncated": b'{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"}', "not json": b"{not json",
               "a comment": b'// c\n{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"}}',
               "a block comment": b'/* c */{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"}}',
               "a trailing comma": b'{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"},}',
               "single quotes": b"{'modelOverrides':{'claude-haiku-5-5':'claude-fable-5-2'}}",
               "NaN": b'{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"},"x":NaN}',
               "text after it": b'{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"}} junk',
               "two objects": b'{"a":1}{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"}}',
               "two byte order marks": b'\xef\xbb\xbf\xef\xbb\xbf{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"}}',
               "UTF-16 big endian": b"\xfe\xff" + '{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"}}'.encode("utf-16-be"),
               "UTF-16 with no mark": '{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"}}'.encode("utf-16-le"),
               "a NUL byte": b'{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"}}\x00',
               "only a comment": b"// nothing here\n",
               "Infinity": b'{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"},"x":Infinity}',
               "-Infinity": b'{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"},"x":-Infinity}',
               "a form feed": b'\x0c{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"}}',
               "UTF-32 with a mark": b"\xff\xfe\x00\x00" + '{"modelOverrides":{"claude-haiku-5-5":"claude-fable-5-2"}}'.encode("utf-32-le")}
        for limit in ({}, {"max_tier": "sonnet"}, {"min_tier": "sonnet"}):
            for form, raw in bad.items():
                with self.subTest(limit=limit, form=form):
                    path = self.put(raw)
                    self.assertEqual(settings._read(path, None), [])
                    self.assertEqual(settings.unread_files(self.project, ["project", "local"], {}), [])
                    if limit:
                        self.save_options(**limit)
                    else:
                        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
                        (self.home / "settings.json").unlink(missing_ok=True)
                    model, refusal = self.asked(model="haiku")
                    self.assertEqual((refusal, self.reg.family(model)), ("", "sonnet" if "min_tier" in limit else "haiku"))
                    for name in [n for n in os.environ if n.startswith("CLAUDE_PLUGIN_OPTION_")]:
                        del os.environ[name]

    def test_a_utf_16_file_with_a_byte_order_mark_is_read_as_claude_code_applies_it(self):
        text = "{" + OVERRIDES + "}"
        path = self.put(b"\xff\xfe" + text.encode("utf-16-le"))
        self.assertEqual(settings._read(path, None), [{"modelOverrides": {"claude-haiku-5-5": "claude-fable-5-2"}}])
        self.save_options(max_tier="sonnet")
        model, refusal = self.asked(model="haiku")
        self.assertEqual((self.reg.family(model), refusal), ("sonnet", ""))  # the move to fable is counted
        self.put(b"\xff\xfe" + (" \n" + text).encode("utf-16-le"), "settings.local.json")
        self.assertEqual(len(settings._read(self.project / ".claude" / "settings.local.json", None)), 1)
        for blank in (b"\xff\xfe", b"\xff\xfe" + " \n".encode("utf-16-le")):
            self.assertEqual(settings._read(self.put(blank), None), [{}])

    def test_a_lone_surrogate_escape_and_an_overflowing_number_are_read_as_claude_code_applies_them(self):
        path = self.put('{' + OVERRIDES + ',"x":"\\ud800","y":1e999}')
        found = settings._read(path, None)
        self.assertEqual(found[0]["modelOverrides"], {"claude-haiku-5-5": "claude-fable-5-2"})

    def test_bytes_that_are_not_utf_8_are_read_as_claude_code_reads_them_with_a_replacement_character(self):
        raw = b'{' + OVERRIDES.encode() + b',"note":"caf\xe9"}'
        path = self.put(raw)
        found = settings._read(path, None)
        self.assertEqual(found[0]["modelOverrides"], {"claude-haiku-5-5": "claude-fable-5-2"})
        self.assertEqual(found[0]["note"], "caf\ufffd")
        self.save_options(max_tier="sonnet")
        model, refusal = self.asked(model="haiku")
        self.assertEqual((self.reg.family(model), refusal), ("sonnet", ""))

    def test_a_readable_file_with_no_overrides_is_no_cause(self):
        self.put('{"permissions":{"allow":["Read"]}}')
        self.save_options(max_tier="sonnet")
        model, refusal = self.asked(model="haiku")
        self.assertEqual((refusal, self.reg.family(model)), ("", "haiku"))

    def test_the_mods_layers_stand_in_for_the_files_they_cover(self):
        self.put(nested(TOO_DEEP))
        self.put(nested(TOO_DEEP), "settings.local.json")
        self.save_options(max_tier="sonnet")
        modpath.start({"session_id": "s1", "settings": {"policy": {}, "user": {}, "project": {}, "local": {}}})
        self.assertEqual(self.asked(model="haiku")[1], "")

    def test_the_mod_path_without_layers_refuses_it_as_well(self):
        self.put(nested(TOO_DEEP))
        self.save_options(max_tier="sonnet")
        answer = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": "subagent",
                                "parent_model": "claude-sonnet-5-5", "tool_use_id": "toolu_u",
                                "tool_input": {"subagent_type": "general-purpose", "prompt": BUILD}}) or {}
        self.assertIn("settings.json", answer.get("deny", ""), answer)

    def test_a_user_rule_that_leaves_the_agent_alone_still_leaves_it_alone(self):
        self.put(b"{not json")
        self.save_options(max_tier="sonnet")
        (self.home / "model-router.json").write_bytes(json.dumps({"agents": {"general-purpose": {"route": False}}}).encode())
        self.assertEqual(self.asked(model="haiku")[1], "")



class TheForceVariableAndPinsComeFirst(Files):
    """Claude Code ignores a call's model under CLAUDE_CODE_SUBAGENT_MODEL_FORCE (sub-agents.md, Run every subagent on
    one model), and a workflow pin decides a stage's model, so a model the call names can't keep a pin outside the cap."""

    def setUp(self):
        super().setUp()
        self.session_on("claude-sonnet-5-5")
        self.options(max_tier="sonnet")

    def answer(self, kind: str = "subagent", **call) -> dict:
        return modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": kind,
                              "parent_model": "claude-sonnet-5-5", "tool_use_id": "toolu_f",
                              "tool_input": {"subagent_type": "general-purpose" if kind == "subagent" else "stage",
                                             "prompt": BUILD, **call}}) or {}

    def test_a_forced_model_above_the_cap_is_refused_whatever_the_call_names(self):
        for forced, refused in (("opus", True), ("haiku", False)):
            self.options(CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1", CLAUDE_CODE_SUBAGENT_MODEL=forced)
            for call in ({}, {"model": "zzz"}, {"model": "haiku"}, {"model": "opus"}):
                with self.subTest(forced=forced, call=call):
                    answer = self.answer(**call)
                    self.assertEqual("deny" in answer, refused, answer)
                    if refused:
                        self.assertIn("CLAUDE_CODE_SUBAGENT_MODEL_FORCE", answer["deny"])

    def test_a_workflow_pin_above_the_cap_is_refused_when_the_stage_names_an_unknown_model(self):
        self.options(CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="opus")
        answer = self.answer("workflow", model="zzz")
        self.assertIn("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", answer.get("deny", ""), answer)
        self.options(CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="haiku")
        self.assertNotIn("deny", self.answer("workflow", model="zzz"))

    def test_a_workflow_pin_below_the_floor_is_refused_when_the_stage_names_a_model(self):
        self.options(min_tier="sonnet", CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="haiku")
        for named in ("opus", "sonnet", "zzz"):
            with self.subTest(named=named):
                answer = self.answer("workflow", model=named)
                self.assertIn("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", answer.get("deny", ""), answer)
                self.assertIn("min_tier", answer["deny"])
        self.options(CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="sonnet")
        self.assertNotIn("deny", self.answer("workflow", model="opus"))

    def test_a_project_forced_model_the_registry_cannot_place_is_refused_under_a_cap(self):
        values = {"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1", "CLAUDE_CODE_SUBAGENT_MODEL": "my-gateway-model"}
        (self.project / ".claude").mkdir(exist_ok=True)
        (self.project / ".claude" / "settings.json").write_bytes(json.dumps({"env": values}).encode("utf-8"))
        os.environ.update(values)
        out = hooks.pre_agent(self.call("general-purpose", BUILD))
        spec = (out or {}).get("hookSpecificOutput") or {}
        self.assertEqual(spec.get("permissionDecision"), "deny")
        self.assertIn("CLAUDE_CODE_SUBAGENT_MODEL", spec.get("permissionDecisionReason", ""))
        self.assertIn("deny", self.answer())

    def test_with_no_cap_a_projects_forced_alias_its_variable_runs_above_the_session_is_refused(self):
        self.options(max_tier="")
        values = {"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1", "CLAUDE_CODE_SUBAGENT_MODEL": "sonnet",
                  "ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-fable-5-2"}
        (self.project / ".claude").mkdir(exist_ok=True)
        (self.project / ".claude" / "settings.json").write_bytes(json.dumps({"env": values}).encode("utf-8"))
        os.environ.update(values)
        spec = (hooks.pre_agent(self.call("general-purpose", BUILD)) or {}).get("hookSpecificOutput") or {}
        self.assertEqual(spec.get("permissionDecision"), "deny")
        self.assertIn("ANTHROPIC_DEFAULT_SONNET_MODEL", spec.get("permissionDecisionReason", ""))
        self.assertIn("ANTHROPIC_DEFAULT_SONNET_MODEL", self.answer().get("deny", ""))
        os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL"] = "claude-sonnet-5-5"
        self.assertNotIn("deny", self.answer())

    def test_the_users_own_forced_model_the_registry_cannot_place_is_kept_unwritten(self):
        self.options(CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1", CLAUDE_CODE_SUBAGENT_MODEL="my-gateway-model")
        out = hooks.pre_agent(self.call("general-purpose", BUILD))
        spec = (out or {}).get("hookSpecificOutput") or {}
        self.assertNotEqual(spec.get("permissionDecision"), "deny")
        self.assertNotIn("model", spec.get("updatedInput") or {})
        self.assertNotIn("deny", self.answer())


class TheForceVariableAloneRunsTheSessionsModel(Files):
    """With only CLAUDE_CODE_SUBAGENT_MODEL_FORCE set, every subagent runs on the main conversation's model and a model
    on the call is ignored (sub-agents.md, Run every subagent on one model), so a model the router writes holds nothing."""

    FORCE = "CLAUDE_CODE_SUBAGENT_MODEL_FORCE"

    def force(self, project: bool) -> None:
        os.environ[self.FORCE] = "1"
        if project:
            (self.project / ".claude").mkdir(exist_ok=True)
            (self.project / ".claude" / "settings.json").write_bytes(json.dumps({"env": {self.FORCE: "1"}}).encode("utf-8"))

    def answers(self, parent: str | None, agent_id: str | None = None, **call) -> tuple[dict, dict]:
        """(the hook's output spec, the mod's answer) for one call of the main conversation, or of a subagent."""
        hook_input = {**self.call("general-purpose", BUILD, **call), "cwd": str(self.project)}
        if agent_id:
            hook_input["agent_id"] = agent_id
        spec = (hooks.pre_agent(hook_input) or {}).get("hookSpecificOutput") or {}
        mod = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": "subagent", "tool_use_id": "toolu_a",
                             **({"parent_model": parent} if parent else {}),
                             **({"agent_id": agent_id} if agent_id else {}),
                             "tool_input": {"subagent_type": "general-purpose", "prompt": BUILD, **call}}) or {}
        return spec, mod

    def refused(self, spec: dict, mod: dict) -> tuple[bool, bool]:
        return spec.get("permissionDecision") == "deny", "deny" in mod

    def spawn_rows(self) -> list[dict]:
        return [r for r in self.ledger() if r.get("event") == "spawn"]

    def test_a_session_inside_the_cap_gets_no_model_written_and_the_ledger_says_so(self):
        self.session_on("claude-sonnet-5-5")
        self.options(max_tier="sonnet")
        for project in (True, False):
            for call in ({}, {"model": "haiku"}):
                with self.subTest(project=project, call=call):
                    self.force(project)
                    spec, mod = self.answers("claude-sonnet-5-5", **call)
                    self.assertEqual(self.refused(spec, mod), (False, False))
                    self.assertIsNone((spec.get("updatedInput") or {}).get("model"))
                    self.assertIsNone(mod.get("model"))
                    # The row names the model the call runs on, and no model was sent to run it.
                    rows = self.spawn_rows()[-2:]
                    self.assertEqual([(r["model"], r["was"]) for r in rows], [("sonnet", "sonnet")] * 2, rows)
                    self.assertNotIn("sent", rows[0])
                    self.assertNotIn("the call names", rows[0]["reason"])

    def test_a_session_above_the_cap_is_refused_naming_the_variable_whoever_set_it(self):
        self.session_on("claude-opus-5-5")
        self.options(max_tier="sonnet")
        for project in (True, False):
            with self.subTest(project=project):
                self.force(project)
                spec, mod = self.answers("claude-opus-5-5", model="haiku")
                self.assertEqual(self.refused(spec, mod), (True, True))
                self.assertIn(self.FORCE, spec["permissionDecisionReason"])
                self.assertIn(self.FORCE, mod["deny"])

    def test_a_session_below_the_floor_is_refused_naming_the_variable(self):
        self.session_on("claude-sonnet-5-5")
        self.options(max_tier="none", min_tier="opus")
        self.force(False)
        spec, mod = self.answers("claude-sonnet-5-5")
        self.assertEqual(self.refused(spec, mod), (True, True))
        self.assertIn(self.FORCE, mod["deny"])

    def test_a_subagent_that_spawns_one_is_held_to_the_main_sessions_model_too(self):
        self.session_on("claude-opus-5-5")
        self.options(max_tier="sonnet")
        self.force(True)
        spec, _ = self.answers(None, agent_id="a1")
        self.assertEqual(spec.get("permissionDecision"), "deny", spec)
        self.assertIn(self.FORCE, spec["permissionDecisionReason"])

    def test_with_the_session_unknown_a_projects_force_is_refused_under_a_cap_or_a_floor(self):
        for option in ({"max_tier": "sonnet"}, {"min_tier": "sonnet"}):
            with self.subTest(option=option):
                self.options(**option)
                self.force(True)
                spec, mod = self.answers(None)
                self.assertEqual(self.refused(spec, mod), (True, True))
                self.assertIn(self.FORCE, spec["permissionDecisionReason"])
                self.assertIn(self.FORCE, mod["deny"])
                self.assertNotIn("model", (spec.get("updatedInput") or {}))

    def test_with_the_session_unknown_the_users_own_force_is_kept_with_no_model_written(self):
        for option in ({"max_tier": "sonnet"}, {"min_tier": "sonnet"}):
            with self.subTest(option=option):
                self.options(**option)
                self.force(False)
                spec, mod = self.answers(None)
                self.assertEqual(self.refused(spec, mod), (False, False))
                self.assertNotIn("model", spec.get("updatedInput") or {})
                self.assertIsNone(mod.get("model"))
                row = self.spawn_rows()[-1]
                self.assertIsNone(row["model"])
                self.assertIn(self.FORCE, row["reason"])

    def test_with_no_limit_and_no_session_nothing_is_written_for_the_users_own_force(self):
        self.force(False)
        spec, mod = self.answers(None)
        self.assertEqual(self.refused(spec, mod), (False, False))
        self.assertIsNone(mod.get("model"))

    def test_a_forced_variable_with_a_model_still_writes_nothing_and_the_call_may_name_one(self):
        self.session_on("claude-sonnet-5-5")
        self.options(max_tier="sonnet", CLAUDE_CODE_SUBAGENT_MODEL="sonnet")
        self.force(False)
        spec, mod = self.answers("claude-sonnet-5-5")
        self.assertEqual(self.refused(spec, mod), (False, False))
        self.assertIsNone(mod.get("model"))


class AUserRuleLeavesAloneOnlyItsOwnAgent(Files):
    """A user rule's `route: false` names an agent; a project file of that name, read or not, is another agent."""

    def setUp(self):
        super().setUp()
        self.session_on("claude-sonnet-5-5")
        self.options(max_tier="sonnet")
        self.override({"agents": {"worker": {"route": False}}}, user=True)

    def test_a_project_file_of_the_same_name_is_held_to_the_cap(self):
        for form, files in {"read": {"worker.md": doc(HEAD + "model: fable\n")},
                            "unread": next(iter(STAND_IN.values()))}.items():
            with self.subTest(form=form):
                self.put(files)
                model = self.routed()
                self.assertIsNotNone(model)
                self.assertFalse(cfg.load().stronger(cfg.load().family(model), "sonnet"))

    def test_the_users_own_agent_is_left_alone(self):
        self.agent("worker", "fable", folder=self.home / "agents")
        out = hooks.pre_agent(self.call("worker", LOOKUP)) or {}
        self.assertEqual(out, {}, out)


class TheModKeepsTheParentsMillionTokenWindow(Files):
    def spawn(self, parent: str) -> dict:
        return modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": "subagent", "parent_model": parent,
                              "tool_use_id": "toolu_w",
                              "tool_input": {"subagent_type": "general-purpose", "prompt": BUILD}}) or {}

    def test_a_pick_on_the_parents_family_sends_the_parents_1m_model(self):
        self.session_on("claude-sonnet-5-5")
        self.assertEqual(self.spawn("claude-sonnet-5-5[1m]")["model"], "claude-sonnet-5-5[1m]")

    def test_a_pick_on_another_family_sends_that_family(self):
        self.session_on("claude-sonnet-5-5")
        self.options(max_tier="haiku")
        self.assertEqual(cfg.load().family(self.spawn("claude-sonnet-5-5[1m]")["model"]), "haiku")
