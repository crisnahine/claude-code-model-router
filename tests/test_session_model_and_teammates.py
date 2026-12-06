"""Tests for the session model and teammate detection."""
from __future__ import annotations

import datetime
import json
from pathlib import Path

from support import HARD, Sandbox, hooks, session


class SessionModel(Sandbox):
    def transcript(self, model: str, seconds_ago: float) -> str:
        when = datetime.datetime.fromtimestamp(self.clock - seconds_ago, datetime.timezone.utc)
        path = Path(self.tmp.name) / f"main-{model}-{seconds_ago}.jsonl"
        path.write_text(json.dumps({"type": "assistant", "timestamp": when.isoformat().replace("+00:00", "Z"),
                                    "message": {"model": model, "content": []}}) + "\n")
        return str(path)

    def test_a_model_switch_after_a_reply_wins_over_the_older_transcript_row(self):
        hooks.session_start({"session_id": "s1", "model": "claude-opus-5-5"})
        older = self.transcript("claude-opus-5-5", seconds_ago=60)
        hooks.model_switch({"session_id": "s1", "to_model": "claude-haiku-5-5"})
        self.assertEqual(session.model("s1", older), "claude-haiku-5-5")
        # A reply written after the record still wins, as does a row without a readable time.
        self.advance(120)
        self.assertEqual(session.model("s1", self.transcript("claude-sonnet-5-5", seconds_ago=1)), "claude-sonnet-5-5")
        undated = Path(self.tmp.name) / "undated.jsonl"
        undated.write_text(json.dumps({"type": "assistant", "message": {"model": "claude-sonnet-5-5"}}) + "\n")
        self.assertEqual(session.model("s1", str(undated)), "claude-sonnet-5-5")


class TranscriptModelRows(Sandbox):
    """The rows Claude Code 2.1.337 writes that name the model, in the shapes its transcripts hold."""

    def rows(self, *rows: object) -> str:
        path = Path(self.tmp.name) / "rows.jsonl"
        path.write_text("".join((row if isinstance(row, str) else json.dumps(row)) + "\n" for row in rows))
        return str(path)

    @staticmethod
    def reply(model: str, **extra: object) -> dict:
        return {"type": "assistant", "isSidechain": False, "timestamp": "2099-01-01T00:00:03Z",
                "message": {"role": "assistant", "model": model, "content": []}, **extra}

    @staticmethod
    def attachment(model: str, **extra: object) -> dict:
        return {"type": "attachment", "isSidechain": False, "timestamp": "2099-01-01T00:00:01Z",
                "attachment": {"type": "model", "identity": {"modelId": model, "marketingName": "x"}, "text": "x"}, **extra}

    @staticmethod
    def request(model: str, source: str = "sdk", **extra: object) -> dict:
        return {"type": "api-request", "timestamp": "2099-01-01T00:00:02Z", "querySource": source,
                "params": {"model": model, "max_tokens": 1}, "thread": {"type": "create"}, **extra}

    PROMPT = {"type": "user", "isSidechain": False, "message": {"role": "user", "content": "list the files"}}

    def test_each_row_that_names_the_model_gives_it_alone(self):
        for name, row in (("reply", self.reply("claude-haiku-5-5")), ("attachment", self.attachment("claude-haiku-5-5")),
                          ("request from -p", self.request("claude-haiku-5-5")),
                          ("request from the prompt", self.request("claude-haiku-5-5", "repl_main_thread:outputStyle:x"))):
            with self.subTest(name):
                self.assertEqual(session.from_transcript(self.rows(row))[0], "claude-haiku-5-5")

    def test_the_first_prompt_and_its_model_row_give_the_model_before_any_reply(self):
        path = self.rows({"type": "queue-operation"}, self.PROMPT, self.attachment("claude-haiku-5-5"), {"type": "last-prompt"})
        at = datetime.datetime(2099, 1, 1, 0, 0, 1, tzinfo=datetime.timezone.utc).timestamp()
        self.assertEqual(session.from_transcript(path), ("claude-haiku-5-5", at))
        self.assertEqual(session.model("s1", path), "claude-haiku-5-5")

    def test_a_subagents_or_a_sidechains_row_is_not_the_sessions_model(self):
        for name, row in (("subagent request", self.request("claude-opus-5-5", "agent:builtin:general-purpose")),
                          ("custom subagent request", self.request("claude-opus-5-5", "agent:custom:big")),
                          ("request with no source", {k: v for k, v in self.request("claude-opus-5-5").items()
                                                      if k != "querySource"}),
                          ("sidechain attachment", self.attachment("claude-opus-5-5", isSidechain=True)),
                          ("sidechain request", self.request("claude-opus-5-5", isSidechain=True)),
                          ("sidechain reply", self.reply("claude-opus-5-5", isSidechain=True)),
                          ("synthetic reply", self.reply("<synthetic>", isApiErrorMessage=True)),
                          ("another attachment", {**self.attachment("claude-opus-5-5"),
                                                  "attachment": {"type": "skill_listing", "model": "claude-opus-5-5"}})):
            with self.subTest(name):
                self.assertEqual(session.from_transcript(self.rows(self.attachment("claude-haiku-5-5"), row))[0],
                                 "claude-haiku-5-5")

    def test_after_a_model_switch_the_later_row_wins(self):
        for first, then in ((self.reply, self.attachment), (self.attachment, self.reply), (self.reply, self.request),
                            (self.request, self.reply), (self.attachment, self.request), (self.request, self.attachment)):
            with self.subTest(first=first.__name__, then=then.__name__):
                path = self.rows(first("claude-opus-5-5"), self.PROMPT, then("claude-haiku-5-5"))
                self.assertEqual(session.from_transcript(path)[0], "claude-haiku-5-5")
                path = self.rows(first("claude-haiku-5-5"), self.PROMPT, then("claude-opus-5-5"))
                self.assertEqual(session.from_transcript(path)[0], "claude-opus-5-5")

    def test_a_malformed_row_is_skipped(self):
        for name, row in (("cut short", '{"type": "attachment", "attachment": {"type": "model", "identity": {"modelId": "x'),
                          ("not an object", '["model", "assistant"]'),
                          ("identity not an object", {**self.attachment("x"), "attachment": {"type": "model", "identity": "x"}}),
                          ("attachment not an object", {**self.attachment("x"), "attachment": "model"}),
                          ("params not an object", {**self.request("x"), "params": ["model"]}),
                          ("model not a string", self.request(7)), ("empty model", self.attachment("")),
                          ("source not a string", self.request("claude-opus-5-5", ["sdk"]))):
            with self.subTest(name):
                self.assertEqual(session.from_transcript(self.rows(self.request("claude-haiku-5-5"), row))[0],
                                 "claude-haiku-5-5")


class Teammates(Sandbox):
    def test_a_named_call_is_a_teammate_only_when_agent_teams_are_on(self):
        self.options(CLAUDE_CODE_SUBAGENT_EFFORT="low")
        self.assertIsNone(self.decide("general-purpose", HARD, name="auditor", model="opus")["effort"])
        self.options(CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS="1")
        out = self.pre("general-purpose", HARD, name="auditor", model="opus")
        self.assertEqual(out["updatedInput"]["effort"], "high")
