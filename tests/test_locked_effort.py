"""A managed lockedEffortLevel sets the effort of every request the session and its subagents send."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from support import BUILD, HARD, Sandbox
from modelrouter import allowlist, session, settings
from modelrouter import mod as modpath


class LockedEffort(Sandbox):
    def lock(self, layers: dict) -> None:
        modpath.start({"session_id": "s1", "settings": layers})

    def effort(self, prompt: str = HARD, **extra) -> str | None:
        return (self.pre("general-purpose", prompt, **extra) or {}).get("updatedInput", {}).get("effort")

    def test_a_managed_level_is_read_and_one_from_any_other_source_is_not(self):
        for source, level, want in (("policy", "low", "low"), ("policy", "xhigh", "xhigh"), ("policy", "max", None),
                                    ("policy", "bogus", None), ("policy", 3, None), ("user", "low", None),
                                    ("project", "low", None), ("local", "low", None), ("flag", "low", None)):
            with self.subTest(source=source, level=level):
                found = allowlist.from_layers({source: {"lockedEffortLevel": level}})
                self.assertEqual(dict(found.efforts).get("policy", {}).get("lockedEffortLevel"), want)

    def test_every_agent_call_names_the_locked_level(self):
        self.session_on("claude-opus-5-5")
        free = self.effort()
        self.assertNotEqual(free, "low")
        for level in ("low", "medium", "xhigh"):
            with self.subTest(level=level):
                self.lock({"policy": {"lockedEffortLevel": level}})
                for prompt in (HARD, BUILD):
                    self.assertEqual(self.effort(prompt), level)

    def test_the_reason_says_what_set_the_effort(self):
        self.session_on("claude-opus-5-5")
        self.lock({"policy": {"lockedEffortLevel": "low"}})
        text = json.dumps(self.pre("general-purpose", HARD))
        self.assertIn("lockedEffortLevel", text)

    def test_a_level_from_a_settings_file_of_the_user_or_project_locks_nothing(self):
        self.session_on("claude-opus-5-5")
        free = self.effort()
        self.lock({"user": {"lockedEffortLevel": "low"}, "project": {"lockedEffortLevel": "low"}})
        self.assertEqual(self.effort(), free)

    def test_the_effort_cap_still_holds_the_locked_level(self):
        self.session_on("claude-opus-5-5")
        self.lock({"policy": {"lockedEffortLevel": "xhigh", "maxEffortLevel": "medium"}})
        self.assertEqual(self.effort(), "medium")
        self.lock({"policy": {"lockedEffortLevel": "high", "modelSettings": {"claude-sonnet-5-5": {"maxEffortLevel": "low"}}}})
        self.assertEqual(self.effort(model="sonnet"), "low")

    def test_the_hook_only_path_reads_the_managed_settings_file(self):
        self.session_on("claude-opus-5-5")
        managed = Path(self.tmp.name) / "managed-settings.json"
        managed.write_bytes(json.dumps({"lockedEffortLevel": "low"}).encode("utf-8"))
        with mock.patch.object(settings, "MANAGED_SETTINGS", (str(managed),)):
            self.assertEqual(self.effort(), "low")
        with mock.patch.object(settings, "MANAGED_SETTINGS", ()):
            self.assertNotEqual(self.effort(), "low")

    def test_the_sessions_own_effort_is_the_locked_level(self):
        self.lock({"policy": {"lockedEffortLevel": "high"}})
        snap = settings.Snapshot({"session_id": "s1", "cwd": str(self.project)})
        self.assertEqual(session.effort_on(snap, "opus", launched="low"), "high")
        self.lock({"policy": {}})
        snap = settings.Snapshot({"session_id": "s1", "cwd": str(self.project)})
        self.assertEqual(session.effort_on(snap, "opus", launched="low"), "low")

    def test_the_session_check_offers_only_the_locked_level(self):
        self.lock({"policy": {"lockedEffortLevel": "medium"}})
        snap = settings.Snapshot({"session_id": "s1", "cwd": str(self.project)})
        options = session.check(snap, "claude-sonnet-5-5").get("options", [])
        self.assertNotIn("sonnet", [o.get("family") for o in options])
        for option in options:
            for pick in [option, *option.get("then", {}).get("options", [])]:
                self.assertEqual(pick.get("effort", "medium"), "medium")
                self.assertNotIn(" at high", pick.get("done", ""))
