"""Tests for the mod's answers and for what counts as a model error."""
from __future__ import annotations

import io
import json
import os
import re
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from support import LOOKUP, PLUGIN, Sandbox, cli, health, hooks, ledger, modpath, run_hook, spawn, store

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
        self.assertEqual(ledger.read()[-1]["models_used"], ["m0"] * 4 + ["m1"])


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
                self.agent("pinned", pinned)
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
    """The mod puts the session note's table in the Agent tool's description, from the runtime's answer."""

    def test_mod_start_answers_the_session_note_while_routing(self):
        for env in ({}, {"max_tier": "sonnet"}, {"CLAUDE_CODE_EFFORT_LEVEL": "high"}):
            with self.subTest(env=env):
                self.options(**env)
                note = hooks.session_start({"session_id": "s1"})["hookSpecificOutput"]["additionalContext"]
                answer = hooks.HANDLERS["mod-start"]({"session_id": "s1"})
                self.assertEqual({k: answer[k] for k in ("ok", "rules")}, {"ok": True, "rules": note})
        self.options(routing_mode="off")
        self.assertEqual(hooks.HANDLERS["mod-start"]({"session_id": "s1"}), {"ok": True})

    def test_mod_start_answers_the_delegation_the_mod_enforces(self):
        note = ("Model Router: this session's own tool calls have moved 16,000 characters or more with no agent started. "
                "Hand the rest of this work to an agent, naming the `model` and `effort` its work needs.")
        deny = ("Model Router (delegation: strict): this session's own tool calls have moved 16,000 characters or more "
                "with no agent started (a fork or the web-fetch agent does not count as one), so this one is refused. Hand this "
                "work to an agent now: once one starts, tool calls run here again.")
        lifted = "Model Router (delegation: strict): the refusals are off now, so tool calls run here."
        fetch = ("A page the web-fetch agent reads counts as this session's own read. Give the page to another agent, "
                 "which can fetch it itself.")
        ask = lambda: hooks.HANDLERS["mod-start"]({"session_id": "s1"})  # noqa: E731
        self.assertEqual(ask()["delegate"], {"after": 16000, "acted": 32000, "each": 4000, "note": note, "deny": deny, "lifted": lifted, "fetch": fetch})
        self.options(delegation="on")
        self.assertEqual(ask()["delegate"], {"after": 16000, "acted": 32000, "each": 4000, "note": note})
        self.options(delegation="nonsense")
        self.assertEqual(ask()["delegate"], {"after": 16000, "acted": 32000, "each": 4000, "note": note, "deny": deny, "lifted": lifted, "fetch": fetch})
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

    def test_mod_start_answers_the_same_table_for_a_workflow_scripts_stages(self):
        # A stage gets its model and effort from the table or from its agent's tools, so the Workflow tool's text carries both.
        text = hooks.HANDLERS["mod-start"]({"session_id": "s1"})["workflow_rules"]
        self.assertTrue(text.startswith("Model Router keeps the `model` and `effort` a workflow script names on an "
                                        "`agent()` call, within the user's cap. Here every `agent()` call in a script "
                                        "names both, by the work:\n- haiku at medium: finding, reading and listing\n"))
        self.assertIn("- opus at high: a judgment call with an open approach or no check to run (a design, a review, a rewrite)\nA stage that names neither runs on its agent's own model, "
                      "else at the level its tools put it.", text)
        self.assertLessEqual(len(text), 540)  # it sits in the Workflow tool's description all session
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="haiku")
        self.assertIn("A stage that names neither runs on its agent's own model or CLAUDE_CODE_SUBAGENT_MODEL.",
                      hooks.HANDLERS["mod-start"]({"session_id": "s1"})["workflow_rules"])
        self.options(CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="haiku")
        self.assertIn("A stage that names neither runs on haiku.", hooks.HANDLERS["mod-start"]({"session_id": "s1"})["workflow_rules"])
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="opus", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.assertNotIn("workflow_rules", hooks.HANDLERS["mod-start"]({"session_id": "s1"}))  # a script can't set a model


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
