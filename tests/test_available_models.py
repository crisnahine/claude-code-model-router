"""availableModels entries and requested models are matched with any [1m] suffix removed (model-config.md, Pin models for third-party deployments)."""
from __future__ import annotations

from test_model_router import Sandbox
from modelrouter import allowlist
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

    def test_the_deny_list_keeps_matching_its_entries_as_written(self):
        self.assertEqual(self.lists("bedrock", deniedModels=["opus[1m]"]).permitted(self.config),
                         self.lists("bedrock").permitted(self.config))
        self.assertTrue(self.lists("bedrock", deniedModels=["claude-opus-5-5[1m]"]).lists_permit(
            self.config, "opus", "claude-opus-5-5"))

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

    def test_a_deny_entry_with_the_suffix_blocks_that_variant_only(self):
        lists = self.lists("bedrock", availableModels=["claude-opus-5-5"], deniedModels=["claude-opus-5-5[1m]"])
        self.assertFalse(lists.lists_permit(self.config, "opus", "claude-opus-5-5[1m]"))
        self.assertTrue(lists.lists_permit(self.config, "opus", "claude-opus-5-5"))
