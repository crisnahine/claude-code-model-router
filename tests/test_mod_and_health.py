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

from support import LOOKUP, PLUGIN, Sandbox, cfg, cli, health, hooks, ledger, modpath, run_cli, run_hook, session, settings, spawn, store

BRIEF = ("An agent knows only what its brief says. For AI models, clear instructions are the exact key to unlocking "
         "their potential.")
STAGES = "In a Workflow script, each `agent()` stage names `model` and `effort` by the same table."
BEDROCK_403 = ("Agent terminated early due to an API error: AWS authentication failed · enable this model for your "
               "account and region in the Amazon Bedrock console · API Error: 403 You don't have access to the "
               "model with the specified model ID.")


class RefusedNewestId(Sandbox):
    def setUp(self):
        super().setUp()
        os.environ["AI_AGENT"] = "claude-code_2-1-351_harness"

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

    def test_either_half_of_bedrocks_model_access_answer_strikes_the_newest_id(self):
        self.options(CLAUDE_CODE_USE_BEDROCK="1")
        hint = ("Agent terminated early due to an API error: AWS authentication failed · enable this model for your "
                "account and region in the Amazon Bedrock console")
        denied = ("Agent terminated early due to an API error: AWS authentication failed · API Error: 403 You don't "
                  "have access to the model with the specified model ID.")
        self.assertEqual(self.spawn_and_fail("toolu_1", hint)["model"], "claude-sonnet-5-5")
        self.assertFalse(health.load("bedrock").healthy("claude-sonnet-5-5"))
        self.assertEqual(self.spawn_and_fail("toolu_2", denied, model="haiku")["model"], "claude-haiku-5-5")
        self.assertFalse(health.load("bedrock").healthy("claude-haiku-5-5"))

    def test_an_expired_aws_token_or_a_rejected_foundry_credential_strikes_no_newest_id(self):
        expired = ("Agent terminated early due to an API error: AWS authentication failed · run /login and select "
                   "\"Claude Platform on AWS · refresh credentials\" · if credentials are current, check AWS permissions and "
                   "model access · API Error: 403 The security token included in the request is expired")
        self.options(CLAUDE_CODE_USE_BEDROCK="1")
        self.assertEqual(self.spawn_and_fail("toolu_1", expired)["model"], "claude-sonnet-5-5")
        self.assertTrue(health.load("bedrock").healthy("claude-sonnet-5-5"))
        del os.environ["CLAUDE_CODE_USE_BEDROCK"]
        rejected = ("Agent terminated early due to an API error: Microsoft Foundry authentication failed · refresh your "
                    "Foundry credential and retry · API Error: 401 Unauthorized")
        self.options(CLAUDE_CODE_USE_FOUNDRY="1")
        self.assertEqual(self.spawn_and_fail("toolu_2", rejected, model="haiku")["model"], "claude-haiku-5-5")
        self.assertTrue(health.load("foundry").healthy("claude-haiku-5-5"))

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
        self.agent("designer", "claude-sonnet-5-5", folder=self.home / "agents")
        self.assertEqual(self.spawn("designer")["model"], "claude-sonnet-5-5")
        updated = self.pre("designer", "design the store")["updatedInput"]
        self.assertNotIn("model", updated)  # the hook can only write the alias, and Claude Code runs the file's own ID
        self.assertTrue(updated["effort"])

    def test_setting_effort_keeps_a_1m_variant(self):
        self.agent("reader", "sonnet[1m]", folder=self.home / "agents")
        self.assertEqual(self.spawn("reader")["model"], "sonnet[1m]")
        self.assertEqual(self.pre("reader", "design the store")["updatedInput"]["model"], "sonnet")

    def test_a_project_agents_exact_id_runs_as_named_on_the_mod_and_as_its_alias_on_the_hook(self):
        # A call with no model runs the project file's own, which may not be the one the reader saw.
        self.agent("reader", "sonnet[1m]")
        self.assertEqual(self.spawn("reader")["model"], "sonnet[1m]")
        self.assertEqual(self.pre("reader", "design the store")["updatedInput"]["model"], "sonnet")

    def test_a_users_rule_naming_an_exact_id_is_written_on_the_call_since_the_session_is_stronger(self):
        self.options(MAX_TIER="sonnet")
        self.override({"agents": {"general-purpose": {"model": "claude-sonnet-5-5"}}}, user=True)
        updated = self.pre("general-purpose", "design the store")["updatedInput"]
        self.assertEqual(updated["model"], "sonnet")

    def test_a_users_rule_naming_the_alias_is_written_on_the_call(self):
        self.options(MAX_TIER="sonnet")
        self.override({"agents": {"general-purpose": {"model": "sonnet"}}}, user=True)
        self.assertEqual(self.pre("general-purpose", "design the store")["updatedInput"]["model"], "sonnet")

    def test_a_users_rule_naming_an_exact_id_is_sent_whole_by_the_mod(self):
        self.options(MAX_TIER="sonnet")
        self.override({"agents": {"general-purpose": {"model": "claude-sonnet-5-5"}}}, user=True)
        self.assertEqual(self.spawn("general-purpose")["model"], "claude-sonnet-5-5")

    def test_a_rule_naming_an_exact_id_over_an_agent_with_another_model_is_written_on_the_call(self):
        self.options(MAX_TIER="sonnet")
        self.agent("designer", "haiku", folder=self.home / "agents")
        self.override({"agents": {"designer": {"model": "claude-sonnet-5-5"}}}, user=True)
        self.assertEqual(self.pre("designer", "design the store")["updatedInput"]["model"], "sonnet")

    def test_a_call_naming_the_exact_id_keeps_it(self):
        self.options(MAX_TIER="sonnet")
        updated = self.pre("general-purpose", "design the store", model="claude-sonnet-5-5")["updatedInput"]
        self.assertEqual(updated["model"], "claude-sonnet-5-5")

    def test_a_users_agent_whose_own_model_is_the_exact_id_keeps_it(self):
        self.options(MAX_TIER="sonnet")
        self.agent("designer", "claude-sonnet-5-5", folder=self.home / "agents")
        self.assertEqual(self.spawn("designer")["model"], "claude-sonnet-5-5")
        self.assertEqual(self.pre("designer", "design the store")["updatedInput"]["model"], "sonnet")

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
        (self.data / modpath.MARKS).mkdir(parents=True, exist_ok=True)  # so "../x" resolves to the file below
        outside = self.data / "x.moved"
        outside.write_text("")
        for bad in ("../x", "a/b", "..", "", None, 5, "x" * 300):
            self.assertFalse(modpath.moved(bad), bad)
        self.assertTrue(outside.exists())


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
        unknown = spawn.redo_note({**same, "model": None, "was": None})
        self.assertTrue(unknown.startswith("This redo ran on its model at max, "), unknown)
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
        for env in ({}, {"max_tier": "sonnet"}, {"CLAUDE_CODE_EFFORT_LEVEL": "high"}, {"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL": "haiku"},
                    {"CLAUDE_CODE_SUBAGENT_MODEL": "haiku"}):
            with self.subTest(env=env):
                self.options(**env)
                answer = hooks.HANDLERS["mod-start"]({"session_id": "s1"})
                self.assertEqual(set(answer), {"ok", "delegate"})
                self.assertIn("\n" + hooks._table(settings.resolve(cfg.load()), cfg.load()) + "\n", answer["delegate"]["note"])
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="opus", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.assertEqual(hooks.HANDLERS["mod-start"]({"session_id": "s1"}), {"ok": True})
        self.options(routing_mode="off")
        self.assertEqual(hooks.HANDLERS["mod-start"]({"session_id": "s1"}), {"ok": True})

    def test_mod_start_answers_the_delegation_the_mod_enforces(self):
        table = hooks._table(settings.resolve(cfg.load()), cfg.load())
        moved = "Model Router: this session's own tool calls have moved 100,000 characters or more with no agent started. "
        acted_moved = "Model Router: this session's own tool calls have moved 200,000 characters or more with no agent started. "
        refuses = " From here, reads, searches, edits and commands are refused until an agent starts."
        note = moved + hooks._DELEGATE + refuses + "\n" + table + "\n" + STAGES + "\n" + BRIEF
        acted_note = acted_moved + hooks._DELEGATE + refuses + "\n" + table + "\n" + STAGES + "\n" + BRIEF
        alone, acted_alone = moved + hooks._DELEGATE + refuses + "\n" + BRIEF, acted_moved + hooks._DELEGATE + refuses + "\n" + BRIEF
        deny = ("Model Router (delegation: strict): this session's own tool calls have moved 100,000 characters or more "
                "with no agent started (a fork or the web-fetch agent does not count as one), so this one is refused. Hand this "
                "work to an agent now: once one starts, tool calls run here again.")
        acted_deny = deny.replace("100,000", "200,000")
        lifted = "Model Router (delegation: strict): the refusals are off now, so tool calls run here."
        fetch = ("A page the web-fetch agent reads counts as this session's own read. Give the page to another agent, "
                 "which can fetch it itself.")
        ask = lambda: hooks.HANDLERS["mod-start"]({"session_id": "s1"})  # noqa: E731
        self.assertEqual(ask()["delegate"], {"after": 100000, "acted": 200000, "each": 4000, "note": note, "deny": deny, "lifted": lifted, "fetch": fetch,
                                             "acted_note": acted_note, "acted_deny": acted_deny, "alone": alone,
                                             "acted_alone": acted_alone})
        self.options(delegation="on")
        self.assertEqual(ask()["delegate"], {"after": 100000, "acted": 200000, "each": 4000,
                                             "note": moved + hooks._DELEGATE + "\n" + table + "\n" + STAGES + "\n" + BRIEF,
                                             "acted_note": acted_moved + hooks._DELEGATE + "\n" + table + "\n" + STAGES + "\n" + BRIEF,
                                             "alone": moved + hooks._DELEGATE + "\n" + BRIEF,
                                             "acted_alone": acted_moved + hooks._DELEGATE + "\n" + BRIEF})
        self.options(delegation="nonsense")
        self.assertEqual(ask()["delegate"], {"after": 100000, "acted": 200000, "each": 4000, "note": note, "deny": deny, "lifted": lifted, "fetch": fetch,
                                             "acted_note": acted_note, "acted_deny": acted_deny, "alone": alone,
                                             "acted_alone": acted_alone})
        self.options(delegation="off")
        self.assertNotIn("delegate", ask())
        self.options(delegation="strict", CLAUDE_CODE_SUBAGENT_MODEL="opus", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.assertNotIn("delegate", ask())
        self.options(routing_mode="off")
        self.assertEqual(ask(), {"ok": True})

    def test_mod_delegate_writes_one_gate_row_for_a_reminder_a_refusal_or_its_end_and_nothing_else(self):
        send = lambda **fields: hooks.HANDLERS["mod-delegate"]({"session_id": "s1", **fields})  # noqa: E731
        for kind, row in (("reminder", "delegate"), ("deny", "delegate-deny"), ("lifted", "delegate-lifted")):
            before = len(ledger.read())
            self.assertEqual(send(kind=kind), {"ok": True, **({"noted": "saved", "table": True} if kind == "reminder" else {})})
            rows = ledger.read()
            self.assertEqual(len(rows), before + 1)
            self.assertEqual({k: rows[-1][k] for k in ("event", "session", "kind")},
                             {"event": "gate", "session": "s1", "kind": row})
        written = len(ledger.read())
        for junk in ("table", "nonsense", "", None, ["reminder"], {"a": 1}, 7):
            self.assertEqual(send(kind=junk), {"ok": True}, junk)
        self.assertEqual(hooks.HANDLERS["mod-delegate"]({"session_id": "s1"}), {"ok": True})
        self.assertEqual(len(ledger.read()), written)

    def test_a_note_after_the_hooks_table_goes_without_it_and_one_before_any_table_carries_and_claims_it(self):
        send = lambda session_id, model="claude-opus-5-5": hooks.HANDLERS["mod-delegate"](  # noqa: E731
            {"session_id": session_id, "kind": "reminder", "model": model})
        rows = lambda: [r["kind"] for r in ledger.read() if r.get("event") == "gate"]  # noqa: E731
        for session_id in ("s1", "s2"):
            self.session_on("claude-opus-5-5", session_id)
            hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": "claude-opus-5-5"})
        self.assertTrue(hooks.post_agent({**self.call("general-purpose", LOOKUP), "tool_response": {"status": "completed"}}))
        before = store.load_entry("briefs", "s1")["table_for"]
        for _ in range(2):  # under strict it comes again
            self.assertEqual(send("s1"), {"ok": True, "noted": "saved", "table": False})
        self.assertEqual([store.load_entry("briefs", "s1")[key] for key in ("note", "table_for")], [True, before])
        self.assertEqual(rows(), ["table", "delegate", "delegate"])
        self.assertEqual([send("s2"), send("s2")], [{"ok": True, "noted": "saved", "table": True},
                                                    {"ok": True, "noted": "saved", "table": False}])
        self.assertEqual({k: store.load_entry("briefs", "s2").get(k) for k in ("table", "note", "table_for")},
                         {"table": True, "note": True, "table_for": "claude-opus-5-5"})
        self.assertNotIn("Model Router keeps", str(self.done("general-purpose", LOOKUP, "claude-haiku-5-5", session_id="s2")))
        self.assertEqual(rows(), ["table", "delegate", "delegate", "delegate", "delegate"])

    def test_a_note_after_a_switch_that_owes_the_table_carries_the_new_models_table(self):
        switch = lambda was, now: hooks.HANDLERS["model-switch"](  # noqa: E731
            {"session_id": "s1", "cwd": str(self.project), "from_model": was, "to_model": now, "source": "command"})
        self.session_on("claude-opus-5-5")
        hooks.HANDLERS["mod-start"]({"session_id": "s1", "model": "claude-opus-5-5"})
        self.assertTrue(hooks.post_agent({**self.call("general-purpose", LOOKUP), "tool_response": {"status": "completed"}}))
        switch("claude-opus-5-5", "claude-haiku-5-5")
        self.assertTrue(store.load_entry("briefs", "s1").get("retable"))
        answer = hooks.HANDLERS["mod-delegate"]({"session_id": "s1", "kind": "reminder", "model": "claude-haiku-5-5"})
        self.assertEqual(answer, {"ok": True, "noted": "saved", "table": True})
        entry = store.load_entry("briefs", "s1")
        self.assertEqual([entry.get("table_for"), entry.get("retable")], ["claude-haiku-5-5", None])
        self.assertNotIn("Model Router keeps", str(self.done("general-purpose", LOOKUP, "claude-haiku-5-5")))
        # A switch whose table reads the same owes nothing.
        switch("claude-haiku-5-5", "claude-haiku-5-5[1m]")
        self.assertEqual(hooks.HANDLERS["mod-delegate"]({"session_id": "s1", "kind": "reminder", "model": "claude-haiku-5-5[1m]"}),
                         {"ok": True, "noted": "saved", "table": False})

    def test_with_no_refusal_to_follow_a_second_note_is_refused_and_a_failed_record_says_why(self):
        send = lambda session_id: hooks.HANDLERS["mod-delegate"](  # noqa: E731
            {"session_id": session_id, "kind": "reminder", "model": "claude-opus-5-5"})
        self.options(delegation="on")
        self.session_on("claude-opus-5-5")
        self.assertEqual([send("s1"), send("s1")], [{"ok": True, "noted": "saved", "table": True}, {"ok": True, "noted": "refused"}])
        self.assertEqual([r["kind"] for r in ledger.read() if r.get("event") == "gate"], ["delegate"])
        for failed in ("busy", "unreadable"):
            with mock.patch.object(store, "mutate_entry", return_value=failed):
                self.assertEqual(send("s3"), {"ok": True, "noted": failed})
        self.assertEqual([r["kind"] for r in ledger.read() if r.get("event") == "gate"], ["delegate"])

    def test_mod_delegate_runs_from_the_command_line(self):
        self.assertEqual(json.loads(run_hook("mod-delegate", {"session_id": "s1", "kind": "deny"})), {"ok": True})
        self.assertEqual(ledger.read()[-1]["kind"], "delegate-deny")

    def test_mod_start_builds_its_texts_for_the_model_the_mod_sends(self):
        self.session_on("claude-opus-5-5")  # the switch hook may not have recorded the new model yet
        answer = hooks.HANDLERS["mod-start"]({"session_id": "s1", "model": "claude-fable-5-2"})
        table = hooks._table_now({"session_id": "s1"}, settings.Snapshot({"session_id": "s1"}), "claude-fable-5-2")
        self.assertIn("- opus at high: a judgment call", table)
        self.assertIn("\n" + table + "\n", answer["delegate"]["note"])


class HooksOnlyTable(Sandbox):
    """Without the mod a delegating session gets no delegation note, so the settings hooks give it the table once."""
    TOLD = ("Model Router: an agent starts from its brief alone. For AI models, clear instructions are the exact key to "
            "unlocking their potential. ")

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
                self.assertEqual(first, self.TOLD + self.table() + "\n" + STAGES)
                self.assertNotIn(self.table(), self.context(self.done("general-purpose", LOOKUP, "claude-haiku-5-5",
                                                                      session_id="a-" + delegation)))
                self.assertIsNone(self.workflow("a-" + delegation))
                self.assertEqual(self.context(self.workflow("w-" + delegation)), self.table() + "\n" + STAGES)
                self.assertIsNone(self.workflow("w-" + delegation))
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"] * 4)

    def test_the_first_agent_result_carries_the_brief_sentence_with_the_table_with_or_without_the_mod(self):
        for with_mod in (False, True):
            with self.subTest(with_mod=with_mod):
                session_id = f"m-{with_mod}"
                self.session_on("claude-opus-5-5", session_id)
                if with_mod:
                    self.mod_start(session_id)
                seen = [self.agent_result(session_id) for _ in range(3)]
                self.assertEqual(seen, [self.TOLD + self.table_on("claude-opus-5-5") + "\n" + STAGES, "", ""])
        self.assertIn(self.table(), self.context(self.workflow("w")))
        self.assertEqual(self.agent_result("w"), self.TOLD.strip())  # a Workflow result carries no sentence, so the first Agent one does

    def test_a_workflow_call_reaches_its_own_settings_hook(self):
        groups = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PostToolUse"]
        self.assertEqual([g["matcher"] for g in groups if any(h["args"][1] == "post-workflow" for h in g["hooks"])], ["Workflow"])
        self.assertEqual(json.loads(run_hook("post-workflow", {"session_id": "s1", "tool_name": "Workflow"}))
                         ["hookSpecificOutput"]["additionalContext"], self.table() + "\n" + STAGES)

    def test_a_first_edit_gets_the_table_and_the_brief_sentence_and_nothing_after(self):
        self.assertEqual(self.context(self.edit()), self.table() + "\n" + BRIEF)
        self.assertIsNone(self.edit())
        self.assertNotIn(self.table(), self.context(self.done("general-purpose", LOOKUP, "claude-haiku-5-5")))

    def test_a_table_that_fails_to_build_is_not_marked_given_and_comes_with_the_next_hook(self):
        with mock.patch.object(hooks, "_table_now", side_effect=RuntimeError("cut short")):
            with self.assertRaises(RuntimeError):
                self.workflow()
        self.assertNotIn("table", store.load_entry("briefs", "s1"))
        self.assertEqual(self.context(self.workflow()), self.table() + "\n" + STAGES)
        self.assertIsNone(self.workflow())
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"])

    def test_a_session_with_no_recorded_model_gets_the_table_of_the_model_its_transcript_names(self):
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
                after = BRIEF if name == "edit" else STAGES
                told = self.TOLD if name == "agent" else ""
                self.assertEqual(self.context(given("t-" + name, transcript_path=str(path))), told + haiku + "\n" + after)
                # A transcript that names no model yet gives the table for an unknown model.
                self.assertEqual(self.context(given("u-" + name, transcript_path=str(path) + ".none")),
                                 told + self.table() + "\n" + after)

    def mod_start(self, session_id: str = "s1", **extra) -> dict:
        return hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": "claude-opus-5-5", **extra})

    def test_with_the_mod_the_first_agent_or_workflow_result_gets_the_table_however_long_after_the_mods_start(self):
        for name in ("workflow", "agent"):
            give = self.gives(name)
            for later in (0, 600):  # a live mod, and one that stopped right after its start
                with self.subTest(name, later=later):
                    session_id = f"{name}-{later}"
                    self.session_on("claude-opus-5-5", session_id)
                    self.assertNotIn("table", self.mod_start(session_id).get("delegate", {}))
                    self.advance(later)
                    self.assertIsNone(self.edit(session_id))  # with the mod, the note carries it
                    told = self.TOLD if name == "agent" else ""
                    self.assertEqual(self.context(give(session_id)), told + self.table_on("claude-opus-5-5") + "\n" + STAGES)
                    self.assertNotIn(self.table_on("claude-opus-5-5"), self.context(give(session_id)))
                    self.assertIsNone(self.workflow(session_id))
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"] * 4)

    def test_a_mod_time_left_in_the_record_gives_the_table_once_with_the_first_edit_or_result(self):
        for first in ("edit", "workflow", "agent"):
            with self.subTest(first=first):
                session_id = "t-" + first
                self.session_on("claude-opus-5-5", session_id)
                store.mutate_entry("briefs", session_id, lambda entry: entry.update(mod=store.now()))
                given = {"edit": lambda: self.edit(session_id), "workflow": lambda: self.workflow(session_id),
                         "agent": lambda: self.done("general-purpose", LOOKUP, "claude-haiku-5-5", session_id=session_id)}
                self.assertIn(self.table_on("claude-opus-5-5"), self.context(given[first]()))
                self.assertEqual([self.table_on("claude-opus-5-5") in self.context(give()) for give in given.values()],
                                 [False] * 3)

    def test_a_mod_record_from_an_earlier_run_leaves_the_first_result_the_table_in_a_run_without_the_mod(self):
        for source in ("resume", "clear", "startup", "fork"):
            with self.subTest(source=source):
                session_id = "s-" + source
                self.mod_start(session_id)
                hooks.session_start({"session_id": session_id, "source": source, "cwd": str(self.project)})
                self.assertIsNone(self.edit(session_id))
                self.assertEqual(self.context(self.workflow(session_id)), self.table() + "\n" + STAGES)
                self.assertIsNone(self.workflow(session_id))

    def test_a_corrupt_record_value_gives_the_table_once_and_breaks_nothing(self):
        for key in ("table", "note", "retable", "table_for", "mod"):
            for value in ([1], {"a": 1}, 5, "x" * 5_000_000, None, False):
                with self.subTest(key=key, kind=type(value).__name__):
                    session_id = f"{key}-{type(value).__name__}-{bool(value)}"
                    self.session_on("claude-opus-5-5", session_id)
                    store.mutate_entry("briefs", session_id, lambda entry: entry.update({key: value}))
                    given = [bool(self.context(self.workflow(session_id))) for _ in range(3)]
                    self.assertEqual(given, [True, False, False])

    def compact(self, session_id: str, model: str = "claude-opus-5-5", **extra) -> str:
        return run_hook("session-start", {"session_id": session_id, "source": "compact", "cwd": str(self.project),
                                          "model": model, **extra})

    def agent_result(self, session_id: str) -> str:
        return self.context(self.done("general-purpose", LOOKUP, "claude-haiku-5-5", session_id=session_id))

    def test_with_the_mod_a_compaction_before_any_table_leaves_it_to_the_first_result_whichever_start_hook_runs_first(self):
        for delegation in ("strict", "on"):
            for mod_first in (False, True):
                with self.subTest(delegation=delegation, mod_first=mod_first):
                    self.options(delegation=delegation)
                    session_id = f"{delegation}-{mod_first}"
                    start = {"session_id": session_id, "source": "startup", "cwd": str(self.project),
                             "model": "claude-opus-5-5"}
                    first, second = ("mod-start", "session-start") if mod_first else ("session-start", "mod-start")
                    answers = {name: run_hook(name, start) for name in (first, second)}
                    self.assertNotIn("table", json.loads(answers["mod-start"])["delegate"])
                    self.assertEqual(answers["session-start"], "")
                    self.assertEqual(self.compact(session_id), "")  # the mod sends no mod-start here
                    self.assertIsNone(self.edit(session_id))
                    self.assertEqual(self.context(self.workflow(session_id)), self.table_on("claude-opus-5-5") + "\n" + STAGES)
                    self.assertNotIn(self.table_on("claude-opus-5-5"), self.agent_result(session_id))
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"] * 4)

    def test_a_compaction_gives_the_table_once_more_with_the_next_agent_or_workflow_result_on_both_paths(self):
        table = self.table_on("claude-opus-5-5") + "\n" + STAGES
        for delegation in ("strict", "on"):
            for given in ("hooks", "mod", "mod-note"):
                with self.subTest(delegation=delegation, given=given):
                    self.options(delegation=delegation)
                    session_id = f"{delegation}-{given}"
                    start = {"session_id": session_id, "source": "startup", "cwd": str(self.project),
                             "model": "claude-opus-5-5"}
                    run_hook("session-start", start)
                    if given != "hooks":
                        run_hook("mod-start", start)
                    if given == "mod-note":
                        run_hook("mod-delegate", {"session_id": session_id, "kind": "reminder"})
                    else:
                        self.assertEqual(self.context(self.workflow(session_id)), table)
                    for _ in range(2):  # two compactions in a row owe one table
                        self.assertEqual(self.compact(session_id), "")
                    self.assertIsNone(self.edit(session_id))
                    self.assertEqual(self.agent_result(session_id), table)
                    self.assertNotIn(table, self.agent_result(session_id))
                    self.assertIsNone(self.workflow(session_id))
                    self.compact(session_id)
                    self.assertEqual(self.context(self.workflow(session_id)), table)
                    self.assertIsNone(self.workflow(session_id))

    def test_after_the_hooks_table_and_a_compaction_the_note_carries_the_table_and_the_next_result_does_not(self):
        for delegation in ("strict", "on"):
            with self.subTest(delegation=delegation):
                self.options(delegation=delegation)
                session_id = "note-" + delegation
                start = {"session_id": session_id, "source": "startup", "cwd": str(self.project), "model": "claude-opus-5-5"}
                run_hook("session-start", start)
                run_hook("mod-start", start)
                self.assertIn(self.table_on("claude-opus-5-5"), self.context(self.workflow(session_id)))
                self.compact(session_id)
                answer = json.loads(run_hook("mod-delegate", {"session_id": session_id, "kind": "reminder",
                                                              "model": "claude-opus-5-5"}))
                self.assertEqual(answer, {"ok": True, "noted": "saved", "table": True})
                self.assertNotIn(self.table_on("claude-opus-5-5"), self.agent_result(session_id))
                self.assertIsNone(self.workflow(session_id))

    def test_a_table_owed_after_a_compaction_comes_first_and_the_note_after_it_goes_without_it(self):
        self.options(delegation="strict")
        start = {"session_id": "s1", "source": "startup", "cwd": str(self.project), "model": "claude-opus-5-5"}
        run_hook("session-start", start)
        run_hook("mod-start", start)
        self.assertIn(self.table_on("claude-opus-5-5"), self.context(self.workflow()))
        self.compact("s1")
        self.assertEqual(self.agent_result("s1"), self.table_on("claude-opus-5-5") + "\n" + STAGES)
        answer = json.loads(run_hook("mod-delegate", {"session_id": "s1", "kind": "reminder", "model": "claude-opus-5-5"}))
        self.assertEqual(answer, {"ok": True, "noted": "saved", "table": False})
        self.assertNotIn(self.table_on("claude-opus-5-5"), self.agent_result("s1"))
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table", "table", "delegate"])

    def test_a_compaction_before_any_table_gives_only_the_first_one(self):
        self.compact("s1")
        self.assertEqual(self.context(self.workflow()), self.table_on("claude-opus-5-5") + "\n" + STAGES)
        self.assertIsNone(self.workflow())
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"])

    def test_a_compaction_right_after_a_switch_gives_one_table_for_the_new_model(self):
        for mod in (False, True):
            with self.subTest(mod=mod):
                session_id = f"switch-{mod}"
                self.session_on("claude-opus-5-5", session_id)
                if mod:
                    self.mod_start(session_id)
                self.assertIn(self.table_on("claude-opus-5-5"), self.context(self.workflow(session_id)))
                self.assertEqual(run_hook("model-switch", {"session_id": session_id, "cwd": str(self.project),
                                                           "from_model": "claude-opus-5-5",
                                                           "to_model": "claude-fable-5-2", "source": "command"}), "")
                self.assertEqual(self.compact(session_id, "claude-fable-5-2"), "")
                self.assertEqual(self.agent_result(session_id), self.table_on("claude-fable-5-2") + "\n" + STAGES)
                self.assertIsNone(self.workflow(session_id))

    def test_a_session_that_had_the_table_at_its_start_gets_it_once_per_compaction_from_the_start_hook(self):
        for options, extra in (({"delegation": "off"}, {}),
                               ({"CLAUDE_CODE_SUBAGENT_MODEL": "haiku", "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}, {}),
                               ({"delegation": "strict"}, {"agent_type": "researcher"})):
            with self.subTest(options=options, extra=extra):
                self.options(**options)
                session_id = "start-" + "-".join(options)
                for _ in range(2):
                    out = json.loads(self.compact(session_id, **extra))
                    self.assertEqual(out["hookSpecificOutput"]["additionalContext"].count(BRIEF), 1)
                    self.assertIsNone(self.workflow(session_id, **extra))
                    self.assertIsNone(self.edit(session_id, **extra))
                    self.assertNotIn(BRIEF, self.agent_result(session_id))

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
                    self.mod_start(session_id)
                self.assertIn(self.table_on(was), self.context(give()))
                self.assertIsNone(self.switch(was, now, session_id))
                self.assertIsNone(self.edit(session_id))
                self.assertEqual(self.context(give()), self.table_on(now) + "\n" + STAGES)
                self.assertNotIn("names neither", self.context(give()))

    def test_a_table_given_while_no_model_is_known_comes_again_once_for_the_model_a_switch_names(self):
        for mod in (False, True):
            with self.subTest(mod=mod):
                session_id = f"unknown-{mod}"
                switch = lambda to: hooks.HANDLERS["model-switch"](  # noqa: E731
                    {"session_id": session_id, "cwd": str(self.project), "to_model": to})
                if mod:  # the note, sent with no model
                    hooks.HANDLERS["mod-start"]({"session_id": session_id})
                    hooks.HANDLERS["mod-delegate"]({"session_id": session_id, "kind": "reminder"})
                    self.assertFalse("table_for" in store.load_entry("briefs", session_id))
                else:
                    self.assertEqual(self.context(self.workflow(session_id)), self.table() + "\n" + STAGES)
                    self.assertIsNone(store.load_entry("briefs", session_id)["table_for"])
                given = []
                for to in ("gpt-9", "claude-opus-5-5", "claude-opus-5-5", "gpt-9"):
                    self.assertIsNone(switch(to))
                    given += [self.context(self.workflow(session_id)), self.context(self.workflow(session_id))]
                self.assertEqual(given, ["", "", self.table_on("claude-opus-5-5") + "\n" + STAGES, "", "", "",
                                         self.table() + "\n" + STAGES, ""])

    @unittest.skipIf(sys.platform == "win32" or getattr(os, "geteuid", lambda: 1)() == 0, "needs POSIX modes that bind the reader")
    def test_a_state_or_marks_folder_that_cannot_be_written_or_listed_breaks_no_hook_and_gives_the_table_once_at_most(self):
        def hook(name: str, hook_input: dict) -> str:
            code, out = run_cli(name, hook_input)
            self.assertEqual(code, 0, name)
            return json.dumps(json.loads(out or "{}").get("hookSpecificOutput", {}).get("additionalContext"))

        marks = self.data / "mod-calls"
        for locked, mode in ((marks, 0), (marks, 0o500), (self.data, 0o500)):
            for mod in (False, True):
                with self.subTest(locked=locked.name, mode=oct(mode), mod=mod):
                    session_id = f"{locked.name}-{mode}-{mod}"
                    call = {**self.call("general-purpose", LOOKUP, session_id), "tool_use_id": "tu1"}
                    if mod:
                        hook("mod-start", {"session_id": session_id})
                    marks.mkdir(parents=True, exist_ok=True)
                    locked.chmod(mode)
                    try:
                        outs = [hook(name, hook_input) for name, hook_input in (
                            ("session-start", {"session_id": session_id, "source": "resume"}), ("mod-spawn", call),
                            ("mod-usage", {"session_id": session_id, "agent_id": "a1"}),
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
            code, out = run_cli(name, hook_input)
            self.assertEqual(code, 0, name)
            json.loads(out or "{}")
            return out

        def every(session_id: str) -> list[str]:
            call = {**self.call("general-purpose", LOOKUP, session_id), "tool_use_id": "tu1", "kind": "reminder"}
            outs = [hook(name, {**call, "tool_response": {"status": "completed"}}) for name in hooks.HANDLERS]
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
                added = [json.loads(out or "{}").get("hookSpecificOutput", {}).get("additionalContext") or "" for out in outs]
                self.assertEqual(sum(self.table() in text for text in added), 0)

    def test_a_table_owed_again_that_fails_to_build_stays_owed_and_comes_with_the_next_result(self):
        self.assertIn(self.table(), self.context(self.workflow()))
        self.switch("claude-opus-5-5", "claude-fable-5-2")
        with mock.patch.object(hooks, "_table_now", side_effect=RuntimeError("cut short")):
            with self.assertRaises(RuntimeError):
                self.workflow()
        self.assertTrue(store.load_entry("briefs", "s1").get("retable"))
        self.assertEqual(self.context(self.workflow()), self.table_on("claude-fable-5-2") + "\n" + STAGES)
        self.assertIsNone(self.workflow())
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"] * 2)

    def test_a_switch_after_the_delegation_note_gives_the_table_again_and_one_before_any_table_gives_nothing_extra(self):
        hooks.HANDLERS["mod-start"]({"session_id": "s1"})
        hooks.HANDLERS["mod-delegate"]({"session_id": "s1", "kind": "reminder"})
        self.switch("claude-opus-5-5", "claude-fable-5-2")
        self.assertEqual(self.context(self.workflow()), self.table_on("claude-fable-5-2") + "\n" + STAGES)
        self.switch("claude-opus-5-5", "claude-fable-5-2", "s2")  # no table yet, and the first one is built on Fable
        self.assertEqual(self.context(self.workflow("s2")), self.table_on("claude-fable-5-2") + "\n" + STAGES)
        self.assertIsNone(self.workflow("s2"))

    def test_a_note_built_before_a_switch_it_had_not_seen_leaves_the_new_models_table_owed(self):
        self.session_on("claude-haiku-5-5")
        self.assertIn(self.table_on("claude-haiku-5-5"), self.context(self.workflow()))
        self.switch("claude-haiku-5-5", "claude-opus-5-5")
        self.note(model="claude-haiku-5-5")
        self.assertEqual(self.context(self.workflow()), self.table_on("claude-opus-5-5") + "\n" + STAGES)
        self.assertIsNone(self.workflow())
        self.note()
        self.assertIsNone(self.workflow())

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
        for name in ("edit", "workflow", "agent"):
            give = self.gives(name)
            with self.subTest(name):
                session_id, opus = "w-" + name, self.table_on("claude-opus-5-5")
                self.session_on("claude-opus-5-5", session_id)
                with self.landing(session_id, "claude-opus-5-5", "claude-fable-5-2"):
                    self.assertNotIn(opus, self.context(give(session_id)))
                self.assertIn(self.table_on("claude-fable-5-2") + "\n" + (BRIEF if name == "edit" else STAGES),
                              self.context(give(session_id)))
                self.assertNotIn(self.table_on("claude-fable-5-2"), self.context(give(session_id)))
        self.assertEqual([row["kind"] for row in self.ledger() if row.get("event") == "gate"], ["table"] * 3)

    def test_a_switch_that_lands_while_a_table_owed_again_is_built_gives_the_newest_models_table(self):
        self.session_on("claude-opus-5-5")
        self.assertIn(self.table_on("claude-opus-5-5"), self.context(self.workflow()))
        self.switch("claude-opus-5-5", "claude-fable-5-2")
        with self.landing("s1", "claude-fable-5-2", "claude-sonnet-5-5"):
            self.assertIsNone(self.workflow())
        self.assertEqual(self.context(self.workflow()), self.table_on("claude-sonnet-5-5") + "\n" + STAGES)
        self.assertIsNone(self.workflow())

    def test_a_switch_that_leaves_the_table_as_it_was_while_it_is_built_gives_it_once(self):
        self.session_on("claude-opus-5-5")
        table = self.table_on("claude-opus-5-5") + "\n" + STAGES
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
        with self.subTest(first="note"):
            self.session_on("claude-haiku-5-5", "first-note")
            self.mod_start("first-note")
            self.between("first-note", "claude-haiku-5-5", "claude-opus-5-5", lambda: self.note("first-note"))
            self.assertNotIn("retable", store.load_entry("briefs", "first-note"))
            self.assertIsNone(self.workflow("first-note"))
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
                self.note(session_id, model=value)
                self.assertIsNone(self.workflow(session_id))

    def test_a_long_string_the_mod_sends_is_stored_nowhere(self):
        long = "opus" * 1_000_000
        self.note(model="opus" * 32)
        self.assertEqual(store.load_entry("briefs", "s1")["table_for"], "opus" * 32)
        self.note(model=long)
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
        if restore_first:
            switched = run_hook("model-switch", restore)
            return run_hook("session-start", {**start, "source": "resume", "model": restored}), switched
        started = run_hook("session-start", {**start, "source": "resume", "model": startup})
        return started, run_hook("model-switch", restore)

    def test_a_resume_leaves_a_session_that_gets_the_table_at_its_start_with_the_table_of_the_model_it_runs_on(self):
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
                            self.table_on("claude-opus-5-5") + "\n" + BRIEF)
                        switched = run_hook("model-switch", {**start, "from_model": "claude-opus-5-5", "to_model": restored,
                                                             "source": "command"})
                        self.assertEqual(self.context(json.loads(switched)) if switched else None,
                                         self.table_on(restored) if differs else None)
                        started, restore = self.resume(session_id, "claude-opus-5-5", restored, restore_first, **extra)
                        given = [self.context(json.loads(out)) for out in (started, restore) if out]
                        if restore_first:
                            self.assertEqual((restore, given), ("", [self.table_on(restored) + "\n" + BRIEF]))
                        elif differs:
                            self.assertEqual(given, [self.table_on("claude-opus-5-5") + "\n" + BRIEF, self.table_on(restored)])
                        else:
                            self.assertEqual((restore, given), ("", [self.table_on(restored) + "\n" + BRIEF]))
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
                    self.assertEqual(self.context(self.workflow(session_id)), self.table_on("claude-sonnet-5-5") + "\n" + STAGES)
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
                self.assertEqual(self.context(self.workflow(session_id)), self.table_on("claude-fable-5-2") + "\n" + STAGES)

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

    def note(self, session_id: str = "s1", **extra) -> dict:
        return hooks.HANDLERS["mod-delegate"]({"session_id": session_id, "kind": "reminder", "model": "claude-opus-5-5", **extra})

    def gates(self) -> list:
        return [row["kind"] for row in self.ledger() if row.get("event") == "gate"]

    def modded(self, session_id: str) -> None:
        self.session_on("claude-opus-5-5", session_id)
        hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": "claude-opus-5-5"})

    def test_an_ask_that_repeats_the_recorded_id_gets_the_recorded_answer_and_writes_nothing(self):
        for delegation in ("strict", "on"):
            with self.subTest(delegation=delegation):
                self.options(delegation=delegation)
                full, alone = f"full-{delegation}", f"alone-{delegation}"
                self.modded(full)
                self.assertEqual(self.note(full, id="n1"), {"ok": True, "noted": "saved", "table": True})
                self.advance(1)
                landed, rows = store.load_entry("briefs", full), self.gates()
                for _ in range(2):
                    self.assertEqual(self.note(full, id="n1"), {"ok": True, "noted": "saved", "table": True})
                self.assertEqual([store.load_entry("briefs", full), self.gates()], [landed, rows])
                self.modded(alone)
                self.assertTrue(self.context(self.done("general-purpose", LOOKUP, "claude-haiku-5-5", session_id=alone)))
                self.assertEqual(self.note(alone, id="n1"), {"ok": True, "noted": "saved", "table": False})
                landed = store.load_entry("briefs", alone)
                self.assertEqual(self.note(alone, id="n1"), {"ok": True, "noted": "saved", "table": False})
                self.assertEqual(store.load_entry("briefs", alone), landed)

    def test_an_ask_with_an_id_not_recorded_is_a_new_note(self):
        for delegation in ("strict", "on"):
            for second in ("n2", None, 5, "", "n" * 129):
                with self.subTest(delegation=delegation, second=second):
                    self.options(delegation=delegation)
                    session_id = f"{delegation}-{second!r}"
                    self.modded(session_id)
                    before = len(self.gates())
                    self.assertEqual(self.note(session_id, id="n1"), {"ok": True, "noted": "saved", "table": True})
                    self.assertEqual(self.note(session_id, gave="n1", **({} if second is None else {"id": second})),
                                     {"ok": True, "noted": "saved", "table": False} if delegation == "strict"
                                     else {"ok": True, "noted": "refused"})
                    self.assertEqual(len(self.gates()) - before, 2 if delegation == "strict" else 1)

    def test_a_repeated_id_after_a_switch_is_answered_for_the_table_the_session_has_now(self):
        for delegation in ("strict", "on"):
            for between in ("nothing", "result", "same table"):
                with self.subTest(delegation=delegation, between=between):
                    self.options(delegation=delegation)
                    session_id = f"{delegation}-{between}"
                    self.modded(session_id)
                    self.assertEqual(self.note(session_id, id="n1"), {"ok": True, "noted": "saved", "table": True})
                    to = "claude-opus-5-5[1m]" if between == "same table" else "claude-fable-5-2"
                    self.switch("claude-opus-5-5", to, session_id)
                    if between == "result":
                        self.assertIn(self.table_on(to), self.context(self.workflow(session_id)))
                    rows = self.gates()
                    answer = self.note(session_id, model=to, id="n1")
                    self.assertEqual(answer, {"ok": True, "noted": "saved", "table": between != "result"})
                    self.assertEqual(self.gates(), rows)
                    self.assertIsNone(self.workflow(session_id))

    def test_a_note_asked_for_a_model_the_session_left_gives_the_new_table_after_it(self):
        H, O = "claude-haiku-5-5", "claude-opus-5-5"
        for stale in ("first", "retry"):
            with self.subTest(stale=stale):
                session_id = f"stale-{stale}"
                self.session_on(H, session_id)
                hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": H})
                if stale == "retry":
                    self.assertEqual(self.note(session_id, model=H, id="n1")["table"], True)
                self.switch(H, O, session_id)
                self.assertIn(self.table_on(O), self.context(self.workflow(session_id)))
                if stale == "first":
                    # The first ask, read before the switch, lands after the table the switch brought, and its answer is
                    # lost; its table may have reached Claude, so the next ask carries the new one again.
                    self.assertEqual(self.note(session_id, model=H, id="n1")["table"], True)
                    self.assertEqual(self.note(session_id, model=O, id="n1"), {"ok": True, "noted": "saved", "table": True})
                    self.assertIsNone(self.workflow(session_id))
                else:
                    # A retry read before the switch carries the old table, so the new one is owed again.
                    self.assertEqual(self.note(session_id, model=H, id="n1")["table"], True)
                    self.assertIn(self.table_on(O), self.context(self.workflow(session_id)))
                    self.assertIsNone(self.workflow(session_id))

    def given(self, session_id: str = "s1", **extra) -> dict:
        return hooks.HANDLERS["mod-delegate"]({"session_id": session_id, "kind": "given", "model": "claude-opus-5-5", **extra})

    def test_a_note_the_mod_never_confirms_is_owed_again_after_a_mod_start_a_switch_or_a_compaction(self):
        O, S = "claude-opus-5-5", "claude-sonnet-5-5"
        for delegation in ("strict", "on"):
            for contact in ("mod-start", "switch", "compaction"):
                with self.subTest(delegation=delegation, contact=contact):
                    self.options(delegation=delegation)
                    session_id = f"void-{delegation}-{contact}"
                    self.modded(session_id)
                    rows = self.gates().count("delegate")
                    self.assertEqual(self.note(session_id, id="n1"), {"ok": True, "noted": "saved", "table": True})
                    self.assertIsNone(self.workflow(session_id))  # an Agent or Workflow result leaves the claim to the mod
                    now = S if contact == "switch" else O
                    if contact == "mod-start":
                        self.assertIn("delegate", hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": O}))
                    elif contact == "switch":
                        self.switch(O, S, session_id)
                    else:
                        self.compact(session_id)
                    self.assertIn("delegate", hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": now}))
                    self.assertEqual(self.context(self.workflow(session_id)), self.table_on(now) + "\n" + STAGES)
                    self.assertEqual(self.note(session_id, id="n1", model=now), {"ok": True, "noted": "saved", "table": False})
                    self.assertEqual(self.gates().count("delegate"), rows + 1)

    def test_a_confirmed_note_counts_and_a_confirm_for_another_note_or_model_changes_nothing(self):
        self.options(delegation="on")
        for confirm in ({"id": "n1"}, {"id": "n2"}, {"id": "n1", "model": "claude-sonnet-5-5"}, {}, {"id": 5}, {"id": "n" * 129}):
            with self.subTest(confirm=confirm):
                session_id = f"given-{confirm!r}"
                self.modded(session_id)
                rows = self.gates().count("delegate")
                self.note(session_id, id="n1")
                self.assertEqual(self.given(session_id, **confirm), {"ok": True})
                counts = confirm == {"id": "n1"}
                self.assertEqual("delegate" in hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": "claude-opus-5-5"}),
                                 not counts)
                self.assertEqual(self.given(session_id, id="n1"), {"ok": True})  # late: the claim is final or void already
                self.compact(session_id)
                self.assertEqual(self.context(self.workflow(session_id)), self.table_on("claude-opus-5-5") + "\n" + STAGES)
                self.assertIsNone(self.workflow(session_id))
                self.assertEqual(self.note(session_id, id="n1"), {"ok": True, "noted": "saved", "table": False})
                self.assertEqual(self.gates().count("delegate"), rows + 1)

    def test_a_note_given_with_its_table_that_no_claim_matches_counts_as_the_last_table_given(self):
        O, S = "claude-opus-5-5", "claude-sonnet-5-5"
        for confirm in ({"id": "n9", "table": True, "model": S}, {"id": "n9", "table": True}, {"id": "n9"},
                        {"id": "n1", "table": True, "model": S}):
            with self.subTest(confirm=confirm):
                session_id = f"unmatched-{confirm!r}"
                self.modded(session_id)
                self.assertTrue(self.context(self.workflow(session_id)))
                self.switch(O, S, session_id)
                if confirm["id"] == "n1":
                    self.note(session_id, id="n1", model=S)
                # A note given whole after asks the plugin never saw carries the new model's table.
                self.given(session_id, whole=True, **confirm)
                self.given(session_id, whole=True, **confirm)
                self.switch(S, O, session_id)
                self.assertEqual(self.note(session_id, id="n2", gave=confirm["id"])["table"], confirm.get("model") == S)
                self.assertIsNone(self.workflow(session_id))

    def test_a_late_confirm_of_the_note_the_next_ask_named_as_given_changes_nothing(self):
        self.options(delegation="strict")
        for lands in ("after the next confirm", "before the next confirm"):
            with self.subTest(lands=lands):
                session_id = f"late-{lands}"
                self.modded(session_id)
                self.note(session_id, id="n1")
                self.assertEqual(self.note(session_id, id="n2", gave="n1")["table"], False)
                if lands == "after the next confirm":
                    self.given(session_id, id="n2")
                self.given(session_id, id="n1", table=True)
                self.given(session_id, id="n2")
                self.assertIsNone(self.workflow(session_id))

    def test_a_confirm_that_lands_after_a_mod_start_counts_the_note_and_owes_only_what_came_since(self):
        O = "claude-opus-5-5"
        for delegation in ("strict", "on"):
            for between in ("nothing", "result", "compaction", "another id"):
                with self.subTest(delegation=delegation, between=between):
                    self.options(delegation=delegation)
                    session_id = f"restart-{delegation}-{between}"
                    self.modded(session_id)
                    self.note(session_id, id="n1")
                    hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": O})
                    if between == "result":
                        self.assertTrue(self.context(self.workflow(session_id)))
                    elif between == "compaction":
                        self.compact(session_id)
                    self.given(session_id, id="n9" if between == "another id" else "n1", table=True)
                    counted = between != "another id"
                    self.assertEqual(self.workflow(session_id) is None, between in ("nothing", "result"), between)
                    started = hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": O})
                    self.assertEqual("delegate" in started, delegation == "strict" or not counted)

    def test_a_confirm_that_lands_after_a_switch_or_compaction_counts_the_note_and_leaves_the_table_owed(self):
        O, S = "claude-opus-5-5", "claude-sonnet-5-5"
        self.options(delegation="on")
        for contact in ("switch", "compaction"):
            with self.subTest(contact=contact):
                session_id = f"late-{contact}"
                self.modded(session_id)
                self.note(session_id, id="n1")
                now = S if contact == "switch" else O
                if contact == "switch":
                    self.switch(O, S, session_id)
                else:
                    self.compact(session_id)
                self.given(session_id, id="n1", table=True)
                self.assertEqual(self.context(self.workflow(session_id)), self.table_on(now) + "\n" + STAGES)
                self.assertNotIn("delegate", hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": now}))

    def test_a_confirm_that_meets_a_busy_lock_says_so_and_records_nothing(self):
        self.modded("s1")
        self.note(id="n1")
        before = store.load_entry("briefs", "s1")
        with mock.patch.object(store, "try_update", return_value=(None, "busy")):
            self.assertEqual(self.given(id="n1", table=True), {"ok": True, "noted": "busy"})
        self.assertEqual(store.load_entry("briefs", "s1"), before)

    def test_a_confirm_that_lands_after_its_resend_and_the_mods_next_two_messages_changes_nothing(self):
        for delegation in ("strict", "on"):
            with self.subTest(delegation=delegation):
                self.options(delegation=delegation)
                session_id = f"latest-{delegation}"
                self.modded(session_id)
                self.note(session_id, id="n1")
                self.given(session_id, id="n1", table=True)
                self.note(session_id, id="n2", gave="n1")
                self.given(session_id, id="n2")
                kept = ({k: v for k, v in store.load_entry("briefs", session_id).items() if k != "_at"}, ledger.read())
                self.given(session_id, id="n1", table=True)
                self.assertEqual(({k: v for k, v in store.load_entry("briefs", session_id).items() if k != "_at"}, ledger.read()), kept)

    def test_a_confirm_that_lands_around_a_switch_and_back_gives_the_notes_table_no_second_time(self):
        O, S = "claude-opus-5-5", "claude-sonnet-5-5"
        for delegation in ("strict", "on"):
            for order in (("switch", "given", "back"), ("switch", "back", "given"), ("switch", "given", "result", "back")):
                with self.subTest(delegation=delegation, order=order):
                    self.options(delegation=delegation)
                    session_id = f"back-{delegation}-{'-'.join(order)}"
                    self.modded(session_id)
                    self.note(session_id, id="n1", model=O)
                    for step in order:
                        if step == "switch":
                            self.switch(O, S, session_id)
                        elif step == "back":
                            self.switch(S, O, session_id)
                        elif step == "given":
                            self.given(session_id, id="n1", table=True, model=O)
                        else:
                            self.assertEqual(self.context(self.workflow(session_id)), self.table_on(S) + "\n" + STAGES)
                    if "result" in order:
                        self.assertEqual(self.context(self.workflow(session_id)), self.table_on(O) + "\n" + STAGES)
                    self.assertIsNone(self.workflow(session_id))

    def test_a_late_confirm_after_two_switches_owes_the_table_only_when_the_session_lacks_the_last_one_given(self):
        O, S = "claude-opus-5-5", "claude-sonnet-5-5"
        for delegation in ("strict", "on"):
            for had in (False, True):
                for compacted in (False, True):
                    for back in (False, True):
                        with self.subTest(delegation=delegation, had=had, compacted=compacted, back=back):
                            self.options(delegation=delegation)
                            session_id = f"rows-{delegation}-{had}-{compacted}-{back}"
                            self.modded(session_id)
                            if had:
                                self.assertTrue(self.context(self.workflow(session_id)))
                            self.switch(O, S, session_id)
                            self.assertIs(self.note(session_id, id="n1", model=S)["table"], True)
                            self.switch(S, O, session_id)
                            now = S if back else O
                            if back:
                                self.switch(O, S, session_id)
                            if compacted:
                                self.compact(session_id, model=now)
                            self.given(session_id, id="n1", table=True, model=S)
                            owed = compacted or not back
                            self.assertEqual(self.context(self.workflow(session_id)),
                                             self.table_on(now) + "\n" + STAGES if owed else "")
                            self.assertIsNone(self.workflow(session_id))

    def test_a_note_given_whole_after_a_void_and_a_switch_is_the_table_the_session_has_last(self):
        O, S = "claude-opus-5-5", "claude-sonnet-5-5"
        for delegation in ("strict", "on"):
            for whole, back in ((S, True), (S, False), (O, False), (O, True)):
                with self.subTest(delegation=delegation, whole=whole, back=back):
                    self.options(delegation=delegation)
                    session_id = f"whole-void-{delegation}-{whole}-{back}"
                    self.modded(session_id)
                    self.assertTrue(self.context(self.workflow(session_id)))
                    self.assertIs(self.note(session_id, id="n1", model=O)["table"], False)
                    self.switch(O, S, session_id)
                    self.given(session_id, id="n1", table=True, model=whole)
                    now = O if back else S
                    if back:
                        self.switch(S, O, session_id)
                    self.assertEqual(self.context(self.workflow(session_id)),
                                     "" if whole == now else self.table_on(now) + "\n" + STAGES)
                    self.assertIsNone(self.workflow(session_id))
        with self.subTest(between="a mod-start and the hooks' table"):
            self.options(delegation="strict")
            self.modded("whole-restart")
            self.assertIs(self.note("whole-restart", id="n1", model=O)["table"], True)
            hooks.HANDLERS["mod-start"]({"session_id": "whole-restart", "model": O})
            self.assertTrue(self.context(self.workflow("whole-restart")))
            self.given("whole-restart", id="n1", table=True, model=O)
            self.assertIsNone(self.workflow("whole-restart"))

    def test_a_confirm_with_no_claim_owes_the_table_again_only_when_it_says_the_note_was_given_whole(self):
        self.options(delegation="strict")
        for whole, owed in ((None, False), (False, False), (True, True)):
            with self.subTest(whole=whole):
                session_id = f"stray-{whole}"
                self.modded(session_id)
                self.note(session_id, id="n1")
                self.given(session_id, id="n1", table=True)
                self.assertEqual(self.note(session_id, id="n2", gave="n1")["table"], False)
                self.given(session_id, id="stray", table=True, model=None, **({} if whole is None else {"whole": whole}))
                self.assertEqual(self.note(session_id, id="n3", gave="n2")["table"], owed)

    def test_a_late_confirm_counts_the_table_the_note_carried_when_it_names_another_model_than_the_claim(self):
        O, S = "claude-opus-5-5", "claude-sonnet-5-5"
        self.options(delegation="strict")
        self.modded("s1")
        self.note(id="n1", model=O)
        self.switch(O, S)
        self.given(id="n1", table=True, model=S)
        self.switch(S, O)
        self.assertEqual(self.context(self.workflow()), self.table_on(O) + "\n" + STAGES)
        self.assertIsNone(self.workflow())

    def test_a_compaction_between_a_switch_back_and_a_late_confirm_leaves_the_table_owed(self):
        O, S = "claude-opus-5-5", "claude-sonnet-5-5"
        self.options(delegation="on")
        self.modded("s1")
        self.note(id="n1", model=O)
        self.switch(O, S)
        self.switch(S, O)
        self.compact("s1")
        self.given(id="n1", table=True, model=O)
        self.assertEqual(self.context(self.workflow()), self.table_on(O) + "\n" + STAGES)
        self.assertIsNone(self.workflow())

    def test_a_confirm_that_lands_after_the_table_a_compaction_owed_came_gives_it_no_third_time(self):
        self.options(delegation="strict")
        self.modded("s1")
        self.assertTrue(self.context(self.workflow()))
        self.assertEqual(self.note(id="n1")["table"], False)
        self.compact("s1")
        self.assertTrue(self.context(self.workflow()))
        self.given(id="n1")
        self.assertIsNone(self.workflow())

    def test_a_confirm_that_lands_after_a_compaction_leaves_the_table_it_owed(self):
        O, S = "claude-opus-5-5", "claude-sonnet-5-5"
        self.options(delegation="strict")
        self.modded("s1")
        self.note(id="n1")
        self.given(id="n1", table=True)
        self.switch(O, S)
        self.assertEqual(self.note(id="n2", gave="n1", model=S)["table"], True)
        self.compact("s1", model=S)
        self.given(id="n2", table=True, model=S)
        self.assertEqual(self.context(self.workflow()), self.table_on(S) + "\n" + STAGES)

    def test_a_mod_start_says_a_note_is_owed_while_the_last_claim_it_voided_has_no_confirm(self):
        O = "claude-opus-5-5"
        for delegation in ("strict", "on"):
            with self.subTest(delegation=delegation):
                self.options(delegation=delegation)
                session_id = f"owed-{delegation}"
                self.modded(session_id)
                self.note(session_id, id="n1")
                for _ in range(2):
                    self.assertIs(hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": O}).get("owed"), True)
                self.given(session_id, id="n1", table=True)
                self.assertNotIn("owed", hooks.HANDLERS["mod-start"]({"session_id": session_id, "model": O}))

    def test_a_note_given_whole_with_the_table_the_session_has_leaves_no_table_owed(self):
        O, S = "claude-opus-5-5", "claude-sonnet-5-5"
        for delegation in ("strict", "on"):
            with self.subTest(delegation=delegation):
                self.options(delegation=delegation)
                session_id = f"whole-{delegation}"
                self.modded(session_id)
                self.note(session_id, id="n1")
                self.given(session_id, id="n1", table=True)
                self.switch(O, S, session_id)
                self.assertIn(self.table_on(S), self.context(self.workflow(session_id)))
                self.given(session_id, id="n9", table=True, model=S, whole=True)
                self.assertIsNone(self.workflow(session_id))
                if delegation == "strict":
                    self.assertEqual(self.note(session_id, id="n10", gave="n9", model=S)["table"], False)

    def test_a_late_confirm_naming_an_older_table_leaves_the_sessions_table_owed(self):
        O, S = "claude-opus-5-5", "claude-sonnet-5-5"
        self.options(delegation="strict")
        self.modded("s1")
        self.note(id="n1")
        self.given(id="n1", table=True)
        self.switch(O, S)
        self.assertIn(self.table_on(S), self.context(self.workflow()))
        self.given(id="n0", table=True, model=O)
        self.switch(S, O)
        self.assertIn(self.table_on(O), self.context(self.workflow()))

    def test_a_repeat_whose_record_lands_after_the_first_read_still_gets_the_recorded_answer(self):
        self.modded("s1")
        self.note(id="n1")
        landed, rows, real = store.load_entry("briefs", "s1"), self.gates(), store.load_entry
        reads = []
        stale = lambda name, session_id: (  # noqa: E731
            {} if name == "briefs" and not reads.append(name) and len(reads) == 1 else real(name, session_id))
        with mock.patch.object(hooks.store, "load_entry", stale):
            self.assertEqual(self.note(id="n1"), {"ok": True, "noted": "saved", "table": True})
        self.assertEqual([store.load_entry("briefs", "s1"), self.gates()], [landed, rows])

    def test_an_ask_with_no_id_drops_the_id_recorded_before_it(self):
        self.options(delegation="strict")
        self.modded("s1")
        self.note(id="n1")
        self.note()
        rows = len(self.gates())
        self.assertEqual(self.note(id="n1"), {"ok": True, "noted": "saved", "table": False})
        self.assertEqual(len(self.gates()), rows + 1)

    def test_a_repeated_id_after_a_compaction_and_the_result_after_it_give_the_table_once(self):
        for delegation in ("strict", "on"):
            for between in ("nothing", "result"):
                with self.subTest(delegation=delegation, between=between):
                    self.options(delegation=delegation)
                    session_id = f"compact-{delegation}-{between}"
                    self.modded(session_id)
                    self.note(session_id, id="n1")
                    self.compact(session_id)
                    if between == "result":
                        self.assertTrue(self.context(self.workflow(session_id)))
                    self.assertEqual(self.note(session_id, id="n1")["table"], between == "nothing")
                    self.assertIsNone(self.workflow(session_id))

    def test_with_no_refusal_to_follow_a_second_note_is_refused_and_a_repeat_of_the_first_never(self):
        self.options(delegation="on")
        self.modded("s1")
        self.note(id="n1")
        self.assertEqual(self.note(id="n2", gave="n1"), {"ok": True, "noted": "refused"})
        self.assertEqual(self.note(id="n1"), {"ok": True, "noted": "saved", "table": True})
        self.assertEqual(self.gates(), ["delegate"])
        # Without `gave`, the next note's ask voids the claim the mod never confirmed.
        self.assertEqual(self.note(id="n2"), {"ok": True, "noted": "saved", "table": True})
        self.assertEqual(self.gates(), ["delegate", "delegate"])

    def test_a_table_given_with_no_model_named_reads_as_given_for_the_sessions_model(self):
        # What 0.2.7 wrote for a delegating session, and a `table_for` that is not a model name.
        for value in ("missing", None, [1], {"a": 1}, 5):
            with self.subTest(table_for=value):
                session_id = f"old-{type(value).__name__}"
                self.modded(session_id)
                store.mutate_entry("briefs", session_id, lambda entry: entry.update(
                    {"table": True, **({} if value == "missing" else {"table_for": value})}))
                self.assertIsNone(self.workflow(session_id))
                self.assertEqual(self.note(session_id), {"ok": True, "noted": "saved", "table": False})
                self.assertIsNone(self.workflow(session_id))
                self.switch("claude-opus-5-5", "claude-fable-5-2", session_id)
                self.assertEqual(self.context(self.workflow(session_id)), self.table_on("claude-fable-5-2") + "\n" + STAGES)
                self.assertIsNone(self.workflow(session_id))


class StatusRouting(Sandbox):
    def test_a_routing_value_that_is_not_text_asks_for_no_switch(self):
        for routing in (["on"], {"on": True}, 1, None):
            with self.subTest(routing=routing):
                answer = modpath.status({"session_id": "s1", "routing": routing})
                self.assertEqual((answer["ok"], answer["routing"], "reply" in answer), (True, True, False))


LITERAL = re.compile(r"/\*.*?\*/|//[^\n]*|'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\""
                     r"|`(?:\\.|\$\{[^{}`]*\}|\$(?!\{)|[^`\\$])*`", re.S)


def handed_the_engine_to_a_nested_function(text: str) -> list[str]:
    """Names called with `$` as an argument that the file does not declare at its top level or import, and the
    shapes that carry `$` as a value (an object, an array, a ternary, an alias)."""
    top = {name for pair in re.findall(r"^(?:export )?(?:async )?function (\w+)|^(?:export )?const (\w+)\b", text, re.M)
           for name in pair if name}
    for line in re.findall(r"^import .*? from ", text, re.M):
        top.update(re.findall(r"\w+", line.replace("import type", "import")))
    # Strings and comments in one pass, whichever opens first, so a paren, a quote or a `//` inside one can't end an
    # argument list early; a template keeps the code of each `${}` in it.
    def blank(found: re.Match) -> str:
        part = found[0]
        if part[0] == "/":
            return ""
        if part[0] != "`":
            return "''"
        return "''" + "".join(f" + ({re.sub(LITERAL, blank, code)})" for code in re.findall(r"\$\{([^{}`]*)\}", part))
    text = re.sub(LITERAL, blank, text)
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

    def test_the_file_that_draws_follows_the_same_rule_and_keeps_only_whether_the_pane_was_closed(self):
        view = (PLUGIN / "hooks" / "view.ts").read_text(encoding="utf-8")
        self.assertEqual(handed_the_engine_to_a_nested_function(view), [])
        # It draws and reads what Claude Code keeps: no process, file, network, setting, or word to the model. Its one
        # value of its own, in the plugin's store, is whether the person closed the pane.
        used = set(re.findall(r"\$\.(\w+)\.\w+", view))
        self.assertEqual(used, {"agent", "clock", "env", "session", "state", "store", "ui"})
        self.assertEqual(set(re.findall(r"\$\.store\.\w+\((\w+)", view)), {"CLOSED"})
        self.assertEqual(re.findall(r"^const CLOSED = (.+)$", view, re.M), ["'view-closed'"])
        self.assertEqual(set(re.findall(r"\$\.env\.get\('(\w+)'\)", view)), {"TERM", "WT_SESSION", "TERM_PROGRAM", "LC_ALL", "LC_CTYPE", "LANG"})
        self.assertEqual(set(re.findall(r"\$\.session\.(\w+)", view)), {"info", "model"})
        self.assertNotIn("fetch(", view)

    def test_the_drawing_hooks_are_registered_in_the_module_claude_code_loads(self):
        router = (PLUGIN / "hooks" / "router.ts").read_text(encoding="utf-8")
        self.assertIn("from './view'\n", router)  # no extension: the plugin check refuses a .ts import path
        self.assertEqual(re.findall(r"\n  on\('ui\.render', \{ component: '(\w+)'", router), ["ToolUse", "Pane"])
        self.assertEqual(json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["modules"], ["./router.ts"])

    def test_the_check_reads_more_shapes_than_a_plain_call(self):
        text = (PLUGIN / "hooks" / "router.ts").read_text(encoding="utf-8")
        for shape in ("x.fn($)", "fn?.($)", "go({ $ })", "go({ engine: $ })", "go([$])", "go(ok ? $ : null)", "go(ok ? null : $)",
                      "const e = $", "go('a)', $)", 'go("a)", $)', "go(`a)`, $)", "go(a /* ) */, $)", "go(a, // )\n $)",
                      "go(`a ${x} )`, $)", "go(`http://h/${x}`, $)", "go(`a\n)`, $)", "go(`${f('a)')}`, $)"):
            with self.subTest(shape=shape):
                self.assertNotEqual(handed_the_engine_to_a_nested_function(f"{text}\n{shape}\n"), [])
        for shape in ("refresh($, opts, live)", "later($, () => ok('a)'))", "$.ui.toast('a)')", "const a = '$'", "const t = `${$.x}`",
                      "const r = /(?=\\s|$)/", "x.fn($.ui)", "// go($)"):
            with self.subTest(shape=shape):
                self.assertEqual(handed_the_engine_to_a_nested_function(f"{text}\n{shape}\n"), [])
