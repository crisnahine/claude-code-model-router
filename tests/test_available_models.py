"""availableModels entries and requested models are matched with any [1m] suffix removed (model-config.md, Pin models for third-party deployments)."""
from __future__ import annotations

import os
from unittest import mock

from support import Sandbox, fallback, settings, spawn
from modelrouter import allowlist
from modelrouter import mod as modpath
from modelrouter import config as cfg


class OneMillionSuffix(Sandbox):
    def setUp(self):
        super().setUp()
        self.config = cfg.load()

    def lists(self, provider, **policy):
        return allowlist.from_layers({"policy": policy}, provider)

    def test_where_the_alias_moves_an_entry_with_the_suffix_already_names_its_family(self):
        # These providers never reach lists_permit: the family is all that is matched.
        for provider in (None, "anthropic_aws"):
            for entry in ("opus", "claude-opus-5", "claude-opus-5-5"):
                with self.subTest(provider=provider, entry=entry):
                    self.assertEqual(self.lists(provider, availableModels=[entry + "[1m]"]).permitted(self.config), {"opus"})

    def test_where_the_alias_does_not_move_an_entry_with_the_suffix_permits_what_one_without_it_does(self):
        for provider in ("bedrock", "vertex", "foundry"):
            for entry in ("opus", "claude-opus-5", "claude-opus-5-5"):
                with self.subTest(provider=provider, entry=entry):
                    plain = self.lists(provider, availableModels=[entry]).permitted(self.config)
                    cut = self.lists(provider, availableModels=[entry + "[1m]"]).permitted(self.config)
                    self.assertEqual(cut, plain)
        self.assertEqual(self.lists("bedrock", availableModels=["opus[1m]"]).permitted(self.config), {"opus"})

    def test_a_requested_id_with_the_suffix_matches_an_entry_without_it_and_the_reverse(self):
        for entry, requested in (("claude-opus-5-5", "claude-opus-5-5[1m]"), ("claude-opus-5-5[1m]", "claude-opus-5-5"),
                                 ("opus[1m]", "opus"), ("claude-opus-5[1m]", "claude-opus-5-5[1m]")):
            with self.subTest(entry=entry, requested=requested):
                self.assertTrue(self.lists("bedrock", availableModels=[entry]).lists_permit(self.config, "opus", requested))

    def test_an_exact_list_still_takes_only_the_entrys_own_version_and_its_dated_id(self):
        exact = self.lists("bedrock", availableModels=["claude-opus-4-5[1m]"], availableModelsMatch="exact")
        self.assertTrue(exact.lists_permit(self.config, "opus", "claude-opus-4-5-20251101[1m]"))
        self.assertFalse(exact.lists_permit(self.config, "opus", "claude-opus-4-5-1[1m]"))
        self.assertFalse(self.lists("bedrock", availableModels=["claude-opus-5[1m]"], availableModelsMatch="exact")
                         .lists_permit(self.config, "opus", "claude-opus-5-5"))

    def test_an_entry_for_another_model_still_permits_nothing_with_the_suffix_cut(self):
        self.assertEqual(self.lists("bedrock", availableModels=["sonnet[1m]"]).permitted(self.config), {"sonnet"})
        self.assertFalse(self.lists("bedrock", availableModels=["claude-sonnet-5-5[1m]"]).lists_permit(
            self.config, "opus", "claude-opus-5-5"))

    def test_a_deny_entry_with_the_suffix_closes_what_one_without_it_does(self):
        for provider in (None, "bedrock"):
            for entry in ("opus", "claude-opus-5-5"):
                with self.subTest(provider=provider, entry=entry):
                    self.assertEqual(self.lists(provider, deniedModels=[f"{entry}[1m]"]).permitted(self.config),
                                     self.lists(provider, deniedModels=[entry]).permitted(self.config))
        self.assertNotIn("opus", self.lists(None, deniedModels=["opus[1m]"]).permitted(self.config))

    def test_a_deny_entry_catches_a_request_with_the_suffix_as_well_as_without_it(self):
        for allow, deny, match, requested in (
                (["claude-opus-4-5"], ["claude-opus-4-5-20251101"], "exact", "claude-opus-4-5-20251101[1m]"),
                (["claude-opus-4-5"], ["claude-opus-4-5-20251101"], "exact", "claude-opus-4-5-20251101"),
                (["claude-opus-5-5"], ["claude-opus-5-5"], None, "claude-opus-5-5[1m]"),
                (["claude-opus-5-5"], ["claude-opus-5-5"], None, "claude-opus-5-5"),
                (None, ["claude-opus-5"], None, "claude-opus-5-5[1m]")):
            with self.subTest(allow=allow, deny=deny, match=match, requested=requested):
                lists = self.lists("bedrock", **{k: v for k, v in (("availableModels", allow), ("deniedModels", deny),
                                                                    ("availableModelsMatch", match)) if v})
                self.assertFalse(lists.lists_permit(self.config, "opus", requested))

    def test_a_deny_entry_with_the_suffix_blocks_the_plain_model_too(self):
        lists = self.lists("bedrock", availableModels=["claude-opus-5"], deniedModels=["claude-opus-5-5[1m]"])
        self.assertFalse(lists.lists_permit(self.config, "opus", "claude-opus-5-5[1m]"))
        self.assertFalse(lists.lists_permit(self.config, "opus", "claude-opus-5-5"))
        self.assertTrue(lists.lists_permit(self.config, "opus", "claude-opus-5-6"))


class EffortForTheIdThatRuns(Sandbox):
    """modelSettings is keyed by each model's canonical ID (settings-reference.md, modelSettings), so the entry that
    applies is the one for the ID a call runs as."""

    def setUp(self):
        super().setUp()
        self.config = cfg.load()

    def test_the_entry_for_the_id_that_runs_applies_and_one_for_another_version_does_not(self):
        found = allowlist.from_layers({"user": {"modelSettings": {
            "claude-opus-5": {"maxEffortLevel": "max", "effortLevel": "low"},
            "claude-opus-5-5": {"maxEffortLevel": "medium", "effortLevel": "high"}}}})
        self.assertEqual((found.effort_cap(self.config, "opus", "claude-opus-5-5"),
                          found.saved_effort(self.config, "opus", "claude-opus-5-5")), ("medium", "high"))
        self.assertEqual((found.effort_cap(self.config, "opus", "claude-opus-5"),
                          found.saved_effort(self.config, "opus", "claude-opus-5")), (None, "low"))
        # A dated, [1m] or provider ID is the same model as its canonical one.
        for model_id in ("claude-opus-5-5-20261101", "claude-opus-5-5[1m]", "us.anthropic.claude-opus-5-5-v1:0"):
            self.assertEqual(found.effort_cap(self.config, "opus", model_id), "medium", model_id)
        # With no ID known, every entry of the family counts, at the highest of them.
        self.assertEqual(found.effort_cap(self.config, "opus"), None)

    def test_with_no_id_known_every_versioned_entry_counts_at_the_highest_of_them(self):
        found = allowlist.from_layers({"user": {"modelSettings": {
            "claude-opus-5": {"maxEffortLevel": "high"}, "claude-opus-5-5": {"maxEffortLevel": "medium"}}}})
        self.assertEqual(found.effort_cap(self.config, "opus"), "high")

    def test_a_key_with_no_version_applies_to_every_version_of_its_family(self):
        found = allowlist.from_layers({"user": {"modelSettings": {"opus": {"maxEffortLevel": "low"}}}})
        self.assertEqual(found.effort_cap(self.config, "opus", "claude-opus-5"), "low")

    def test_a_spawn_caps_the_id_its_path_sends(self):
        layers = {"user": {"modelSettings": {"claude-sonnet-4-5": {"maxEffortLevel": "low"},
                                             "claude-sonnet-5-5": {"maxEffortLevel": "high"}}}}
        call = {"session_id": "s1", "settings": layers, "tool_input": {"subagent_type": "general-purpose", "prompt": "x"}}
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_USE_BEDROCK": "1"}):  # where the sonnet alias runs Sonnet 4.5
            mod = settings.Snapshot(call)
            fallback = settings.Snapshot(call, sends_ids=False)
            self.assertEqual(spawn.facts(call, mod).effort_caps["sonnet"], "high")  # the mod sends the newest ID
            self.assertEqual(spawn.facts(call, fallback).effort_caps["sonnet"], "low")
        self.assertEqual(spawn.facts(call, settings.Snapshot(call)).effort_caps["sonnet"], "high")

    def test_a_user_files_top_level_level_counts_only_before_the_current_models(self):
        # settings-reference.md, effortLevel: the user file's key is ignored for Opus 5.5, Sonnet 5.5, Haiku 5.5, Fable 5.2 and newer.
        user = allowlist.from_layers({"user": {"effortLevel": "high"}})
        for name, model_id, want in (("opus", "claude-opus-5", "high"), ("opus", "claude-opus-5-5", None),
                                     ("sonnet", "claude-sonnet-5", "high"), ("sonnet", "claude-sonnet-5-5", None),
                                     ("haiku", "claude-haiku-4-5-20251001", "high"), ("haiku", "claude-haiku-5-5", None),
                                     ("fable", "claude-fable-5-1", "high"), ("fable", "claude-fable-5-2", None),
                                     ("opus", None, None)):
            self.assertEqual(user.saved_effort(self.config, name, model_id), want, model_id)
        self.assertEqual(allowlist.from_layers({"project": {"effortLevel": "high"}}).saved_effort(
            self.config, "opus", "claude-opus-5-5"), "high")

    def test_a_claude_3_id_names_its_version_before_the_family_and_reads_as_an_earlier_model(self):
        for model_id, family, want in (("claude-3-5-haiku-20241022", "haiku", (3, 5)), ("claude-3-opus-20240229", "opus", (3,)),
                                       ("anthropic.claude-3-7-sonnet-20250219-v1:0", "sonnet", (3, 7))):
            self.assertEqual(cfg.version(model_id, family), want, model_id)
            self.assertFalse(cfg.current(model_id, family), model_id)
        user = allowlist.from_layers({"user": {"effortLevel": "high",
                                               "modelSettings": {"claude-3-5-haiku-20241022": {"maxEffortLevel": "low"}}}})
        self.assertEqual(user.saved_effort(self.config, "haiku", "claude-3-5-haiku-20241022"), "high")
        self.assertIsNone(user.effort_cap(self.config, "haiku", "claude-haiku-5-5"))  # that entry is another model's


class AnAliasRunsItsParentsVersion(Sandbox):
    """A subagent naming a family alias runs on its parent's own model where the parent is of that family
    (sub-agents.md, "Which version a model alias selects"). Probe r12 on 2.1.352: on Vertex, with availableModels naming
    claude-opus-5-6 and not opus, an opus call from an Opus 5.6 session ran on claude-opus-5-6."""

    PROVIDERS = {"vertex": "CLAUDE_CODE_USE_VERTEX", "foundry": "CLAUDE_CODE_USE_FOUNDRY",
                 "bedrock": "CLAUDE_CODE_USE_BEDROCK", "anthropic_google_cloud": "CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD"}

    def setUp(self):
        super().setUp()
        os.environ["AI_AGENT"] = "claude-code_2-1-352_harness"

    def spawned(self, parent: str, named: str = "opus", **policy) -> tuple[str, str]:
        out = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": parent,
                             "tool_input": {"prompt": "x", "description": "Review x", "model": named},
                             "settings": {"policy": policy}}) or {}
        return out.get("model", named), out.get("reason", "")

    def on(self, provider: str):
        return mock.patch.dict(os.environ, {self.PROVIDERS[provider]: "1"})

    def test_a_list_naming_the_parents_full_id_keeps_its_family_open(self):
        for provider in self.PROVIDERS:
            with self.subTest(provider=provider), self.on(provider):
                model, reason = self.spawned("claude-opus-5-6", availableModels=["claude-opus-5-6", "sonnet", "haiku"])
                self.assertIn(model, ("opus", "claude-opus-5-6"))
                self.assertNotIn("don't allow opus", reason)

    def test_under_a_parent_of_another_family_a_blocked_alias_goes_out_only_inside_the_cap(self):
        with self.on("vertex"):  # Claude Code runs it on the parent's Fable
            allow = ["claude-opus-5-6", "sonnet", "haiku"]
            self.assertEqual(self.spawned("claude-fable-5-2", availableModels=allow)[0], "opus")
            with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "opus"}):
                model, reason = self.spawned("claude-fable-5-2", availableModels=allow)
        self.assertEqual(model, "sonnet")
        self.assertIn("don't allow opus", reason)

    def test_a_deny_entry_with_the_parents_full_id_closes_its_family(self):
        for provider in self.PROVIDERS:
            with self.subTest(provider=provider), self.on(provider):
                model, reason = self.spawned("claude-opus-5-6", deniedModels=["claude-opus-5-6"])
                self.assertNotIn(model, ("opus", "claude-opus-5-6"))
                self.assertIn("don't allow opus", reason)

    def test_an_alias_list_keeps_the_family_open(self):
        with self.on("vertex"):
            model, _ = self.spawned("claude-opus-5-6", availableModels=["opus", "sonnet", "haiku"])
        self.assertIn(model, ("opus", "claude-opus-5-6"))

    def test_a_list_naming_only_an_older_id_keeps_the_family_open_for_a_newer_parent(self):
        with self.on("vertex"):
            for parent in ("claude-opus-5-6", "claude-opus-5-5"):
                model, _ = self.spawned(parent, availableModels=["claude-opus-5-5", "sonnet", "haiku"])
                self.assertIn(model, ("opus", "claude-opus-5-5"))

    def test_the_cap_and_the_floor_still_hold(self):
        allow = ["claude-opus-5-6", "sonnet", "haiku"]
        with self.on("vertex"):
            os.environ["CLAUDE_PLUGIN_OPTION_MAX_TIER"] = "sonnet"
            self.assertEqual(self.spawned("claude-opus-5-6", availableModels=allow)[0], "sonnet")
            del os.environ["CLAUDE_PLUGIN_OPTION_MAX_TIER"]
            os.environ["CLAUDE_PLUGIN_OPTION_MIN_TIER"] = "opus"
            self.assertIn(self.spawned("claude-opus-5-6", "haiku", availableModels=allow)[0], ("opus", "claude-opus-5-6"))
            del os.environ["CLAUDE_PLUGIN_OPTION_MIN_TIER"]

    def test_a_parent_on_a_full_id_takes_its_family_out_of_the_lagging_ones(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_USE_BEDROCK": "1"}):
            call = {"session_id": "s1", "tool_input": {"prompt": "x"}}
            self.assertIn("sonnet", settings.Snapshot({**call, "parent_model": "claude-opus-5-5"}, sends_ids=False).lagging)
            self.assertNotIn("sonnet", settings.Snapshot({**call, "parent_model": "us.anthropic.claude-sonnet-5-5"},
                                                         sends_ids=False).lagging)
            # A parent on an older version runs the older model too, so the family still lags.
            self.assertIn("sonnet", settings.Snapshot({**call, "parent_model": "us.anthropic.claude-sonnet-4-5-20250929-v1:0"},
                                                      sends_ids=False).lagging)

    def test_an_effort_cap_keyed_by_the_parents_id_holds_an_alias_call(self):
        layers = {"user": {"modelSettings": {"claude-opus-5-6": {"maxEffortLevel": "medium"}}}}
        call = {"session_id": "s1", "settings": layers, "parent_model": "claude-opus-5-6",
                "tool_input": {"subagent_type": "general-purpose", "prompt": "x"}}
        self.assertEqual(spawn.facts(call, settings.Snapshot(call)).effort_caps.get("opus"), "medium")
        other = {**call, "parent_model": "claude-sonnet-5-5"}
        self.assertIsNone(spawn.facts(other, settings.Snapshot(other)).effort_caps.get("opus"))

    def test_a_parent_named_in_a_providers_own_form_or_other_case_is_read_as_before(self):
        with self.on("bedrock"):
            allow = ["claude-opus-5-5", "sonnet", "haiku"]
            self.assertIn(self.spawned("us.anthropic.claude-opus-5-5", availableModels=allow)[0],
                          ("opus", "claude-opus-5-5"))
        with self.on("vertex"):
            allow = ["claude-opus-5-6", "sonnet", "haiku"]
            self.assertIn(self.spawned("Claude-Opus-5-6", availableModels=allow)[0], ("opus", "claude-opus-5-6"))

    def test_a_nested_call_with_no_parent_model_does_not_take_the_sessions(self):
        call = {"session_id": "s1", "parent_agent_id": "a1", "tool_input": {"prompt": "x"}}
        with mock.patch.object(settings.Snapshot, "session_model", "claude-opus-5-6"):
            self.assertEqual(settings.Snapshot(call).parent_ids, {})
            self.assertEqual(settings.Snapshot({**call, "parent_agent_id": None}).parent_ids, {"opus": "claude-opus-5-6"})

    def test_the_first_call_table_reads_the_model_it_is_asked_about(self):
        pol = {"policy": {"availableModels": ["claude-opus-5-6", "sonnet", "haiku"]}}
        with self.on("vertex"), mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_OPTION_MAX_TIER": "opus"}):
            call = {"session_id": "s1", "settings": pol, "parent_model": "claude-fable-5-2"}
            snap = settings.Snapshot(call)
            self.assertNotIn("opus", snap.usable)
            self.assertEqual(spawn.first_top({"session_id": "s1", "settings": pol}, snap, "claude-opus-5-6")[2], "opus")
            self.assertIn("opus", snap.with_parent("claude-opus-5-6").usable)
            self.assertNotIn("opus", snap.usable)


class TheProvidersOwnIds(Sandbox):
    """model-config.md, "Add provider model IDs to an availableModels allowlist": an admin lists the provider's own IDs, with or
    without the variables that pin them. With no plugin every call below ran (measured on 2.1.351, 2.1.352 and 2.1.354)."""

    HAIKU = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
    PROFILE = "arn:aws:bedrock:us-east-1:111122223333:inference-profile/"

    def closed(self, provider: str | None, entries: list[str], pins: dict | None = None, **policy) -> set[str]:
        """The families of Opus, Sonnet and Haiku that a call can't run on."""
        env = {f"ANTHROPIC_DEFAULT_{n.upper()}_MODEL": i for n, i in (pins or {}).items()}
        with mock.patch.dict(os.environ, env):
            lists = allowlist.from_layers({"policy": {"availableModels": entries, **policy}}, provider)
            return {"opus", "sonnet", "haiku"} - lists.permitted(cfg.load())

    def test_an_entry_in_a_providers_own_form_opens_its_family(self):
        for provider, entries in (
                ("bedrock", ["us.anthropic.claude-opus-5-5", "us.anthropic.claude-sonnet-5-5", self.HAIKU]),
                ("bedrock", ["us.anthropic.claude-opus-4-8", "global.anthropic.claude-sonnet-4-5-20250929-v1:0", self.HAIKU]),
                ("bedrock", [f"{self.PROFILE}us.anthropic.claude-opus-5-6", f"{self.PROFILE}us.anthropic.claude-sonnet-5-6",
                             f"{self.PROFILE}{self.HAIKU}"]),
                ("mantle", ["anthropic.claude-opus-5-5", "anthropic.claude-sonnet-5", "anthropic.claude-haiku-4-5"]),
                ("vertex", ["claude-opus-4-1@20250805", "claude-sonnet-4-5@20250929", "claude-haiku-4-5@20251001"])):
            with self.subTest(entries=entries):
                self.assertEqual(self.closed(provider, entries), set())
                self.assertEqual(self.closed(provider, entries[1:]), {"opus"})

    def test_an_entry_that_equals_a_pin_opens_the_family_it_pins(self):
        for provider in ("foundry", "bedrock", "vertex", "anthropic_aws", None):
            for ids in (("prod-large", "prod-mid", "prod-small"), ("my-opus", "My-Sonnet", "my-haiku[1m]")):
                pins = dict(zip(("opus", "sonnet", "haiku"), ids))
                with self.subTest(provider=provider, ids=ids):
                    self.assertEqual(self.closed(provider, [i.lower() for i in ids], pins), set())
                    self.assertEqual(self.closed(provider, [ids[1], ids[2]], {k: pins[k] for k in ("sonnet", "haiku")}), {"opus"})

    def test_an_entry_naming_5_6_in_the_providers_form_lets_the_router_pick_sonnet(self):
        env = {"CLAUDE_CODE_USE_BEDROCK": "1", "AWS_REGION": "us-east-1", "AI_AGENT": "claude-code_2-1-354_harness"}
        for entry, denied, later in (("us.anthropic.claude-sonnet-5-6", [], True), ("us.anthropic.claude-sonnet-5-5", [], False),
                                     ("us.anthropic.claude-sonnet-5-6", ["claude-sonnet-5-6"], False)):
            layers = {"policy": {"availableModels": [entry, "us.anthropic.claude-opus-5-6"], "deniedModels": denied}}
            with self.subTest(entry=entry, denied=denied), mock.patch.dict(os.environ, env):
                self.assertEqual("sonnet" in settings.Snapshot({"session_id": "s1", "settings": layers}).later, later)

    def test_a_pin_opens_a_family_and_never_closes_one(self):
        # Claude Code runs a call that names a blocked alias on the session's model, and one that names none as it would.
        self.assertEqual(self.closed("vertex", ["claude-opus-4-6", "sonnet", "haiku"], {"opus": "claude-opus-4-6"}), set())
        arn = "arn:aws:bedrock:us-east-1:111122223333:application-inference-profile/{}"
        for provider, ids in (("foundry", ("prod-large", "prod-mid", "prod-small")),
                              ("bedrock", tuple(arn.format(i) for i in ("a1", "b2", "c3"))),
                              ("vertex", ("claude-opus-4-6", "claude-sonnet-4-5", "claude-haiku-4-5"))):
            for count in (1, 3):
                pins = dict(list(zip(("opus", "sonnet", "haiku"), ids))[:count])
                with self.subTest(provider=provider, count=count):
                    self.assertEqual(self.closed(provider, ["opus", "sonnet", "haiku"], pins), set())
        ids = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-4-5")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_USE_BEDROCK": "1"}):
            self.assertNotIn("opus", self.closed("bedrock", list(ids), dict(zip(("opus", "sonnet", "haiku"),
                                                                          (f"us.anthropic.{i}" for i in ids)))))

    def test_a_deny_entry_still_closes_a_family_an_entry_opens(self):
        entries = ["us.anthropic.claude-opus-5-5", "us.anthropic.claude-sonnet-5-5", self.HAIKU]
        for denied in ("opus", "claude-opus-5-5"):
            with self.subTest(denied=denied):
                self.assertEqual(self.closed("bedrock", entries, deniedModels=[denied]), {"opus"})

    def test_an_entry_for_a_version_the_alias_does_not_run_opens_its_family(self):
        for provider in (None, "anthropic_aws", "vertex", "foundry", "bedrock"):  # `opus` ran Opus 4.8 there, the session's on Bedrock
            self.assertEqual(self.closed(provider, ["claude-opus-4-8", "sonnet", "haiku"]), set(), provider)

    ENTRIES = ("us.anthropic.claude-opus-5-5", "us.anthropic.claude-sonnet-5-5", HAIKU)

    def started(self, named: str | None, parent: str, entries: tuple[str, ...] = ENTRIES, version: str = "2.1.352",
                cap: str = "", mod: bool = True, **env) -> str:
        """The model a call naming `named` starts on in us-east-1 on Bedrock, or "refused"."""
        call = {"session_id": "s1", "cwd": str(self.project), "settings": {"policy": {"availableModels": list(entries)}},
                "tool_input": {"prompt": "x", "description": "x", **({"model": named} if named else {})}}
        env = {"CLAUDE_CODE_USE_BEDROCK": "1", "AWS_REGION": "us-east-1", "CLAUDE_PLUGIN_OPTION_MAX_TIER": cap,
               "AI_AGENT": f"claude-code_{version.replace('.', '-')}_harness", **env}
        with mock.patch.dict(os.environ, env):
            if mod:
                out = modpath.spawn({**call, "parent_model": parent}) or {}
                return "refused" if "deny" in out else out.get("model", named)
            call = {**call, "hook_event_name": "PreToolUse", "tool_name": "Agent", "model": parent}
            out = (fallback.route(call, settings.Snapshot(call, sends_ids=False)) or {}).get("hookSpecificOutput", {})
            return "refused" if out.get("permissionDecision") == "deny" else (out.get("updatedInput") or {}).get("model", named)

    def under(self, env: dict, named: str | None, parent: str, policy: dict, version: str, cap: str = "", agent: str = "") -> str:
        """The model a call naming `named` starts on with `env` choosing the provider and `policy` its lists, or "refused"."""
        env = {"AWS_REGION": "", "CLAUDE_PLUGIN_OPTION_MAX_TIER": cap, "AI_AGENT": f"claude-code_{version.replace('.', '-')}_harness", **env}
        # A review, so the first-run line doesn't hold a call that names the session's own model.
        call = {"prompt": "x", "description": "Review x", **({"model": named} if named else {}), **({"subagent_type": agent} if agent else {})}
        with mock.patch.dict(os.environ, env):
            out = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "settings": {"policy": policy}, "parent_model": parent,
                                 "tool_input": call}) or {}
        return "refused" if "deny" in out else out.get("model", named) or "unchanged"

    def test_a_denied_pin_leaves_the_conversations_own_family_open(self):
        old = {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-5", "ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-haiku-4-5"}
        deny = {"deniedModels": ["claude-sonnet-4-5", "claude-haiku-4-5"]}
        for provider in ("VERTEX", "FOUNDRY"):
            for version in ("2.1.352", "2.1.354"):
                env = {f"CLAUDE_CODE_USE_{provider}": "1", **old}
                with self.subTest(provider=provider, version=version):
                    for named in (None, "sonnet"):
                        self.assertIn(self.under(env, named, "claude-sonnet-5-5", deny, version), ("unchanged", "sonnet"))
                    self.assertNotIn(self.under(env, "haiku", "claude-sonnet-5-5", deny, version), ("refused", "haiku"))
                    pin = {f"CLAUDE_CODE_USE_{provider}": "1", "ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-opus-4-8"}
                    self.assertEqual(self.under(pin, "opus", "claude-opus-5-5", {"deniedModels": ["claude-opus-4-8"]}, version), "opus")

    def test_google_cloud_moves_a_denied_pin_on_so_its_family_stays_open(self):
        env = {"CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD": "1", "ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-6"}
        for version in ("2.1.352", "2.1.354"):
            with self.subTest(version=version):
                self.assertEqual(self.under(env, "sonnet", "claude-opus-5-5", {"deniedModels": ["claude-sonnet-4-6"]}, version), "sonnet")

    def test_a_denied_pin_of_the_conversations_family_lets_no_call_past_the_cap(self):
        opus = "eu.anthropic.claude-opus-5-5"
        env = {"CLAUDE_CODE_USE_BEDROCK": "1", "AWS_REGION": "eu-west-1", "ANTHROPIC_DEFAULT_OPUS_MODEL": "eu.anthropic.claude-opus-4-6"}
        lists = {"availableModels": [opus], "deniedModels": ["claude-opus-4-6", "claude-sonnet-4-5", "claude-haiku-4-5"]}
        for version in ("2.1.352", "2.1.354"):
            for named in (None, "opus"):
                with self.subTest(version=version, named=named):
                    self.assertEqual(self.under(env, named, opus, lists, version, cap="sonnet"), "refused")

    def test_mantle_beside_bedrock_leaves_the_aliases_bedrocks_and_the_cap_held(self):
        # Mantle takes only IDs in its own form there (docs/en/amazon-bedrock.md, Run Mantle alongside the Invoke API).
        opus, both = "us.anthropic.claude-opus-5-5", {"CLAUDE_CODE_USE_BEDROCK": "1", "CLAUDE_CODE_USE_MANTLE": "1", "AWS_REGION": "us-east-1"}
        old = {"deniedModels": ["claude-sonnet-4-5", "claude-sonnet-4-6", "claude-haiku-4-5"]}
        own = {"availableModels": [f"us.anthropic.claude-{n}-5-5" for n in ("opus", "sonnet", "haiku")]}
        for lists, prefix in ((old, ""), (own, "us.anthropic."), ({}, "")):
            for named in (None, "sonnet", "opus"):
                with self.subTest(lists=[*lists], named=named):
                    self.assertEqual(self.under(both, named, opus, lists, "2.1.352", cap="sonnet"), f"{prefix}claude-sonnet-5-5")

    def test_an_agent_files_id_the_list_holds_in_bedrocks_form_stays_inside_the_cap(self):
        us = [f"us.anthropic.claude-{name}-5-5" for name in ("opus", "sonnet", "haiku")]
        for name in ("sonnet", "haiku"):
            self.agent(f"own-{name}", f"claude-{name}-5-5", folder=self.home / "agents")
        env = {"CLAUDE_CODE_USE_BEDROCK": "1", "AWS_REGION": "us-east-1"}
        for version in ("2.1.351", "2.1.352"):
            for cap in ("sonnet", ""):
                for name, model in (("sonnet", us[1]), ("haiku", us[2])):
                    with self.subTest(version=version, cap=cap, name=name):
                        self.assertEqual(self.under(env, None, us[0], {"availableModels": us}, version, cap, f"own-{name}"), model)

    def test_a_call_gets_the_lists_own_entry_for_the_newest_version_under_the_conversations_prefix(self):
        sonnet, arn = "us.anthropic.claude-sonnet-5-5", f"{self.PROFILE}us.anthropic.claude-sonnet-5-5"
        fable, opus = "us.anthropic.claude-fable-5-2", "us.anthropic.claude-opus-5-5"
        for version in ("2.1.351", "2.1.352", "2.1.354"):
            for cap in ("", "sonnet"):
                for parent in (opus, fable):
                    with self.subTest(version=version, cap=cap, parent=parent):
                        entries = (*self.ENTRIES, "eu.anthropic.claude-sonnet-5-5", fable)
                        self.assertEqual([self.started(n, parent, entries, version, cap) for n in ("sonnet", None, "haiku")],
                                         [sonnet, sonnet, "haiku"])
        self.assertEqual(self.started("sonnet", opus, (opus, arn)), arn)
        for parent in ("claude-opus-5-5", f"{self.PROFILE}{opus}"):
            self.assertEqual(self.started("sonnet", parent), sonnet, parent)

    def test_with_no_entry_to_send_the_alias_goes_out_except_where_that_runs_past_the_cap(self):
        # Before 2.1.354 the alias runs Sonnet 4.5, which the list blocks, and Claude Code runs the call on the session's Opus.
        other = ("us.anthropic.claude-opus-5-5", "eu.anthropic.claude-sonnet-5-5", self.HAIKU)
        opus = "us.anthropic.claude-opus-5-5"
        for entries, mod in ((other, True), (self.ENTRIES, False)):
            with self.subTest(mod=mod):
                self.assertEqual(self.started("sonnet", opus, entries, mod=mod), "sonnet")
                self.assertNotEqual(self.started(None, opus, entries, mod=mod), "refused")
                self.assertNotIn(self.started("sonnet", opus, entries, cap="sonnet", mod=mod), ("sonnet", "opus", None))
                self.assertEqual(self.started("sonnet", opus, entries, cap="opus", mod=mod), "sonnet")
        self.assertEqual(self.started("sonnet", opus, version="2.1.354", cap="sonnet", mod=False), "sonnet")
        # From 2.1.354 on it takes only an entry under the conversation's own prefix, a `global.` one among them.
        for entry, parent, held in (("eu.anthropic.claude-sonnet-5-5", opus, True), ("global.anthropic.claude-sonnet-5-5", opus, True),
                                    ("anthropic.claude-sonnet-5-5", opus, True), ("us.anthropic.claude-sonnet-5-5", opus, False),
                                    ("global.anthropic.claude-sonnet-5-5", "global.anthropic.claude-opus-5-6", False),
                                    ("eu.anthropic.claude-sonnet-5-5", "global.anthropic.claude-opus-5-6", True)):
            with self.subTest(entry=entry, parent=parent):
                got = self.started("sonnet", parent, (parent, entry, self.HAIKU), "2.1.354", "sonnet")
                (self.assertNotIn if held else self.assertIn)(got, ("sonnet", "opus", None, entry))

    def test_a_copy_for_another_parent_asks_again_which_families_are_held_out(self):
        us, world = "us.anthropic.claude-opus-5-5", "global.anthropic.claude-opus-5-6"
        entries = [us, world, "global.anthropic.claude-sonnet-5-5", self.HAIKU]
        env = {"CLAUDE_CODE_USE_BEDROCK": "1", "AWS_REGION": "us-east-1", "CLAUDE_PLUGIN_OPTION_MAX_TIER": "sonnet",
               "AI_AGENT": "claude-code_2-1-354_harness"}
        with mock.patch.dict(os.environ, env):
            policy = {"availableModels": entries}
            snap = settings.Snapshot({"session_id": "s1", "settings": {"policy": policy}, "parent_model": us})
            self.assertIn("sonnet", snap.held_out)
            self.assertNotIn("sonnet", snap.with_parent(world).held_out)

    def test_a_pin_a_list_blocks_is_refused_only_where_the_sessions_model_is_past_the_cap(self):
        pins = {f"ANTHROPIC_DEFAULT_{n}_MODEL": f"{self.PROFILE}x{i}" for i, n in enumerate(("OPUS", "SONNET", "HAIKU"))}
        names, opus = ("opus", "sonnet", "haiku"), "us.anthropic.claude-opus-5-6"
        for named in (None, "sonnet"):
            with self.subTest(named=named):
                self.assertNotEqual(self.started(named, opus, names, "2.1.354", **pins), "refused")
                self.assertNotEqual(self.started(named, opus, names, "2.1.354", cap="opus", **pins), "refused")
                self.assertEqual(self.started(named, opus, names, "2.1.354", cap="sonnet", **pins), "refused")
