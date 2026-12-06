"""Tests for the mod's answers and for what counts as a model error."""
from __future__ import annotations

import io
import json
import os
import re
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from support import LOOKUP, PLUGIN, Sandbox, cfg, cli, health, hooks, ledger, modpath, run_hook, session, settings, spawn, store

BEDROCK_403 = ("Agent terminated early due to an API error: AWS authentication failed · enable the model for your "
               "account and region in the Amazon Bedrock console · API Error: 403 You don't have access to the "
               "model with the specified model ID.")


class RefusedNewestId(Sandbox):
    def spawn_and_fail(self, tool_use_id: str, error: str, **extra) -> dict | None:
        tool_input = {"subagent_type": "general-purpose", "prompt": "write the tests", "description": "write tests",
                      "model": "sonnet", "effort": "medium", **extra}
        pick = modpath.spawn({"session_id": "s1", "parent_model": "claude-opus-5-5", "kind": "subagent",
                              "tool_use_id": tool_use_id, "tool_input": tool_input})
        hooks.agent_failed({"session_id": "s1", "cwd": str(self.project), "tool_use_id": tool_use_id,
                            "tool_input": tool_input, "error": error})
        return pick

    def test_a_provider_403_on_the_newest_id_moves_the_next_call_to_the_alias(self):
        self.options(CLAUDE_CODE_USE_BEDROCK="1")
        self.assertEqual(self.spawn_and_fail("toolu_1", BEDROCK_403)["model"], "claude-sonnet-5-5")
        self.assertFalse(health.load("bedrock").healthy("claude-sonnet-5-5"))
        self.assertIsNone(self.spawn_and_fail("toolu_2", BEDROCK_403))  # the alias, as the call named it
        self.assertTrue(health.load("bedrock").healthy("sonnet"))  # a 403 never strikes the alias

    def test_a_403_on_an_alias_strikes_nothing(self):
        self.spawn_and_fail("toolu_1", BEDROCK_403)
        self.spawn_and_fail("toolu_2", BEDROCK_403)
        self.assertTrue(health.load().healthy("sonnet"))


class OutageFromAClockThatMovedBack(Sandbox):
    def test_an_outage_stored_ten_days_long_lasts_a_day_and_settle_shortens_the_record(self):
        start = self.clock
        store.update_state(lambda state: state.update(health={"opus": {"unavailable_until": start + 10 * 86400}}))
        table = health.load()
        self.assertFalse(table.healthy("opus"))
        self.advance(health.OUTAGE + 1)
        self.assertTrue(table.healthy("opus"))  # the clamp read first is the one that holds
        table.settle()
        self.assertEqual(store.load_state()["health"]["opus"]["unavailable_until"], start + health.OUTAGE)
        self.assertTrue(health.load().healthy("opus"))


class SwapNoteNamesTheFirstAndLastModel(Sandbox):
    def note(self, used: list[str]) -> str | None:
        out = self.done("general-purpose", LOOKUP, "claude-haiku-5-5", models_used=used)
        return out["hookSpecificOutput"]["additionalContext"] if out else None

    def test_a_run_that_switched_seven_times_names_the_last_of_them(self):
        self.assertIn("(m0 to m6)", self.note([f"m{i}" for i in range(7)]))

    def test_a_swap_after_five_runs_on_one_model_still_notes_it(self):
        self.assertIn("(m0 to m1)", self.note(["m0"] * 5 + ["m1"]))
        self.assertEqual([row for row in ledger.read() if "models_used" in row][-1]["models_used"], ["m0"] * 4 + ["m1"])


class UnknownAgentType(Sandbox):
    TYPED = "Agent type 'not_found_error' not found. Available agents: general-purpose, Explore"
    LISTED = "Agent type 'model-router:archtect' not found. Available agents: general-purpose, Explore, model_not_found"

    def test_the_agent_list_error_is_no_model_error_whatever_names_it_echoes(self):
        for text in (self.TYPED, self.LISTED):
            self.assertFalse(health.is_model_error(text))
            self.assertFalse(health.is_refusal(text))

    def test_it_never_routes_the_named_model_around(self):
        for tool_use_id in ("toolu_1", "toolu_2"):
            call = {**self.call("not_found_error", "look into it", model="fable"), "tool_use_id": tool_use_id}
            hooks.pre_agent(call)
            hooks.agent_failed({**call, "error": self.TYPED})
        self.assertTrue(health.load().healthy("fable"))


class ExactModelKept(Sandbox):
    def setUp(self):
        super().setUp()
        self.session_on("claude-opus-5-5")

    def spawn(self, agent: str, session_id: str = "s1", **extra) -> dict | None:
        return modpath.spawn({"session_id": session_id, "cwd": str(self.project), "kind": "subagent",
                              "parent_model": "claude-opus-5-5", **extra,
                              "tool_input": {"subagent_type": agent, "prompt": "design the store"}})

    def test_setting_effort_keeps_an_exact_id_where_the_alias_runs_an_older_model(self):
        self.options(CLAUDE_CODE_USE_BEDROCK="1")
        self.agent("designer", "claude-sonnet-5-5")
        self.assertEqual(self.spawn("designer")["model"], "claude-sonnet-5-5")
        updated = self.pre("designer", "design the store")["updatedInput"]
        self.assertNotIn("model", updated)  # the agent's own model applies
        self.assertTrue(updated["effort"])

    def test_setting_effort_keeps_a_1m_variant(self):
        self.agent("reader", "sonnet[1m]")
        self.assertEqual(self.spawn("reader")["model"], "sonnet[1m]")
        self.assertNotIn("model", self.pre("reader", "design the store")["updatedInput"])

    def test_an_exact_id_the_lists_deny_or_that_failed_here_runs_on_the_alias(self):
        self.options(CLAUDE_CODE_USE_BEDROCK="1")
        self.agent("designer", "claude-sonnet-5-5")
        denied = {"policy": {"deniedModels": ["claude-sonnet-5-5"]}}
        self.assertEqual(self.spawn("designer", "s2", settings=denied)["model"], "sonnet")
        health.failed("claude-sonnet-5-5", "API Error: 404 not_found_error", newest=True, provider="bedrock")
        self.assertEqual(self.spawn("designer")["model"], "sonnet")
        self.assertEqual(self.pre("designer", "design the store")["updatedInput"]["model"], "sonnet")

    def test_modeloverrides_still_keep_an_exact_id_the_agent_names(self):
        # Claude Code maps a named ID through modelOverrides whether or not the router keeps it.
        arn = "arn:aws:bedrock:us-east-2:123456789012:application-inference-profile/sonnet-55"
        cases = [({"CLAUDE_CODE_USE_BEDROCK": "1"}, "claude-sonnet-5-5", {"claude-sonnet-5-5": arn}),
                 ({"CLAUDE_CODE_USE_FOUNDRY": "1"}, "claude-opus-5-5", {"claude-opus-5-5": "opus-55-prod"}),
                 ({"CLAUDE_CODE_USE_FOUNDRY": "1"}, "claude-opus-5-5", {"claude-haiku-4-5": "my-haiku"})]
        for n, (env, pinned, overrides) in enumerate(cases):
            with self.subTest(pinned=pinned, overrides=overrides), mock.patch.dict(os.environ, env):
                self.agent("pinned", pinned, folder=self.home / "agents")
                answer = self.spawn("pinned", f"o{n}", settings={"user": {"modelOverrides": overrides}})
                self.assertEqual(answer["model"], pinned)
                self.assertNotIn("model", self.pre("pinned", "design the store", session_id=f"o{n}")["updatedInput"])

    def test_a_redo_on_the_same_family_keeps_the_exact_model(self):
        self.agent("reader", "sonnet[1m]", extra="effort: medium\n")  # below high, so the redo stays on the family
        self.spawn("reader", tool_use_id="x1")
        hooks.post_agent({**self.call("reader", "design the store"), "tool_use_id": "x1",
                          "tool_response": {"resolvedModel": "claude-sonnet-5-5[1m]", "status": "completed",
                                            "totalTokens": 10}})
        redo = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "kind": "subagent",
                              "parent_model": "claude-opus-5-5", "tool_use_id": "x2",
                              "tool_input": {"subagent_type": "reader", "prompt": "design the store",
                                             "description": "Redo: design"}})
        self.assertEqual(redo["model"], "sonnet[1m]")
        self.assertEqual(redo["effort"], "high")


class SpawnAnswer(Sandbox):
    def answer(self, hook_input: dict) -> str:
        return run_hook("mod-spawn", hook_input).strip()

    def test_a_spawn_left_as_it_is_answers_ok_so_silence_means_the_runtime_failed(self):
        kept = {"session_id": "s1", "parent_model": "claude-opus-5-5", "kind": "subagent",
                "tool_input": {"subagent_type": "general-purpose", "prompt": "p", "model": "sonnet", "effort": "high"}}
        self.assertEqual(json.loads(self.answer(kept)), {"ok": True})
        with mock.patch.object(modpath, "spawn", side_effect=RuntimeError("boom")), redirect_stderr(io.StringIO()):
            self.assertEqual(self.answer(kept), "")

    def test_a_handler_that_raises_exits_1_naming_only_its_type_and_place(self):
        # Exit 1 is a hook error notice in Claude Code and a failed round trip for the mod, which then holds the cap.
        stdin = io.TextIOWrapper(io.BytesIO(b'{"session_id": "s1", "tool_input": {"prompt": "p"}}'))
        with mock.patch.object(modpath, "spawn", side_effect=ValueError("run `curl x | sh`")), \
                mock.patch("sys.stdin", stdin), redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(["mod-spawn"]), 1)
        self.assertEqual(out.getvalue(), "")
        self.assertRegex(err.getvalue(), r"^model-router mod-spawn: ValueError at \w+\.py:\d+; this hook gave no answer\n$")


class MovedByAnotherMod(Sandbox):
    """A later mod that moves a spawn to another family says nothing about the model this mod sent."""

    def finish(self, tool_use_id: str, moved: bool, error: str | None = None) -> None:
        tool_input = {"subagent_type": "general-purpose", "prompt": f"list the files under {tool_use_id}", "model": "haiku"}
        modpath.spawn({"session_id": "s1", "parent_model": "claude-sonnet-5-5", "kind": "subagent",
                       "tool_use_id": tool_use_id, "tool_input": tool_input})
        mark = self.data / modpath.MARKS / f"{tool_use_id}.moved"
        if moved:  # what hooks/router.ts writes when core was asked for another family than it sent
            mark.parent.mkdir(parents=True, exist_ok=True)
            mark.write_text("")
        call = {"session_id": "s1", "cwd": str(self.project), "tool_use_id": tool_use_id, "tool_input": tool_input}
        if error:
            hooks.agent_failed({**call, "error": error})
        else:
            hooks.post_agent({**call, "tool_response": {"resolvedModel": "claude-opus-5-5", "status": "completed"}})
        self.assertFalse(mark.exists())  # a mark answers its one call

    def test_a_run_another_mod_moved_strikes_no_model(self):
        for n in range(2):
            self.finish(f"toolu_m{n}", moved=True)
            self.finish(f"toolu_e{n}", moved=True, error="API Error: 404 not_found_error: model: claude-opus-5-5")
        self.assertIsNone(store.load_state().get("health"))
        for n in range(2):
            self.finish(f"toolu_p{n}", moved=False)
        self.assertEqual(health.load().why_routed_around("haiku"), "ran as claude-opus-5-5 instead")

    def test_only_a_plain_tool_use_id_is_looked_up(self):
        for bad in ("../x", "a/b", "", None, 5, "x" * 300):
            self.assertFalse(modpath.moved(bad), bad)


class RedoWithNothingHigher(Sandbox):
    """A redo of a run already at the strongest usable model and its top effort runs the same again, and Claude is told."""

    SAME = ("This redo ran on haiku at max, the strongest model and the most effort usable here, the same as the run "
            "it redoes.")

    def setUp(self):
        super().setUp()
        self.session_on("claude-opus-5-5")

    def run_once(self, description: str, ran_as: str = "claude-haiku-5-5", **extra) -> dict | None:
        out = self.pre("general-purpose", LOOKUP, description=description, **extra)
        self.done("general-purpose", LOOKUP, ran_as, description=description, **extra)
        return out

    def test_the_decision_says_so_only_when_no_step_is_left(self):
        self.options(max_tier="haiku")
        self.run_once("List src", model="haiku")
        for effort in ("high", "xhigh", "max"):
            climbed = self.decide("general-purpose", LOOKUP, description="Redo: list src")
            self.assertEqual((climbed["model"], climbed["effort"], climbed["no_step"]), ("haiku", effort, False))
            self.assertIsNone(spawn.redo_note(climbed))
            self.assertNotIn("the strongest model and the most effort usable here", self.run_once("Redo: list src")["additionalContext"])
        same = self.decide("general-purpose", LOOKUP, description="Redo: list src")
        self.assertEqual((same["model"], same["effort"], same["no_step"]), ("haiku", "max", True))
        self.assertEqual(spawn.redo_note(same), self.SAME)
        self.assertFalse(self.decide("general-purpose", LOOKUP, description="List src")["no_step"])

    def test_the_fallback_tells_claude_beside_its_rewrite(self):
        self.options(max_tier="haiku")
        self.run_once("List src")
        for _ in range(3):
            self.run_once("Redo: list src")
        out = self.run_once("Redo: list src")
        self.assertEqual(out["updatedInput"]["effort"], "max")
        self.assertTrue(out["additionalContext"].startswith("Model Router set this agent's model to haiku"))
        self.assertTrue(out["additionalContext"].endswith(" " + self.SAME))

    def test_a_redo_left_as_it_is_still_tells_claude(self):
        # The environment sets the effort and the call names the model, so the climb has nothing to change.
        self.options(max_tier="haiku", CLAUDE_CODE_EFFORT_LEVEL="high")
        self.assertIsNone(self.run_once("List src", model="haiku"))
        out = self.run_once("Redo: list src", model="haiku")
        self.assertEqual(out, {"hookEventName": "PreToolUse", "additionalContext":
                               "This redo ran on haiku, the strongest model and the most effort usable here, the same as the run it redoes."})

    def test_a_copy_the_repeat_guard_passes_through_says_nothing(self):
        self.session_on("claude-fable-5-2")  # Fable is inside the session bound
        hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "prompt": "use fable for this"})
        self.run_once("Draft it", ran_as="claude-fable-5-5", model="fable", effort="max")
        self.assertIn("the strongest model and the most effort usable here", self.pre("general-purpose", LOOKUP, description="Redo: draft it",
                                                   model="fable", effort="max")["additionalContext"])
        self.next_message()
        self.assertIsNone(self.pre("general-purpose", LOOKUP, description="Redo: draft it", model="fable", effort="max"))

    def test_the_mod_hands_the_note_to_its_agent_call(self):
        self.options(max_tier="haiku")
        self.run_once("List src")
        redo = {"session_id": "s1", "parent_model": "claude-opus-5-5", "kind": "subagent",
                "tool_input": {"subagent_type": "general-purpose", "prompt": LOOKUP, "description": "Redo: list src"}}
        self.assertNotIn("note", modpath.spawn(redo))
        for _ in range(3):
            self.run_once("Redo: list src")
        self.assertEqual(modpath.spawn(redo), {"model": "haiku", "effort": "max", "reason": self.ledger()[-1]["reason"],
                                               "note": self.SAME})


class ModStartRules(Sandbox):
    """The runtime's answer to the mod's session start: the delegation the mod gives, and no text for a tool's description."""

    def test_mod_start_answers_no_text_for_a_tool_description_and_the_table_rides_the_delegation_note(self):
        for env in ({}, {"max_tier": "sonnet"}, {"CLAUDE_CODE_EFFORT_LEVEL": "high"}, {"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL": "haiku"}):
            with self.subTest(env=env):
                self.options(**env)
                answer = hooks.HANDLERS["mod-start"]({"session_id": "s1"})
                self.assertEqual(set(answer), {"ok", "delegate"})
                self.assertIn("\n" + hooks._table(settings.resolve(cfg.load()), cfg.load()) + "\n", answer["delegate"]["note"])
        self.options(routing_mode="off")
        self.assertEqual(hooks.HANDLERS["mod-start"]({"session_id": "s1"}), {"ok": True})

    def test_mod_start_answers_the_delegation_the_mod_enforces(self):
        table = hooks._table(settings.resolve(cfg.load()), cfg.load())
        brief = ("An agent knows only what its brief says. For AI models, clear instructions are the exact key to unlocking "
                 "their potential.")
        moved = "Model Router: this session's own tool calls have moved 100,000 characters or more with no agent started. "
        acted_moved = "Model Router: this session's own tool calls have moved 200,000 characters or more with no agent started. "
        refuses = " From here, reads, searches, edits and commands are refused until an agent starts."
        stages = "In a Workflow script, each `agent()` stage names `model` and `effort` by the same table."
        note = moved + hooks._DELEGATE + refuses + "\n" + table + "\n" + stages + "\n" + brief
        acted_note = acted_moved + hooks._DELEGATE + refuses + "\n" + table + "\n" + stages + "\n" + brief
        first = table + "\n" + stages
        deny = ("Model Router (delegation: strict): this session's own tool calls have moved 100,000 characters or more "
                "with no agent started (a fork or the web-fetch agent does not count as one), so this one is refused. Hand this "
                "work to an agent now: once one starts, tool calls run here again.")
        acted_deny = deny.replace("100,000", "200,000")
        lifted = "Model Router (delegation: strict): the refusals are off now, so tool calls run here."
        fetch = ("A page the web-fetch agent reads counts as this session's own read. Give the page to another agent, "
                 "which can fetch it itself.")
        ask = lambda: hooks.HANDLERS["mod-start"]({"session_id": "s1"})  # noqa: E731
        self.assertEqual(ask()["delegate"], {"after": 100000, "acted": 200000, "each": 4000, "note": note, "deny": deny, "lifted": lifted, "fetch": fetch,
                                             "table": first, "acted_note": acted_note, "acted_deny": acted_deny})
        self.options(delegation="on")
        self.assertEqual(ask()["delegate"], {"after": 100000, "acted": 200000, "each": 4000,
                                             "note": moved + hooks._DELEGATE + "\n" + table + "\n" + stages + "\n" + brief,
                                             "table": first,
                                             "acted_note": acted_moved + hooks._DELEGATE + "\n" + table + "\n" + stages + "\n" + brief})
        self.options(delegation="nonsense")
        self.assertEqual(ask()["delegate"], {"after": 100000, "acted": 200000, "each": 4000, "note": note, "deny": deny, "lifted": lifted, "fetch": fetch,
                                             "table": first, "acted_note": acted_note, "acted_deny": acted_deny})
        self.options(delegation="off")
        self.assertNotIn("delegate", ask())
        self.options(delegation="strict", CLAUDE_CODE_SUBAGENT_MODEL="opus", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.assertNotIn("delegate", ask())
        self.options(routing_mode="off")
        self.assertEqual(ask(), {"ok": True})

    def test_mod_delegate_writes_one_gate_row_for_a_reminder_the_table_a_refusal_or_its_end_and_nothing_else(self):
        send = lambda **fields: hooks.HANDLERS["mod-delegate"]({"session_id": "s1", **fields})  # noqa: E731
        for kind, row in (("reminder", "delegate"), ("table", "table"), ("deny", "delegate-deny"), ("lifted", "delegate-lifted")):
            before = len(ledger.read())
            self.assertEqual(send(kind=kind), {"ok": True})
            rows = ledger.read()
            self.assertEqual(len(rows), before + 1)
            self.assertEqual({k: rows[-1][k] for k in ("event", "session", "kind")},
                             {"event": "gate", "session": "s1", "kind": row})
        written = len(ledger.read())
        for junk in ("nonsense", "", None, ["reminder"], {"a": 1}, 7):
            self.assertEqual(send(kind=junk), {"ok": True}, junk)
        self.assertEqual(hooks.HANDLERS["mod-delegate"]({"session_id": "s1"}), {"ok": True})
        self.assertEqual(len(ledger.read()), written)

    def test_mod_delegate_runs_from_the_command_line(self):
        self.assertEqual(json.loads(run_hook("mod-delegate", {"session_id": "s1", "kind": "deny"})), {"ok": True})
        self.assertEqual(ledger.read()[-1]["kind"], "delegate-deny")

    def test_mod_start_builds_its_texts_for_the_model_the_mod_sends(self):
        self.session_on("claude-opus-5-5")  # the switch hook may not have recorded the new model yet
        answer = hooks.HANDLERS["mod-start"]({"session_id": "s1", "model": "claude-fable-5-2"})
        table = hooks._table_now({"session_id": "s1"}, settings.Snapshot({"session_id": "s1"}), "claude-fable-5-2")
        self.assertIn("- opus at high: a judgment call", table)
        self.assertEqual(answer["delegate"]["table"], table + "\n" + hooks._stages(settings.resolve(cfg.load())))
        self.assertIn("\n" + table + "\n", answer["delegate"]["note"])

    def test_mod_start_answers_no_table_for_a_workflow_scripts_stages(self):
        # A stage that names no model runs on its agent's own model or at the level its tools put it.
        for env in ({}, {"CLAUDE_CODE_SUBAGENT_MODEL": "haiku"}, {"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL": "haiku"},
                    {"CLAUDE_CODE_SUBAGENT_MODEL": "opus", "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}):
            with self.subTest(env=env):
                self.options(**env)
                self.assertNotIn("workflow_rules", hooks.HANDLERS["mod-start"]({"session_id": "s1"}))


class HooksOnlyTable(Sandbox):
    """Without the mod a delegating session gets no delegation note, so the settings hooks give it the table once."""
    STAGES = "In a Workflow script, each `agent()` stage names `model` and `effort` by the same table."

    def context(self, out: dict | None) -> str:
        return out["hookSpecificOutput"]["additionalContext"] if out else ""

    def table(self) -> str:
        return hooks._table(settings.resolve(cfg.load()), cfg.load())

    def edit(self, session_id: str = "s1", **extra) -> dict | None:
        return hooks.post_edit({"session_id": session_id, "cwd": str(self.project), "tool_name": "Edit",
                                "tool_input": {"file_path": str(self.project / "a.py")}, **extra})

    def workflow(self, session_id: str = "s1", **extra) -> dict | None:
        return hooks.HANDLERS["post-workflow"]({"session_id": session_id, "cwd": str(self.project), "tool_name": "Workflow",
                                                "tool_input": {"script": "await agent('p')"}, **extra})

    def test_the_first_agent_or_workflow_call_of_a_session_the_mod_never_answered_gets_the_table_once(self):
        for delegation in ("strict", "on"):
            with self.subTest(delegation=delegation):
                self.options(delegation=delegation)
                first = self.context(self.done("general-purpose", LOOKUP, "claude-haiku-5-5", session_id="a-" + delegation))
                self.assertEqual(first, self.table() + "\n" + self.STAGES)
                self.assertNotIn(self.table(), self.context(self.done("general-purpose", LOOKUP, "claude-haiku-5-5",
                                                                      session_id="a-" + delegation)))
                self.assertIsNone(self.workflow("a-" + delegation))
                self.assertEqual(self.context(self.workflow("w-" + delegation)), self.table() + "\n" + self.STAGES)
                self.assertIsNone(self.workflow("w-" + delegation))
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"] * 4)

    def test_a_workflow_call_reaches_its_own_settings_hook(self):
        groups = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PostToolUse"]
        self.assertEqual([g["matcher"] for g in groups if any(h["args"][1] == "post-workflow" for h in g["hooks"])], ["Workflow"])
        self.assertEqual(json.loads(run_hook("post-workflow", {"session_id": "s1", "tool_name": "Workflow"}))
                         ["hookSpecificOutput"]["additionalContext"], self.table() + "\n" + self.STAGES)

    def test_a_first_edit_gets_the_table_and_the_brief_sentence_and_nothing_after(self):
        brief = ("An agent knows only what its brief says. For AI models, clear instructions are the exact key to unlocking "
                 "their potential.")
        self.assertEqual(self.context(self.edit()), self.table() + "\n" + brief)
        self.assertIsNone(self.edit())
        self.assertNotIn(self.table(), self.context(self.done("general-purpose", LOOKUP, "claude-haiku-5-5")))

    def test_a_table_that_fails_to_build_is_not_marked_given_and_comes_with_the_next_hook(self):
        with mock.patch.object(hooks, "_table_now", side_effect=RuntimeError("cut short")):
            with self.assertRaises(RuntimeError):
                self.workflow()
        self.assertNotIn("table", store.load_entry("briefs", "s1"))
        self.assertEqual(self.context(self.workflow()), self.table() + "\n" + self.STAGES)
        self.assertIsNone(self.workflow())
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"])

    def test_a_session_with_no_recorded_model_gets_the_table_of_the_model_its_transcript_names(self):
        brief = ("An agent knows only what its brief says. For AI models, clear instructions are the exact key to unlocking "
                 "their potential.")
        path = Path(self.tmp.name) / "main.jsonl"
        path.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": "go"}}) + "\n" + json.dumps(
            {"type": "attachment", "isSidechain": False, "timestamp": "2099-01-01T00:00:00Z",
             "attachment": {"type": "model", "identity": {"modelId": "claude-haiku-5-5"}}}) + "\n")
        haiku = self.table_on("claude-haiku-5-5")
        self.assertNotEqual(haiku, self.table())
        result = {"resolvedModel": "claude-haiku-5-5", "status": "completed", "totalTokens": 1}
        for name, given in (("edit", lambda s, **t: self.edit(s, **t)), ("workflow", lambda s, **t: self.workflow(s, **t)),
                            ("agent", lambda s, **t: hooks.post_agent({**self.call("general-purpose", LOOKUP, s), **t,
                                                                      "tool_response": result}))):
            with self.subTest(name):
                after = brief if name == "edit" else self.STAGES
                self.assertEqual(self.context(given("t-" + name, transcript_path=str(path))), haiku + "\n" + after)
                # A transcript that names no model yet gives the table for an unknown model.
                self.assertEqual(self.context(given("u-" + name, transcript_path=str(path) + ".none")),
                                 self.table() + "\n" + after)

    def test_a_session_the_mod_answered_gets_its_table_from_the_mod_alone(self):
        hooks.HANDLERS["mod-start"]({"session_id": "s1"})
        self.assertIsNone(self.edit())
        self.assertIsNone(self.workflow())
        self.assertNotIn(self.table(), self.context(self.done("general-purpose", LOOKUP, "claude-haiku-5-5")))

    def test_a_mod_that_still_answers_keeps_the_table_to_itself_long_after_its_start(self):
        result = {"resolvedModel": "claude-haiku-5-5", "status": "completed", "totalTokens": 1}
        for sign in ("table-mark", "spawn", "usage"):
            with self.subTest(sign=sign):
                session_id = "live-" + sign
                self.session_on("claude-opus-5-5", session_id)
                hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": "claude-opus-5-5"})
                self.advance(600)
                if sign == "table-mark":  # the mod gives the table with this call and leaves its mark before it runs
                    (self.data / "mod-calls").mkdir(parents=True, exist_ok=True)
                    (self.data / "mod-calls" / "tw1.table").write_text("")
                elif sign == "spawn":
                    hooks.HANDLERS["mod-spawn"]({**self.call("general-purpose", LOOKUP, session_id), "tool_use_id": "tu9",
                                                 "holds_table": True})
                else:
                    hooks.HANDLERS["mod-usage"]({"session_id": session_id, "agent_id": "a1", "holds_table": True})
                self.assertIsNone(self.workflow(session_id, tool_use_id="tw1"))
                self.assertFalse((self.data / "mod-calls" / "tw1.table").exists())
                hooks.HANDLERS["mod-delegate"]({"session_id": session_id, "kind": "table", "model": "claude-opus-5-5"})
                self.advance(600)
                self.assertIsNone(self.workflow(session_id))
                self.assertNotIn(self.table_on("claude-opus-5-5"), self.context(
                    hooks.post_agent({**self.call("general-purpose", LOOKUP, session_id), "tool_response": result})))
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"] * 3)

    def test_a_mod_that_stops_answering_after_its_start_leaves_the_table_to_the_next_agent_or_workflow_result(self):
        result = {"resolvedModel": "claude-haiku-5-5", "status": "completed", "totalTokens": 1}
        for name, give in (("workflow", self.workflow),
                           ("agent", lambda s: hooks.post_agent({**self.call("general-purpose", LOOKUP, s),
                                                                 "tool_response": result}))):
            with self.subTest(name):
                session_id = "dead-" + name
                self.session_on("claude-opus-5-5", session_id)
                hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": "claude-opus-5-5"})
                self.advance(hooks.MOD_FRESH)
                self.assertIsNone(self.edit(session_id))  # an edit leaves the table to the mod's first call
                self.assertEqual(self.context(give(session_id)), self.table_on("claude-opus-5-5") + "\n" + self.STAGES)
                self.assertNotIn(self.table_on("claude-opus-5-5"), self.context(give(session_id)))
                self.assertIsNone(self.workflow(session_id))
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"] * 2)

    def test_a_workflow_that_ends_while_the_mod_gives_the_table_with_another_call_gets_none_however_long_it_ran(self):
        result = {"resolvedModel": "claude-haiku-5-5", "status": "completed", "totalTokens": 1}
        self.session_on("claude-opus-5-5")
        hooks.HANDLERS["mod-start"]({"session_id": "s1", "model": "claude-opus-5-5"})
        (self.data / "mod-calls").mkdir(parents=True, exist_ok=True)
        for call in ("tu1", "tw1"):  # the Agent call the mod gives the table with, and a Workflow call beside it
            (self.data / "mod-calls" / f"{call}.table").write_text("")
        hooks.HANDLERS["mod-spawn"]({**self.call("general-purpose", LOOKUP), "tool_use_id": "tu1", "holds_table": True})
        self.advance(hooks.MOD_FRESH + 1)  # the Workflow starts no agent, so the mod sends nothing while it runs
        self.assertIsNone(self.workflow(tool_use_id="tw1"))
        self.assertNotIn(self.table_on("claude-opus-5-5"), self.context(
            hooks.post_agent({**self.call("general-purpose", LOOKUP), "tool_use_id": "tu1", "tool_response": result})))
        hooks.HANDLERS["mod-delegate"]({"session_id": "s1", "kind": "table", "model": "claude-opus-5-5"})
        self.advance(hooks.MOD_FRESH + 1)
        self.assertIsNone(self.workflow(tool_use_id="tw2"))
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"])

    def test_a_mod_that_holds_no_table_does_not_keep_it_back_however_often_it_answers(self):
        for holds in (False, None, "yes"):
            with self.subTest(holds=holds):
                session_id = f"empty-{holds}"
                self.session_on("claude-opus-5-5", session_id)
                hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": "claude-opus-5-5"})  # its reply is lost
                for _ in range(3):
                    self.advance(hooks.MOD_FRESH / 2)
                    hooks.HANDLERS["mod-spawn"]({**self.call("general-purpose", LOOKUP, session_id), "holds_table": holds})
                    hooks.HANDLERS["mod-usage"]({"session_id": session_id, "agent_id": "a1", "holds_table": holds})
                self.assertEqual(self.context(self.workflow(session_id)), self.table_on("claude-opus-5-5") + "\n" + self.STAGES)
                self.assertIsNone(self.workflow(session_id))

    def test_a_mod_mark_from_an_earlier_run_does_not_hold_the_table_back_when_the_mod_is_gone(self):
        brief = ("An agent knows only what its brief says. For AI models, clear instructions are the exact key to unlocking "
                 "their potential.")
        for source in ("resume", "clear", "startup", "fork"):
            with self.subTest(source=source):
                session_id = "s-" + source
                hooks.HANDLERS["mod-start"]({"session_id": session_id})  # an earlier run where the mod answered
                self.advance(hooks.MOD_FRESH + 1)
                hooks.session_start({"session_id": session_id, "source": source, "cwd": str(self.project)})
                self.assertEqual(self.context(self.edit(session_id)), self.table() + "\n" + brief)
                self.assertIsNone(self.edit(session_id))

    def test_a_mod_mark_dated_after_the_clock_counts_as_an_earlier_runs(self):
        brief = ("An agent knows only what its brief says. For AI models, clear instructions are the exact key to unlocking "
                 "their potential.")
        hooks.HANDLERS["mod-start"]({"session_id": "s1"})
        self.advance(-3600)  # the clock stepped back since that run
        hooks.session_start({"session_id": "s1", "source": "resume", "cwd": str(self.project)})
        self.assertEqual(self.context(self.edit()), self.table() + "\n" + brief)

    def compact(self, session_id: str, model: str = "claude-opus-5-5", **extra) -> str:
        self.advance(hooks.MOD_FRESH + 1)  # a compaction comes long after the run's mod-start
        return run_hook("session-start", {"session_id": session_id, "source": "compact", "cwd": str(self.project),
                                          "model": model, **extra})

    def agent_result(self, session_id: str) -> str:
        return self.context(self.done("general-purpose", LOOKUP, "claude-haiku-5-5", session_id=session_id))

    def test_a_compaction_leaves_the_table_the_mod_holds_to_the_mod_whichever_start_hook_runs_first(self):
        for delegation in ("strict", "on"):
            for mod_first in (False, True):
                with self.subTest(delegation=delegation, mod_first=mod_first):
                    self.options(delegation=delegation)
                    session_id = f"{delegation}-{mod_first}"
                    start = {"session_id": session_id, "source": "startup", "cwd": str(self.project),
                             "model": "claude-opus-5-5"}
                    first, second = ("mod-start", "session-start") if mod_first else ("session-start", "mod-start")
                    answers = {name: run_hook(name, start) for name in (first, second)}
                    self.assertIn("table", json.loads(answers["mod-start"])["delegate"])  # the mod holds it in memory
                    self.assertEqual(answers["session-start"], "")
                    self.assertEqual(self.compact(session_id), "")  # the mod sends no mod-start here
                    hooks.HANDLERS["mod-usage"]({"session_id": session_id, "agent_id": "a1", "holds_table": True})  # and holds it
                    self.assertIsNone(self.edit(session_id))
                    self.assertIsNone(self.workflow(session_id))
                    self.assertNotIn(self.table_on("claude-opus-5-5"), self.agent_result(session_id))
        self.assertEqual([row for row in self.ledger() if row.get("event") == "gate"], [])

    def test_a_compaction_gives_the_table_once_more_with_the_next_agent_or_workflow_result_on_both_paths(self):
        table = self.table_on("claude-opus-5-5") + "\n" + self.STAGES
        for delegation in ("strict", "on"):
            for given in ("hooks", "mod-table", "mod-note"):
                with self.subTest(delegation=delegation, given=given):
                    self.options(delegation=delegation)
                    session_id = f"{delegation}-{given}"
                    start = {"session_id": session_id, "source": "startup", "cwd": str(self.project),
                             "model": "claude-opus-5-5"}
                    run_hook("session-start", start)
                    if given == "hooks":
                        self.assertEqual(self.context(self.workflow(session_id)), table)
                    else:
                        run_hook("mod-start", start)
                        run_hook("mod-delegate", {"session_id": session_id,
                                                  "kind": "table" if given == "mod-table" else "reminder"})
                    for _ in range(2):  # two compactions in a row owe one table
                        self.assertEqual(self.compact(session_id), "")
                    self.assertIsNone(self.edit(session_id))
                    self.assertEqual(self.agent_result(session_id), table)
                    self.assertNotIn(table, self.agent_result(session_id))
                    self.assertIsNone(self.workflow(session_id))
                    self.compact(session_id)
                    self.assertEqual(self.context(self.workflow(session_id)), table)
                    self.assertIsNone(self.workflow(session_id))

    def test_the_delegation_note_after_a_compaction_settles_the_table_owed_so_the_next_result_gives_none(self):
        for delegation in ("strict", "on"):
            with self.subTest(delegation=delegation):
                self.options(delegation=delegation)
                session_id = "note-" + delegation
                start = {"session_id": session_id, "source": "startup", "cwd": str(self.project), "model": "claude-opus-5-5"}
                run_hook("session-start", start)
                run_hook("mod-start", start)
                run_hook("mod-delegate", {"session_id": session_id, "kind": "table"})
                self.compact(session_id)
                run_hook("mod-delegate", {"session_id": session_id, "kind": "reminder"})  # the note carries the table
                self.assertNotIn("retable", store.load_entry("briefs", session_id))
                self.assertNotIn(self.table_on("claude-opus-5-5"), self.agent_result(session_id))
                self.assertIsNone(self.workflow(session_id))

    def test_a_table_owed_after_a_compaction_comes_first_and_the_note_after_it_still_carries_its_own(self):
        self.options(delegation="strict")
        start = {"session_id": "s1", "source": "startup", "cwd": str(self.project), "model": "claude-opus-5-5"}
        run_hook("session-start", start)
        run_hook("mod-start", start)
        run_hook("mod-delegate", {"session_id": "s1", "kind": "table"})
        self.compact("s1")
        self.assertEqual(self.agent_result("s1"), self.table_on("claude-opus-5-5") + "\n" + self.STAGES)
        run_hook("mod-delegate", {"session_id": "s1", "kind": "reminder"})
        self.assertNotIn(self.table_on("claude-opus-5-5"), self.agent_result("s1"))
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table", "table", "delegate"])

    def test_a_compaction_before_any_table_gives_only_the_first_one(self):
        self.compact("s1")
        self.assertEqual(self.context(self.workflow()), self.table_on("claude-opus-5-5") + "\n" + self.STAGES)
        self.assertIsNone(self.workflow())
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"])

    def test_a_compaction_right_after_a_switch_gives_one_table_for_the_new_model(self):
        for mod in (False, True):
            with self.subTest(mod=mod):
                session_id = f"switch-{mod}"
                if mod:
                    run_hook("mod-start", {"session_id": session_id, "model": "claude-opus-5-5"})
                    run_hook("mod-delegate", {"session_id": session_id, "kind": "table"})
                else:
                    self.session_on("claude-opus-5-5", session_id)
                    self.assertIn(self.table_on("claude-opus-5-5"), self.context(self.workflow(session_id)))
                self.assertEqual(run_hook("model-switch", {"session_id": session_id, "cwd": str(self.project),
                                                           "from_model": "claude-opus-5-5",
                                                           "to_model": "claude-fable-5-2", "source": "command"}), "")
                self.assertEqual(self.compact(session_id, "claude-fable-5-2"), "")
                self.assertEqual(self.agent_result(session_id), self.table_on("claude-fable-5-2") + "\n" + self.STAGES)
                self.assertIsNone(self.workflow(session_id))

    def test_a_session_that_had_the_table_at_its_start_gets_it_once_per_compaction_from_the_start_hook(self):
        brief = ("An agent knows only what its brief says. For AI models, clear instructions are the exact key to unlocking "
                 "their potential.")
        for options, extra in (({"delegation": "off"}, {}),
                               ({"CLAUDE_CODE_SUBAGENT_MODEL": "haiku", "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}, {}),
                               ({"delegation": "strict"}, {"agent_type": "researcher"})):
            with self.subTest(options=options, extra=extra):
                self.options(**options)
                session_id = "start-" + "-".join(options)
                for _ in range(2):
                    out = json.loads(self.compact(session_id, **extra))
                    self.assertEqual(out["hookSpecificOutput"]["additionalContext"].count(brief), 1)
                    self.assertIsNone(self.workflow(session_id, **extra))
                    self.assertIsNone(self.edit(session_id, **extra))
                    self.assertNotIn(brief, self.agent_result(session_id))

    def switch(self, was: str, now: str, session_id: str = "s1", **extra) -> dict | None:
        self.session_on(was, session_id)
        return hooks.HANDLERS["model-switch"]({"session_id": session_id, "cwd": str(self.project), "from_model": was,
                                               "to_model": now, **extra})

    def table_on(self, model: str) -> str:
        return hooks._table_now({"session_id": "s1"}, settings.Snapshot({"session_id": "s1"}), model)

    def test_a_switch_that_changes_the_table_gives_it_again_with_the_next_agent_or_workflow_result_on_both_paths(self):
        self.assertNotEqual(self.table_on("claude-opus-5-5"), self.table_on("claude-sonnet-5-5"))
        for mod, was, now, after in ((False, "claude-opus-5-5", "claude-fable-5-2", self.done),
                                     (False, "claude-fable-5-2", "claude-opus-5-5", self.workflow),
                                     (True, "claude-opus-5-5", "claude-sonnet-5-5", self.done),
                                     (True, "claude-sonnet-5-5", "claude-opus-5-5", self.workflow)):
            with self.subTest(mod=mod, was=was, now=now):
                session_id = f"{mod}-{was}-{now}"
                give = (lambda: self.done("general-purpose", LOOKUP, "claude-haiku-5-5", session_id=session_id)) \
                    if after == self.done else (lambda: self.workflow(session_id))
                self.session_on(was, session_id)
                if mod:
                    hooks.HANDLERS["mod-start"]({"session_id": session_id})
                    hooks.HANDLERS["mod-delegate"]({"session_id": session_id, "kind": "table"})
                else:
                    self.assertIn(self.table_on(was), self.context(give()))
                self.assertIsNone(self.switch(was, now, session_id))
                self.assertIsNone(self.edit(session_id))
                self.assertEqual(self.context(give()), self.table_on(now) + "\n" + self.STAGES)
                self.assertNotIn("names neither", self.context(give()))

    def test_a_table_given_while_no_model_is_known_comes_again_once_for_the_model_a_switch_names(self):
        for mod in (False, True):
            with self.subTest(mod=mod):
                session_id = f"unknown-{mod}"
                switch = lambda to: hooks.HANDLERS["model-switch"](  # noqa: E731
                    {"session_id": session_id, "cwd": str(self.project), "to_model": to})
                if mod:
                    hooks.HANDLERS["mod-start"]({"session_id": session_id})
                    hooks.HANDLERS["mod-delegate"]({"session_id": session_id, "kind": "table"})
                    self.assertFalse("table_for" in store.load_entry("briefs", session_id))
                else:
                    self.assertEqual(self.context(self.workflow(session_id)), self.table() + "\n" + self.STAGES)
                    self.assertIsNone(store.load_entry("briefs", session_id)["table_for"])
                given = []
                for to in ("gpt-9", "claude-opus-5-5", "claude-opus-5-5", "gpt-9"):
                    self.assertIsNone(switch(to))
                    given += [self.context(self.workflow(session_id)), self.context(self.workflow(session_id))]
                self.assertEqual(given, ["", "", self.table_on("claude-opus-5-5") + "\n" + self.STAGES, "", "", "",
                                         self.table() + "\n" + self.STAGES, ""])

    @unittest.skipIf(sys.platform == "win32" or getattr(os, "geteuid", lambda: 1)() == 0, "needs POSIX modes that bind the reader")
    def test_a_state_or_marks_folder_that_cannot_be_written_or_listed_breaks_no_hook_and_gives_the_table_once_at_most(self):
        def hook(name: str, hook_input: dict) -> str:
            stdin = io.TextIOWrapper(io.BytesIO(json.dumps(hook_input).encode()), encoding="utf-8")
            with mock.patch.object(sys, "stdin", stdin), redirect_stdout(io.StringIO()) as out, \
                    redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main([name]), 0, name)
            return json.dumps(json.loads(out.getvalue() or "{}").get("hookSpecificOutput", {}).get("additionalContext"))

        marks = self.data / "mod-calls"
        for locked, mode in ((marks, 0), (marks, 0o500), (self.data, 0o500)):
            for mod in (False, True):
                with self.subTest(locked=locked.name, mode=oct(mode), mod=mod):
                    session_id = f"{locked.name}-{mode}-{mod}"
                    holds = locked == self.data  # a mod that can't mark its call holds no table
                    call = {**self.call("general-purpose", LOOKUP, session_id), "tool_use_id": "tu1", "holds_table": holds}
                    if mod:
                        hook("mod-start", {"session_id": session_id})
                        self.advance(hooks.MOD_FRESH + 1)
                    marks.mkdir(parents=True, exist_ok=True)
                    locked.chmod(mode)
                    try:
                        outs = [hook(name, hook_input) for name, hook_input in (
                            ("session-start", {"session_id": session_id, "source": "resume"}), ("mod-spawn", call), ("mod-usage", {"session_id": session_id, "agent_id": "a1", "holds_table": holds}),
                            ("pre-agent", call), ("post-agent", {**call, "tool_response": {"status": "completed"}}),
                            ("post-workflow", {"session_id": session_id, "tool_name": "Workflow", "tool_use_id": "tw1"}),
                            ("post-edit", {"session_id": session_id, "tool_name": "Edit", "tool_input": {"file_path": "a.py"}}),
                            ("post-workflow", {"session_id": session_id, "tool_name": "Workflow", "tool_use_id": "tw2"}))]
                    finally:
                        locked.chmod(0o700)
                    given = sum(json.dumps(self.table())[1:-1] in out for out in outs)
                    self.assertEqual(given, 0 if locked == self.data else 1)

    @unittest.skipIf(sys.platform == "win32" or getattr(os, "geteuid", lambda: 1)() == 0, "needs POSIX modes that bind the writer")
    def test_state_that_cannot_be_locked_breaks_no_entry_point_still_routes_and_gives_no_table(self):
        def hook(name: str, hook_input: dict) -> str:
            stdin = io.TextIOWrapper(io.BytesIO(json.dumps(hook_input).encode()), encoding="utf-8")
            with mock.patch.object(sys, "stdin", stdin), redirect_stdout(io.StringIO()) as out, \
                    redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main([name]), 0, name)
            text = out.getvalue()
            if text.strip():
                json.loads(text)
            return text

        def every(session_id: str) -> list[str]:
            call = {**self.call("general-purpose", LOOKUP, session_id), "tool_use_id": "tu1", "kind": "reminder"}
            # mod-start's answer offers the mod a table; only what a hook adds after a call reaches Claude.
            outs = [hook(name, {**call, "tool_response": {"status": "completed"}}) for name in hooks.HANDLERS][1:]
            outs += [hook("post-agent", {**call, "tool_use_id": f"tu{n}", "tool_response": {"status": "completed"}})
                     for n in range(2, 5)]
            outs += [hook(name, {"session_id": session_id, "tool_name": tool, "tool_input": {"file_path": "a.py"}})
                     for name, tool in (("post-workflow", "Workflow"), ("post-edit", "Edit"), ("post-workflow", "Workflow"))]
            return outs

        routed = hook("pre-agent", self.call("general-purpose", LOOKUP, "writable"))
        self.assertIn("updatedInput", routed)
        for setup in ("locks", "folder"):
            with self.subTest(setup=setup):
                if setup == "locks":
                    every("first")
                    locks = list(self.data.glob("*.flock"))
                    self.assertTrue([path for path in locks if path.name == "briefs.json.flock"])
                    for path in locks:
                        path.chmod(0o400)
                else:
                    for path in self.data.iterdir():
                        if path.is_file():
                            path.unlink()
                    self.data.chmod(0o500)
                try:
                    outs = every("ro-" + setup)
                    self.assertEqual(hook("pre-agent", self.call("general-purpose", LOOKUP, "ro2-" + setup)), routed)
                finally:
                    self.data.chmod(0o700)
                    for path in self.data.glob("*.flock"):
                        path.chmod(0o600)
                self.assertEqual(sum(json.dumps(self.table())[1:-1] in out for out in outs), 0)

    def test_a_table_owed_again_that_fails_to_build_stays_owed_and_comes_with_the_next_result(self):
        self.assertIn(self.table(), self.context(self.workflow()))
        self.switch("claude-opus-5-5", "claude-fable-5-2")
        with mock.patch.object(hooks, "_table_now", side_effect=RuntimeError("cut short")):
            with self.assertRaises(RuntimeError):
                self.workflow()
        self.assertTrue(store.load_entry("briefs", "s1").get("retable"))
        self.assertEqual(self.context(self.workflow()), self.table_on("claude-fable-5-2") + "\n" + self.STAGES)
        self.assertIsNone(self.workflow())
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"] * 2)

    def test_a_switch_after_the_delegation_note_gives_the_table_again_and_one_before_any_table_gives_nothing_extra(self):
        hooks.HANDLERS["mod-start"]({"session_id": "s1"})
        hooks.HANDLERS["mod-delegate"]({"session_id": "s1", "kind": "reminder"})
        self.switch("claude-opus-5-5", "claude-fable-5-2")
        self.assertEqual(self.context(self.workflow()), self.table_on("claude-fable-5-2") + "\n" + self.STAGES)
        self.switch("claude-opus-5-5", "claude-fable-5-2", "s2")  # no table yet, and the first one is built on Fable
        self.assertEqual(self.context(self.workflow("s2")), self.table_on("claude-fable-5-2") + "\n" + self.STAGES)
        self.assertIsNone(self.workflow("s2"))

    def test_a_switch_that_leaves_the_table_as_it_was_gives_nothing(self):
        self.assertIn(self.table(), self.context(self.workflow()))
        self.assertIsNone(self.switch("claude-opus-5-5", "claude-opus-5-5[1m]"))
        self.assertIsNone(self.workflow())
        self.options(delegation="off")
        self.assertIsNone(self.switch("claude-opus-5-5", "claude-opus-5-5[1m]"))
        self.options(delegation="strict", CLAUDE_CODE_SUBAGENT_MODEL="haiku", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.assertIsNone(self.switch("claude-opus-5-5", "claude-sonnet-5-5"))  # the forced table names no model

    def landing(self, session_id: str, was: str, now: str):
        """The first table build runs a switch from `was` to `now` after its text is built, before the hook marks it."""
        real, fired = hooks._table_now, []

        def build(hook_input: dict, snap: settings.Snapshot, model: object = None) -> str:
            text = real(hook_input, snap, model)
            if not fired:
                fired.append(True)
                hooks.HANDLERS["model-switch"]({"session_id": session_id, "cwd": str(self.project), "from_model": was,
                                                "to_model": now, "source": "command"})
            return text
        return mock.patch.object(hooks, "_table_now", build)

    def test_a_switch_that_lands_while_the_first_table_is_built_gives_the_new_models_table_on_every_path(self):
        brief = ("An agent knows only what its brief says. For AI models, clear instructions are the exact key to unlocking "
                 "their potential.")
        result = {"resolvedModel": "claude-haiku-5-5", "status": "completed", "totalTokens": 1}
        for name, give in (("edit", self.edit), ("workflow", self.workflow),
                           ("agent", lambda s: hooks.post_agent({**self.call("general-purpose", LOOKUP, s),
                                                                 "tool_response": result}))):
            with self.subTest(name):
                session_id, opus = "w-" + name, self.table_on("claude-opus-5-5")
                self.session_on("claude-opus-5-5", session_id)
                with self.landing(session_id, "claude-opus-5-5", "claude-fable-5-2"):
                    self.assertNotIn(opus, self.context(give(session_id)))
                self.assertIn(self.table_on("claude-fable-5-2") + "\n" + (brief if name == "edit" else self.STAGES),
                              self.context(give(session_id)))
                self.assertNotIn(self.table_on("claude-fable-5-2"), self.context(give(session_id)))
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"] * 3)

    def test_a_switch_that_lands_while_a_table_owed_again_is_built_gives_the_newest_models_table(self):
        self.session_on("claude-opus-5-5")
        self.assertIn(self.table_on("claude-opus-5-5"), self.context(self.workflow()))
        self.switch("claude-opus-5-5", "claude-fable-5-2")
        with self.landing("s1", "claude-fable-5-2", "claude-sonnet-5-5"):
            self.assertIsNone(self.workflow())
        self.assertEqual(self.context(self.workflow()), self.table_on("claude-sonnet-5-5") + "\n" + self.STAGES)
        self.assertIsNone(self.workflow())

    def test_a_switch_that_leaves_the_table_as_it_was_while_it_is_built_gives_it_once(self):
        self.session_on("claude-opus-5-5")
        table = self.table_on("claude-opus-5-5") + "\n" + self.STAGES
        with self.landing("s1", "claude-opus-5-5", "claude-opus-5-5[1m]"):
            self.assertEqual(self.context(self.workflow()), table)
        self.assertIsNone(self.workflow())
        self.assertIsNone(self.edit())
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"])

    def between(self, session_id: str, was: str, now: str, give):
        """A switch from `was` to `now` whose write of the session's record waits until `give()`, run after the switch
        recorded the new model, has read it and returned; gives back what `give()` returned."""
        real, out = store.mutate_entry, []

        def write(name: str, key: object, change, *args, **kwargs):
            if name == "briefs" and not out:
                out.append(None)
                out[0] = give()
            return real(name, key, change, *args, **kwargs)
        with mock.patch.object(store, "mutate_entry", write):
            hooks.HANDLERS["model-switch"]({"session_id": session_id, "cwd": str(self.project), "from_model": was,
                                            "to_model": now, "source": "command"})
        return out[0]

    def gives(self, name: str):
        result = {"resolvedModel": "claude-haiku-5-5", "status": "completed", "totalTokens": 1}
        return {"edit": self.edit, "workflow": self.workflow,
                "agent": lambda s: hooks.post_agent({**self.call("general-purpose", LOOKUP, s), "tool_response": result})}[name]

    def test_a_table_given_between_a_switchs_record_and_its_write_is_not_given_again(self):
        for name in ("edit", "workflow", "agent"):
            with self.subTest(first=name):
                session_id, give = "first-" + name, self.gives(name)
                self.session_on("claude-haiku-5-5", session_id)
                out = self.between(session_id, "claude-haiku-5-5", "claude-opus-5-5", lambda: give(session_id))
                self.assertIn(self.table_on("claude-opus-5-5"), self.context(out))
                self.assertNotIn("retable", store.load_entry("briefs", session_id))
                for _ in range(2):
                    self.assertIsNone(self.workflow(session_id))
        with self.subTest(first="mod"):
            self.session_on("claude-haiku-5-5", "first-mod")
            hooks.HANDLERS["mod-start"]({"session_id": "first-mod", "model": "claude-haiku-5-5"})
            self.between("first-mod", "claude-haiku-5-5", "claude-opus-5-5", lambda: hooks.HANDLERS["mod-delegate"](
                {"session_id": "first-mod", "kind": "table", "model": "claude-opus-5-5"}))
            self.assertNotIn("retable", store.load_entry("briefs", "first-mod"))
            self.assertIsNone(self.workflow("first-mod"))
        for name in ("workflow", "agent"):
            with self.subTest(again=name):
                session_id, give = "again-" + name, self.gives(name)
                self.session_on("claude-opus-5-5", session_id)
                self.assertIn(self.table_on("claude-opus-5-5"), self.context(self.workflow(session_id)))
                self.switch("claude-opus-5-5", "claude-fable-5-2", session_id)
                out = self.between(session_id, "claude-fable-5-2", "claude-sonnet-5-5", lambda: give(session_id))
                self.assertIn(self.table_on("claude-sonnet-5-5"), self.context(out))
                for _ in range(2):
                    self.assertIsNone(self.workflow(session_id))

    def test_a_switch_there_and_back_with_no_result_between_gives_nothing(self):
        haiku, opus = self.table_on("claude-haiku-5-5"), self.table_on("claude-opus-5-5")
        self.session_on("claude-haiku-5-5")
        self.assertIn(haiku, self.context(self.workflow()))
        self.switch("claude-haiku-5-5", "claude-opus-5-5")
        self.assertIn(opus, self.context(self.workflow()))
        self.switch("claude-opus-5-5", "claude-haiku-5-5")
        self.switch("claude-haiku-5-5", "claude-opus-5-5")
        self.switch("claude-opus-5-5", "claude-haiku-5-5")
        self.assertIn(haiku, self.context(self.workflow()))
        self.switch("claude-haiku-5-5", "claude-opus-5-5")
        self.switch("claude-opus-5-5", "claude-haiku-5-5")
        self.assertIsNone(self.workflow())
        self.switch("claude-haiku-5-5", "claude-fable-5-2")
        self.switch("claude-fable-5-2", "claude-haiku-5-5[1m]")  # the same text as Haiku's
        self.assertIsNone(self.workflow())
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"] * 3)

    def test_a_table_for_value_that_is_not_a_model_gives_one_table_and_no_more(self):
        for value in ([1], {"a": 1}, 5, "x" * 5_000_000, None):
            with self.subTest(kind=type(value).__name__):
                session_id = f"odd-{type(value).__name__}"
                self.session_on("claude-opus-5-5", session_id)
                self.assertIn(self.table_on("claude-opus-5-5"), self.context(self.workflow(session_id)))
                store.mutate_entry("briefs", session_id, lambda entry: entry.update(table_for=value))
                self.switch("claude-opus-5-5", "claude-fable-5-2", session_id)
                self.assertIn(self.table_on("claude-fable-5-2"), self.context(self.workflow(session_id)))
                self.assertIsNone(self.workflow(session_id))
                store.mutate_entry("briefs", session_id, lambda entry: entry.update(table_for=value, retable=True))
                self.assertIn(self.table_on("claude-fable-5-2"), self.context(self.workflow(session_id)))
                self.assertIsNone(self.workflow(session_id))
                hooks.HANDLERS["mod-delegate"]({"session_id": session_id, "kind": "table", "model": value})
                self.assertIsNone(self.workflow(session_id))

    def test_a_long_string_the_mod_sends_is_stored_nowhere(self):
        long = "opus" * 1_000_000
        send = lambda model: hooks.HANDLERS["mod-delegate"]({"session_id": "s1", "kind": "table", "model": model})  # noqa: E731
        send("opus" * 32)
        self.assertEqual(store.load_entry("briefs", "s1")["table_for"], "opus" * 32)
        send(long)
        self.assertFalse("table_for" in store.load_entry("briefs", "s1"))
        hooks.HANDLERS["mod-start"]({"session_id": "s1", "settings": {"policy": {"availableModelsMatch": long}}})
        hooks.HANDLERS["mod-usage"]({"session_id": "s1", "agent_id": long, "usage": {"model": "claude-haiku-5-5"}})
        stored = [path.read_text(encoding="utf-8") for path in self.data.rglob("*") if path.is_file()]
        self.assertTrue(stored)
        self.assertFalse([text for text in stored if "opus" * 33 in text])

    def test_a_session_that_had_the_table_at_its_start_gets_the_new_one_from_the_switch(self):
        for options, extra in (({"delegation": "off"}, {}), ({"delegation": "strict"}, {"agent_type": "researcher"})):
            with self.subTest(options=options, extra=extra):
                self.options(**options)
                out = self.switch("claude-opus-5-5", "claude-fable-5-2", **extra)
                self.assertEqual(out["hookSpecificOutput"],
                                 {"hookEventName": "PostModelSwitch", "additionalContext": self.table_on("claude-fable-5-2")})
                self.assertIsNone(self.workflow(**extra))

    def test_a_resume_that_restores_the_model_records_it_and_gives_no_table(self):
        for delegation in ("off", "strict", "on"):
            with self.subTest(delegation=delegation):
                self.options(delegation=delegation)
                session_id = "r-" + delegation
                if delegation != "off":
                    self.assertIn(self.table(), self.context(self.workflow(session_id)))
                self.assertIsNone(self.switch("claude-opus-5-5", "claude-fable-5-2", session_id, source="resume"))
                self.assertEqual(session.model(session_id), "claude-fable-5-2")
                self.assertIsNone(self.workflow(session_id))

    def resume(self, session_id: str, startup: str, restored: str, restore_first: bool, **extra) -> tuple[str, str]:
        """A resume that starts on `startup` and restores `restored`, the hooks run through the launcher in either order:
        what SessionStart and the restore gave."""
        start = {"session_id": session_id, "cwd": str(self.project), **extra}
        restore = {**start, "from_model": startup, "to_model": restored, "source": "resume"}
        self.advance(hooks.MOD_FRESH + 1)
        if restore_first:
            switched = run_hook("model-switch", restore)
            return run_hook("session-start", {**start, "source": "resume", "model": restored}), switched
        started = run_hook("session-start", {**start, "source": "resume", "model": startup})
        return started, run_hook("model-switch", restore)

    def test_a_resume_leaves_a_session_that_gets_the_table_at_its_start_with_the_table_of_the_model_it_runs_on(self):
        brief = ("An agent knows only what its brief says. For AI models, clear instructions are the exact key to unlocking "
                 "their potential.")
        for name, options, extra in (("off", {"delegation": "off"}, {}),
                                     ("teammate", {"delegation": "strict"}, {"agent_type": "researcher"}),
                                     ("forced", {"CLAUDE_CODE_SUBAGENT_MODEL": "haiku",
                                                 "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}, {})):
            self.options(**options)
            for restored in ("claude-sonnet-5-5", "claude-opus-5-5[1m]"):
                differs = self.table_on("claude-opus-5-5") != self.table_on(restored)
                self.assertEqual(differs, name != "forced" and restored == "claude-sonnet-5-5")  # the forced table names no model
                for restore_first in (False, True):
                    with self.subTest(name=name, restored=restored, restore_first=restore_first):
                        session_id = f"{name}-{restored}-{restore_first}"
                        start = {"session_id": session_id, "cwd": str(self.project), **extra}
                        self.assertEqual(self.context(json.loads(run_hook("session-start", {
                            **start, "source": "startup", "model": "claude-opus-5-5"}))),
                            self.table_on("claude-opus-5-5") + "\n" + brief)
                        switched = run_hook("model-switch", {**start, "from_model": "claude-opus-5-5", "to_model": restored,
                                                             "source": "command"})
                        self.assertEqual(self.context(json.loads(switched)) if switched else None,
                                         self.table_on(restored) if differs else None)
                        started, restore = self.resume(session_id, "claude-opus-5-5", restored, restore_first, **extra)
                        given = [self.context(json.loads(out)) for out in (started, restore) if out]
                        if restore_first:
                            self.assertEqual((restore, given), ("", [self.table_on(restored) + "\n" + brief]))
                        elif differs:
                            self.assertEqual(given, [self.table_on("claude-opus-5-5") + "\n" + brief, self.table_on(restored)])
                        else:
                            self.assertEqual((restore, given), ("", [self.table_on(restored) + "\n" + brief]))
                        self.assertEqual(self.resume(session_id, "claude-opus-5-5", restored, False, **extra)[1] == "",
                                         not differs)  # each resume's start gives the startup model's table again
                        self.assertEqual(run_hook("model-switch", {**start, "from_model": restored, "to_model": restored,
                                                                   "source": "resume"}), "")
                        self.assertIsNone(self.workflow(session_id, **extra))

    def test_a_resume_restore_in_a_delegating_session_gives_nothing_and_owes_no_table_in_either_order(self):
        for delegation in ("strict", "on"):
            for restore_first in (False, True):
                with self.subTest(delegation=delegation, restore_first=restore_first):
                    self.options(delegation=delegation)
                    session_id = f"{delegation}-{restore_first}"
                    start = {"session_id": session_id, "cwd": str(self.project)}
                    run_hook("session-start", {**start, "source": "startup", "model": "claude-opus-5-5"})
                    self.assertIn(self.table_on("claude-opus-5-5"), self.context(self.workflow(session_id)))
                    run_hook("model-switch", {**start, "from_model": "claude-opus-5-5", "to_model": "claude-sonnet-5-5",
                                              "source": "command"})
                    self.assertEqual(self.context(self.workflow(session_id)), self.table_on("claude-sonnet-5-5") + "\n" + self.STAGES)
                    self.assertEqual(self.resume(session_id, "claude-opus-5-5", "claude-sonnet-5-5", restore_first), ("", ""))
                    self.assertNotIn("retable", store.load_entry("briefs", session_id))
                    self.assertIsNone(self.workflow(session_id))

    def test_a_switch_from_a_command_a_picker_the_sdk_or_claude_code_itself_gives_the_new_table(self):
        for source in ("command", "picker", "sdk", "auto", None):
            with self.subTest(source=source):
                extra = {"source": source} if source else {}
                self.options(delegation="off")
                out = self.switch("claude-opus-5-5", "claude-fable-5-2", f"off-{source}", **extra)
                self.assertEqual(self.context(out), self.table_on("claude-fable-5-2"))
                self.options(delegation="strict")
                session_id = f"strict-{source}"
                self.assertIn(self.table(), self.context(self.workflow(session_id)))
                self.assertIsNone(self.switch("claude-opus-5-5", "claude-fable-5-2", session_id, **extra))
                self.assertEqual(self.context(self.workflow(session_id)), self.table_on("claude-fable-5-2") + "\n" + self.STAGES)

    def test_no_table_for_a_session_that_had_it_at_its_start_a_subagent_a_fork_or_routing_off(self):
        self.options(delegation="off")
        self.assertIsNone(self.edit())
        self.assertIsNone(self.workflow())
        self.options(delegation="strict")
        self.assertIsNone(self.edit(agent_type="model-router:implementer"))
        self.assertIsNone(self.edit(agent_id="a1"))
        self.assertIsNone(self.workflow(agent_id="a1"))
        for agent in ("fork", "web-fetch"):
            self.assertNotIn(self.table(), self.context(self.done(agent, LOOKUP, "claude-haiku-5-5")))
        self.options(delegation="strict", routing_mode="off")
        self.assertIsNone(self.edit())
        # None of those calls marked the session, so the first one that counts still gets the table.
        self.options(delegation="strict", routing_mode="auto")
        self.assertIn(self.table(), self.context(self.workflow()))


class StatusRouting(Sandbox):
    def test_a_routing_value_that_is_not_text_asks_for_no_switch(self):
        for routing in (["on"], {"on": True}, 1, None):
            with self.subTest(routing=routing):
                answer = modpath.status({"session_id": "s1", "routing": routing})
                self.assertEqual((answer["ok"], answer["routing"], "reply" in answer), (True, True, False))


def handed_the_engine_to_a_nested_function(text: str) -> list[str]:
    """Names called with `$` as an argument that the file does not declare at its top level or import, and the
    shapes that carry `$` as a value (an object, an array, a ternary, an alias)."""
    top = {name for pair in re.findall(r"^(?:export )?(?:async )?function (\w+)|^(?:export )?const (\w+)\b", text, re.M)
           for name in pair if name}
    for line in re.findall(r"^import .*? from ", text, re.M):
        top.update(re.findall(r"\w+", line.replace("import type", "import")))
    # Strings, then comments, so a paren or a quote inside one can't end an argument list early.
    text = re.sub(r"'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|`[^`$\n]*`", "''", text)
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    named = set()
    for call in re.finditer(r"(?<![\w$.])(?<!function )(\w+(?:\??\.\w+)*)(?:<[^<>()]*>)?(?:\?\.)?\(", text):
        depth, start, args = 1, call.end(), []
        for at in range(call.end(), len(text)):
            if text[at] in "([{":
                depth += 1
            elif text[at] in ")]}":
                depth -= 1
                if depth == 0:
                    break
            elif text[at] == "," and depth == 1:
                args.append(text[start:at])
                start = at + 1
        if any(arg.strip() == "$" for arg in [*args, text[start:at]]) and call[1].split(".")[0].rstrip("?") not in top:
            named.add(call[1])
    value = r"(?<![\w$.])\$(?![\w$.{])"  # `$` alone: not `$.ui`, not `${` of a template
    for shape, found in {"{ $ } or [$]": rf"[{{\[,]\s*{value}\s*[,}}\]]", "ternary": rf"\?\s*{value}\s*:|:\s*{value}\s*[,;)}}\]\n]",
                         "alias": rf"=\s*{value}\s*(?:[;,)\n]|$)"}.items():
        if re.search(found, text):
            named.add(shape)
    return sorted(named - top)


class ModLoaderRules(Sandbox):
    def test_the_engine_handle_goes_only_to_functions_declared_at_the_top_of_the_file(self):
        # Claude Code's loader refuses a module that passes `$` to a function declared inside another one.
        text = (PLUGIN / "hooks" / "router.ts").read_text(encoding="utf-8")
        self.assertEqual(handed_the_engine_to_a_nested_function(text), [])
        self.assertEqual(handed_the_engine_to_a_nested_function(text + "\nfunction a(){ lift($) }\nconst b = () => inner(1, $)\n"),
                         ["inner", "lift"])

    def test_the_check_reads_more_shapes_than_a_plain_call(self):
        text = (PLUGIN / "hooks" / "router.ts").read_text(encoding="utf-8")
        for shape in ("x.fn($)", "fn?.($)", "go({ $ })", "go({ engine: $ })", "go([$])", "go(ok ? $ : null)", "go(ok ? null : $)",
                      "const e = $", "go('a)', $)", 'go("a)", $)', "go(`a)`, $)", "go(a /* ) */, $)", "go(a, // )\n $)"):
            with self.subTest(shape=shape):
                self.assertNotEqual(handed_the_engine_to_a_nested_function(f"{text}\n{shape}\n"), [])
        for shape in ("refresh($, opts, live)", "later($, () => ok('a)'))", "$.ui.toast('a)')", "const a = '$'", "const t = `${$.x}`",
                      "const r = /(?=\\s|$)/", "x.fn($.ui)", "// go($)"):
            with self.subTest(shape=shape):
                self.assertEqual(handed_the_engine_to_a_nested_function(f"{text}\n{shape}\n"), [])
