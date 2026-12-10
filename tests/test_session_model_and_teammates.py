"""Tests for the session model and teammate detection."""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path

from support import BUILD, HARD, Sandbox, hooks, modpath, router, session, settings, spawn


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


ARN = "arn:aws:bedrock:us-east-1:111111111111:application-inference-profile/abc"
GATEWAY = "gw-frontier-1"


class AnUnplaceableSessionModel(Sandbox):
    """A session on a gateway name or an ARN: no family name in it, so the registry can't tell how strong it is."""

    def ran(self, snapshot: bool = False, **named) -> tuple | None:
        hook_input = self.call("general-purpose", BUILD, **named)
        snap = settings.Snapshot(hook_input)
        facts = spawn.facts(hook_input, snap)
        return router._ran(router.decide(facts, snap.registry, snap.options), facts, snap.registry, snap.options)

    def user(self, settings_json: dict) -> None:
        (self.home / "settings.json").write_text(json.dumps(settings_json), encoding="utf-8")

    def project_file(self, settings_json: dict) -> None:
        (self.project / ".claude").mkdir(exist_ok=True)
        (self.project / ".claude" / "settings.json").write_text(json.dumps(settings_json), encoding="utf-8")

    def test_the_session_family_option_bounds_a_call_as_a_session_of_that_family_is(self):
        self.session_on(ARN)
        self.assertEqual(self.ran(model="opus")[0], "opus")  # no bound is known
        models = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5", "fable": "claude-fable-5-2"}
        for family, model in models.items():
            for named in models:
                with self.subTest(family=family, named=named):
                    self.session_on(ARN)
                    self.options(session_family=family)
                    placed = self.ran(model=named)
                    os.environ.pop("CLAUDE_PLUGIN_OPTION_SESSION_FAMILY")
                    self.session_on(model)
                    self.assertEqual(placed, self.ran(model=named))
        self.session_on(ARN)
        self.options(session_family="sonnet")
        self.assertEqual(self.ran(model="opus")[0], "sonnet")

    def test_the_option_only_places_a_model_the_registry_cannot(self):
        self.options(session_family="haiku")
        for model in ("claude-opus-5-5", "opus", "claude-sonnet-5-5[1m]"):
            with self.subTest(model=model):
                self.session_on(model)
                self.assertEqual(self.ran(model="sonnet")[0], "sonnet")

    def test_a_session_with_no_model_on_record_is_placed_by_the_option_too(self):
        self.assertEqual(self.ran(model="opus")[0], "opus")
        self.options(session_family="sonnet")
        self.assertEqual(self.ran(model="opus")[0], "sonnet")

    def test_the_options_other_values_place_nothing(self):
        self.session_on(ARN)
        for value in ("none", "", "banana", "NONE"):
            with self.subTest(value=value):
                self.options(session_family=value)
                self.assertEqual(self.ran(model="opus")[0], "opus")
        self.options(session_family=" Sonnet ")
        self.assertEqual(self.ran(model="opus")[0], "sonnet")

    def test_a_name_the_users_own_settings_point_a_family_at_is_placed_by_it(self):
        for name, declared in (("an env variable", {"env": {"ANTHROPIC_DEFAULT_SONNET_MODEL": GATEWAY}}),
                               ("a model override", {"modelOverrides": {"claude-sonnet-5-5": GATEWAY}}),
                               ("an ARN override, in other case", {"modelOverrides": {"claude-sonnet-5-5": ARN.upper()}})):
            with self.subTest(declared=name):
                self.user(declared)
                self.session_on(ARN if "ARN" in name else GATEWAY)
                self.assertEqual(self.ran(model="opus")[0], "sonnet")
        self.user({})
        self.assertEqual(self.ran(model="opus")[0], "opus")

    def test_a_declared_family_that_is_wrong_for_the_name_is_not_used_for_another(self):
        self.user({"env": {"ANTHROPIC_DEFAULT_SONNET_MODEL": GATEWAY}})
        self.session_on("gw-other-2")
        self.assertEqual(self.ran(model="opus")[0], "opus")

    def test_a_projects_own_settings_place_nothing(self):
        self.session_on(GATEWAY)
        os_env = {"ANTHROPIC_DEFAULT_HAIKU_MODEL": GATEWAY}
        for name, declared in (("an env variable", {"env": os_env}), ("a model override", {"modelOverrides": {"claude-haiku-5-5": GATEWAY}})):
            with self.subTest(declared=name):
                self.project_file(declared)
                self.assertEqual(self.ran(model="opus")[0], "opus")

    def test_the_mod_names_the_parent_and_the_same_rules_place_it(self):
        spawn_input = {"session_id": "s1", "kind": "subagent", "parent_model": GATEWAY, "cwd": str(self.project),
                       "tool_input": {"subagent_type": "general-purpose", "model": "opus", "prompt": BUILD}}
        self.assertEqual(modpath.spawn(spawn_input)["model"], "opus")
        self.user({"env": {"ANTHROPIC_DEFAULT_SONNET_MODEL": GATEWAY}})
        self.assertEqual(modpath.spawn(spawn_input)["model"], "sonnet")
        self.user({})
        self.options(session_family="haiku")
        self.assertEqual(modpath.spawn(spawn_input)["model"], "haiku")


class Teammates(Sandbox):
    def test_a_named_call_is_a_teammate_only_when_agent_teams_are_on(self):
        self.options(CLAUDE_CODE_SUBAGENT_EFFORT="low")
        self.assertIsNone(self.decide("general-purpose", HARD, name="auditor", model="opus")["effort"])
        self.options(CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS="1")
        out = self.pre("general-purpose", HARD, name="auditor", model="opus")
        self.assertEqual(out["updatedInput"]["effort"], "high")
