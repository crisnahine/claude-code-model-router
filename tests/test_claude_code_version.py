"""What an alias runs on each Claude Code version: from 2.1.354 `opus` and `sonnet` run 5.6, so the plugin sends the alias
where an earlier version needs the 5.5 ID. The IDs without the plugin were read off live requests on 2.1.351 and 2.1.354."""
from __future__ import annotations

import itertools
import json
import os
import sys
import unittest
from unittest import mock

from support import PLUGIN, Sandbox, fallback, health, hooks, modpath, session, settings, spawn, store

from modelrouter import launch

FABLE = "claude-fable-5-2"
IDS = itertools.count()
OPUS, SONNET, HAIKU = "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"
OLD, NEW = ("2.1.351", "2.1.353"), ("2.1.354", "2.1.360", "2.2.0", "3.0.0")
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

    def sent(self, named: str | None, parent: str = FABLE, layers: dict | None = None, agent: str | None = None,
             **fields) -> str:
        """The model an Agent call naming `named` starts on, as the mod passes it on."""
        call = {"prompt": "x", "description": "x", **({"model": named} if named else {}), **({"subagent_type": agent} if agent else {})}
        out = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": parent, "settings": layers or {},
                             "tool_input": call, **fields}) or {}
        return out.get("model", named)

    def picked(self, parent: str = FABLE) -> str:
        """The model an Agent call that names none starts on: the router's own pick, Sonnet."""
        return self.sent(None, parent=parent)

    def ran(self, model: str, named: str | None = "sonnet", parent: str = "eu.anthropic.claude-fable-5-2", status="completed",
            response: dict | None = None, **fields) -> None:
        """An Agent call naming `named` went out through the mod, and Claude Code reports that it ran on `model`."""
        call = {"session_id": "s1", "cwd": str(self.project), "tool_use_id": f"toolu_{next(IDS)}",
                "tool_input": {"prompt": "x", "description": "x", **({"model": named} if named else {})}, **fields}
        modpath.spawn({**call, "parent_model": parent})
        hooks.post_agent({**call, "hook_event_name": "PostToolUse", "model": parent,
                          "tool_response": {"resolvedModel": model, "status": status, "agentId": "a1", **(response or {})}})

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

    def test_the_bedrock_region_is_read_in_claude_codes_order(self):
        for env, want in (({"AWS_REGION": "us-east-1", "AWS_DEFAULT_REGION": "eu-west-1"}, "sonnet"),
                          ({"AWS_DEFAULT_REGION": "us-east-1"}, "sonnet"), ({"AWS_DEFAULT_REGION": "eu-west-1"}, SONNET),
                          ({"AWS_REGION": "not/a.region", "AWS_DEFAULT_REGION": "us-west-2"}, "sonnet"),
                          ({"ANTHROPIC_BEDROCK_REGION_PREFIX": "global", "AWS_REGION": "eu-west-1"}, "sonnet"),
                          ({"ANTHROPIC_BEDROCK_REGION_PREFIX": "jp", "AWS_REGION": "us-east-1"}, SONNET),
                          ({"ANTHROPIC_BEDROCK_REGION_PREFIX": "mars", "AWS_REGION": "eu-west-1"}, SONNET)):
            with self.subTest(env=env), self.on("2.1.354", {**BEDROCK, **env}):
                self.assertEqual(self.picked(), want)

    def test_a_region_only_an_aws_profile_names_is_read_off_the_conversations_model(self):
        # With `region = eu-west-1` in ~/.aws/config the alias ran Sonnet 4.5 under a `claude-`, a `global.` and an ARN parent.
        arn = "arn:aws:bedrock:{}:111122223333:application-inference-profile/abc"
        for parent, want in (("us.anthropic.claude-fable-5-2", "sonnet"), ("us-gov.anthropic.claude-fable-5-2", "sonnet"),
                             ("eu.anthropic.claude-fable-5-2", SONNET), ("apac.anthropic.claude-fable-5-2", SONNET),
                             ("global.anthropic.claude-fable-5-2", SONNET), (FABLE, SONNET), (arn.format("us-east-1"), "sonnet"),
                             (arn.format("ca-central-1"), "sonnet"), (arn.format("eu-west-1"), SONNET), (arn.format(""), SONNET)):
            with self.subTest(parent=parent), self.on("2.1.354", BEDROCK):
                self.assertEqual([self.sent("sonnet", parent=parent), self.picked(parent)], ["sonnet", want])

    def test_the_active_aws_profiles_region_is_read_from_the_aws_config_file(self):
        config, other = self.home / "aws-config", "[default]\nregion = eu-west-1\n"
        for text, profile, want in (("[default]\nregion = us-east-1\n", "", "sonnet"), (other, "", SONNET),
                                    (other + "[profile work]\nregion=ca-central-1  # home\n", "work", "sonnet"),
                                    (other + "[profile 'work']\r\nregion = us-west-2\r\n", "work", "sonnet"),
                                    ("[default]\nregion = us-east-1\n[profile work]\noutput = json\n", "work", SONNET),
                                    ("[work]\nregion = us-east-1\n", "work", SONNET),
                                    ("[profile  work]\nregion = us-east-1\n", "work", SONNET), ("[profile default]\nregion = us-east-1\n" + other, "", "sonnet"),
                                    ("[default]\nregion = us-east-1\nregion = eu-west-1\n", "", SONNET),
                                    ("[default]\ns3 =\n  region = us-east-1\n", "", SONNET), ("region = us-east-1", "", SONNET)):
            config.write_bytes(text.encode("utf-8"))
            with self.subTest(text=text), self.on("2.1.354", {**BEDROCK, "AWS_PROFILE": profile, "AWS_CONFIG_FILE": str(config)}):
                self.assertEqual([self.picked(), self.picked("global.anthropic.claude-fable-5-2")], [want, want])

    def test_the_aws_config_file_is_read_only_where_bedrocks_region_is_not_in_the_environment(self):
        config = self.home / "aws-config"
        config.write_bytes(b"[default]\nregion = us-east-1\n")
        default = {**BEDROCK, "AWS_DEFAULT_REGION": "us-east-1"}
        for env, reads in ((BEDROCK, True), (US, False), (EU, False), (default, False), (AWS, False), (VERTEX, False),
                           ({}, False)):
            with self.subTest(env=env), self.on("2.1.354", {**env, "AWS_CONFIG_FILE": str(config)}), \
                    mock.patch.object(store, "read_head", side_effect=store.read_head) as read:
                self.ran("claude-sonnet-4-5")  # with a run on record, the next call looks up where it ran
                self.picked()
                self.assertEqual(str(config) in [str(c.args[0]) for c in read.call_args_list], reads)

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
        for version, lagging in (("2.1.353", {"sonnet", "haiku"}), ("2.1.354", {"haiku"})):
            with self.subTest(version=version), self.on(version, US):
                self.assertEqual(settings.Snapshot({"session_id": "s1"}, sends_ids=False).lagging, lagging)


class WhereTheTablesCannotTell(Versions):
    """On Bedrock the EU and Asia Pacific run Sonnet 4.5 on the alias until the account lists a later regional model, which a
    hook can't see, and an unknown Claude Code version may be before or after 2.1.354. A run reports what the alias gave
    (measured on 2.1.354 with and without `eu.anthropic.claude-sonnet-5-6` listed)."""

    OLDER, LATER = "eu.anthropic.claude-sonnet-4-5-20250929-v1:0", "eu.anthropic.claude-sonnet-5-6"
    UNKNOWN = ((EU, "2.1.354"), (AP, "2.1.354"), ({**US, "ANTHROPIC_BEDROCK_REGION_PREFIX": "eu"}, "2.1.360"), (US, None), (AWS, None))

    def test_this_plugins_implementer_gets_the_5_5_id_unless_the_call_names_the_alias(self):
        for env, version in self.UNKNOWN:
            with self.subTest(env=env, version=version), self.on(version, env):
                self.assertEqual(self.sent(None, agent="model-router:implementer"), SONNET)
                self.assertEqual(self.sent("sonnet", agent="model-router:implementer"), "sonnet")

    def test_an_agent_whose_file_is_not_seen_stays_on_the_sessions_model_until_a_run_tells(self):
        # Its file, as one passed with --agents, may name the alias, which can run 5.6, or none, which runs the session's.
        parent = "eu.anthropic.claude-opus-5-5"
        with self.on("2.1.354", EU):
            self.assertEqual(self.sent(None, parent=parent, agent="mystery"), "opus")
            with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                self.assertEqual(self.sent(None, parent=parent, agent="mystery"), SONNET)
            for ran, want in ((self.OLDER, SONNET), (self.LATER, "sonnet")):
                health.forget()
                self.ran(ran)
                self.assertEqual(self.sent(None, parent=parent, agent="mystery"), want)
        with self.on("2.1.354", US):
            self.assertEqual(self.sent(None, parent=parent, agent="mystery"), "sonnet")

    def both(self) -> list[str]:
        """What a call naming `sonnet` starts on, and one the router picks Sonnet for."""
        return [self.sent("sonnet"), self.picked()]

    def test_a_call_that_names_the_alias_keeps_it_and_the_routers_own_pick_gets_the_5_5_id(self):
        for env, version in self.UNKNOWN:
            with self.subTest(env=env, version=version), self.on(version, env):
                self.assertEqual(self.both(), ["sonnet", SONNET])
                self.assertEqual(self.sent("haiku"), HAIKU)
        for env in (US, EU, AWS):
            with self.subTest(env=env), self.on("2.1.353", env):
                self.assertEqual(self.both(), [SONNET, SONNET])

    def test_an_alias_that_ran_an_older_model_gets_the_5_5_id_for_a_day(self):
        for env, version in self.UNKNOWN:
            for status in ("completed", "async_launched"):
                with self.subTest(env=env, version=version, status=status), self.on(version, env):
                    health.forget()
                    self.ran(self.OLDER, status=status)
                    self.assertEqual(self.both(), [SONNET, SONNET])
                    for later in (86401, -60):  # a day on, or a record dated ahead of the clock
                        with mock.patch.object(store, "now", return_value=store.now() + later):
                            self.assertEqual(self.both(), ["sonnet", SONNET])

    def test_an_alias_that_ran_5_6_is_sent_for_every_call(self):
        for env, version in self.UNKNOWN:
            with self.subTest(env=env, version=version), self.on(version, env):
                health.forget()
                self.ran(self.LATER)
                self.assertEqual(self.both(), ["sonnet", "sonnet"])
                self.ran(self.OLDER)  # the account no longer has it
                self.assertEqual(self.both(), [SONNET, SONNET])

    def test_a_region_that_should_run_5_6_still_learns_that_it_does_not(self):
        with self.on("2.1.354", US):
            self.assertEqual(self.both(), ["sonnet", "sonnet"])
            self.ran(self.OLDER, parent="global.anthropic.claude-fable-5-2")
            self.assertEqual(self.both(), [SONNET, SONNET])

    def test_what_ran_counts_only_for_that_version_region_and_aws_profile(self):
        with self.on("2.1.354", {**EU, "AWS_PROFILE": "work"}):
            self.ran(self.OLDER)
            self.assertEqual(self.both(), [SONNET, SONNET])
        work = {**EU, "AWS_PROFILE": "work"}
        for version, env in (("2.1.355", work), ("2.1.354", {**EU, "AWS_PROFILE": "other"}),
                             ("2.1.354", {**AP, "AWS_PROFILE": "work"}),
                             ("2.1.354", {**work, "AWS_DEFAULT_REGION": "eu-central-1"}),
                             ("2.1.354", {**work, "ANTHROPIC_BEDROCK_REGION_PREFIX": "eu"})):
            with self.subTest(version=version, env=env), self.on(version, env):
                self.assertEqual(self.both(), ["sonnet", SONNET])
        self.assertNotIn("work", store.state_path().read_text(encoding="utf-8"))
        config = self.home / "aws-config"
        with self.on("2.1.354", {**BEDROCK, "AWS_CONFIG_FILE": str(config)}):
            config.write_bytes(b"[default]\nregion = eu-west-1\n")
            self.ran(self.LATER)
            self.assertEqual(self.both(), ["sonnet", "sonnet"])
            config.write_bytes(b"[default]\nregion = eu-west-2\n")
            self.assertEqual(self.both(), ["sonnet", SONNET])
        with self.on("2.1.354", US):
            self.assertEqual(self.both(), ["sonnet", "sonnet"])

    def test_forgetting_the_record_asks_again(self):
        with self.on("2.1.354", EU):
            self.ran(self.OLDER)
            health.forget()
            self.assertEqual(self.both(), ["sonnet", SONNET])

    def test_a_run_the_alias_did_not_choose_says_nothing(self):
        overrides = {"user": {"modelOverrides": {"claude-sonnet-5-6": self.OLDER}}}
        with self.on("2.1.354", EU):
            self.ran(self.LATER, parent=self.LATER)
            self.assertEqual(self.both(), ["sonnet", SONNET])
            for case in ({"named": None}, {"parent": "eu.anthropic.claude-sonnet-4-5-20250929-v1:0"},
                         {"settings": overrides, "session_id": "s2"}):
                with self.subTest(case=case):
                    self.ran(self.OLDER, **case)
                    self.assertEqual(self.both(), ["sonnet", SONNET])
            with mock.patch.dict(os.environ, {"ANTHROPIC_DEFAULT_SONNET_MODEL": self.OLDER}):
                self.ran(self.OLDER)
            with mock.patch.dict(os.environ, {"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1", "CLAUDE_CODE_SUBAGENT_MODEL": self.OLDER}):
                self.ran(self.OLDER)
            with mock.patch.dict(os.environ, {"CLAUDE_CODE_EFFORT_LEVEL": "high"}):  # the call's full ID goes out as written
                self.ran(self.OLDER, named=self.OLDER)
            self.ran(self.OLDER, response={"modelsUsed": [self.LATER, self.OLDER]})
            mark = self.data / modpath.MARKS / "toolu_moved.moved"  # another mod changed the family
            mark.parent.mkdir(parents=True, exist_ok=True)
            mark.write_bytes(b"")
            self.ran(self.OLDER, tool_use_id="toolu_moved")
            self.assertEqual(self.both(), ["sonnet", SONNET])

    def test_an_alias_shown_to_run_an_older_model_counts_as_an_older_session_model(self):
        with self.on("2.1.354", EU):
            self.assertFalse(session.older(settings.Snapshot({"session_id": "s1"}), "sonnet"))
            self.ran(self.OLDER)
            self.assertTrue(session.older(settings.Snapshot({"session_id": "s1"}), "sonnet"))

    def test_a_nested_call_past_the_sessions_model_is_not_moved_back_up_to_its_parents(self):
        with self.on("2.1.354", EU):
            self.session_on("eu.anthropic.claude-sonnet-5-5")
            self.assertEqual(self.sent(None, parent=FABLE, agent="mystery", parent_agent_id="a1"), SONNET)

    def test_a_copy_for_another_parent_reads_the_region_off_that_parent(self):
        def answers(snap: settings.Snapshot) -> list:
            return [snap.later, snap.unsure, snap.older, snap.sendable]
        with self.on("2.1.354", BEDROCK):
            eu, us = "eu.anthropic.claude-fable-5-2", "us.anthropic.claude-fable-5-2"
            snap = settings.Snapshot({"session_id": "s1", "parent_model": eu})
            before = answers(snap)
            fresh = answers(settings.Snapshot({"session_id": "s1", "parent_model": us}))
            self.assertTrue(all(a != b for a, b in zip(before, fresh)))
            self.assertEqual(answers(snap.with_parent(us)), fresh)

    def test_a_list_naming_only_5_6_leaves_the_family_open(self):
        for env, version in self.UNKNOWN[:3]:
            with self.subTest(env=env, version=version), self.on(version, env):
                layers = {"policy": {"availableModels": ["claude-sonnet-5-6", "fable", "haiku"]}}
                self.assertEqual(self.sent("sonnet", layers=layers), "sonnet")

    def test_the_agent_call_fallback_picks_opus_until_the_alias_ran_5_6(self):
        with self.on("2.1.354", EU):
            for ran, lagging in ((None, {"sonnet", "haiku"}), (self.OLDER, {"sonnet", "haiku"}), (self.LATER, {"haiku"})):
                with self.subTest(ran=ran):
                    health.forget()
                    if ran:
                        self.ran(ran)
                    self.assertEqual(settings.Snapshot({"session_id": "s1"}, sends_ids=False).lagging, lagging)

    def test_a_run_through_the_agent_call_fallback_counts_too(self):
        call = {**self.call("general-purpose", "x", model="sonnet"), "hook_event_name": "PreToolUse", "model": FABLE}
        with self.on("2.1.354", EU):
            hooks.pre_agent(call)
            hooks.post_agent({**call, "hook_event_name": "PostToolUse",
                              "tool_response": {"resolvedModel": self.OLDER, "status": "completed"}})
            self.assertEqual(self.both(), [SONNET, SONNET])


class WithoutTheMod(Versions):
    def routed(self, parent: str, **fields) -> str:
        call = {**self.call("general-purpose", "x"), "hook_event_name": "PreToolUse", "tool_name": "Agent", "model": parent, **fields}
        self.session_on(parent)
        out = fallback.route(call, settings.Snapshot(call, sends_ids=False))
        return ((out or {}).get("hookSpecificOutput", {}).get("updatedInput") or call["tool_input"]).get("model", "opus")

    def test_a_call_that_names_no_model_stays_on_opus_where_the_sonnet_alias_runs_an_older_model(self):
        for env, version in ((US, "2.1.351"), (AWS, "2.1.351"), (EU, "2.1.354"), (US, None)):
            with self.subTest(env=env, version=version), self.on(version, env):
                self.assertEqual(self.routed("us.anthropic.claude-opus-5-5"), "opus")
                with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                    self.assertEqual(self.routed("us.anthropic.claude-opus-5-5"), "sonnet")
        with self.on("2.1.354", US):
            self.assertEqual(self.routed("us.anthropic.claude-opus-5-5"), "sonnet")

    def test_an_opus_agent_held_under_the_session_stays_on_opus_where_the_sonnet_alias_runs_an_older_model(self):
        self.agent("big", model="opus")
        parent, call = "us.anthropic.claude-opus-5-5", {"subagent_type": "big", "prompt": "x", "description": "x"}
        for env, version, want in ((US, "2.1.352", "opus"), (EU, "2.1.354", "opus"), (US, None, "opus"), (US, "2.1.354", "sonnet")):
            with self.subTest(env=env, version=version), self.on(version, env):
                self.assertEqual(self.routed(parent, tool_input=call), want)
        with self.on("2.1.352", US):  # a family the user chose in their own rule goes out on its alias
            (self.home / "model-router.json").write_bytes(json.dumps({"agents": {"big": {"model": "sonnet"}}}).encode("utf-8"))
            self.assertEqual(self.routed(parent, tool_input=call), "sonnet")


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

    def test_a_list_naming_only_5_6_leaves_the_family_open_on_a_version_not_known(self):
        for env in (VERTEX, FOUNDRY, GOOGLE, US, AWS):
            with self.subTest(env=env), self.on(None, env):
                self.assertEqual(self.sent_under("opus", "claude-opus-5-6"), "opus")
                self.assertEqual(self.sent_under("sonnet", "claude-sonnet-5-6"), "sonnet")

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
            for version in (*NEW, None):
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.sent_under("sonnet", deniedModels=["claude-sonnet-5-6"]), SONNET)

    def test_an_effort_cap_on_5_6_leaves_an_agent_that_names_5_5_alone(self):
        self.agent("old", model=OPUS)
        layers = {"user": {"modelSettings": {"claude-opus-5-6": {"maxEffortLevel": "low"}}}}
        for named, want in (("old", None), ("general-purpose", "low")):
            call = {"session_id": "s1", "cwd": str(self.project), "settings": layers, "parent_model": FABLE,
                    "tool_input": {"prompt": "x", "subagent_type": named}}
            with self.subTest(named=named), self.on("2.1.354"):
                self.assertEqual(spawn.facts(call, settings.Snapshot(call)).effort_caps.get("opus"), want)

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

    def test_a_switch_to_sonnet_names_the_alias_from_2_1_354_and_is_left_out_where_the_alias_is_unknown(self):
        for i, (version, env, want) in enumerate((("2.1.353", US, SONNET), ("2.1.354", US, "sonnet"), ("2.1.353", EU, SONNET),
                                                  ("2.1.354", EU, None), (None, US, None))):
            with self.subTest(version=version, env=env), self.on(version, env):
                answer = self.asked(OPUS, "low", f"switch-{i}")
                offered = {o["family"]: o.get("model") for o in answer["options"] if "family" in o}
                self.assertEqual(offered.get("sonnet"), want)
                self.assertEqual("sonnet" in offered, bool(want))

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
