"""Standard work (writing and fixing to a settled brief) runs on Sonnet at medium, within the session's bound."""
from __future__ import annotations

import unittest

from support import Sandbox, hooks, settings, spawn
from modelrouter import router

BUILD = "fix the parser so quoted fields stay whole, and add a test for it"
ROW = "- sonnet at medium: writing and fixing code, figures and documents to a brief that settles the approach"


class StandardLevel(Sandbox):
    def setUp(self):
        super().setUp()
        self.session_on("claude-opus-5-5")
        self.agent("reader", extra="tools: Read, Grep, Glob\n")

    def runs(self, agent: str | None, **extra) -> tuple:
        hook_input = self.call(agent, BUILD, description="parser fix", **extra)
        snap = settings.Snapshot(hook_input)
        facts = spawn.facts(hook_input, snap)
        return router._ran(router.decide(facts, snap.registry, snap.options), facts, snap.registry, snap.options)

    def test_an_opus_session_runs_unnamed_standard_work_on_sonnet_at_medium(self):
        self.assertEqual(self.runs("general-purpose"), ("sonnet", "medium"))
        self.assertEqual(self.runs(None), ("sonnet", "medium"))

    def test_lookup_and_complex_work_keep_their_rows(self):
        self.assertEqual(self.runs("reader"), ("haiku", "medium"))
        self.assertEqual(self.runs("model-router:reviewer"), ("sonnet", "high"))

    def test_a_named_model_and_effort_are_kept_and_a_named_sonnet_gets_standards_effort(self):
        self.assertEqual(self.runs("general-purpose", model="haiku", effort="high"), ("haiku", "high"))
        self.assertEqual(self.runs("general-purpose", model="sonnet"), ("sonnet", "medium"))

    def test_a_sonnet_session_runs_standard_work_on_sonnet_at_medium(self):
        self.session_on("claude-sonnet-5-5")
        self.assertEqual(self.runs("general-purpose"), ("sonnet", "medium"))

    def test_a_haiku_session_lifts_to_the_levels_model_and_a_haiku_cap_holds_it_one_effort_step_up(self):
        # With no cap, the router's own level is no weaker than the session's model allows (`router._top`).
        self.session_on("claude-haiku-5-5")
        self.assertEqual(self.runs("general-purpose"), ("sonnet", "medium"))
        # Haiku is weaker than standard needs, so it gets one more effort step there.
        self.session_on("claude-opus-5-5")
        self.options(max_tier="haiku")
        self.assertEqual(self.runs("general-purpose"), ("haiku", "high"))

    def test_a_sonnet_floor_changes_nothing_for_standard_work(self):
        self.options(min_tier="sonnet")
        self.assertEqual(self.runs("general-purpose"), ("sonnet", "medium"))

    def test_a_redo_of_standard_work_climbs_effort_then_model(self):
        ran = []
        for description in ("Parser fix", "Redo: parser fix", "Redo: parser fix"):
            self.pre("general-purpose", BUILD, description=description)
            ran.append((self.ledger()[-1]["model"], self.ledger()[-1]["effort"]))
            self.done("general-purpose", BUILD, f"claude-{ran[-1][0]}-5-5", description=description)
        self.assertEqual(ran, [("sonnet", "medium"), ("sonnet", "high"), ("opus", "medium")])

    def test_both_paths_tell_a_delegating_session_sonnet_at_medium_for_standard_work(self):
        mod_note = hooks.mod_start({"session_id": "s1", "model": "claude-opus-5-5"})["delegate"]["note"]
        out = self.done("general-purpose", BUILD, "claude-sonnet-5-5", description="parser fix")
        hooks_note = out["hookSpecificOutput"]["additionalContext"]
        rows = [[line for line in text.splitlines() if line.startswith("- ")] for text in (mod_note, hooks_note)]
        self.assertIn(ROW, rows[0])
        self.assertEqual(rows[0], rows[1])


if __name__ == "__main__":
    unittest.main()
