"""A project agent file Claude Code loads but the plugin can't read, a cut walk and a duplicate name run at the cap."""
from __future__ import annotations

import io
import os
import shutil
import sys
from pathlib import Path
from unittest import mock

from support import HARD, LOOKUP, Sandbox
from modelrouter import agents, cli, hooks, router, settings, spawn
from modelrouter import config as cfg
from modelrouter import mod as modpath

HEAD = "name: worker\ndescription: does a job\n"
STD = HEAD + "model: fable\n"
LONG = "x" * 25000


def doc(body: str) -> str:
    return f"---\n{body}---\nbody\n"


def filler(count: int) -> dict[str, str]:
    return {f"a{n:04d}.md": "just docs\n" for n in range(count)}


# Forms Claude Code 2.1.339 loads as an agent whose model the plugin can't see: the lookup answers with the stand-in.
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
    "a flow list never closed": {"worker.md": doc(HEAD + "tools: [Read\nmodel: fable\n")},
}

# Forms the plugin reads, though a model of the file's may go unseen: the call is held to the cap as a no-model agent.
READ_NO_MODEL = {
    "a model with an escape": {"worker.md": doc(HEAD + 'model: "fab\\x6ce"\n')},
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

    def test_a_readable_file_keeps_its_own_model_under_the_cap_it_is_held_to(self):
        self.options(max_tier="haiku")
        self.session_on("claude-sonnet-5-5")
        self.put({"worker.md": doc(STD)})
        self.assertEqual(self.routed(), "haiku")
        self.put({"worker.md": doc(HEAD + "model: haiku\n")})
        self.assertIn(self.routed(), (None, "haiku"))

    def test_a_workflow_stage_or_teammate_keeps_the_stand_in(self):
        self.put(STAND_IN["a quoted key"])
        for kind in ("workflow", "teammate"):
            with self.subTest(kind=kind):
                hook_input = {**self.call("worker", LOOKUP), "kind": kind}
                found = spawn.facts(hook_input, settings.Snapshot(hook_input)).definition
                self.assertTrue(agents.blind(found))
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
    RANK = {"haiku": 0, "sonnet": 1, "opus": 2, "fable": 3}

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
                    self.assertLessEqual(self.RANK[model], self.RANK[cap])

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

    def test_an_agent_with_no_model_line_at_all_still_inherits(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-sonnet-5-5")
        self.put({"worker.md": doc(HEAD)})
        self.assertIsNone(hooks.pre_agent({**self.call("worker", LOOKUP, effort="high"), "cwd": str(self.project)}))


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

    def test_a_repeated_call_to_an_ordinary_agent_is_still_passed_through(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-opus-5-5")
        self.put({"worker.md": doc(HEAD + "model: haiku\n")})
        call = {**self.call("worker", LOOKUP, effort="high"), "cwd": str(self.project)}
        hooks.pre_agent(call)
        self.next_message()
        again = hooks.pre_agent(call)
        self.assertNotEqual(((again or {}).get("hookSpecificOutput") or {}).get("permissionDecision"), "deny")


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

    def test_a_file_with_no_model_still_runs_on_the_sessions_model(self):
        out, tool_input = self.decide(self.NO_MODEL, model="haiku")
        self.assertEqual((out["action"], out["model"]), ("rewrite", None))
        self.assertTrue(router.drops_model(out, tool_input))
        out, _ = self.decide(self.NO_MODEL, {"model": "haiku", "level": "standard", "effort": "high"})
        self.assertTrue(router.sends_none(out))

    def test_both_paths_refuse_it_for_a_real_unread_file(self):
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

    def test_a_redo_at_the_cap_writes_the_model_it_would_keep_for_a_readable_file(self):
        earlier = {"model": "sonnet", "level": "standard", "effort": "high"}
        for definition, action in ((self.STAND_IN_FILE, "rewrite"), (self.MODEL_UNSEEN, "rewrite"), (self.NO_MODEL, "keep")):
            with self.subTest(definition=sorted(definition)):
                facts = router.Facts(agent="worker", tool_input={"prompt": "x", "description": "Redo: x"},
                                     usable=["haiku", "sonnet"], definition=definition, parent="sonnet",
                                     session="sonnet", earlier=earlier)
                out = router.decide(facts, cfg.load(), settings.Settings(cap="sonnet", effort_level="high"))
                self.assertEqual((out["action"], out["model"], out["effort"]), (action, "sonnet", None))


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

        def slow(root, cut=None):
            for path in walk(root, cut):
                clock[0] += agents.SCAN_SECONDS
                yield path
        with mock.patch.object(agents, "_markdown_files", slow), mock.patch("time.monotonic", lambda: clock[0]):
            self.assertTrue(agents.find("worker", self.project).get("unread"))


    def test_a_hook_run_has_a_budget_while_its_handler_runs_and_none_after(self):
        seen = []
        stdin = io.TextIOWrapper(io.BytesIO(b'{"session_id": "s1"}'))
        handlers = {**hooks.HANDLERS, "mod-spawn": lambda hook_input: seen.append(agents._run is not None)}
        with mock.patch.object(hooks, "HANDLERS", handlers), mock.patch.object(sys, "stdin", stdin):
            self.assertEqual(cli.main(["mod-spawn"]), 0)
        self.assertEqual(seen, [True])
        self.assertIsNone(agents._run)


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
