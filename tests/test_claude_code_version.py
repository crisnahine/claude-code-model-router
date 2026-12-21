"""What an alias runs on each Claude Code version: from 2.1.354 `opus` and `sonnet` run 5.6, so the plugin sends the alias
where an earlier version needs the 5.5 ID. The IDs without the plugin were read off live requests on 2.1.351 and 2.1.354."""
from __future__ import annotations

import json
import os
import sys
import unittest
from unittest import mock

from support import PLUGIN, Sandbox, fallback, modpath, session, settings, spawn, store

from modelrouter import launch

FABLE = "claude-fable-5-2"
OPUS, SONNET, HAIKU = "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"
OLD, NEW = ("2.1.351", "2.1.353", None), ("2.1.354", "2.1.360", "2.2.0", "3.0.0")
BEDROCK = {"CLAUDE_CODE_USE_BEDROCK": "1"}
US, EU, AP = ({**BEDROCK, "AWS_REGION": r} for r in ("us-east-1", "eu-west-1", "ap-northeast-1"))
AWS, GOOGLE, VERTEX, FOUNDRY, MANTLE = ({f"CLAUDE_CODE_USE_{p}": "1"} for p in (
    "ANTHROPIC_AWS", "ANTHROPIC_GOOGLE_CLOUD", "VERTEX", "FOUNDRY", "MANTLE"))


class Versions(Sandbox):
    def on(self, version: str | None, env: dict | None = None):
        """As a hook of that Claude Code version sees it; None names no version."""
        agent = {"AI_AGENT": f"claude-code_{version.replace('.', '-')}_harness"} if version else {"AI_AGENT": ""}
        clear = {name: "" for name in ("AWS_REGION", "AWS_DEFAULT_REGION", "ANTHROPIC_BEDROCK_REGION_PREFIX")}
        return mock.patch.dict(os.environ, {**clear, **agent, **(env or {})})

    def sent(self, named: str, parent: str = FABLE, layers: dict | None = None, **fields) -> str:
        """The model an Agent call naming `named` starts on, as the mod passes it on."""
        out = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": parent, "settings": layers or {},
                             "tool_input": {"prompt": "x", "description": "x", "model": named}, **fields}) or {}
        return out.get("model", named)

    def three(self, **kwargs) -> list[str]:
        return [self.sent(n, **kwargs) for n in ("opus", "sonnet", "haiku")]


class WhatIsSent(Versions):
    def test_bedrock_and_claude_platform_on_aws_get_the_sonnet_alias_from_2_1_354(self):
        for env in (US, AWS, {**BEDROCK, "AWS_REGION": "ca-central-1"}, {**BEDROCK, "AWS_REGION": "us-gov-west-1"}):
            for version in OLD:
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.three(), ["opus", SONNET, HAIKU])
            for version in NEW:
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.three(), ["opus", "sonnet", HAIKU])  # haiku still runs 4.5 there

    def test_an_eu_or_asia_pacific_prefix_keeps_the_sonnet_id_on_every_version(self):
        # Until the account lists a later regional model, the alias there runs Sonnet 4.5.
        for env in (EU, AP, {**US, "ANTHROPIC_BEDROCK_REGION_PREFIX": "eu"}, {**US, "ANTHROPIC_BEDROCK_REGION_PREFIX": "jp"}):
            for version in (*OLD, *NEW):
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.three(), ["opus", SONNET, HAIKU])

    def test_the_bedrock_region_is_read_in_claude_codes_order(self):
        for env, want in (({"AWS_REGION": "us-east-1", "AWS_DEFAULT_REGION": "eu-west-1"}, "sonnet"),
                          ({"AWS_DEFAULT_REGION": "us-east-1"}, "sonnet"), ({"AWS_DEFAULT_REGION": "eu-west-1"}, SONNET),
                          ({"AWS_REGION": "not/a.region", "AWS_DEFAULT_REGION": "us-west-2"}, "sonnet"),
                          ({"ANTHROPIC_BEDROCK_REGION_PREFIX": "global", "AWS_REGION": "eu-west-1"}, "sonnet"),
                          ({"ANTHROPIC_BEDROCK_REGION_PREFIX": "mars", "AWS_REGION": "eu-west-1"}, SONNET)):
            with self.subTest(env=env), self.on("2.1.354", {**BEDROCK, **env}):
                self.assertEqual(self.sent("sonnet"), want)

    def test_a_region_only_an_aws_profile_names_is_read_off_the_conversations_model(self):
        for parent, want in (("us.anthropic.claude-fable-5-2", "sonnet"), ("eu.anthropic.claude-fable-5-2", SONNET),
                             ("apac.anthropic.claude-fable-5-2", SONNET), ("global.anthropic.claude-fable-5-2", SONNET),
                             (FABLE, SONNET)):
            with self.subTest(parent=parent), self.on("2.1.354", BEDROCK):
                self.assertEqual(self.sent("sonnet", parent=parent), want)

    def test_every_other_provider_gets_the_opus_and_sonnet_alias_on_every_version(self):
        for env, haiku in (({}, "haiku"), (GOOGLE, HAIKU), (VERTEX, HAIKU), (FOUNDRY, HAIKU), (MANTLE, "haiku")):
            for version in (*OLD, *NEW):
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.three(), ["opus", "sonnet", haiku])

    def test_a_gateway_gets_the_alias_and_is_judged_on_5_5_on_every_version(self):
        (self.home / "settings.json").write_bytes(json.dumps({"forceLoginMethod": "gateway"}).encode("utf-8"))
        with mock.patch.object(settings, "MANAGED_SETTINGS", ()):
            for version in (*OLD, *NEW):
                with self.subTest(version=version), self.on(version):
                    self.assertEqual(self.three(), ["opus", "sonnet", "haiku"])
                    snap = settings.Snapshot({"session_id": "s1"})
                    self.assertEqual([snap.runs_as(n) for n in ("opus", "sonnet")], [OPUS, SONNET])

    def test_no_5_6_id_is_ever_sent(self):
        for env in ({}, US, EU, AP, BEDROCK, AWS, GOOGLE, VERTEX, FOUNDRY, MANTLE):
            for version in (*OLD, *NEW):
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertFalse([m for m in self.three() if "5-6" in m])

    def test_the_users_own_alias_variable_always_wins(self):
        for env in (US, EU, AWS):
            for version in (*OLD, *NEW):
                pinned = {**env, "ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-6"}
                with self.subTest(env=env, version=version), self.on(version, pinned):
                    self.assertEqual(self.sent("sonnet"), "sonnet")
                    self.assertEqual(settings.Snapshot({"session_id": "s1"}).runs_as("sonnet"), "claude-sonnet-4-6")

    def test_a_parent_on_a_later_version_of_the_family_keeps_its_alias(self):
        # An alias of the parent's family runs the parent's own model, which the 5.5 ID would be older than.
        for version in (*OLD, *NEW):
            with self.subTest(version=version), self.on(version, EU):
                self.assertEqual(self.sent("sonnet", parent="eu.anthropic.claude-sonnet-5-6"), "sonnet")
                self.assertEqual(self.sent("sonnet", parent="eu.anthropic.claude-sonnet-4-5-20250929-v1:0"), SONNET)

    def test_the_cap_and_the_floor_still_hold(self):
        for env in ({}, US, AWS, VERTEX):
            for version in (*OLD, *NEW):
                with self.subTest(env=env, version=version), self.on(version, env):
                    with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                        self.assertIn(self.sent("opus"), ("sonnet", SONNET))
                    with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MIN_TIER": "sonnet"}):
                        self.assertIn(self.sent("haiku"), ("sonnet", SONNET))

    def test_the_agent_call_fallback_no_longer_passes_over_sonnet(self):
        for version, lagging in ((None, {"sonnet", "haiku"}), ("2.1.353", {"sonnet", "haiku"}), ("2.1.354", {"haiku"})):
            with self.subTest(version=version), self.on(version, US):
                self.assertEqual(settings.Snapshot({"session_id": "s1"}, sends_ids=False).lagging, lagging)


class Lists(Versions):
    def sent_under(self, named: str, *allow: str, parent: str = FABLE, **policy) -> str:
        policy = {"availableModels": [*allow, "fable", "haiku"], **policy} if allow else policy
        return self.sent(named, parent=parent, layers={"policy": policy})

    def test_a_list_naming_only_5_6_leaves_the_family_open_from_2_1_354(self):
        for env in (VERTEX, FOUNDRY, GOOGLE, US):
            for version in NEW:
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.sent_under("opus", "claude-opus-5-6"), "opus")
                    self.assertEqual(self.sent_under("sonnet", "claude-sonnet-5-6"), "sonnet")
            for version in OLD:  # the alias runs 5.5 there, which the list rules out
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.sent_under("opus", "claude-opus-5-6"), HAIKU)

    def test_a_list_naming_only_5_5_runs_5_5_on_every_version(self):
        # Measured on 2.1.354 on Vertex: under such a list the aliases ran 5.5.
        for env, sonnet in ((VERTEX, "sonnet"), (FOUNDRY, "sonnet"), (US, SONNET), (EU, SONNET), (AWS, SONNET)):
            for version in (*OLD, *NEW):
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.sent_under("opus", OPUS), "opus")
                    self.assertEqual(self.sent_under("sonnet", SONNET), sonnet)

    def test_a_list_naming_the_alias_leaves_the_choice_to_claude_code(self):
        for version, want in (*((v, SONNET) for v in OLD), *((v, "sonnet") for v in NEW)):
            with self.subTest(version=version), self.on(version, US):
                self.assertEqual(self.sent_under("sonnet", "opus", "sonnet"), want)

    def test_a_deny_entry_naming_5_6_keeps_the_5_5_id_where_the_alias_would_run_an_older_one(self):
        for env in (US, AWS):
            for version in NEW:
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.sent_under("sonnet", deniedModels=["claude-sonnet-5-6"]), SONNET)

    def test_an_effort_cap_keyed_by_5_6_holds_an_alias_call(self):
        layers = {"user": {"modelSettings": {"claude-opus-5-6": {"maxEffortLevel": "low"}}}}
        call = {"session_id": "s1", "settings": layers, "parent_model": FABLE, "tool_input": {"prompt": "x"}}
        for version, want in ((None, None), ("2.1.353", None), ("2.1.354", "low"), ("2.1.360", "low")):
            with self.subTest(version=version), self.on(version):
                self.assertEqual(spawn.facts(call, settings.Snapshot(call)).effort_caps.get("opus"), want)

    def test_an_override_of_the_5_6_id_that_runs_a_stronger_family_is_held_to_the_cap(self):
        layers = {"user": {"modelOverrides": {"claude-sonnet-5-6": "claude-opus-5-6"}}}
        for version, want in (("2.1.353", None), ("2.1.354", "opus")):
            with self.subTest(version=version), self.on(version):
                snap = settings.Snapshot({"session_id": "s1", "settings": layers})
                self.assertEqual(snap.runs.get("sonnet"), want)


class TheSessionCheck(Versions):
    def asked(self, model: str, effort: str, session_id: str) -> dict:
        with mock.patch.object(session, "_argv", return_value=["claude", "--effort", effort]):
            return session.check(settings.Snapshot({"session_id": session_id}), model)

    def test_a_session_on_a_full_5_5_id_is_never_offered_5_6(self):
        # An organization can keep 5.6 off, and fast mode starts Opus 5.5 on purpose.
        for env in ({}, US, AWS, VERTEX):
            for i, version in enumerate((*OLD, *NEW)):
                for model in (OPUS, SONNET):
                    with self.subTest(env=env, version=version, model=model), self.on(version, env):
                        self.assertEqual(self.asked(model, "high", f"{i}-{model}-{len(env)}-{sorted(env)}"), {})

    def test_the_sonnet_alias_on_bedrock_is_an_older_model_only_before_2_1_354(self):
        for i, version in enumerate((*OLD, *NEW)):
            with self.subTest(version=version), self.on(version, US):
                self.assertEqual(bool(self.asked("sonnet", "high", f"alias-{i}")), version in OLD)

    def test_a_switch_to_sonnet_names_the_alias_from_2_1_354(self):
        for i, (version, want) in enumerate(((None, SONNET), ("2.1.353", SONNET), ("2.1.354", "sonnet"))):
            with self.subTest(version=version), self.on(version, US):
                answer = self.asked(OPUS, "low", f"switch-{i}")
                self.assertEqual({o["family"]: o.get("model") for o in answer["options"] if "family" in o}["sonnet"], want)

    def test_a_5_6_session_on_an_earlier_version_is_estimated_at_high(self):
        # Claude Code runs a model it doesn't know at high; an unknown version is read as one that knows it.
        for i, (version, want) in enumerate((("2.1.351", "high"), ("2.1.353", "high"), ("2.1.354", "medium"), (None, "medium"))):
            for model in ("claude-sonnet-5-6", "claude-opus-5-6"):
                with self.subTest(version=version, model=model), self.on(version):
                    self.assertEqual(session.effort_on(settings.Snapshot({"session_id": "s1"}), model), want)
            with self.subTest(version=version), self.on(version, {"CLAUDE_CODE_EFFORT_LEVEL": "auto"}):  # the API's default
                self.assertEqual(session.effort_on(settings.Snapshot({"session_id": "s1"}), "claude-sonnet-5-6"), "medium")


class ReadingTheVersion(Versions):
    def test_it_is_read_from_the_variable_claude_code_gives_its_processes(self):
        for value, want in (("claude-code_2-1-354_harness", (2, 1, 354)), ("claude-code_2-1-354_agent", (2, 1, 354)),
                            ("claude-code_2-1-354", (2, 1, 354)), ("claude-code_10-0-1_x", (10, 0, 1)), ("claude-code", ()),
                            ("claude-code_2-1", ()), ("other claude-code_2-1-354", ()), ("", ())):
            with self.subTest(value=value), mock.patch.dict(os.environ, {"AI_AGENT": value}):
                self.assertEqual(launch.claude_code(), want)

    def test_where_another_tool_set_it_a_native_installs_path_names_it(self):
        home = "/Users/x/.local/share/claude/versions"
        with mock.patch.dict(os.environ, {"AI_AGENT": "other-tool", "CLAUDE_PID": "4242"}):
            for path, want in ((f"{home}/2.1.354", (2, 1, 354)), (f"{home}/2.1.354 (deleted)", (2, 1, 354)),
                               (f"{home}/bundles/2.1.354@b8af.609c/claude.app/Contents/MacOS/claude", (2, 1, 354)),
                               ("/Users/x/.nodenv/versions/22.14.0/bin/node", ()), ("/opt/claude/versions/latest/claude", ()), ("", ())):
                with self.subTest(path=path), mock.patch.object(launch, "_executable", return_value=path):
                    self.assertEqual(launch.claude_code(path=True), want)
                    self.assertEqual(launch.claude_code(), ())

    def test_the_path_is_read_only_where_it_changes_the_model_sent(self):
        native = "/Users/x/.local/share/claude/versions/2.1.354"
        for env, reads in ((US, True), (AWS, True), ({}, False), (VERTEX, False), (FOUNDRY, False), (GOOGLE, False)):
            with self.subTest(env=env), self.on(None, {**env, "AI_AGENT": "other-tool"}), \
                    mock.patch.object(launch, "_executable", return_value=native) as path:
                self.assertEqual(self.sent("sonnet"), "sonnet")
                self.assertEqual(path.called, reads)

    @unittest.skipIf(sys.platform == "win32", "Windows gives no path here")
    def test_the_path_of_a_process_is_the_file_it_runs(self):
        path = launch._executable(str(os.getpid()))
        self.assertIn("python", path.lower())
        self.assertTrue(os.path.isfile(path))
        self.assertEqual([launch._executable(p) for p in (None, "", "x", "-1", "99999999")], [""] * 5)

    def test_the_tables_start_where_the_docs_say(self):
        reg = settings.Snapshot({"session_id": "s1"}).registry
        self.assertEqual((reg.later_from, dict(reg.later_aliases)),
                         ((2, 1, 354), {"opus": "claude-opus-5-6", "sonnet": "claude-sonnet-5-6"}))
        shipped = json.loads((PLUGIN / "config" / "models.json").read_text(encoding="utf-8"))
        self.assertEqual(shipped["later_aliases"]["from"], "2.1.354")


class TheParentAToolHookNames(Versions):
    """PreToolUse and PostToolUse carry `model`, the full ID the calling conversation runs on, a subagent's own inside one
    (measured on 2.1.351, 2.1.352 and 2.1.354)."""

    ALLOW = {"policy": {"availableModels": ["claude-opus-4-8", "sonnet", "haiku"]}}

    def snap(self, **fields) -> settings.Snapshot:
        return settings.Snapshot({"session_id": "s1", "cwd": str(self.project), "hook_event_name": "PreToolUse",
                                  "tool_name": "Agent", "tool_input": {"prompt": "x"}, **fields}, sends_ids=False)

    def routed(self, **fields) -> str:
        call = {"session_id": "s1", "cwd": str(self.project), "hook_event_name": "PreToolUse", "tool_name": "Agent",
                "agent_id": "a1", "settings": self.ALLOW,
                "tool_input": {"subagent_type": "general-purpose", "prompt": "x", "description": "x", "model": "opus"}, **fields}
        out = fallback.route(call, settings.Snapshot(call, sends_ids=False))
        return ((out or {}).get("hookSpecificOutput", {}).get("updatedInput") or call["tool_input"])["model"]

    def test_a_nested_call_runs_on_the_subagents_version_that_the_list_names(self):
        for version in ("2.1.351", "2.1.354"):
            with self.subTest(version=version), self.on(version, VERTEX):
                self.assertEqual(self.routed(model="claude-opus-4-8"), "opus")

    def test_a_missing_or_odd_model_reads_as_no_parent(self):
        for fields in ({}, {"model": None}, {"model": ""}, {"model": 7}, {"model": ["claude-opus-4-8"]}, {"model": "opus"},
                       {"model": "gpt-9"}):
            with self.subTest(fields=fields), self.on(None, VERTEX):
                self.assertEqual(self.routed(**fields), "sonnet")
                self.assertEqual(self.snap(agent_id="a1", **fields).parent_ids, {})

    def test_an_odd_model_on_the_main_thread_falls_back_to_the_sessions(self):
        store.save_entry("sessions", "s1", {"model": "claude-opus-4-8"})
        for fields in ({}, {"model": "opus"}, {"model": 7}):
            with self.subTest(fields=fields):
                self.assertEqual(self.snap(**fields).parent_ids, {"opus": "claude-opus-4-8"})
        self.assertEqual(self.snap(model="claude-sonnet-5-6").parent_ids, {"sonnet": "claude-sonnet-5-6"})
        self.assertEqual(self.snap(model="claude-sonnet-5-6", parent_model=FABLE).parent_ids, {"fable": FABLE})

    def test_only_a_tool_hooks_model_is_the_parent(self):
        for event in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
            self.assertEqual(self.snap(hook_event_name=event, agent_id="a1", model=OPUS).parent_ids, {"opus": OPUS})
        for event in (None, "SessionStart", "SubagentStop"):  # the mod's own payloads name no event
            self.assertEqual(self.snap(hook_event_name=event, agent_id="a1", model=OPUS).parent_ids, {}, event)


if __name__ == "__main__":
    unittest.main()
