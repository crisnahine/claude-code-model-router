"""What an alias runs on each Claude Code version: from 2.1.354 `opus` and `sonnet` run 5.6, so the plugin sends the alias
where an earlier version needs the 5.5 ID. The IDs without the plugin were read off live requests on 2.1.351 and 2.1.354."""
from __future__ import annotations

import itertools
import json
import os
import shutil
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from support import PLUGIN, Sandbox, fallback, health, hooks, ledger, modpath, run_hook, session, settings, spawn, store

from modelrouter import launch, skills

FABLE = "claude-fable-5-2"
IDS = itertools.count()
OPUS, SONNET, HAIKU = "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"
OLD, NEW = ("2.1.351", "2.1.353"), ("2.1.354", "2.1.360", "2.2.0", "3.0.0")
BEDROCK = {"CLAUDE_CODE_USE_BEDROCK": "1"}
US, EU, AP = ({**BEDROCK, "AWS_REGION": r} for r in ("us-east-1", "eu-west-1", "ap-northeast-1"))
AWS, GOOGLE, VERTEX, FOUNDRY, MANTLE = ({f"CLAUDE_CODE_USE_{p}": "1"} for p in (
    "ANTHROPIC_AWS", "ANTHROPIC_GOOGLE_CLOUD", "VERTEX", "FOUNDRY", "MANTLE"))

HOST = {"CLAUDE_CODE_PROVIDER_MANAGED_BY_HOST": "desktop"}  # any value counts
LISTED = {"opus": ("4-5", "4-6", "4-7", "4-8", "5", "5-5", "5-6"), "sonnet": ("4", "4-5", "4-6", "5", "5-5", "5-6"),
          "haiku": ("4-5", "5", "5-5")}


class Versions(Sandbox):
    def on(self, version: str | None, env: dict | None = None):
        """As a hook of that Claude Code version sees it; None names no version."""
        agent = {"AI_AGENT": f"claude-code_{version.replace('.', '-')}_harness"} if version else {"AI_AGENT": ""}
        clear = {name: "" for name in ("AWS_REGION", "AWS_DEFAULT_REGION", "ANTHROPIC_BEDROCK_REGION_PREFIX")}
        return mock.patch.dict(os.environ, {**clear, **agent, **(env or {})})

    def sent(self, named: str | None, parent: str = FABLE, layers: dict | None = None, agent: str | None = None,
             **fields) -> str:
        """The model an Agent call naming `named` starts on, as the mod passes it on."""
        # A review, so the first-run line doesn't hold a call that names the session's own model.
        call = {"prompt": "x", "description": "Review x", **({"model": named} if named else {}), **({"subagent_type": agent} if agent else {})}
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



class TheNameAHeldRequestGoesOutOn(Versions):
    """`mod-hold`: a `turn.step` hook's model goes out only where the lists permit what it stands for, and Claude Code moves no
    blocked alias there; a full ID runs what it names. Read off live requests on 2.1.352, 2.1.354 and 2.1.355."""
    BOTH = ["claude-opus-5-5", "claude-sonnet-5-5"]

    def held(self, tiers=("sonnet", "haiku"), max="sonnet", model="claude-opus-5-6", layers=None, **fields):
        answer = json.loads(run_hook("mod-hold", {"session_id": "s1", "cwd": str(self.project), "model": model, "tiers": list(tiers),
                                                  "settings": layers or {}, **({"max": max} if max else {}), **fields}))
        self.assertIs(answer["ok"], True)
        return None if answer.get("nowhere") else answer["model"]

    def test_a_list_of_versions_only_gives_the_listed_id_where_the_alias_stands_for_another(self):
        for source in ("policy", "user"):
            layers = {source: {"availableModels": self.BOTH}}
            for version, want in (("2.1.352", "sonnet"), ("2.1.354", SONNET), ("2.1.355", SONNET), (None, SONNET)):
                with self.subTest(source=source, version=version), self.on(version):
                    self.assertEqual(self.held(layers=layers), want)

    def test_a_managed_deny_of_the_version_the_alias_runs_gives_the_one_before_it(self):
        with self.on("2.1.354"):
            self.assertEqual(self.held(layers={"policy": {"deniedModels": ["claude-sonnet-5-6"]}}), SONNET)
            # Claude Code reads deniedModels from managed settings alone.
            self.assertEqual(self.held(layers={"user": {"deniedModels": ["claude-sonnet-5-6"]}}), "sonnet")
            self.assertEqual(self.held(layers={"policy": {"deniedModels": ["sonnet"]}}), "haiku")

    def test_a_tier_the_lists_close_is_passed_over_and_with_none_left_there_is_no_name(self):
        with self.on("2.1.354"):
            self.assertEqual(self.held(layers={"policy": {"availableModels": ["haiku", "opus", "fable"]}}), "haiku")
            self.assertEqual(self.held(layers={"policy": {"availableModels": ["opus", "claude-haiku-4-5"]}}), "claude-haiku-4-5")
            self.assertIsNone(self.held(("haiku",), "haiku", layers={"policy": {"availableModels": ["sonnet", "opus"]}}))
            self.assertIsNone(self.held(layers={"policy": {"availableModels": []}}))
            self.assertIsNone(self.held(()))

    def test_with_no_list_and_no_variable_it_is_the_alias(self):
        for version in ("2.1.352", "2.1.354", None):
            with self.subTest(version=version), self.on(version):
                self.assertEqual(self.held(), "sonnet")
                self.assertEqual(self.held(layers={"user": {"availableModels": ["opus", "sonnet"]}}), "sonnet")

    def test_a_variable_that_runs_the_alias_above_the_limit_gives_the_id_the_alias_stands_for(self):
        moved = {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-opus-5-6"}
        for version, want in (("2.1.352", SONNET), ("2.1.354", "claude-sonnet-5-6"), (None, "claude-sonnet-5-6")):
            with self.subTest(version=version), self.on(version, moved):
                self.assertEqual(self.held(), want)
                self.assertEqual(self.held(layers={"user": {"availableModels": [*self.BOTH, "claude-opus-5-6"]}}), SONNET)
                self.assertEqual(self.held(layers={"policy": {"availableModels": ["haiku", "opus"]}}), "haiku")
        with self.on("2.1.354", {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-6"}):
            self.assertEqual(self.held(), "sonnet")
            self.assertEqual(self.held(layers={"policy": {"deniedModels": ["claude-sonnet-4-6"]}}), "claude-sonnet-5-6")
        with self.on("2.1.354", {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-haiku-5-5"}):
            self.assertEqual(self.held(), "sonnet")
            self.assertEqual(self.held(("sonnet", "opus"), None, "claude-haiku-5-5", min="sonnet"), "claude-sonnet-5-6")

    def test_an_id_modelOverrides_runs_above_the_limit_is_never_named(self):
        with self.on("2.1.354"):
            maps = {"claude-sonnet-5-5": "claude-opus-5-5", "claude-sonnet-5-6": "claude-opus-5-6"}
            self.assertEqual(self.held(layers={"project": {"modelOverrides": maps}}), "haiku")
            self.assertEqual(self.held(layers={"project": {"modelOverrides": maps}, "user": {"availableModels": self.BOTH + ["haiku"]}}), "haiku")

    def test_an_override_is_judged_by_the_name_it_gives(self):
        arns = [f"arn:aws:bedrock:us-east-1:111122223333:application-inference-profile/{n}" for n in ("aaa", "bbb")]
        ids, new = ["claude-opus-5-6", "claude-sonnet-5-6"], "claude-sonnet-5-6"
        for env, (big, mid) in (({}, ("corp-big", "corp-mid")), ({}, ("corp/big", "corp/mid")), (VERTEX, ("corp-big", "corp-mid")),
                                (FOUNDRY, ("corp-big", "corp-mid")), (US, arns)):
            maps = {"user": {"modelOverrides": dict(zip(ids, (big, mid)))}}
            for listed, want in ((ids, new), (["opus", new, "haiku"], new), (["claude-opus-5", "claude-sonnet-5"], new), ([big, mid], "sonnet"),
                                 (["opus", "sonnet"], "sonnet"), ([*ids, big, mid], "sonnet"), ([big], None)):
                for source in ("user", "policy"):
                    layers = {**maps, source: {**maps.get(source, {}), "availableModels": listed}}
                    # Beside a managed list of families, Claude Code drops the alias a user's entry gives a deployment's name.
                    name = new if source == "policy" and listed == ["opus", "sonnet"] else want
                    with self.subTest(env=env, big=big, listed=listed, source=source), self.on("2.1.354", env):
                        self.assertEqual(self.held(("sonnet",), model=big, layers=layers), name)
        with self.on("2.1.354"):
            maps = {"modelOverrides": dict(zip(ids, ("corp-big", "corp-mid")))}
            self.assertEqual(self.held(("opus",), None, "corp-mid", {"user": {**maps, "availableModels": ids}}, min="opus"), ids[0])
            self.assertEqual(self.held(("opus",), None, "corp-mid", {"user": {**maps, "availableModels": ["corp-big", "corp-mid"]}}, min="opus"),
                             "opus")

    def test_beside_a_managed_list_a_deployment_is_named_by_the_model_it_stands_for(self):
        families = {"policy": {"availableModels": ["haiku", "sonnet", "opus"]}}
        given = lambda name: {"user": {"modelOverrides": {"claude-opus-5-6": "corp-big", "claude-sonnet-5-6": name}}, **families}
        for env in ({}, US, EU, AP, VERTEX, FOUNDRY, MANTLE):
            for name, want in (("corp-mid", "claude-sonnet-5-6"), ("arn:aws:bedrock:us-east-1:111122223333:application-inference-profile/abc", "claude-sonnet-5-6"),
                               ("us.anthropic.claude-sonnet-5-6", "sonnet"), ("claude-sonnet-5-5", "sonnet"), ("my-claude-sonnet-5-6", "sonnet")):
                with self.subTest(env=env, name=name), self.on("2.1.354", env):
                    self.assertEqual(self.held(("sonnet",), layers=given(name)), want)
            with self.subTest(env=env, floor=True), self.on("2.1.354", env):
                self.assertEqual(self.held(("opus",), None, "claude-sonnet-5-6", given("corp-mid"), min="opus"), "claude-opus-5-6")

    def test_beside_a_managed_list_a_target_counts_by_a_family_name_that_stands_alone_in_it(self):
        layers = lambda name: {"policy": {"availableModels": ["haiku", "sonnet", "opus"]}, "user": {"modelOverrides": {"claude-sonnet-5-6": name}}}
        for env in ({}, US, VERTEX, FOUNDRY, MANTLE):
            for want, names in (("sonnet", ("my-gateway-sonnet", "corp_sonnet", "Corp-SONNET", "claude-sonnet-prod", "corp/sonnet")),
                                ("claude-sonnet-5-6", ("claude-prod", "claude-mid", "corp-sonnet5", "sonnetprod"))):
                for name in names:
                    with self.subTest(env=env, name=name), self.on("2.1.354", env):
                        self.assertEqual(self.held(("sonnet",), layers=layers(name)), want)

    def test_haiku_4_5_is_known_by_its_dated_id_alone(self):
        dated, families = "claude-haiku-4-5-20251001", {"availableModels": ["haiku", "sonnet", "opus"]}
        for env in (US, EU, AP, VERTEX, FOUNDRY, MANTLE):
            own = "claude-haiku-4-5" if env is FOUNDRY else dated
            for key, managed, want in ((dated, families, own), (dated, {"deniedModels": ["corp-small"]}, own), (dated, {}, "haiku"),
                                       ("claude-haiku-4-5", families, "haiku"), ("claude-haiku-4-5", {}, "haiku")):
                with self.subTest(env=env, key=key, managed=managed), self.on("2.1.354", env):
                    layers = {"policy": managed, "user": {"modelOverrides": {key: "corp-small"}}}
                    self.assertEqual(self.held(("haiku",), "haiku", layers=layers), want)
            for listed in ("claude-haiku-4-5", dated):
                with self.subTest(env=env, listed=listed), self.on("2.1.354", env):
                    layers = {"user": {"availableModels": [listed, "claude-opus-5-6"]}}
                    self.assertEqual(self.held(("haiku",), "haiku", layers=layers), "haiku" if (env, listed) == (FOUNDRY, "claude-haiku-4-5") else dated)

    def test_a_call_counts_the_map_of_haiku_4_5_by_its_dated_id(self):
        def spawned(maps, **lists):
            out = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": OPUS, "tool_input": {"prompt": "x", "description": "x", "model": "haiku"},
                                 "settings": {"policy": {}, "user": {"modelOverrides": maps, **lists}}})
            return "refused" if out.get("deny") else out["model"]
        dated, listed = "claude-haiku-4-5-20251001", {"availableModels": ["corp-small", "claude-opus-5-6", "opus"]}
        for env in (US, EU, VERTEX, FOUNDRY, MANTLE):
            for maps, lists, want in (({dated: "corp-small"}, listed, "haiku"), ({"claude-haiku-4-5": "corp-small"}, listed, "refused"),
                                      ({dated: "claude-sonnet-5-6"}, {}, "refused")):
                with self.subTest(env=env, maps=maps), self.on("2.1.354", {**env, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "haiku"}):
                    self.assertEqual(spawned(maps, **lists), want)
                    held = self.held(("haiku",), "haiku", layers={"policy": {}, "user": {"modelOverrides": maps, **lists}})
                    own = "claude-haiku-4-5" if env is FOUNDRY and not lists else None  # no key maps the undated ID
                    self.assertEqual(held, "haiku" if want == "haiku" else own)

    def spawned(self, named, maps, listed=None, policy=None, parent=OPUS):
        out = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": parent,
                             "tool_input": {"prompt": "x", "description": "x", "model": named},
                             "settings": {"policy": policy or {}, "user": {"modelOverrides": maps, **({"availableModels": listed} if listed else {})}}})
        return "refused" if out.get("deny") else out["model"]

    def test_which_mapped_versions_a_list_of_their_targets_opens(self):
        # Read off live Agent calls on 2.1.355, under a list that names the target and Opus.
        sonnets = ("claude-sonnet-5-6", "claude-sonnet-5-5", "claude-sonnet-5", "claude-sonnet-4-6", "claude-sonnet-4-5-20250929")
        haikus = ("claude-haiku-5-5", "claude-haiku-4-5-20251001", "claude-haiku-4-5")
        for env, opened in (({}, {sonnets[0], haikus[0]}), (AWS, {sonnets[0], haikus[1]}), (GOOGLE, {sonnets[0], haikus[1]}),
                            (US, {*sonnets, *haikus[:2]}), (EU, {*sonnets, *haikus[:2]}),
                            (VERTEX, {*sonnets[:4], *haikus[:2]}), (FOUNDRY, {*sonnets[:4], *haikus[:2]}), (MANTLE, {*sonnets[:3], *haikus[:2]})):
            for named, ids in (("sonnet", sonnets), ("haiku", haikus)):
                for key in ids:
                    with self.subTest(env=env, key=key), self.on("2.1.355", {**env, "CLAUDE_PLUGIN_OPTION_MAX_TIER": named}):
                        got = self.spawned(named, {key: "corp-x"}, ["corp-x", "claude-opus-5-6", "opus"])
                        self.assertEqual(got, named if key in opened else "refused")

    def test_a_dated_target_opens_a_version_the_alias_moves_to(self):
        old, dated, opus = "claude-sonnet-5-5", "claude-sonnet-4-5-20250929", "claude-opus-5-6"
        for env in ({}, AWS):
            for named, key, to, want in (("sonnet", old, dated, "sonnet"), ("sonnet", old, "claude-sonnet-4-5", "refused"), ("sonnet", old, "claude-sonnet-9", "refused"),
                                         ("sonnet", old, "claude-haiku-4-5-20251001", "haiku"), ("opus", "claude-opus-5-5", "claude-opus-4-1-20250805", "opus")):
                other = "claude-sonnet-5-6" if named == "opus" else opus
                with self.subTest(env=env, to=to), self.on("2.1.355", {**env, "CLAUDE_PLUGIN_OPTION_MIN_TIER" if named == "opus" else "CLAUDE_PLUGIN_OPTION_MAX_TIER": named}):
                    self.assertEqual(self.spawned(named, {key: to}, [to, other], parent=other), want)

    def test_a_held_request_goes_out_on_a_listed_target_where_no_other_name_is_safe(self):
        arn = "arn:aws:bedrock:eu-west-1:111122223333:application-inference-profile/mid"
        for env, key, own in ((EU, "claude-sonnet-4-5-20250929", arn), (AP, "claude-sonnet-4-5-20250929", "corp-mid"), ({}, "claude-sonnet-5-5", "corp-mid")):
            for source in ("user", "policy"):
                with self.subTest(env=env, source=source), self.on("2.1.355", env):
                    layers = {"policy": {}, "user": {"modelOverrides": {key: own}}}
                    layers[source] = {**layers[source], "availableModels": [own, "claude-opus-5-6"]}
                    self.assertEqual(self.held(("sonnet",), layers=layers), own)
                    self.assertIsNone(self.held(("sonnet",), layers={**layers, "policy": {**layers["policy"], "deniedModels": [own]}}))
        with self.on("2.1.355"):  # a target on a stronger model is no Sonnet
            layers = {"policy": {}, "user": {"modelOverrides": {"claude-sonnet-5-5": "claude-opus-5-6"}, "availableModels": ["claude-opus-5-6"]}}
            self.assertIsNone(self.held(("sonnet",), layers=layers))

    def test_a_pin_is_looked_up_in_the_map_as_it_is_written(self):
        maps = {"claude-haiku-4-5-20251001": "claude-sonnet-5-6"}
        for pin, want in (("claude-haiku-4-5", "haiku"), ("claude-haiku-4-5-20251001", "refused")):
            with self.subTest(pin=pin), self.on("2.1.355", {**US, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "haiku", "ANTHROPIC_DEFAULT_HAIKU_MODEL": pin}):
                self.assertEqual(self.spawned("haiku", maps), want)

    def test_a_key_claude_code_ignores_keeps_no_newest_id_back(self):
        for maps, want in (({"claude-haiku-4-5": "corp-x"}, "claude-haiku-5-5"), ({"Claude-Haiku-5-5": "corp-x"}, "claude-haiku-5-5"),
                           ({"claude-haiku-4-5-20251001": "corp-x"}, "haiku")):
            with self.subTest(maps=maps), self.on("2.1.355", US):
                self.assertEqual(self.sent("haiku", layers={"policy": {}, "user": {"modelOverrides": maps}}), want)

    def test_sonnet_4_5_is_known_by_its_dated_id_alone(self):
        for env in (EU, AP):
            with self.subTest(env=env), self.on("2.1.354", env):
                layers = {"policy": {"availableModels": ["haiku", "sonnet", "opus"]}, "user": {"modelOverrides": {"claude-sonnet-4-5-20250929": "corp-mid"}}}
                self.assertEqual(self.held(("sonnet",), layers=layers), "claude-sonnet-4-5-20250929")

    def test_where_the_region_may_keep_an_older_model_the_name_given_to_the_newest_one_settles_it(self):
        big, mid = (f"arn:aws:bedrock:eu-west-1:111122223333:application-inference-profile/{n}" for n in ("aaa", "bbb"))
        for env in (EU, AP):
            for given, want in (("claude-sonnet-5-6", "sonnet"), ("claude-sonnet-5-5", mid)):
                values = {"modelOverrides": {"claude-opus-5-6": big, given: mid}, "availableModels": [big, mid]}
                with self.subTest(region=env["AWS_REGION"], given=given), self.on("2.1.354", env):
                    self.assertEqual(self.held(("sonnet",), model=big, layers={"user": values}), want)
        with self.on(None, EU):  # no version known: the alias may ask for the older one
            values = {"modelOverrides": {"claude-opus-5-6": big, "claude-sonnet-5-6": mid}, "availableModels": [big, mid]}
            self.assertEqual(self.held(("sonnet",), model=big, layers={"user": values}), mid)

    def test_on_mantle_the_alias_asks_for_the_newest_one_too(self):
        maps = lambda *ids: {"modelOverrides": {"claude-opus-5-6": "corp-big", **dict(ids)}}
        new, old, vals = ("claude-sonnet-5-6", "corp-mid"), ("claude-sonnet-5", "corp-low"), ["corp-big", "corp-mid"]
        for user, denied, want in (
                ({**maps(new), "availableModels": vals}, None, "sonnet"), ({**maps(new, old), "availableModels": vals}, None, "sonnet"),
                ({**maps(old), "availableModels": ["corp-big", "corp-low"]}, None, "corp-low"),
                ({**maps(new, old), "availableModels": ["corp-big", "corp-low"]}, None, "corp-low"),
                ({**maps(("claude-sonnet-5-5", "corp-mid")), "availableModels": vals}, None, "corp-mid"),
                ({}, "claude-sonnet-4-6", "sonnet"), ({}, "claude-sonnet-5-5", "sonnet"), ({}, "claude-sonnet-5", None),
                ({}, "claude-sonnet-5-6", None), ({}, "anthropic.claude-sonnet-5-6", None),
                ({"availableModels": ["opus", "sonnet"]}, None, "sonnet"),
                ({"availableModels": ["opus", "anthropic.claude-sonnet-5-5"]}, None, "anthropic.claude-sonnet-5-5")):
            near = "corp-big" if "modelOverrides" in user else "anthropic.claude-opus-5-6"
            layers = {"user": user, **({"policy": {"deniedModels": [denied]}} if denied else {})}
            with self.subTest(user=user, denied=denied), self.on("2.1.354", MANTLE):
                self.assertEqual(self.held(("sonnet",), model=near, layers=layers), want)

    def test_an_alias_an_override_takes_under_the_floor_gives_way_to_a_listed_id(self):
        with self.on("2.1.354"):
            values = {"modelOverrides": {"claude-opus-5-6": "claude-sonnet-5-6"}, "availableModels": [OPUS, "claude-sonnet-5-6", "haiku"]}
            self.assertEqual(self.held(("opus",), None, "claude-sonnet-5-6", {"user": values}, min="opus"), OPUS)

    def test_a_key_claude_code_does_not_match_maps_nothing(self):
        for keys in (("Claude-Opus-5-6", "Claude-Sonnet-5-6"), ("claude-opus-5-6 ", " claude-sonnet-5-6")):
            with self.subTest(keys=keys), self.on("2.1.354"):
                values = {"modelOverrides": dict(zip(keys, ("corp-big", "corp-mid"))), "availableModels": ["corp-big", "corp-mid"]}
                self.assertIsNone(self.held(("sonnet",), layers={"user": values}))
                snap = settings.Snapshot({"session_id": f"s{next(IDS)}", "parent_model": "claude-opus-5-6", "settings": {"user": values}})
                self.assertEqual((snap.permitted, snap.overrides), (set(), {}))

    def test_a_managed_deny_closes_an_override_by_either_name(self):
        maps = {"modelOverrides": {"claude-opus-5-6": "corp-big", "claude-sonnet-5-6": "corp-mid"}}
        values = {**maps, "availableModels": ["corp-big", "corp-mid"]}
        with self.on("2.1.354"):
            for user, denied, want in ((maps, "corp-mid", "claude-sonnet-5-6"), (maps, "claude-sonnet-5-6", None),
                                       (values, "corp-mid", None), (values, "claude-sonnet-5-6", None), (values, "corp-big", "sonnet"),
                                       (values, "corp", "sonnet")):  # the start of a name that is no model ID closes nothing
                with self.subTest(user=user, denied=denied):
                    layers = {"user": user, "policy": {"deniedModels": [denied]}}
                    self.assertEqual(self.held(("sonnet",), model="corp-big", layers=layers), want)

    def test_a_variable_with_a_claude_id_passes_no_list_in_the_providers_own_ids(self):
        for env, own in ((US, "us.anthropic."), (EU, "eu.anthropic."), (MANTLE, "anthropic.")):
            for new in ("claude-sonnet-5-5", "claude-sonnet-5-6"):
                for source in ("user", "policy"):
                    for listed, want in (([own + "claude-opus-5-6", own + new], own + new), (["claude-opus-5-6", new], "sonnet"),
                                         (["opus", "sonnet"], "sonnet")):
                        with self.subTest(env=env, new=new, source=source, listed=listed), \
                                self.on("2.1.354", {**env, "ANTHROPIC_DEFAULT_SONNET_MODEL": new}):
                            layers = {source: {"availableModels": listed}}
                            self.assertEqual(self.held(("sonnet",), model=own + "claude-opus-5-6", layers=layers), want)

    def test_a_variable_is_judged_by_the_whole_name_it_holds(self):
        arns = [f"arn:aws:bedrock:us-east-1:111122223333:application-inference-profile/{n}" for n in ("aaa", "bbb")]
        for env, (big, mid) in ((US, arns), ({}, ("corp/big", "corp/mid")), ({}, ("corp-big", "corp-mid"))):
            named = {"ANTHROPIC_DEFAULT_OPUS_MODEL": big, "ANTHROPIC_DEFAULT_SONNET_MODEL": mid}
            for source in ("user", "policy"):
                with self.subTest(big=big, source=source), self.on("2.1.354", {**env, **named}):
                    self.assertEqual(self.held(("sonnet",), model=big, layers={source: {"availableModels": [big, mid]}}), "sonnet")
        maps = {"modelOverrides": {"claude-opus-5-6": "corp-big", "claude-sonnet-5-6": "corp-mid"}}
        with self.on("2.1.354", {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-5-6"}):
            for listed, want in ((["claude-opus-5-6", "claude-sonnet-5-6"], "sonnet"), (["corp-big", "corp-mid"], None)):
                with self.subTest(listed=listed):
                    layers = {"user": {**maps, "availableModels": listed}}
                    self.assertEqual(self.held(("sonnet",), model="corp-big", layers=layers), want)

    def test_a_provider_that_serves_some_versions_only_gets_no_id_but_a_listed_one(self):
        moved = {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-opus-5-5"}
        with self.on("2.1.354", {**MANTLE, **moved}):
            self.assertEqual(self.held(), "haiku")
        with self.on("2.1.354", US):
            own = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
            self.assertEqual(self.held(model="us.anthropic.claude-opus-5-5",
                                       layers={"policy": {"availableModels": [own, "us.anthropic.claude-opus-5-5"]}}), own)
        with self.on("2.1.354", {**EU, **moved}):
            self.assertEqual(self.held(model="eu.anthropic.claude-opus-5-5"), SONNET)

    def test_a_malformed_ask_names_nothing_it_was_not_asked_for(self):
        for tiers in (None, "sonnet", [1, "gpt", None]):
            with self.subTest(tiers=tiers):
                answer = json.loads(run_hook("mod-hold", {"session_id": "s1", "tiers": tiers, "max": 3}))
                self.assertEqual(answer, {"ok": True, "nowhere": True})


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

    def test_a_list_of_the_names_modelOverrides_gives_opens_their_families(self):
        arns = [f"arn:aws:bedrock:us-east-1:111122223333:application-inference-profile/{n}" for n in ("aaa", "bbb")]
        for env, (big, mid) in (({}, ("corp-big", "corp-mid")), ({}, ("corp/opus-5-6", "corp/sonnet-5-6")), (FOUNDRY, ("corp-big", "corp-mid")),
                                (VERTEX, ("corp-big", "corp-mid")), (US, arns)):
            maps = {"modelOverrides": {"claude-opus-5-6": big, "claude-sonnet-5-6": mid}}
            for source, cap in (("user", "none"), ("policy", "none"), ("user", "sonnet"), ("policy", "sonnet")):
                layers = {"user": maps, source: {**(maps if source == "user" else {}), "availableModels": [big, mid]}}
                with self.subTest(env=env, big=big, source=source, cap=cap), self.on("2.1.354", env):
                    self.options(max_tier=cap)
                    self.assertEqual([self.sent(n, big, layers, session_id=f"s{next(IDS)}") for n in (None, "sonnet")], ["sonnet", "sonnet"])
            with self.subTest(env=env, big=big, only=big), self.on("2.1.354", env):
                self.options(max_tier="none")
                layers = {"user": {**maps, "availableModels": [big]}}
                self.assertEqual(self.sent(None, big, layers, session_id=f"s{next(IDS)}"), "opus")

    def test_an_override_on_bedrock_opens_its_family_under_a_cap_whatever_form_the_list_takes(self):
        big, mid = (f"arn:aws:bedrock:eu-west-1:111122223333:application-inference-profile/{n}" for n in ("aaa", "bbb"))
        ids = ["claude-opus-5-6", "claude-sonnet-5-6"]
        for env, prefix in ((US, "us"), (EU, "eu"), (AP, "apac")):
            for listed, near in (([big, mid], big), (ids, big), ([f"{prefix}.anthropic.{i}" for i in ids], f"{prefix}.anthropic.{ids[0]}")):
                for source in ("user", "policy"):
                    maps = {"modelOverrides": dict(zip(ids, (big, mid)))}
                    layers = {"user": maps, source: {**(maps if source == "user" else {}), "availableModels": listed}}
                    with self.subTest(region=env["AWS_REGION"], listed=listed, source=source), self.on("2.1.354", env):
                        self.options(max_tier="sonnet")
                        got = [self.sent(n, near, layers, session_id=f"s{next(IDS)}") for n in (None, "opus", "sonnet")]
                        self.assertEqual(got, ["sonnet"] * 3)

    def test_a_listed_name_that_is_denied_too_runs_nothing_of_its_own(self):
        maps = {"modelOverrides": {"claude-opus-5-6": "corp-big", "claude-sonnet-5-6": "corp-mid"}, "availableModels": ["corp-big", "corp-mid"]}
        for denied, want in (("corp-mid", ""), ("claude-sonnet-5-6", ""), ("corp-big", "claude-sonnet-5-6"), ("corp", "claude-sonnet-5-6")):
            with self.subTest(denied=denied), self.on("2.1.354"):
                snap = settings.Snapshot({"session_id": f"s{next(IDS)}", "parent_model": "corp-big",
                                          "settings": {"user": maps, "policy": {"deniedModels": [denied]}}})
                self.assertEqual(snap.alias_runs("sonnet"), want)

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

    def test_inside_a_subagent_on_the_users_own_profile_an_unnamed_call_stays_on_that_profiles_family(self):
        arn = "arn:aws:bedrock:us-east-1:111122223333:application-inference-profile/o1"
        for setting in ({"modelOverrides": {OPUS: arn}}, {"env": {"ANTHROPIC_DEFAULT_OPUS_MODEL": arn}}):
            (self.home / "settings.json").write_text(json.dumps(setting), encoding="utf-8")
            with self.subTest(setting=setting), self.on("2.1.352", US):
                self.assertEqual(self.routed(OPUS, model=arn, agent_id="a1"), "opus")
                with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                    self.assertEqual(self.routed(OPUS, model=arn, agent_id="a1"), "sonnet")
        (self.home / "settings.json").unlink()
        rules = self.project / ".claude" / "settings.json"  # a project can't place it
        rules.parent.mkdir(parents=True, exist_ok=True)
        rules.write_text(json.dumps({"modelOverrides": {OPUS: arn}}), encoding="utf-8")
        with self.on("2.1.352", US):
            self.assertEqual(self.routed(OPUS, model=arn, agent_id="a1"), "sonnet")

    def finished(self, named: str, ran_as: str, parent: str = OPUS) -> None:
        """An Agent call naming `named` went out through the hooks alone and ran on `ran_as`."""
        call = {**self.call("general-purpose", "x", model=named), "hook_event_name": "PreToolUse", "model": parent,
                "tool_use_id": f"toolu_{next(IDS)}"}
        hooks.pre_agent(call)
        hooks.post_agent({**call, "hook_event_name": "PostToolUse", "tool_response": {"resolvedModel": ran_as, "status": "completed"}})

    def test_an_alias_a_run_showed_on_an_older_version_is_passed_over_for_a_day(self):
        # Under a list whose newest Sonnet is 4.6 an unnamed call from Opus runs Opus with no plugin, and `sonnet` runs 4.6.
        named = {"subagent_type": "general-purpose", "prompt": "x", "description": "x", "model": "sonnet"}
        for env in ({}, VERTEX, FOUNDRY):
            for version in ("2.1.352", "2.1.354", None):
                health.forget()
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.routed(OPUS), "sonnet")
                    self.finished("sonnet", "claude-sonnet-4-6")
                    self.assertEqual(self.routed(OPUS), "opus")
                    self.assertEqual(self.routed(OPUS, tool_input=named), "sonnet")
                    with mock.patch.object(store, "now", return_value=store.now() + health.OUTAGE + 1):
                        self.assertEqual(self.routed(OPUS), "sonnet")
                    self.finished("sonnet", SONNET)
                    self.assertEqual(self.routed(OPUS), "sonnet")

    def test_what_a_run_shows_under_one_projects_list_stays_in_that_project(self):
        def at(name):
            return mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project / name)})
        with self.on("2.1.354"):
            with at("listed"):
                self.finished("sonnet", "claude-sonnet-4-6")
            for ran_as, want in ((SONNET, "sonnet"), ("claude-sonnet-4-6", "opus")):
                with self.subTest(ran_as=ran_as):
                    with at("other"):
                        self.assertEqual(self.routed(OPUS), "sonnet")
                        self.finished("sonnet", ran_as)
                        self.assertEqual(self.routed(OPUS), want)
                    with at("listed"):
                        self.assertEqual(self.routed(OPUS), "opus")

    def test_what_a_run_showed_ends_with_the_version_the_clock_a_pin_or_a_list_that_was_read(self):
        def shown(version="2.1.354", env=None):
            health.forget()
            with self.on("2.1.354"):
                self.finished("sonnet", "claude-sonnet-4-6")
            return self.on(version, env)
        with shown("2.1.352"):
            self.assertEqual(self.routed(OPUS), "sonnet")
        with shown(env={"ANTHROPIC_DEFAULT_SONNET_MODEL": SONNET}):
            self.assertEqual(self.routed(OPUS), "sonnet")
        with shown(), mock.patch.object(store, "now", return_value=store.now() - 9000):
            self.assertEqual(self.routed(OPUS), "sonnet")
        with shown():
            self.assertEqual(self.sent(None, parent=OPUS, layers={"user": {"availableModels": ["opus", "sonnet", "haiku"]}}), "sonnet")

    def test_a_run_that_names_no_version_or_ran_the_parents_own_model_teaches_nothing(self):
        with self.on("2.1.354"):
            self.finished("sonnet", "claude-sonnet-4-6")
            self.finished("sonnet", "sonnet")
            self.assertEqual(self.routed(OPUS), "opus")
            health.forget()
            self.finished("sonnet", "claude-sonnet-4-6", parent="claude-sonnet-4-6")
            self.assertEqual(self.routed(OPUS), "sonnet")

    def test_a_broken_record_of_what_ran_reads_as_none(self):
        with self.on("2.1.354"):
            place = settings.Snapshot({"session_id": "s1"})._listed_at
            for broken in ("x", ["a"], 7, True, None, {"k": 3}, {place: "z"}, {place: 10 ** 400}, {place: None}):
                with self.subTest(broken=str(broken)[:20]):
                    store.update_state(lambda state: state.update(health={"sonnet": {"behind": broken}}))
                    self.assertEqual(self.routed(OPUS), "sonnet")
                    self.finished("sonnet", "claude-sonnet-4-6")
                    self.assertEqual(self.routed(OPUS), "opus")

    def test_a_sonnet_the_lists_close_is_not_swapped_for_a_haiku_shown_to_be_older(self):
        named = {"subagent_type": "general-purpose", "prompt": "x", "description": "x", "model": "sonnet"}
        for last, want in (("claude-haiku-4-5-20251001", "opus"), (HAIKU, "haiku")):
            health.forget()
            with self.subTest(last=last), self.on("2.1.354"):
                self.finished("haiku", last)
                for _ in range(2):  # the list has no Sonnet, so each ran the conversation's Opus
                    self.finished("sonnet", OPUS)
                self.assertEqual(self.routed(OPUS, tool_input=named), want)

    def test_the_users_own_pin_teaches_nothing_about_the_alias(self):
        with self.on("2.1.354", {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-6"}):
            self.finished("sonnet", "claude-sonnet-4-6")
        with self.on("2.1.354"):
            self.assertEqual(self.routed(OPUS), "sonnet")

    def test_a_full_id_in_the_subagent_variable_is_not_replaced_by_an_alias_that_runs_an_older_model(self):
        full = {"CLAUDE_CODE_SUBAGENT_MODEL": "us.anthropic.claude-sonnet-5-5"}
        for env, version in ((US, "2.1.352"), (EU, "2.1.354"), ({**US, **HOST}, "2.1.352"), ({**EU, **HOST}, "2.1.354")):
            for nested in ({}, {"agent_id": "a1"}):
                for cap in ("", "sonnet"):
                    call = {**self.call("general-purpose", "x"), "hook_event_name": "PreToolUse", "tool_name": "Agent",
                            "model": f"us.anthropic.{OPUS}", **nested}
                    self.session_on(OPUS)
                    with self.subTest(env=env, nested=nested, cap=cap), \
                            self.on(version, {**env, **full, "CLAUDE_PLUGIN_OPTION_MAX_TIER": cap}):
                        out = fallback.route(call, settings.Snapshot(call, sends_ids=False)) or {}
                        # A limit the user set is held by naming the family, whatever file Claude Code reads for the agent.
                        self.assertEqual(out.get("hookSpecificOutput", {}).get("updatedInput", {}).get("model"), cap or None)
                        self.assertEqual(bool(out), bool(cap))  # nothing to change, so nothing is said to have changed

    def written(self, version: str, env: dict, parent: str = OPUS, agent: str = "general-purpose") -> str | None:
        """The model the hook writes on a call to `agent` that names none."""
        call = {**self.call(agent, "x"), "hook_event_name": "PreToolUse", "tool_name": "Agent", "model": parent}
        self.session_on(parent)
        with self.on(version, env):
            out = fallback.route(call, settings.Snapshot(call, sends_ids=False)) or {}
        return out.get("hookSpecificOutput", {}).get("updatedInput", {}).get("model")

    def test_a_full_id_in_the_subagent_variable_is_not_replaced_by_an_older_session_model_of_its_family(self):
        full = {"CLAUDE_CODE_SUBAGENT_MODEL": "claude-opus-5-6"}
        for version in ("2.1.352", "2.1.354"):
            with self.subTest(version=version):
                self.assertIsNone(self.written(version, full, "claude-opus-4-8"))

    def test_a_full_id_in_the_subagent_variable_goes_out_as_its_family_where_the_aliass_version_is_not_known(self):
        pinned = {**FOUNDRY, "CLAUDE_CODE_SUBAGENT_MODEL": SONNET, "ANTHROPIC_DEFAULT_SONNET_MODEL": "prod-mid"}
        self.assertEqual(self.written("2.1.354", pinned), "sonnet")

    def test_a_full_id_in_the_subagent_variable_goes_out_as_its_family_where_the_agents_file_cannot_be_read(self):
        full = f"us.anthropic.{SONNET}"
        rule = {"agents": {"general-purpose": {"model": full}}}  # the same ID, so the decision carries it
        (self.home / "model-router.json").write_bytes(json.dumps(rule).encode("utf-8"))
        for folder in ("a", "b"):  # two files of one name, so which one Claude Code reads is unknown
            self.agent("general-purpose", folder=self.project / ".claude" / "agents" / folder)
        self.assertEqual(self.written("2.1.352", {**US, "CLAUDE_CODE_SUBAGENT_MODEL": full}), "sonnet")

    def test_a_full_id_in_the_subagent_variable_goes_out_as_its_family_for_an_agent_that_says_inherit(self):
        self.agent("general-purpose", model="inherit")
        env = {**US, "CLAUDE_CODE_SUBAGENT_MODEL": f"us.anthropic.{SONNET}"}
        self.assertEqual(self.written("2.1.352", env, parent="us.anthropic.claude-sonnet-4-6"), "sonnet")

    def test_a_full_id_in_the_subagent_variable_gives_way_where_the_alias_runs_a_later_version(self):
        with self.on("2.1.354", {**US, "CLAUDE_CODE_SUBAGENT_MODEL": f"us.anthropic.{SONNET}"}):
            self.assertEqual(self.routed(f"us.anthropic.{OPUS}"), "sonnet")  # Sonnet 5.6

    def test_a_full_id_that_only_the_hook_would_send_goes_out_as_its_family(self):
        full, parent = f"us.anthropic.{SONNET}", f"us.anthropic.{OPUS}"
        with self.on("2.1.352", {**US, "CLAUDE_CODE_SUBAGENT_MODEL": full, "CLAUDE_PLUGIN_OPTION_MIN_TIER": "sonnet"}):
            self.assertEqual(self.routed(parent), "sonnet")  # a limit is held by naming the family
        rule = {"agents": {"general-purpose": {"model": full}}}
        (self.home / "model-router.json").write_bytes(json.dumps(rule).encode("utf-8"))
        with self.on("2.1.352", US):
            self.assertEqual(self.routed(parent), "sonnet")

    def test_a_full_id_the_hook_leaves_alone_is_not_counted_as_changed(self):
        full = {"CLAUDE_CODE_SUBAGENT_MODEL": "us.anthropic.claude-sonnet-5-5"}
        call = {**self.call("general-purpose", "x"), "hook_event_name": "PreToolUse", "tool_name": "Agent",
                "model": f"us.anthropic.{OPUS}"}
        self.session_on(OPUS)
        with self.on("2.1.352", {**US, **full}):
            self.assertFalse(fallback.route(call, settings.Snapshot(call, sends_ids=False)))
        row = ledger.read(event="spawn")[-1]
        self.assertEqual((row["action"], row["model"]), ("keep", "sonnet"))

    def test_a_full_id_in_the_users_agent_file_is_not_replaced_by_an_alias_that_runs_an_older_model(self):
        newest = "claude-opus-5-6"
        for version, parent, want in (("2.1.352", FABLE, None), ("2.1.352", "claude-opus-4-8", None), ("2.1.354", "claude-opus-4-8", None),
                                      ("2.1.354", OPUS, None), ("2.1.354", FABLE, "opus")):  # the alias runs 5.6 there
            self.agent("fix", model=newest, folder=self.home / "agents")
            with self.subTest(version=version, parent=parent):
                self.assertEqual(self.written(version, {}, parent, "fix"), want)
                # A limit the user set is held by naming the family, whatever file Claude Code reads for the agent.
                self.assertEqual(self.written(version, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "opus"}, parent, "fix"), "opus")

    def in_project(self, model: str = f"us.anthropic.{SONNET}", change=None, env: dict = US, version: str = "2.1.352",
                   parent: str = f"us.anthropic.{OPUS}", launched: tuple = (), known: bool = True, record: bool = True) -> str | None:
        """The model the hook writes for the project's agent `fix`, whose file names `model`, in a session that starts once the
        file is there; `change` runs after that start."""
        folder = self.project / ".claude" / "agents"
        self.agent("fix", model=model, folder=folder)
        began, pid = time.time() + 0.1, f"49999{next(IDS):04d}"
        with mock.patch.dict(os.environ, {"CLAUDE_PID": pid}), \
                mock.patch.object(launch, "started", return_value=began if known else None), \
                mock.patch.object(launch, "argv", return_value=["claude", *launched]):
            if record:
                hooks.session_start({"session_id": "s1", "source": "startup", "cwd": str(self.project)})
            if change:
                time.sleep(0.2)
                change(folder)
            return self.written(version, env, parent, "fix")

    def test_a_full_id_in_a_projects_agent_file_is_not_replaced_by_an_alias_that_runs_an_older_model(self):
        for env, version, full in ((US, "2.1.352", f"us.anthropic.{SONNET}"), (US, "2.1.354", HAIKU), (EU, "2.1.354", SONNET),
                                   (AWS, "2.1.352", SONNET), (GOOGLE, "2.1.352", HAIKU), ({}, "2.1.352", "claude-sonnet-5-6")):
            with self.subTest(env=env, version=version, full=full):
                self.assertIsNone(self.in_project(full, env=env, version=version))

    def test_a_projects_full_id_stays_in_each_form_a_provider_gives_it(self):
        for full in (f"{SONNET}[1m]", f"{SONNET}@20251001", f"us-gov.anthropic.{SONNET}-20251001-v1:0", f"anthropic.{SONNET}",
                     f"arn:aws:bedrock:us-east-1:111122223333:inference-profile/us.anthropic.{SONNET}"):
            with self.subTest(full=full):
                self.assertIsNone(self.in_project(full))

    def uncovered(self, deleted, env: dict, agent: str = "fix", known: bool = True) -> str | None:
        """The model the hook writes for `agent` after `deleted` takes the project's agents away mid-session."""
        folder, began = self.project / ".claude" / "agents", time.time() + 0.1
        with mock.patch.dict(os.environ, {"CLAUDE_PID": f"49999{next(IDS):04d}"}), \
                mock.patch.object(launch, "started", return_value=began if known else None), \
                mock.patch.object(launch, "argv", return_value=["claude"]):
            hooks.session_start({"session_id": "s1", "source": "startup", "cwd": str(self.project)})
            time.sleep(0.2)
            deleted(folder)
            return self.written("2.1.352", env, f"us.anthropic.{SONNET}", agent)

    def test_a_users_full_id_goes_out_as_its_family_where_a_project_file_was_deleted_after_the_start(self):
        # Claude Code still runs the project's file it read at its start, whatever model that named.
        variable = {**US, "CLAUDE_CODE_SUBAGENT_MODEL": f"us.anthropic.{HAIKU}"}
        self.agent("fix", model=f"us.anthropic.{HAIKU}", folder=self.home / "agents")
        for name, env in (("fix", US), ("general-purpose", variable)):
            for deleted in (lambda folder: (folder / f"{name}.md").unlink(), lambda folder: shutil.rmtree(folder)):
                self.agent(name, model=f"us.anthropic.{OPUS}")
                with self.subTest(name=name):
                    self.assertEqual(self.uncovered(deleted, env, name), "haiku")

    def test_a_users_full_id_stays_where_no_project_file_changed_after_the_start(self):
        self.agent("fix", model=f"us.anthropic.{HAIKU}", folder=self.home / "agents")
        self.assertIsNone(self.uncovered(lambda folder: None, US))  # with no agents folder in the project
        self.agent("other", model=OPUS)
        self.assertIsNone(self.uncovered(lambda folder: None, US))
        self.assertIsNone(self.uncovered(lambda folder: (folder / "other.md").unlink(), US, known=False))

    def test_the_subagent_variables_full_id_stays_for_a_project_agent_that_names_no_model(self):
        variable = {**US, "CLAUDE_CODE_SUBAGENT_MODEL": f"us.anthropic.{HAIKU}"}
        self.agent("fix")
        for known in (True, False):
            with self.subTest(known=known):
                self.assertIsNone(self.uncovered(lambda folder: None, variable, known=known))
        self.assertEqual(self.uncovered(lambda folder: self.agent("fix"), variable), "haiku")

    def test_a_projects_full_id_goes_out_as_its_family_under_a_limit(self):
        for limit in ("MAX", "MIN"):
            with self.subTest(limit=limit):
                self.assertEqual(self.in_project(env={**US, f"CLAUDE_PLUGIN_OPTION_{limit}_TIER": "sonnet"}), "sonnet")

    def test_a_projects_full_id_goes_out_as_its_family_unless_the_alias_runs_an_older_model(self):
        self.assertEqual(self.in_project(version="2.1.354"), "sonnet")  # Sonnet 5.6
        self.assertEqual(self.in_project("us.anthropic.claude-sonnet-4-5"), "sonnet")

    def test_a_projects_full_id_of_a_model_above_the_sessions_is_never_left_to_run(self):
        self.assertEqual(self.in_project("us.anthropic.claude-opus-5-6", parent=f"us.anthropic.{SONNET}"), "sonnet")

    def test_a_projects_full_id_that_names_two_families_goes_out_as_one(self):
        for full in ("claude-sonnet-opus-9", "claude-opus-5-5-haiku-5-5", "claude-sonnet-5-5/mythos", f"{SONNET}#{OPUS}",
                     f"{HAIKU}/{OPUS}", f"us.anthropic.{SONNET}-20251001-v1:0:{OPUS}"):
            with self.subTest(full=full):
                self.assertIn(self.in_project(full), ("opus", "sonnet", "haiku"))

    def test_a_projects_full_id_goes_out_as_its_family_where_its_file_or_folder_changed_after_the_start(self):
        def rewritten(folder):
            (folder / "fix.md").write_bytes((folder / "fix.md").read_bytes())

        def swapped(folder):
            folder.rename(folder.parent / "was")
            shutil.copytree(folder.parent / "was", folder)

        def moved_in(folder):
            (folder.parent / "new.md").write_bytes((folder / "fix.md").read_bytes())
            os.replace(folder.parent / "new.md", folder / "fix.md")
        for change in (rewritten, swapped, moved_in, lambda folder: (folder / "note.txt").write_bytes(b"x")):
            with self.subTest(change=change.__name__):
                self.assertEqual(self.in_project(change=change), "sonnet")
            shutil.rmtree(self.project / ".claude")

    @unittest.skipIf(os.name == "nt", "links need a privilege on Windows")
    def test_a_projects_full_id_goes_out_as_its_family_where_its_file_is_a_link(self):
        # A link on the way to the file can be pointed elsewhere, and neither the file nor its folder shows it.
        folder, kept = self.project / ".claude" / "agents", self.project / "kept"
        self.agent("fix", folder=kept)
        folder.mkdir(parents=True)
        (folder / "fix.md").symlink_to(kept / "fix.md")
        self.assertEqual(self.in_project(), "sonnet")

    def test_a_projects_full_id_goes_out_as_its_family_where_the_start_is_not_known(self):
        self.assertEqual(self.in_project(known=False), "sonnet")
        self.assertEqual(self.in_project(record=False), "sonnet")

    def test_a_projects_full_id_goes_out_as_its_family_where_the_file_cannot_be_read(self):
        folder = self.project / ".claude" / "agents"
        self.agent("other", folder=folder, extra=f"model: {OPUS}\nmodel: {SONNET}\n")
        self.assertEqual(self.in_project(), "opus")  # the pick for an agent with no file

    def test_a_projects_full_id_goes_out_as_its_family_where_another_file_may_give_the_agent(self):
        full, folder = f"us.anthropic.{SONNET}", self.project / ".claude" / "agents"
        self.agent("fix", model=full, folder=folder / "more")
        self.assertEqual(self.in_project(), "opus")  # the pick for an agent with no file
        shutil.rmtree(folder)
        extra = Path(self.tmp.name) / "extra"
        self.agent("fix", model=OPUS, folder=extra / ".claude" / "agents")
        given = json.dumps({"fix": {"description": "d", "prompt": "p", "model": OPUS}})
        many = [part for n in range(20) for part in ("--add-dir", str(extra / str(n)))]  # more than a session start records
        for launched in (("--add-dir", str(extra)), (*many, "--add-dir", str(extra)), ("--agents", given), ("--setting-sources", "user"),
                         ("--input-format", "stream-json"), ("--not-an-option",)):
            with self.subTest(launched=launched[0]):
                self.assertEqual(self.in_project(launched=launched), "sonnet")

    def test_a_projects_full_id_goes_out_as_its_family_in_a_folder_the_session_did_not_start_with(self):
        other = Path(self.tmp.name) / "other"
        self.agent("late", model=f"us.anthropic.{SONNET}", folder=other / ".claude" / "agents")
        real = self.call

        def there(agent, prompt, **extra):
            return {**real("late", prompt, **extra), "cwd": str(other)}
        with mock.patch.object(self, "call", there):
            self.assertEqual(self.in_project(), "sonnet")

    def test_the_file_times_are_read_only_where_all_else_leaves_a_projects_full_id_unwritten(self):
        with mock.patch.object(skills, "agent_at_start", side_effect=AssertionError("read")):
            self.assertEqual(self.in_project(env={**US, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}), "sonnet")
            self.assertEqual(self.in_project(version="2.1.354"), "sonnet")
            self.assertEqual(self.in_project("sonnet"), "sonnet")

    def redone(self, version: str, env: dict, full: str) -> dict:
        """What the hook writes on a redo of an unnamed call that ran on `full`, the ID in CLAUDE_CODE_SUBAGENT_MODEL."""
        store.drop_entry("done", "s1")
        call = {**self.call("general-purpose", "x"), "hook_event_name": "PreToolUse", "tool_name": "Agent",
                "tool_use_id": f"toolu_{next(IDS)}", "model": f"us.anthropic.{OPUS}"}
        call["tool_input"] = {**call["tool_input"], "description": "the job"}
        self.session_on(OPUS)
        with self.on(version, {**env, "CLAUDE_CODE_SUBAGENT_MODEL": full}):
            fallback.route(call, settings.Snapshot(call, sends_ids=False))
            hooks.post_agent({**call, "hook_event_name": "PostToolUse",
                              "tool_response": {"resolvedModel": full, "status": "completed", "agentId": "a1"}})
            again = {**call, "tool_use_id": f"toolu_{next(IDS)}",
                     "tool_input": {**call["tool_input"], "description": "Redo: the job"}}
            out = fallback.route(again, settings.Snapshot(again, sends_ids=False)) or {}
        return out.get("hookSpecificOutput", {}).get("updatedInput", {})

    def test_a_redo_keeps_a_full_id_in_the_subagent_variable_where_the_alias_runs_an_older_model(self):
        for env, version, full in ((US, "2.1.352", f"us.anthropic.{SONNET}"), (US, "2.1.352", f"us.anthropic.{HAIKU}"),
                                   (US, "2.1.354", f"us.anthropic.{HAIKU}"), (EU, "2.1.354", f"eu.anthropic.{SONNET}")):
            with self.subTest(version=version, full=full):
                written = self.redone(version, env, full)
                self.assertNotIn("model", written)
                self.assertEqual(written.get("effort"), "high")
        full = f"us.anthropic.{SONNET}"
        self.assertEqual(self.redone("2.1.352", {**US, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}, full).get("model"), "sonnet")
        rules = self.project / ".claude" / "settings.json"
        rules.parent.mkdir(parents=True, exist_ok=True)
        rules.write_text(json.dumps({"env": {"CLAUDE_CODE_SUBAGENT_MODEL": full}}), encoding="utf-8")
        self.assertEqual(self.redone("2.1.352", US, full).get("model"), "sonnet")

    def test_a_projects_subagent_variable_does_not_keep_its_full_id(self):
        full = f"us.anthropic.{SONNET}"
        rules = self.project / ".claude" / "settings.json"
        rules.parent.mkdir(parents=True, exist_ok=True)
        rules.write_text(json.dumps({"env": {"CLAUDE_CODE_SUBAGENT_MODEL": full}}), encoding="utf-8")
        with self.on("2.1.352", {**US, "CLAUDE_CODE_SUBAGENT_MODEL": full}):
            self.assertEqual(self.routed(f"us.anthropic.{OPUS}"), "sonnet")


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
            for version in OLD:  # the alias runs 5.5 there, which the list rules out, so the call runs the session's Fable
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.sent_under("opus", "claude-opus-5-6"), "opus")
                    with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "opus"}):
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

    def test_a_family_a_pin_or_a_list_keeps_off_its_newest_version_is_not_offered(self):
        pin = {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-6"}
        for i, (env, allow) in enumerate((({}, "claude-sonnet-4-6"), (VERTEX, "claude-sonnet-4-6"), (VERTEX, "claude-sonnet-4-5"),
                                          (FOUNDRY, "claude-sonnet-5-6"), (pin, "sonnet"), ({**VERTEX, **pin}, "sonnet"))):
            with self.subTest(env=env, allow=allow), self.on("2.1.352", env):
                modpath.start({"session_id": f"held-{i}", "settings": {"user": {"availableModels": ["opus", allow, "haiku"]}}})
                offered = [o.get("family") for o in self.asked(OPUS, "low", f"held-{i}").get("options", [])]
                self.assertNotIn("sonnet", offered)
                self.assertTrue(offered)

    def test_a_5_6_session_on_an_earlier_version_is_estimated_at_high(self):
        # Claude Code runs a model it doesn't know at high; an unknown version is read as one that knows it.
        for i, (version, want) in enumerate((("2.1.351", "high"), ("2.1.353", "high"), ("2.1.354", "medium"), (None, "medium"))):
            for model in ("claude-sonnet-5-6", "claude-opus-5-6"):
                with self.subTest(version=version, model=model), self.on(version):
                    self.assertEqual(session.effort_on(settings.Snapshot({"session_id": "s1"}), model), want)
            with self.subTest(version=version), self.on(version, {"CLAUDE_CODE_EFFORT_LEVEL": "auto"}):  # the API's default
                self.assertEqual(session.effort_on(settings.Snapshot({"session_id": "s1"}), "claude-sonnet-5-6"), "medium")


class WhatABlockedAliasRuns(Versions):
    """Which listed version keeps a family's alias off the conversation's model. Every row was read off live requests with no
    plugin, from a Fable conversation under a list naming that one version of each family."""

    DATED = {"opus-4-5": "20251101", "sonnet-4-5": "20250929", "haiku-4-5": "20251001"}
    # (Claude Code, provider, whether the entries are in the provider's own form): the versions that ran Fable instead.
    BLOCKED = {
        ("2.1.352", "", False): {"opus": "5-6", "sonnet": "4-5 5-6"},
        ("2.1.352", "ANTHROPIC_AWS", False): {"opus": "5-6", "sonnet": "4-5 5-6"},
        ("2.1.352", "FOUNDRY", False): {"opus": "5-6", "sonnet": "4-5 5-6"},
        ("2.1.352", "VERTEX", False): {"opus": "4-5 5-6", "sonnet": "4-5 5-6", "haiku": "4-5"},
        ("2.1.352", "VERTEX", True): {"opus": "5-6", "sonnet": "4-5 5-6"},
        ("2.1.352", "us-east-1", True): {"opus": "5-6", "sonnet": "4-6 5 5-5 5-6"},
        ("2.1.352", "eu-west-1", True): {"opus": "5-6", "sonnet": "4-6 5 5-5 5-6"},
        ("2.1.354", "", False): {"sonnet": "4-5"},
        ("2.1.354", "ANTHROPIC_AWS", False): {"sonnet": "4-5"},
        ("2.1.354", "FOUNDRY", False): {"sonnet": "4-5"},
        ("2.1.354", "VERTEX", False): {"opus": "4-5", "sonnet": "4-5", "haiku": "4-5"},
        ("2.1.354", "VERTEX", True): {"sonnet": "4-5"},
        ("2.1.354", "us-east-1", True): {},
        ("2.1.354", "eu-west-1", True): {"sonnet": "5"},
        ("2.1.352", "ANTHROPIC_GOOGLE_CLOUD", False): {"opus": "5-6", "sonnet": "4-5 5-6"},
        ("2.1.354", "ANTHROPIC_GOOGLE_CLOUD", False): {"sonnet": "4-5"},
        ("2.1.352", "MANTLE", True): {"opus": "4-5 4-6 5-6", "sonnet": "4 4-5 4-6 5-6"},
        ("2.1.354", "MANTLE", True): {"opus": "4-5 4-6", "sonnet": "4 4-5 4-6"},
        **{(v, r, False): {f: " ".join(LISTED[f]) for f in LISTED} for v in ("2.1.352", "2.1.354")
           for r in ("us-east-1", "eu-west-1", "MANTLE")},
    }

    def entry(self, provider: str, own: bool, model: str) -> str:
        date = self.DATED.get(model, "")
        if own and "-" in provider:
            return f"{provider[:2]}.anthropic.claude-{model}" + (f"-{date}-v1:0" if date else "")
        if own and provider == "MANTLE":
            return f"anthropic.claude-{model}"
        return f"claude-{model}" + (f"@{date}" if own and date else "")

    def test_under_a_cap_the_alias_goes_out_only_where_it_does_not_run_the_conversations_model(self):
        for (version, provider, own), blocked in self.BLOCKED.items():
            region = "-" in provider
            env = {**BEDROCK, "AWS_REGION": provider} if region else {f"CLAUDE_CODE_USE_{provider}": "1"} if provider else {}
            parent = f"{provider[:2]}.anthropic.{FABLE}" if region else f"anthropic.{FABLE}" if provider == "MANTLE" else FABLE
            for family, listed in LISTED.items():
                for ran in listed:
                    layers = {"policy": {"availableModels": [parent, FABLE, self.entry(provider, own, f"{family}-{ran}")]}}
                    with self.subTest(version=version, provider=provider, own=own, listed=f"{family}-{ran}"), \
                            self.on(version, {**env, "CLAUDE_PLUGIN_OPTION_MAX_TIER": family}):
                        out = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": parent, "settings": layers,
                                             "tool_input": {"prompt": "x", "description": "x", "model": family}}) or {}
                        sent = "" if "deny" in out else out.get("model", family)
                        if ran in blocked.get(family, "").split():
                            self.assertNotEqual(sent, family)
                            self.assertIn(f"claude-{family}-5-5" if sent else "", sent)
                        else:
                            self.assertIn(family, sent)

    def test_a_cap_past_a_blocked_sonnet_moves_the_call_to_haiku(self):
        # With no plugin each `sonnet` call runs the conversation's Opus, past the cap.
        for env, version, *allow in (({}, "2.1.354", "opus", "claude-sonnet-4-5", "haiku"),
                                     *((e, v, "opus", "us.anthropic.claude-sonnet-5-5", "haiku") for e in ({}, FOUNDRY)
                                       for v in ("2.1.352", "2.1.354")),
                                     ({}, "2.1.352", "claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-4-5"),
                                     (AWS, "2.1.352", "opus", "claude-sonnet-4-5", "haiku"),
                                     (US, "2.1.354", "opus", "claude-sonnet-4-5", "haiku")):
            layers = {"user": {"availableModels": allow}}
            for named in ("opus", "sonnet", None):
                with self.subTest(env=env, version=version, named=named), \
                        self.on(version, {**env, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                    self.assertIn(self.sent(named, parent=OPUS, layers=layers), ("haiku", HAIKU))

    def test_a_cap_reads_a_session_no_table_places_by_the_session_family_option(self):
        arn = "arn:aws:bedrock:us-east-1:111122223333:application-inference-profile/abc"
        layers = {"user": {"availableModels": [arn, OPUS, SONNET, "haiku"]}}
        opus = {name: "opus" for name in ("CLAUDE_PLUGIN_OPTION_MAX_TIER", "CLAUDE_PLUGIN_OPTION_SESSION_FAMILY")}
        for floor in ({}, {"CLAUDE_PLUGIN_OPTION_MIN_TIER": "opus"}):
            with self.subTest(floor=floor), self.on("2.1.354", {**US, **opus, **floor}):
                self.assertEqual(self.sent("opus", parent=arn, layers=layers), "opus")
                self.assertNotIn("deny", modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": arn, "settings": layers,
                                                        "tool_input": {"prompt": "x", "description": "x", "model": "opus"}}) or {})
        # Inside a subagent the option says nothing of the model the call comes from.
        with self.on("2.1.354", {**US, **opus}):
            self.assertNotEqual(self.sent("opus", parent=arn, layers=layers, parent_agent_id="a1"), "opus")

    def test_the_family_the_mod_finds_for_the_conversations_model_places_it(self):
        # The mod reads the shell's ANTHROPIC_DEFAULT_*_MODEL, which no settings file here holds.
        arn = "arn:aws:bedrock:us-east-1:111122223333:application-inference-profile/{}".format
        for env, names in ((US, [arn(n) for n in ("aaa", "bbb", "ccc")]), (FOUNDRY, ["team-low", "team-mid", "team-big"]), (VERTEX, ["low", "mid", "big"])):
            pins = dict(zip((f"ANTHROPIC_DEFAULT_{n}_MODEL" for n in ("HAIKU", "SONNET", "OPUS")), names))
            layers = {"policy": {}, "user": {"availableModels": ["haiku", "sonnet", "opus"]}}
            for parent, family in ((names[1], "sonnet"), (names[2], "opus")):
                with self.subTest(env=env, family=family), self.on("2.1.355", {**env, **pins, "CLAUDE_PLUGIN_OPTION_MAX_TIER": family}):
                    said = lambda named, **sent: modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": parent, "settings": layers,
                                                                "tool_input": {"prompt": "x", "description": "Review x", "model": named}, **sent})
                    self.assertEqual(said(family, session_family=family)["model"], family)
                    self.assertEqual(said("haiku", session_family=family)["model"], "haiku")
                    self.assertEqual(said("fable", session_family=family)["model"], family)
                    for junk in ("banana", ["opus"], None):
                        self.assertIn("deny", said(family, session_family=junk))
        with self.on("2.1.355", US):  # it places that model alone, and a session on Sonnet bounds its calls
            self.assertEqual(self.sent("opus", parent=arn("bbb"), session_family="sonnet"), "sonnet")

    def test_with_no_cap_a_blocked_alias_goes_out_and_runs_the_conversations_model_as_without_the_plugin(self):
        allow = {"user": {"availableModels": ["claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-4-5"]}}
        for env in ({}, AWS, VERTEX, FOUNDRY):
            with self.subTest(env=env), self.on("2.1.352", env):
                self.assertEqual([self.sent(n, parent=SONNET, layers=allow) for n in ("opus", "sonnet")], ["sonnet", "sonnet"])
                self.assertIn(self.sent(None, parent=SONNET, layers=allow), (None, "sonnet"))

    def test_a_bedrock_entry_under_another_region_prefix_does_not_open_the_alias(self):
        parent, haiku = f"us.anthropic.{OPUS}", "us.anthropic.claude-haiku-4-5-20251001-v1:0"
        layers = {"user": {"availableModels": [parent, f"eu.anthropic.{SONNET}", haiku]}}
        for version in ("2.1.352", "2.1.354"):
            with self.subTest(version=version), self.on(version, {**US, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                self.assertEqual(self.sent("sonnet", parent=parent, layers=layers), "haiku")

    def test_a_pin_the_list_blocks_moves_to_the_listed_newest_version(self):
        layers = {"user": {"availableModels": ["opus", "claude-sonnet-5-6", "haiku"]}}
        for version, want in (("2.1.354", "sonnet"), ("2.1.352", "haiku")):  # 2.1.352 runs Opus, past the cap
            with self.subTest(version=version), self.on(version, {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-5",
                                                                  "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                self.assertEqual(self.sent("sonnet", parent=OPUS, layers=layers), want)

    def test_a_deny_list_alone_moves_the_alias_too(self):
        def policy(*deny: str) -> dict:
            return {"policy": {"deniedModels": list(deny)}}

        with self.on("2.1.352"):
            self.assertIn(self.sent(None, parent=OPUS, layers=policy(SONNET)), (None, "opus"))  # `sonnet` runs Sonnet 5
            with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                self.assertEqual(self.sent("sonnet", parent=OPUS, layers=policy(SONNET)), "sonnet")
                self.assertEqual(self.sent("sonnet", parent=OPUS, layers=policy(SONNET, "claude-sonnet-4-6")), "sonnet")
                self.assertEqual(self.sent("sonnet", parent=OPUS, layers=policy("claude-sonnet-5", "claude-sonnet-4-6")), "haiku")

    def capped(self, tier: str = "sonnet"):
        return mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": tier})

    def test_a_denied_sonnet_4_5_does_not_lift_the_cap_where_the_alias_would_run_it(self):
        for env, prefix in ((EU, "eu"), (AP, "apac")):
            for entry in ("claude-sonnet-4-5", f"{prefix}.anthropic.claude-sonnet-4-5-20250929-v1:0"):
                where = {"parent": f"{prefix}.anthropic.{OPUS}", "layers": {"policy": {"deniedModels": [entry]}}}
                with self.subTest(env=env, entry=entry), self.on("2.1.354", env), self.capped():
                    self.assertEqual([self.sent(n, **where) for n in ("sonnet", None)], [SONNET, SONNET])

    def test_a_pin_on_the_newest_version_keeps_its_family_open_where_the_older_ones_are_denied(self):
        denied = {"policy": {"deniedModels": ["claude-sonnet-4-5", "claude-sonnet-4-6", "claude-haiku-4-5"]}}
        for env, form in ((US, "{}"), (US, "us.anthropic.{}"), (VERTEX, "{}"), (FOUNDRY, "{}"), (GOOGLE, "{}"),
                          (MANTLE, "anthropic.{}")):
            pins = {"ANTHROPIC_DEFAULT_SONNET_MODEL": form.format(SONNET), "ANTHROPIC_DEFAULT_HAIKU_MODEL": form.format(HAIKU)}
            for version, tier in itertools.product(("2.1.352", "2.1.354"), ("", "sonnet")):
                where = {"parent": form.format(OPUS), "layers": denied}
                with self.subTest(env=env, form=form, version=version, tier=tier), self.on(version, {**env, **pins}), self.capped(tier):
                    self.assertEqual([self.sent(n, **where) for n in ("sonnet", "haiku", None)], ["sonnet", "haiku", "sonnet"])

    def test_a_pin_the_deny_list_blocks_does_not_lift_the_cap(self):
        for env, form in ((US, "{}"), (US, "us.anthropic.{}"), (VERTEX, "{}"), (FOUNDRY, "{}")):
            pin = {"ANTHROPIC_DEFAULT_SONNET_MODEL": form.format("claude-sonnet-4-6")}
            where = {"parent": form.format(OPUS), "layers": {"policy": {"deniedModels": ["claude-sonnet-4-6"]}}}
            for version in ("2.1.352", "2.1.354"):
                with self.subTest(env=env, form=form, version=version), self.on(version, {**env, **pin}), self.capped():
                    for named in ("sonnet", "opus", None):
                        self.assertIn(self.sent(named, **where), ("haiku", HAIKU))

    def test_a_session_on_opus_5_6_in_the_providers_own_form_keeps_opus_open_where_5_5_is_denied(self):
        for env, prefix in ((US, "us."), (EU, "eu."), (MANTLE, "")):
            for version in ("2.1.352", "2.1.354"):
                where = {"parent": f"{prefix}anthropic.claude-opus-5-6", "session_id": f"s{next(IDS)}",
                         "layers": {"policy": {"deniedModels": [OPUS]}}}
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.sent("opus", **where), "opus")
                    if env is MANTLE:
                        self.assertIn(self.sent(None, **where), (None, "opus"))

    def test_a_deny_entry_with_the_1m_suffix_blocks_the_plain_model(self):
        later = "claude-sonnet-5-6[1m]"
        with self.on("2.1.352"):  # `sonnet` runs Sonnet 5 there
            self.assertIn(self.sent(None, parent=OPUS, layers={"policy": {"deniedModels": [f"{SONNET}[1m]"]}}), (None, "opus"))
        with self.on("2.1.354", US), self.capped():
            where = {"parent": f"us.anthropic.{OPUS}", "layers": {"policy": {"deniedModels": [f"{SONNET}[1m]", later]}}}
            self.assertNotEqual(self.sent("sonnet", **where), "opus")
            self.assertEqual(self.sent("sonnet", **where), "sonnet")
        with self.on("2.1.354"), self.capped():
            self.assertEqual(self.sent("sonnet", parent=OPUS, layers={"policy": {"deniedModels": ["sonnet[1m]"]}}), "haiku")

    def test_a_dated_entry_of_a_major_version_names_that_version_only(self):
        for env, form in (({}, "{}-20250514"), (US, "us.anthropic.{}-20250514-v1:0"), (VERTEX, "{}@20250514")):
            layers = {"user": {"availableModels": ["opus", form.format("claude-sonnet-4"), "haiku"]}}
            parent = form.split("{")[0] + OPUS
            for version in ("2.1.352", "2.1.354"):
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.sent("sonnet", parent=parent, layers=layers), "sonnet")  # it runs the parent's Opus
                    with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                        for named in ("opus", "sonnet", None):
                            self.assertIn(self.sent(named, parent=parent, layers=layers), ("haiku", HAIKU))

    def test_a_major_version_in_bedrocks_own_form_lets_the_newest_id_under_it_go_out(self):
        entry = "us.anthropic.claude-sonnet-5"
        layers = {"user": {"availableModels": ["us.anthropic.claude-opus-5", entry, "us.anthropic.claude-haiku-4-5-20251001-v1:0"]}}
        for cap in ("", "sonnet"):
            with self.subTest(cap=cap), self.on("2.1.352", {**US, "CLAUDE_PLUGIN_OPTION_MAX_TIER": cap}):
                self.assertEqual(self.sent(None, parent=f"us.anthropic.{OPUS}", layers=layers), f"{entry}-5")
        exact = {"policy": {**layers["user"], "availableModelsMatch": "exact"}}
        with self.on("2.1.352", US):
            self.assertNotEqual(self.sent(None, parent=f"us.anthropic.{OPUS}", layers=exact), f"{entry}-5")

    def test_with_the_version_unknown_a_list_of_only_5_6_ids_refuses_nothing(self):
        layers = {"user": {"availableModels": ["claude-opus-5-6", "claude-sonnet-5-6"]}}
        native = "/Users/x/.local/share/claude/versions/2.1.354"
        for env in ({}, VERTEX, FOUNDRY):
            for path in (native, ""):  # an npm install names no version
                for named in ("opus", "sonnet", None):
                    with self.subTest(env=env, path=path, named=named), mock.patch.object(launch, "_executable", return_value=path), \
                            self.on(None, {**env, "AI_AGENT": "other-tool", "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                        self.assertEqual(self.sent(named, parent="claude-opus-5-6", layers=layers), "sonnet")
                        self.assertFalse(settings.Snapshot({"session_id": "s1", "settings": layers}).held_out)

    def test_with_the_version_unknown_a_list_that_blocks_the_later_model_still_holds_the_cap(self):
        layers = {"user": {"availableModels": ["opus", "claude-sonnet-4-5", "haiku"]}}
        with self.on(None, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
            self.assertEqual(self.sent("sonnet", parent=OPUS, layers=layers), "haiku")

    def test_under_a_list_the_version_is_read_from_a_native_installs_path_on_any_provider(self):
        layers = {"user": {"availableModels": ["opus", "claude-sonnet-5-6", "haiku"]}}
        for version, want in (("2.1.352", HAIKU), ("2.1.354", "sonnet")):
            path = f"/Users/x/.local/share/claude/versions/{version}"
            with self.subTest(version=version), mock.patch.object(launch, "_executable", return_value=path), \
                    self.on(None, {**VERTEX, "AI_AGENT": "other-tool", "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                self.assertEqual(self.sent("sonnet", parent=OPUS, layers=layers), want)

    def test_with_the_version_unknown_a_european_list_settles_nothing(self):
        own = "eu.anthropic.claude-{}".format
        layers = {"user": {"availableModels": [own("opus-5-6"), own("sonnet-5-5"), own("sonnet-5-6")]}}
        with self.on(None, EU):
            self.assertEqual(self.sent(None, parent=own("opus-5-6"), layers=layers, agent="model-router:implementer"), own("sonnet-5-5"))

    def test_a_european_list_that_blocks_the_older_sonnet_settles_what_the_alias_runs(self):
        own, parent = "eu.anthropic.claude-{}".format, "eu.anthropic.claude-opus-5-6"
        old, new = [own("sonnet-4-5-20250929-v1:0")], [own("opus-5-6"), own("sonnet-5-6"), own("haiku-4-5-20251001-v1:0")]
        call = {"parent": parent, "agent": "model-router:implementer"}
        both = [own("sonnet-5-5"), *new]
        for allow, want in ((new, (None, "sonnet")), (both, (None, "sonnet")), ([*old, *both], (own("sonnet-5-5"),))):
            with self.subTest(allow=allow), self.on("2.1.354", EU):
                self.assertIn(self.sent(None, layers={"user": {"availableModels": allow}}, **call), want)

    def test_a_snapshot_for_another_parent_judges_the_lists_by_that_parent(self):
        layers = {"user": {"availableModels": ["us.anthropic.claude-opus-5-5", "us.anthropic.claude-sonnet-5-6"]}}
        with self.on("2.1.354", US):
            snap = settings.Snapshot({"session_id": "s1", "settings": layers, "parent_model": f"us.anthropic.{OPUS}"})
            self.assertIn("sonnet", snap.maybe_later)
            self.assertEqual(snap.with_parent(f"eu.anthropic.{OPUS}").maybe_later, {})

    def test_after_a_run_on_the_older_sonnet_a_list_is_judged_from_that_version(self):
        # The list permits 5.6, which the alias asks for, and nothing it moves to from the 4.6 that ran.
        layers = {"user": {"availableModels": ["opus", "claude-sonnet-5-6", "haiku"]}}
        with self.on("2.1.354", {**AWS, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
            self.assertEqual(self.sent("sonnet", parent=OPUS, layers=layers), "sonnet")
            self.ran("claude-sonnet-4-6", parent=OPUS)
            self.assertEqual(self.sent("sonnet", parent=OPUS, layers=layers, session_id="s2"), HAIKU)


class TheRoutersOwnPick(Versions):
    """No call the router picks a model for runs an older model than the call would with no plugin."""

    PINS = {f"ANTHROPIC_DEFAULT_{f.upper()}_MODEL": f"claude-{f}-4-5" for f in ("sonnet", "haiku")}

    def test_it_stays_on_opus_where_a_pin_puts_sonnet_on_an_older_version(self):
        for env, form in (({}, "{}"), (US, "us.anthropic.{}-20250929-v1:0"), (VERTEX, "{}@20250929"), (FOUNDRY, "{}")):
            for version in ("2.1.352", "2.1.354"):
                pin = {"ANTHROPIC_DEFAULT_SONNET_MODEL": form.format("claude-sonnet-4-5")}
                with self.subTest(env=env, version=version), self.on(version, {**env, **pin}):
                    self.assertIn(self.picked(OPUS), (None, "opus"))
                    self.assertEqual(self.sent("sonnet", parent=OPUS), "sonnet")
                    with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                        self.assertEqual(self.picked(OPUS), "sonnet")

    def test_a_pin_on_the_newest_version_or_on_a_name_with_no_version_still_takes_the_call(self):
        arn = "arn:aws:bedrock:us-east-1:111122223333:application-inference-profile/abc"
        for env, pin in (({}, SONNET), ({}, "claude-sonnet-5-6"), (US, f"us.anthropic.{SONNET}"), (US, arn), (FOUNDRY, "prod-mid")):
            with self.subTest(env=env, pin=pin), self.on("2.1.354", {**env, "ANTHROPIC_DEFAULT_SONNET_MODEL": pin}):
                self.assertEqual(self.picked(OPUS), "sonnet")

    def test_it_stays_on_opus_where_a_list_moves_sonnet_to_an_older_version(self):
        for env in ({}, AWS, VERTEX, FOUNDRY, GOOGLE):
            with self.subTest(env=env), self.on("2.1.352", env):
                layers = {"user": {"availableModels": ["opus", "claude-sonnet-4-6", "haiku"]}}
                self.assertIn(self.sent(None, parent=OPUS, layers=layers), (None, "opus"))
                self.assertEqual(self.sent("sonnet", parent=OPUS, layers=layers), "sonnet")

    def test_the_family_of_a_session_on_an_older_version_is_not_passed_over(self):
        with self.on("2.1.354"):  # there `opus` runs the session's own 4.8
            snap = settings.Snapshot({"session_id": "s1", "parent_model": "claude-opus-4-8"})
            self.assertEqual(snap.lagging, frozenset())
        with self.on("2.1.354", {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-5", "CLAUDE_PLUGIN_OPTION_MAX_TIER": "opus"}):
            self.assertIn(self.picked("claude-sonnet-4-5"), (None, "sonnet"))

    def test_a_call_naming_a_family_no_list_entry_opens_does_not_land_on_an_older_haiku(self):
        # With no plugin each runs the conversation's Opus 5.5.
        for env, haiku in (({}, "claude-haiku-4-5"), (VERTEX, "claude-haiku-4-5@20251001"), (AWS, "claude-haiku-4-5")):
            for version in ("2.1.352", "2.1.354"):
                layers = {"user": {"availableModels": [OPUS, haiku]}}
                with self.subTest(env=env, version=version), self.on(version, env):
                    self.assertEqual(self.sent("sonnet", parent=OPUS, layers=layers), "opus")
                    self.assertEqual(self.sent("haiku", parent=OPUS, layers=layers), "haiku")
                    with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                        self.assertEqual(self.sent("sonnet", parent=OPUS, layers=layers), "haiku")
        for env in ({}, AWS, VERTEX, FOUNDRY):  # and the conversation's Fable, where every stand-in is older
            layers = {"user": {"availableModels": [FABLE, "claude-opus-4-8", "claude-haiku-4-5"]}}
            with self.subTest(env=env), self.on("2.1.354", env):
                self.assertEqual(self.sent("sonnet", layers=layers), "fable")
                with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "opus"}):
                    self.assertEqual(self.sent("sonnet", layers=layers), "opus")
        with self.on("2.1.354"):  # Haiku 5.5 is current, so the cheaper family takes the call
            self.assertEqual(self.sent("sonnet", parent=OPUS, layers={"user": {"availableModels": ["opus", "haiku"]}}), "haiku")

    def test_a_haiku_call_raised_to_the_users_floor_stops_at_the_floor(self):
        pin = {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-6"}
        for env, version in ((MANTLE, "2.1.352"), (MANTLE, "2.1.354"), (pin, "2.1.354")):
            for parent in (OPUS, FABLE):
                with self.subTest(env=env, version=version, parent=parent), \
                        self.on(version, {**env, "CLAUDE_PLUGIN_OPTION_MIN_TIER": "sonnet"}):
                    self.assertEqual(self.sent("haiku", parent=parent), "sonnet")

    def test_a_haiku_call_past_a_closed_floor_does_not_land_on_an_older_opus(self):
        old = {"ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-opus-4-8"}
        for env, allow in (({}, [FABLE, "claude-opus-4-8", "claude-haiku-4-5"]), (old, ["fable", "opus", "haiku"])):
            with self.subTest(allow=allow), self.on("2.1.354", {**env, "CLAUDE_PLUGIN_OPTION_MIN_TIER": "sonnet"}):
                self.assertEqual(self.sent("haiku", layers={"user": {"availableModels": allow}}), "fable")

    def test_a_call_naming_a_closed_family_is_not_sent_to_the_session_where_the_subagent_variable_runs_it(self):
        layers = {"user": {"availableModels": [FABLE, "claude-opus-4-8", "claude-haiku-4-5"]}}
        for version in ("2.1.352", "2.1.354", None):
            with self.subTest(version=version), self.on(version, {"CLAUDE_CODE_SUBAGENT_MODEL": "haiku"}):
                self.assertNotEqual(self.sent("sonnet", layers=layers), "fable")

    def test_on_google_cloud_a_blocked_pin_moves_to_the_listed_version(self):
        layers = {"user": {"availableModels": ["opus", "claude-sonnet-4-6", "haiku"]}}
        with self.on("2.1.354", {**GOOGLE, "ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-5"}):
            self.assertIn(self.sent(None, parent=OPUS, layers=layers), (None, "opus"))
            with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                self.assertEqual(self.sent("sonnet", parent=OPUS, layers=layers), "sonnet")

    def test_on_mantle_under_a_list_in_its_own_ids_a_capped_call_runs_and_a_pick_stays_off_an_older_opus(self):
        own, parent = "anthropic.{}".format, f"anthropic.{OPUS}"
        for version in ("2.1.352", "2.1.354"):
            layers = {"user": {"availableModels": [own(OPUS), own("claude-sonnet-5"), own("claude-haiku-4-5")]}}
            with self.on(version, {**MANTLE, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                for named, runs in (("sonnet", "sonnet"), ("haiku", "haiku"), ("opus", "sonnet"), (None, "sonnet")):
                    with self.subTest(version=version, named=named):
                        self.assertEqual(self.sent(named, parent=parent, layers=layers), runs)
            layers = {"user": {"availableModels": [own(FABLE), own("claude-opus-4-8"), own("claude-haiku-4-5")]}}
            with self.subTest(version=version), self.on(version, MANTLE):
                self.assertIn(self.sent(None, parent=own(FABLE), layers=layers, session_id="s2"), (None, "fable"))

    def test_it_stays_on_opus_where_an_exact_list_or_a_deny_list_leaves_sonnet_5(self):
        for env, form in (({}, "{}"), (AWS, "{}"), (GOOGLE, "{}"), (VERTEX, "{}"), (FOUNDRY, "{}"), (MANTLE, "anthropic.{}"),
                          (US, "us.anthropic.{}")):
            parent = form.format(OPUS)
            listed = {"availableModels": [parent, form.format("claude-sonnet-5"), "haiku"], "availableModelsMatch": "exact"}
            denied = {"deniedModels": [form.format(SONNET), form.format("claude-sonnet-5-6"), "haiku"]}
            for policy in (listed, denied):
                with self.subTest(env=env, policy=policy), self.on("2.1.354", env):
                    where = {"parent": parent, "layers": {"policy": policy}, "session_id": f"s{next(IDS)}"}
                    self.assertIn(self.sent(None, **where), (None, "opus"))
                    with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                        if policy is listed:
                            self.assertEqual(self.sent("sonnet", **where), "sonnet")

    def test_it_stays_on_opus_on_mantle_where_sonnet_and_haiku_run_older_versions(self):
        for version in ("2.1.352", "2.1.354", None):  # from 2.1.354 on `sonnet` asks for a 5.6 that Mantle doesn't serve yet
            with self.subTest(version=version), self.on(version, MANTLE):
                self.assertIn(self.picked(OPUS), (None, "opus"))
                self.assertEqual(self.sent("sonnet", parent=OPUS), "sonnet")
                self.assertEqual(settings.Snapshot({"session_id": "s1"}).lagging, frozenset({"haiku", "sonnet"}))

    def test_explore_and_plan_stay_on_the_model_they_would_run_on_where_the_cheaper_families_are_older(self):
        pins = {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-6", "ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-haiku-4-5"}
        listed = {"policy": {"availableModels": [FABLE, OPUS, "claude-sonnet-4-6", "claude-haiku-4-5"]}}
        for env, layers, parent, explore, plan in (
                (MANTLE, {}, f"anthropic.{OPUS}", "opus", "opus"), (pins, {}, OPUS, "opus", "opus"), ({}, listed, OPUS, "opus", "opus"),
                # Claude Code runs Explore on Opus under Fable on the Anthropic API alone.
                (pins, {}, FABLE, "opus", "fable"), ({}, listed, FABLE, "opus", "fable"),
                (MANTLE, {}, f"anthropic.{FABLE}", "fable", "fable")):
            for version in ("2.1.352", "2.1.354"):
                where = {"parent": parent, "layers": layers, "session_id": f"s{next(IDS)}"}
                with self.subTest(env=env, layers=layers, parent=parent, version=version), self.on(version, env):
                    self.assertEqual([self.sent(None, agent=a, **where) for a in ("Explore", "Plan")], [explore, plan])
        with self.on("2.1.352", {**MANTLE, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
            self.assertEqual(self.sent(None, agent="Explore", parent=f"anthropic.{OPUS}"), "sonnet")
        with self.on("2.1.354"):
            self.assertEqual(self.sent(None, agent="Explore", parent=OPUS), "haiku")

    def test_under_a_cap_an_unnamed_call_goes_to_the_strongest_model_inside_it_where_the_cheaper_ones_are_older(self):
        pins = {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-6", "ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-haiku-4-5"}
        for env, parent in ((MANTLE, f"anthropic.{FABLE}"), (pins, FABLE), ({**US, **pins}, f"us.anthropic.{FABLE}")):
            for version in ("2.1.352", "2.1.354"):
                with self.subTest(env=env, version=version), self.on(version, {**env, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "opus"}):
                    where = {"parent": parent, "session_id": f"s{next(IDS)}"}
                    self.assertEqual([self.sent(None, agent=a, **where) for a in ("Explore", "Plan", "general-purpose")], ["opus"] * 3)
                    self.assertEqual(self.sent("sonnet", agent="Plan", **where), "sonnet")
            with self.on("2.1.354", {**env, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                self.assertEqual(self.sent(None, agent="Plan", parent=parent, session_id=f"s{next(IDS)}"), "sonnet")

    def test_explore_stays_on_fable_where_a_list_closes_opus_and_the_cheaper_ones_are_older(self):
        listed = {"policy": {"availableModels": [FABLE, "claude-sonnet-4-6", "claude-haiku-4-5"]}}
        for version in ("2.1.352", "2.1.354"):
            where = {"parent": FABLE, "layers": listed, "session_id": f"s{next(IDS)}"}
            with self.subTest(version=version), self.on(version):
                self.assertEqual([self.sent(None, agent=a, **where) for a in ("Explore", "Plan")], ["fable", "fable"])

    def test_a_rule_naming_the_family_of_an_agent_files_own_id_doesnt_put_it_on_an_older_alias(self):
        self.agent("pinned", SONNET, folder=self.home / "agents")
        self.agent("plain", "sonnet", folder=self.home / "agents")
        self.override({"agents": {"pinned": {"model": "sonnet"}, "plain": {"model": "sonnet"}}}, user=True)
        where = {"parent": f"eu.anthropic.{OPUS}"}
        for cap in ("", "sonnet"):
            with self.subTest(cap=cap), self.on("2.1.354", {**EU, "CLAUDE_PLUGIN_OPTION_MAX_TIER": cap}):
                self.assertEqual(self.sent(None, agent="pinned", **where), SONNET)
        self.agent("bare", None, folder=self.home / "agents")
        self.override({"agents": {n: {"model": "sonnet"} for n in ("pinned", "plain", "bare")}}, user=True)
        with self.on("2.1.354", {**EU, "CLAUDE_CODE_SUBAGENT_MODEL": SONNET}):
            self.assertEqual(self.sent(None, agent="bare", **where), SONNET)
        with self.on("2.1.354", EU):  # the alias may run Sonnet 5.6, as it would without the rule
            self.assertIn(self.sent(None, agent="plain", **where), (None, "sonnet"))

    def test_a_claude_apps_gateway_keeps_unnamed_calls_off_the_older_versions_it_serves(self):
        # Its haiku is Haiku 4.5 and the gateway sets the other two (docs/en/model-config.md, Model aliases).
        (self.home / "settings.json").write_text(json.dumps({"forceLoginMethod": "gateway"}), encoding="utf-8")
        both = lambda: [self.sent(None, agent=a, parent=OPUS, layers=layers) for a in ("Explore", "general-purpose")]  # noqa: E731
        for version, layers in itertools.product(("2.1.352", "2.1.354"), ({}, {"user": {}})):
            with self.subTest(version=version, layers=layers), self.on(version):
                health.forget()
                self.assertEqual(both(), ["sonnet", "sonnet"])
                self.ran("claude-sonnet-4-6", parent=OPUS, settings=layers)
                self.assertEqual(both(), ["opus", "opus"])
                self.assertEqual(self.sent("sonnet", parent=OPUS, layers=layers), "sonnet")
                self.ran(SONNET, parent=OPUS, settings=layers)
                self.assertEqual(both(), ["sonnet", "sonnet"])

    def test_explore_through_the_agent_call_fallback_stays_on_opus_where_the_cheaper_aliases_are_older(self):
        call = {**self.call("Explore", "x"), "hook_event_name": "PreToolUse", "tool_name": "Agent", "model": f"us.anthropic.{OPUS}"}
        self.session_on(OPUS)
        with self.on("2.1.352", US):
            out = fallback.route(call, settings.Snapshot(call, sends_ids=False)) or {}
            self.assertEqual(out.get("hookSpecificOutput", {}).get("updatedInput", {}).get("model", "opus"), "opus")

    def test_a_nested_call_through_the_agent_call_fallback_stays_on_its_parents_opus(self):
        for env, version in ((US, "2.1.352"), (EU, "2.1.354"), (AWS, "2.1.352")):
            call = {**self.call("general-purpose", "x"), "hook_event_name": "PreToolUse", "tool_name": "Agent", "agent_id": "a1",
                    "model": f"us.anthropic.{OPUS}"}
            self.session_on(OPUS)
            with self.subTest(env=env, version=version), self.on(version, env):
                out = fallback.route(call, settings.Snapshot(call, sends_ids=False))
                self.assertEqual((out or {}).get("hookSpecificOutput", {}).get("updatedInput", {}).get("model", "opus"), "opus")


class OverridesAndTheNewestId(Versions):
    """modelOverrides maps one model ID to the user's own: it keeps the newest ID back only in a family it maps."""

    ARN = "arn:aws:bedrock:us-east-1:111122223333:application-inference-profile/{}"

    def test_an_override_of_another_family_or_of_the_id_itself_lets_it_go_out(self):
        for overrides in ({OPUS: self.ARN.format("opus")}, {SONNET: self.ARN.format("sonnet")},
                          {"claude-sonnet-4-5-20250929": self.ARN.format("old"), SONNET: self.ARN.format("sonnet")}):
            for cap in ("", "sonnet"):
                with self.subTest(overrides=overrides, cap=cap), self.on("2.1.352", {**US, "CLAUDE_PLUGIN_OPTION_MAX_TIER": cap}):
                    self.assertEqual(self.sent(None, parent=OPUS, layers={"user": {"modelOverrides": overrides}}), SONNET)

    def test_an_override_that_puts_the_newest_version_on_an_older_one_keeps_the_pick_on_opus(self):
        layers = {"user": {"modelOverrides": {SONNET: "claude-sonnet-4-6", "claude-sonnet-5-6": "claude-sonnet-4-6"}}}
        for version in ("2.1.352", "2.1.354"):
            with self.subTest(version=version), self.on(version, VERTEX):
                self.assertIn(self.sent(None, parent=OPUS, layers=layers), (None, "opus"))
                self.assertEqual(self.sent("sonnet", parent=OPUS, layers=layers), "sonnet")

    def test_overrides_whose_map_was_not_sent_keep_the_newest_id_back(self):
        with self.on("2.1.352", US):
            self.assertEqual(self.sent("sonnet", parent=OPUS, layers={"user": {"modelOverrides": True}}), "sonnet")

    def test_an_override_of_only_what_the_alias_runs_keeps_the_users_model(self):
        for overrides in ({"claude-sonnet-4-5-20250929": self.ARN.format("old")}, {SONNET: "us.anthropic.claude-sonnet-4-5-20250929-v1:0"}):
            layers = {"user": {"modelOverrides": overrides}}
            with self.subTest(overrides=overrides), self.on("2.1.352", US):
                self.assertEqual(self.sent("sonnet", parent=OPUS, layers=layers), "sonnet")
                self.assertIn(self.sent(None, parent=OPUS, layers=layers), (None, "opus"))


class WhereAHostManagesTheProvider(Versions):
    """An app that starts Claude Code can choose the provider. Hooks then see its switch and none a settings file sets, and
    live requests ran what that provider's aliases run without the app."""

    OLDER = "claude-sonnet-4-6"

    def test_an_unnamed_call_never_lands_on_an_older_sonnet(self):
        moved = {"modelOverrides": {SONNET: self.OLDER, "claude-sonnet-5-6": self.OLDER}}
        for n, (version, env, held, picked) in enumerate((
                ("2.1.352", US, {}, SONNET), ("2.1.354", US, {}, "sonnet"), ("2.1.354", EU, {}, SONNET), ("2.1.352", AWS, {}, SONNET),
                ("2.1.352", {}, {}, "sonnet"), ("2.1.354", {}, {}, "sonnet"), ("2.1.352", FOUNDRY, {}, "sonnet"),
                *((v, e, h, "opus") for v in ("2.1.352", "2.1.354") for e, h in (
                    ({}, {"availableModels": [OPUS, self.OLDER, "haiku"]}), ({"ANTHROPIC_DEFAULT_SONNET_MODEL": self.OLDER}, {}),
                    (US, {"availableModels": [f"us.anthropic.{OPUS}", f"us.anthropic.{self.OLDER}", "haiku"]}), ({}, moved))))):
            parent = f"us.anthropic.{OPUS}" if env is US else f"eu.anthropic.{OPUS}" if env is EU else OPUS
            with self.subTest(version=version, env=env, held=held), self.on(version, {**env, **HOST}):
                self.assertEqual(self.sent(None, parent=parent, layers={"user": held}, session_id=f"s{n}") or "opus", picked)

    def test_a_cap_holds_under_a_list_that_leaves_sonnet_on_the_conversations_model(self):
        call = {"session_id": "s1", "cwd": str(self.project), "parent_model": OPUS,
                "settings": {"user": {"availableModels": [OPUS, "claude-sonnet-4-5"]}}}
        for named in ({}, {"model": "sonnet"}, {"model": "opus"}):  # with no plugin each runs Opus
            with self.subTest(named=named), self.on("2.1.354", {**HOST, "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet"}):
                self.assertIn("deny", modpath.spawn({**call, "tool_input": {"prompt": "x", "description": "x", **named}}) or {})


class ReadingTheVersion(Versions):
    def test_it_is_read_from_the_variable_claude_code_gives_its_processes(self):
        for value, want in (("claude-code_2-1-354_harness", (2, 1, 354)), ("claude-code_2-1-354_agent", (2, 1, 354)),
                            ("claude-code_2-1-354", (2, 1, 354)), ("claude-code_10-0-1_x", (10, 0, 1)), ("claude-code", ()),
                            ("claude-code_2-1", ()), ("other claude-code_2-1-354", ()), ("", ())):
            with self.subTest(value=value), mock.patch.dict(os.environ, {"AI_AGENT": value}):
                self.assertEqual(launch.claude_code(), want)

    def test_where_another_tool_set_it_a_native_installs_path_names_it(self):
        home = "/Users/x/.local/share/claude/versions"
        with mock.patch.dict(os.environ, {"AI_AGENT": "other-tool", "CLAUDE_PID": "499994242"}):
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
                self.assertEqual(self.routed(**fields), "opus")  # Agent Platform moves `opus` to the 4.8 the list names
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
