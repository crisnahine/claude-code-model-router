"""Standard work (writing and fixing to a settled brief) runs on Sonnet at medium, never above the session's model."""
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

    def decided(self, agent: str | None, kind: str | None = None, hook: dict | None = None, **extra) -> tuple:
        hook_input = {**self.call(agent, BUILD, description="parser fix", **extra), **({"kind": kind} if kind else {}),
                      **(hook or {})}
        snap = settings.Snapshot(hook_input)
        facts = spawn.facts(hook_input, snap)
        decision = router.decide(facts, snap.registry, snap.options)
        return router._ran(decision, facts, snap.registry, snap.options), decision["reason"]

    def runs(self, agent: str | None, kind: str | None = None, hook: dict | None = None, **extra) -> tuple:
        return self.decided(agent, kind, hook, **extra)[0]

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

    def test_a_haiku_session_keeps_standard_work_on_haiku_one_effort_step_up(self):
        # Haiku is weaker than standard needs, so it gets one more effort step there.
        self.session_on("claude-haiku-5-5")
        self.assertEqual(self.runs("general-purpose"), ("haiku", "high"))
        self.assertEqual(self.runs(None), ("haiku", "high"))
        self.assertEqual(self.runs("model-router:implementer"), ("haiku", "high"))
        self.session_on("claude-opus-5-5")
        self.options(max_tier="haiku")
        self.assertEqual(self.runs("general-purpose"), ("haiku", "high"))
        self.assertEqual(self.runs("model-router:implementer"), ("haiku", "high"))

    def test_the_implementer_runs_standard_work_on_sonnet_at_medium_from_a_sonnet_or_opus_session(self):
        self.assertEqual(self.runs("model-router:implementer"), ("sonnet", "medium"))
        self.session_on("claude-sonnet-5-5")
        self.assertEqual(self.runs("model-router:implementer"), ("sonnet", "medium"))

    def test_a_haiku_session_still_lifts_complex_work_and_a_users_own_agent(self):
        self.session_on("claude-haiku-5-5")
        self.assertEqual(self.runs("model-router:reviewer"), ("opus", "high"))
        self.agent("mine", model="sonnet", folder=self.home / "agents")
        self.assertEqual(self.runs("mine")[0], "sonnet")

    def test_a_haiku_sessions_redo_of_standard_work_climbs_effort_on_haiku(self):
        self.session_on("claude-haiku-5-5")
        ran = []
        for description in ("Parser fix", "Redo: parser fix", "Redo: parser fix"):
            self.pre("general-purpose", BUILD, description=description)
            ran.append((self.ledger()[-1]["model"], self.ledger()[-1]["effort"]))
            self.done("general-purpose", BUILD, f"claude-{ran[-1][0]}-5-5", description=description)
        self.assertEqual(ran, [("haiku", "high"), ("haiku", "xhigh"), ("haiku", "max")])
        self.assertEqual([(row["level"], row.get("escalated_from")) for row in self.ledger() if "effort" in row][-2:],
                         [("standard", "standard"), ("standard", "standard")])

    def test_a_users_own_standard_level_is_not_held_to_a_haiku_session(self):
        self.override({"levels": {"standard": {"needs": 2, "effort": "medium"}}}, user=True)
        self.session_on("claude-haiku-5-5")
        self.assertEqual(self.runs("general-purpose"), ("sonnet", "medium"))
        self.assertEqual(self.runs(None), ("sonnet", "medium"))
        self.assertEqual(self.runs("model-router:implementer"), ("sonnet", "medium"))
        ran = []
        for description in ("Parser fix", "Redo: parser fix", "Redo: parser fix"):
            self.pre("general-purpose", BUILD, description=description)
            ran.append((self.ledger()[-1]["model"], self.ledger()[-1]["effort"]))
            self.done("general-purpose", BUILD, f"claude-{ran[-1][0]}-5-5", description=description)
        self.assertEqual(ran, [("sonnet", "medium"), ("sonnet", "high"), ("sonnet", "xhigh")])

    def test_a_haiku_session_holds_the_implementer_and_teammates_to_haiku_whatever_they_name(self):
        self.session_on("claude-haiku-5-5")
        implementer = "model-router:implementer"
        self.assertEqual(self.runs(implementer, "teammate"), ("haiku", "high"))
        self.assertEqual(self.runs(implementer, "workflow"), ("haiku", "high"))
        self.assertEqual(self.runs(implementer, model="sonnet"), ("haiku", "high"))
        self.assertEqual(self.runs(implementer, model="sonnet", effort="medium"), ("haiku", "medium"))
        self.assertEqual(self.runs("builder", "teammate", model="sonnet"), ("haiku", "high"))
        self.assertEqual(self.runs("builder", "teammate", model="opus"), ("haiku", "xhigh"))
        self.assertEqual(self.runs("builder", "teammate"), ("haiku", "high"))
        ran, reason = self.decided(implementer, model="opus")
        self.assertEqual(ran, ("haiku", "high"))
        self.assertIn("opus is held to haiku", reason)
        self.assertNotIn("sonnet", reason)

    def test_the_implementer_follows_a_users_own_standard_level(self):
        implementer = "model-router:implementer"
        self.override({"levels": {"standard": {"needs": 1, "effort": "high"}}}, user=True)
        for session in ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"):
            with self.subTest(session=session):
                self.session_on(session)
                self.assertEqual(self.runs("general-purpose"), ("haiku", "high"))
                self.assertEqual(self.runs(implementer), ("haiku", "high"))
                self.assertEqual(self.runs(implementer, "teammate"), ("haiku", "high"))
        self.session_on("claude-opus-5-5")
        self.assertEqual(self.runs(implementer, model="sonnet"), self.runs("general-purpose", model="sonnet"))
        self.assertEqual(self.runs(implementer, model="sonnet")[0], "sonnet")
        self.override({"levels": {"standard": {"needs": 3}}}, user=True)
        self.assertEqual(self.runs(implementer), self.runs("general-purpose"))
        self.assertEqual(self.runs(implementer), ("opus", "medium"))

    def test_a_project_standard_level_held_to_the_session_is_named_as_the_projects_level(self):
        self.session_on("claude-haiku-5-5")
        self.override({"levels": {"standard": {"needs": 3}}})
        for agent in ("model-router:implementer", "general-purpose"):
            with self.subTest(agent=agent):
                ran, reason = self.decided(agent)
                self.assertEqual(ran, ("haiku", "high"))
                self.assertIn("a project's model-router.json sets the standard level to opus, held to haiku", reason)
                self.assertNotIn("agent file", reason)

    def test_the_implementer_on_a_forced_model_gets_what_a_plain_call_gets(self):
        implementer = "model-router:implementer"
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="opus", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.assertEqual(self.runs(implementer), ("opus", "high"))
        self.assertEqual(self.runs("general-purpose"), ("opus", "high"))
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="haiku")
        self.assertEqual(self.runs(implementer), ("haiku", "medium"))
        self.assertEqual(self.runs("general-purpose"), ("haiku", "medium"))

    def test_the_implementer_on_a_managed_pin_gets_what_a_plain_call_gets(self):
        implementer = "model-router:implementer"
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="opus", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1", max_tier="sonnet")
        managed = {"managed_pins": ["CLAUDE_CODE_SUBAGENT_MODEL", "CLAUDE_CODE_SUBAGENT_MODEL_FORCE"], "project_pins": []}
        self.assertEqual(self.runs(implementer, hook=managed), ("opus", "high"))
        self.assertEqual(self.runs("general-purpose", hook=managed), ("opus", "high"))

    def test_a_session_whose_model_is_not_known_runs_standard_work_on_sonnet_at_medium(self):
        self.assertEqual(self.runs("general-purpose", session_id="s2"), ("sonnet", "medium"))
        self.assertEqual(self.runs("model-router:implementer", session_id="s2"), ("sonnet", "medium"))

    def test_a_users_effort_alone_for_standard_keeps_the_hold(self):
        self.override({"levels": {"standard": {"effort": "high"}}}, user=True)
        self.session_on("claude-haiku-5-5")
        self.assertEqual(self.runs("general-purpose"), ("haiku", "xhigh"))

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

    def test_both_paths_tell_a_haiku_session_haiku_at_high_for_standard_work(self):
        self.session_on("claude-haiku-5-5")
        mod_note = hooks.mod_start({"session_id": "s1", "model": "claude-haiku-5-5"})["delegate"]["note"]
        out = self.done("general-purpose", BUILD, "claude-haiku-5-5", description="parser fix")
        hooks_note = out["hookSpecificOutput"]["additionalContext"]
        rows = [[line for line in text.splitlines() if line.startswith("- ")] for text in (mod_note, hooks_note)]
        self.assertIn(ROW.replace("sonnet at medium", "haiku at high"), rows[0])
        self.assertEqual(rows[0], rows[1])


    def test_both_paths_name_a_users_own_standard_level_in_a_haiku_session(self):
        self.override({"levels": {"standard": {"needs": 2, "effort": "medium"}}}, user=True)
        self.session_on("claude-haiku-5-5")
        self.assertEqual(self.runs("general-purpose"), ("sonnet", "medium"))
        mod_note = hooks.mod_start({"session_id": "s1", "model": "claude-haiku-5-5"})["delegate"]["note"]
        out = self.done("general-purpose", BUILD, "claude-sonnet-5-5", description="parser fix")
        hooks_note = out["hookSpecificOutput"]["additionalContext"]
        rows = [[line for line in text.splitlines() if line.startswith("- ")] for text in (mod_note, hooks_note)]
        self.assertIn(ROW, rows[0])
        self.assertEqual(rows[0], rows[1])


if __name__ == "__main__":
    unittest.main()
