"""How long `edits.json` keeps a session: every write drops the sessions a month unwritten, and never its own."""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
from unittest import mock

from support import Sandbox, hooks, store
from modelrouter import edit_record

DAY = 86400
WROTE = "2099-01-01T00:00:30Z"


def _at(when: str) -> float:
    return datetime.datetime.fromisoformat(when.replace("Z", "+00:00")).timestamp()


class EditsRetention(Sandbox):
    def setUp(self):
        super().setUp()
        self.options(verify_gate="true")
        page = self.project / "docs" / "API.md"
        page.parent.mkdir(parents=True)
        page.write_text("x", encoding="utf-8")
        os.utime(page, (_at(WROTE), _at(WROTE)))
        self.clock = _at("2099-01-01T01:00:00Z")

    def transcript(self, name: str, command: str) -> str:
        path = Path(self.tmp.name) / name
        path.write_bytes((json.dumps({"timestamp": "2099-01-01T00:00:00Z", "message": {"content": [
            {"type": "tool_use", "name": "Bash", "input": {"command": command}}]}}) + "\n").encode("utf-8"))
        return str(path)

    def shell_agent_writes(self) -> None:
        """An agent of s1 whose shell rewrote docs/API.md, with no file tool, then stopped."""
        hooks.agent_stopped({"session_id": "s1", "agent_id": "a3", "agent_type": "model-router:implementer",
                             "agent_transcript_path": self.transcript("agent-a3.jsonl", "python3 tools/describe.py"),
                             "last_assistant_message": "Done."})

    def test_a_shell_write_drops_a_session_a_month_unwritten(self):
        with self.clock_at(self.clock - 31 * DAY):
            hooks.post_edit({"session_id": "old", "tool_input": {"file_path": "src/app.py"}})
        with self.clock_at(self.clock - 29 * DAY):
            hooks.post_edit({"session_id": "recent", "tool_input": {"file_path": "src/app.py"}})
        self.shell_agent_writes()
        self.assertEqual(store.load_entry("edits", "old"), {})
        self.assertTrue(store.load_entry("edits", "recent"))
        self.assertEqual(store.load_entry("edits", "s1").get("edited_at"), _at(WROTE))

    def test_a_write_never_drops_its_own_sessions_record(self):
        with self.clock_at(self.clock - 31 * DAY):
            hooks.post_edit({"session_id": "s1", "agent_id": "a1", "tool_input": {"file_path": "src/app.py"}})
        before = store.load_entry("edits", "s1")
        self.shell_agent_writes()
        after = store.load_entry("edits", "s1")
        self.assertEqual((after.get("by_agent"), after.get("tool_wrote")), (True, before.get("tool_wrote")))
        self.assertEqual(after.get("edited_at"), _at(WROTE))

    def test_the_stop_check_drops_a_session_a_month_unwritten(self):
        with self.clock_at(self.clock - 30 * DAY - 3600):
            hooks.post_edit({"session_id": "old", "tool_input": {"file_path": "src/app.py"}})
        with self.clock_at(self.clock - 7200):
            hooks.post_edit({"session_id": "s1", "tool_input": {"file_path": "src/app.py"}})
        self.assertTrue(store.load_entry("edits", "old"))
        self.assertTrue(hooks.stop({"session_id": "s1", "transcript_path": self.transcript("main.jsonl", "ls")}))
        self.assertEqual(store.load_entry("edits", "old"), {})
        self.assertTrue(store.load_entry("edits", "s1").get("verified_at"))

    def test_an_edit_made_while_the_check_waits_for_the_lock_is_not_marked_checked(self):
        asked_at, update = self.clock, store.try_update

        def edit_lands_first(path, change, *args, **kwargs):
            if path.name == "edits.json" and self.clock == asked_at:
                self.advance(0.2)
                hooks.post_edit({"session_id": "s1", "agent_id": "a1", "tool_input": {"file_path": "src/app.py"}})
                self.advance(0.05)
            return update(path, change, *args, **kwargs)

        with mock.patch.object(store, "try_update", side_effect=edit_lands_first):
            edit_record.note_checked_or_asked("s1")
        entry = store.load_entry("edits", "s1")
        self.assertEqual(store.stamp(entry.get("verified_at")), asked_at)
        self.assertGreater(store.stamp(entry.get("edited_at")), asked_at)
