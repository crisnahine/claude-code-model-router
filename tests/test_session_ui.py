"""The runtime behind the mod's status line, its /model-router command and the session check."""
from __future__ import annotations

import json
import os
import sys
import unittest
from unittest import mock

from support import FIXTURES, HARD, LOOKUP, PLUGIN, Sandbox, cfg, hooks, modpath, report, session, settings, store
from modelrouter import launch

OPUS, SONNET = "claude-opus-5-5", "claude-sonnet-5-5"


def snapshot(session_id: str | None = "s1", **extra) -> settings.Snapshot:
    return settings.Snapshot({**({"session_id": session_id} if session_id else {}), **extra})


def launched_at(level: str, session_id: str, model: str) -> dict:
    """The session check for a session Claude Code started with `--effort level`."""
    with mock.patch.object(session, "_argv", return_value=["claude", "--effort", level]):
        return session.check(snapshot(session_id), model)


class SessionSetups(Sandbox):
    def test_the_registry_holds_each_familys_lowest_recommended_effort_in_order(self):
        self.assertEqual(list(cfg.load().session.items()), [("opus", "medium"), ("fable", "medium"), ("sonnet", "high")])

    def test_a_family_left_out_is_never_recommended(self):
        reg = cfg.load()
        for effort in cfg.EFFORTS:
            self.assertFalse(session.recommended(reg, "haiku", effort), effort)
        self.assertEqual([e for e in cfg.EFFORTS if session.recommended(reg, "sonnet", e)], ["high", "xhigh", "max"])
        self.assertEqual([e for e in cfg.EFFORTS if session.recommended(reg, "opus", e)], ["medium", "high", "xhigh", "max"])
        self.assertFalse(session.recommended(reg, "opus", None))
        self.assertFalse(session.recommended(reg, None, "max"))

    def test_an_override_file_cannot_change_them(self):
        self.override({"session": {"haiku": "low"}})
        self.override({"session": {"haiku": "low"}}, user=True)
        self.assertNotIn("haiku", cfg.load().session)


class SessionSwitch(Sandbox):
    def test_a_switch_turns_routing_off_for_its_session_only(self):
        settings.switch("s1", "off")
        self.assertEqual((snapshot().options.mode, snapshot().options.switched), ("off", True))
        self.assertEqual((snapshot("s2").options.mode, snapshot(None).options.mode), ("auto", "auto"))

    def test_a_switch_on_overrides_a_saved_off(self):
        self.options(routing_mode="off")
        settings.switch("s1", "auto")
        self.assertEqual((snapshot().options.mode, snapshot().options.switched), ("auto", True))

    def test_a_switch_to_the_saved_mode_keeps_nothing(self):
        settings.switch("s1", "off")
        settings.switch("s1", "auto")
        self.assertEqual((snapshot().options.mode, snapshot().options.switched), ("auto", False))
        self.assertNotIn("routing", store.load_entry(settings.SWITCHES, "s1"))

    def test_forget_drops_the_sessions_entry(self):
        settings.switch("s1", "off")
        settings.switch("s2", "off")
        settings.forget("s1")
        self.assertEqual((snapshot().options.mode, snapshot("s2").options.mode), ("auto", "off"))
        settings.forget(None)

    def test_both_entry_points_record_routing_is_off(self):
        self.session_on(OPUS)
        settings.switch("s1", "off")
        mod = modpath.spawn({"session_id": "s1", "parent_model": OPUS, "kind": "subagent",
                             "tool_input": {"subagent_type": "general-purpose", "prompt": LOOKUP, "model": "fable"}})
        self.assertIsNone(mod)
        self.assertIsNone(self.pre("general-purpose", HARD, model="fable"))
        self.assertEqual([(r["via"], r["reason"]) for r in self.ledger() if r["event"] == "spawn"],
                         [("mod", "routing is off"), ("fallback", "routing is off")])
        self.assertIsNone(hooks.session_start({"session_id": "s1", "source": "compact", "cwd": str(self.project)}))

    def test_a_corrupt_entry_reads_as_no_switch(self):
        (self.data / f"{settings.SWITCHES}.json").parent.mkdir(parents=True, exist_ok=True)
        (self.data / f"{settings.SWITCHES}.json").write_text("{not json")
        self.assertEqual(snapshot().options.mode, "auto")

    def test_the_session_check_option(self):
        self.assertEqual(settings.resolve().session_check, "ask")
        for value, want in (("off", "off"), (" OFF", "off"), ("ask", "ask"), ("nonsense", "ask")):
            self.options(session_check=value)
            self.assertEqual(settings.resolve().session_check, want, value)
        field = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["userConfig"]["session_check"]
        self.assertEqual((field["default"], field["options"], field["title"]), ("ask", ["ask", "off"], "Session check"))


class StatusLine(Sandbox):
    def spawn(self, session_id: str = "s1", **tool) -> None:
        modpath.spawn({"session_id": session_id, "parent_model": OPUS, "kind": "subagent",
                       "tool_input": {"subagent_type": "general-purpose", "prompt": LOOKUP, **tool}})

    def line(self, session_id: str = "s1") -> str:
        return report.status(snapshot(session_id))["line"]

    def test_it_counts_this_sessions_calls_the_ones_changed_and_redos(self):
        self.assertEqual(self.line(), "auto · mod · 0 calls")
        self.spawn(model="haiku", description="d")  # the effort is filled in: changed
        self.spawn(model="haiku", effort="medium", prompt="list the docs")  # kept as named
        self.spawn("s2", model="haiku")
        self.done("general-purpose", LOOKUP, "claude-haiku-5-5", description="d")
        self.spawn(model="haiku", description="Redo: d")
        self.assertEqual(self.line(), "auto · mod · 3 calls · 2 changed · 1 redo")
        self.assertEqual(self.line("s2"), "auto · mod · 1 call · 1 changed")

    def test_it_parses_only_the_sessions_spawn_rows(self):
        self.spawn(model="haiku")
        for turn in range(3):
            modpath.usage({"session_id": "s1", "agent_id": "a1", "models": [{"model": "claude-haiku-5-5"}], "cost": {"usd": turn}})
        with mock.patch.object(store, "loads", wraps=store.loads) as parsed:
            self.assertEqual(self.line(), "auto · mod · 1 call · 1 changed")
        self.assertEqual([c for c in parsed.call_args_list if '"usage"' in str(c.args[0])], [])

    def test_it_names_the_cap_and_the_path_that_routed_last(self):
        self.options(max_tier="opus")
        self.session_on(OPUS)
        self.pre("general-purpose", LOOKUP, model="haiku")
        self.assertEqual(self.line(), "auto · fallback · cap opus · 1 call · 1 changed")

    def test_routing_off_reads_off_and_a_session_switch_is_marked(self):
        self.options(routing_mode="off")
        self.assertEqual(self.line(), "off")
        settings.switch("s1", "auto")
        self.assertEqual(self.line(), "auto (this session) · mod · 0 calls")
        self.options(routing_mode="auto")
        settings.switch("s1", "off")
        self.assertEqual(self.line(), "off (this session)")

    def test_it_stays_under_100_characters(self):
        self.options(max_tier="sonnet", routing_mode="off")
        settings.switch("s1", "auto")
        row = {"event": "spawn", "via": "fallback", "session": "s1", "action": "rewrite", "escalated_from": "lookup"}
        path = store.ledger_path()
        path.write_text("".join(json.dumps({"ts": "2099-01-01T00:00:00+00:00", **row}) + "\n" for _ in range(10000)))
        line = self.line()
        self.assertEqual(line, "auto (this session) · fallback · cap sonnet · 10000 calls · 10000 changed · 10000 redos")
        self.assertLess(len(line), 100)

    def test_the_text_adds_the_session_and_how_to_switch(self):
        text = report.status(snapshot())["text"].splitlines()
        self.assertEqual(text, ["auto · mod · 0 calls",
                                "Switch it off for this session with /model-router off, or for good with Routing mode in /config."])
        session.observe(snapshot(), SONNET, "medium")
        self.assertEqual(report.status(snapshot())["text"].splitlines()[1],
                         "session: sonnet at medium (below the recommended setups)")
        session.observe(snapshot(), OPUS, "medium")
        self.assertEqual(report.status(snapshot())["text"].splitlines()[1], "session: opus at medium")
        settings.switch("s1", "off")
        self.assertEqual(report.status(snapshot())["text"].splitlines()[-1],
                         "Switch it on for this session with /model-router on, or for good with Routing mode in /config.")

    def test_an_estimate_shows_until_a_request_confirms_it(self):
        session.check(snapshot(), SONNET)
        self.assertEqual(report.status(snapshot())["text"].splitlines()[1],
                         "session: sonnet at medium (below the recommended setups), estimated before the first request")

    def test_each_switch_says_whether_it_lasts(self):
        self.assertEqual(report.switched(snapshot(), "off"), "Routing stays on: the switch could not be saved.")
        settings.switch("s1", "off")
        self.assertEqual(report.switched(snapshot(), "off"),
                         "Routing is off for this session. To keep it off, set Routing mode in /config.")
        settings.switch("s1", "auto")
        self.assertEqual(report.switched(snapshot(), "auto"), "Routing is on, as Routing mode in /config sets it.")
        self.options(routing_mode="off")
        settings.switch("s1", "auto")
        self.assertEqual(report.switched(snapshot(), "auto"),
                         "Routing is on for this session. To keep it on, set Routing mode in /config.")
        settings.switch("s1", "off")
        self.assertEqual(report.switched(snapshot(), "off"), "Routing is off, as Routing mode in /config sets it.")


class StatusView(Sandbox):
    """What the mod's row and pane draw, sent with the status answer."""

    def spawn(self, spawn_id: str, **tool) -> None:
        modpath.spawn({"session_id": "s1", "parent_model": OPUS, "kind": "subagent", "tool_use_id": spawn_id,
                       "tool_input": {"subagent_type": "general-purpose", "prompt": LOOKUP, **tool}})

    def view(self, session_id: str | None = "s1") -> dict:
        return modpath.status({"session_id": session_id})["view"]

    def test_a_session_with_no_call_has_no_route(self):
        self.assertEqual(self.view(), {"routes": {}})
        self.assertEqual(self.view(None), {"routes": {}})

    def test_each_call_has_its_model_effort_and_level_under_its_id(self):
        self.spawn("toolu_01", model="fable", description="Review the docs")
        self.spawn("toolu_02", model="haiku", effort="medium", prompt="list the docs")
        routes = self.view()["routes"]
        self.assertEqual(sorted(routes), ["toolu_01", "toolu_02"])
        moved, kept = routes["toolu_01"], routes["toolu_02"]
        self.assertEqual((moved["was"], moved["model"]), ("fable", "opus"))  # the Opus session bound
        self.assertIn(moved["level"], [level.value for level in cfg.Level])
        self.assertEqual((kept["model"], kept["effort"]), ("haiku", "medium"))
        self.assertEqual(set(moved), {"model", "was", "effort", "level"})

    def test_a_call_shows_the_model_and_effort_its_requests_ran_on(self):
        self.spawn("toolu_01", model="sonnet", effort="high")
        modpath.usage({"session_id": "s1", "tool_use_id": "toolu_01", "agent_id": "a1", "subagent_type": "general-purpose",
                       "ran": {"model": "claude-haiku-5-5", "effort": "low"}})
        route = self.view()["routes"]["toolu_01"]
        self.assertEqual((route["model"], route["effort"], route["level"]), ("haiku", "low", "lookup"))

    def test_it_names_the_cap_the_floor_and_the_sessions_model(self):
        self.options(max_tier="opus", min_tier="sonnet")
        session.observe(snapshot(), OPUS, "high")
        view = self.view()
        self.assertEqual((view["cap"], view["floor"]), ("opus", "sonnet"))
        self.assertEqual(view["session"], {"model": "opus", "effort": "high"})

    def test_it_keeps_the_newest_routes_only(self):
        for number in range(report.VIEW_ROUTES + 5):
            store.mutate_entry("routes", "s1", lambda entry, number=number: entry.update(
                {f"toolu_{number:03d}": {"model": "haiku", "at": number}}))
        routes = self.view()["routes"]
        self.assertEqual(len(routes), report.VIEW_ROUTES)
        self.assertNotIn("toolu_000", routes)

    def test_a_junk_route_is_left_out(self):
        store.mutate_entry("routes", "s1", lambda entry: entry.update(
            {"a": "text", "b": {"model": 5, "level": ["x"], "effort": "high"}, "c": {"at": 1}}))
        self.assertEqual(self.view()["routes"], {"b": {"effort": "high"}})


class SessionCheck(Sandbox):
    EFFORT = "Which effort for {}? Claude Code keeps this model and effort as your default for new sessions."
    NEVER = "Don't ask again (/model-router check on brings this back)"
    HAIKU = ["Opus (Recommended)", "Fable (the strongest model)", "Sonnet (at high effort or higher)", "Stay on Haiku at medium"]

    def check(self, model: str = SONNET, session_id: str = "s1", locked: bool = False, **layers) -> dict:
        if layers:
            modpath.start({"session_id": session_id, "settings": layers})
        return session.check(snapshot(session_id), model, locked)

    def labels(self, step: dict) -> list[str]:
        return [o["label"] for o in step.get("options", [])]

    def choice(self, answer: dict, label: str) -> dict:
        return next(o for o in answer["options"] if o["label"].startswith(label))

    def test_a_recommended_setup_is_not_asked(self):
        for model, layers in ((OPUS, {}), ("claude-fable-5-2", {}), ("opus[1m]", {}),
                              (SONNET, {"user": {"modelSettings": {SONNET: {"effortLevel": "xhigh"}}}})):
            self.assertEqual(self.check(model, session_id=model, **layers), {}, model)

    def test_an_effort_flag_at_launch_counts_ahead_of_the_settings_files(self):
        # --effort is in no settings file, so the check reads it from the Claude Code process's arguments.
        self.assertEqual(launched_at("xhigh", "flag", SONNET), {})
        low = launched_at("low", "low", OPUS)
        self.assertIn("This session is on Opus at low.", low["question"])
        # The flag holds on whichever model is picked, so the effort command runs or not by it.
        self.assertEqual(self.choice(self.choice(low, "Opus")["then"], "medium").get("effort"), "medium")
        high = launched_at("xhigh", "high", "claude-haiku-5-5")
        self.assertNotIn("effort", self.choice(self.choice(high, "Sonnet")["then"], "xhigh"))
        self.assertIn("Sonnet at medium", launched_at("--model", "junk", SONNET)["question"])
        self.options(CLAUDE_CODE_EFFORT_LEVEL="medium")  # the variable outranks the flag
        self.assertIn("Sonnet at medium", launched_at("xhigh", "env", SONNET)["question"])

    def test_the_effort_flag_is_read_from_the_arguments_one_by_one(self):
        for argv, want in ((["claude", "-p", "fix the --effort max bug"], None), (["claude", "--effort", "high"], "high"),
                           (["claude", "--effort=low"], "low"), (["node", "cli.js", "--effort", "ultracode"], "xhigh"),
                           (["claude", "--", "--effort", "high"], None), (["claude", "--effort"], None),
                           (["claude", "--effort", "turbo"], None), (["--effort", "high"], None),
                           (["claude", "--effort", "low", "--effort", "high"], "high"),
                           (["claude", "--effort", "high", "--effort", "turbo"], None),
                           (["claude", "--append-system-prompt", "--effort=max"], None),
                           (["claude", "--not-an-option", "--effort", "high"], "high"),
                           (["claude", "--not-an-option", "--effort", "low", "--effort", "high"], "high"),
                           (["claude", "--not-an-option", "--append-system-prompt", "--effort", "max"], "max")):
            self.assertEqual(session._effort_flag(argv), want, argv)

    def test_the_session_check_reads_the_claude_code_processs_arguments(self):
        self.options(CLAUDE_PID="499994242")
        with mock.patch.object(session, "_argv", return_value=["claude", "-p", "fix the --effort low bug"]) as argv:
            self.assertEqual(session.check(snapshot("prompt"), OPUS), {})  # Opus at medium asks nothing
        argv.assert_called_with("499994242")
        with mock.patch.object(session, "_argv", return_value=["claude", "--effort", "low"]):
            self.assertIn("This session is on Opus at low.", session.check(snapshot("flag"), OPUS)["question"])
        with mock.patch.object(session, "_argv", return_value=None):  # unreadable, as on Windows: no flag counts
            self.assertEqual(session.check(snapshot("unread"), OPUS), {})

    def test_the_mod_check_reads_no_launch_effort_from_the_mod(self):
        # Opus at medium asks nothing; a level the mod read from a command line would have made it ask.
        with mock.patch.object(session, "_argv", return_value=None):
            self.assertEqual(hooks.HANDLERS["mod-check"]({"session_id": "s1", "model": OPUS, "launch_effort": "low"}),
                             {"ok": True})

    def test_linux_arguments_come_from_proc_and_a_process_that_isnt_there_has_none(self):
        with mock.patch.object(launch.sys, "platform", "linux"), \
                mock.patch("builtins.open", mock.mock_open(read_data=b"claude\0--effort\0high\0")) as opened:
            self.assertEqual(session._argv("499994242"), ["claude", "--effort", "high"])
        self.assertEqual(opened.call_args[0][0], "/proc/499994242/cmdline")
        with mock.patch.object(launch.sys, "platform", "win32"), mock.patch("builtins.open") as opened:
            self.assertIsNone(session._argv("499994242"))
        opened.assert_not_called()
        for pid in (None, "", "42 43", "../1", "-1"):
            self.assertIsNone(session._argv(pid), pid)
        with mock.patch.object(launch.sys, "platform", "darwin"), mock.patch.dict(sys.modules, {"ctypes": None}):
            self.assertIsNone(session._argv("499994242"))  # a Python built without ctypes

    @unittest.skipUnless(sys.platform == "darwin" or sys.platform.startswith("linux"), "reads macOS or Linux arguments")
    def test_this_processs_own_arguments_read_whole(self):
        found = session._argv(str(os.getpid()))
        self.assertEqual(found[len(found) - len(sys.argv) + 1:], sys.argv[1:])

    def test_step_one_offers_each_usable_model_then_stay(self):
        answer = self.check("claude-haiku-5-5")
        self.assertEqual(self.labels(answer), self.HAIKU)
        self.assertEqual(answer["header"], "Model Router")
        self.assertLessEqual(len(answer["header"]), 12)
        self.assertEqual(answer["question"], "Model Router works best with a strong session to plan and delegate. This "
                                             "session is on Haiku at medium. Which model should it run on?")
        self.assertEqual({k: v for k, v in self.choice(answer, "Opus").items() if k != "then"},
                         {"label": "Opus (Recommended)", "family": "opus", "model": "opus"})

    def test_the_recommended_and_strongest_marks_follow_what_is_usable(self):
        for name, layers, want in (
                ("opus blocked", {"policy": {"deniedModels": ["opus"]}},
                 ["Fable (Recommended)", "Sonnet (at high effort or higher)"]),
                ("fable blocked", {"policy": {"deniedModels": ["fable"]}}, ["Opus (Recommended)", "Sonnet (at high effort or higher)"]),
                ("only sonnet", {"policy": {"availableModels": ["haiku", "sonnet"]}}, ["Sonnet (Recommended, at high effort or higher)"])):
            self.assertEqual(self.labels(self.check("claude-haiku-5-5", name, **layers))[:-1], want, name)

    def test_step_two_offers_each_familys_efforts(self):
        answer = self.check("claude-haiku-5-5")
        for name, efforts in (("Opus", ["medium (Recommended, Claude Code's default)", "high", "xhigh", "max (this session only)"]),
                              ("Fable", ["medium (Recommended, Claude Code's default)", "high", "xhigh", "max (this session only)"]),
                              ("Sonnet", ["high (Recommended)", "xhigh", "max (this session only)"])):
            then = self.choice(answer, name)["then"]
            self.assertEqual((then["question"], then["header"]), (self.EFFORT.format(name), "Model Router"))
            self.assertEqual(self.labels(then), efforts, name)
            levels = [e.split()[0] for e in efforts]
            self.assertEqual([o["done"] for o in then["options"]], [f"This session is now on {name} at {e}." for e in levels])
            # The session would run each model at medium, so medium needs no /effort.
            self.assertEqual([o.get("effort") for o in then["options"]], [None if e == "medium" else e for e in levels], name)

    def test_a_session_on_a_recommended_family_at_too_low_an_effort_keeps_its_model(self):
        answer = self.check(OPUS, user={"modelSettings": {OPUS: {"effortLevel": "low"}}})
        self.assertEqual(self.labels(answer)[-1], "Stay on Opus at low")
        opus = self.choice(answer, "Opus")
        self.assertNotIn("model", opus)
        self.assertEqual(opus["then"]["options"][0], {"label": "medium (Recommended, Claude Code's default)",
                                                      "done": "This session is now on Opus at medium.", "effort": "medium"})
        sonnet = self.choice(self.check(SONNET, "s2"), "Sonnet")
        self.assertNotIn("model", sonnet)
        self.assertEqual([o.get("effort") for o in sonnet["then"]["options"]], ["high", "xhigh", "max"])

    def test_stay_asks_whether_to_ask_again(self):
        stay = self.choice(self.check(SONNET), "Stay")
        self.assertEqual(stay["label"], "Stay on Sonnet at medium")
        self.assertEqual(stay["then"], {"question": "Ask about this again?", "header": "Model Router",
                                        "options": [{"label": "Ask again next session"}, {"label": self.NEVER, "check": "off"}]})
        self.assertEqual(self.choice(self.check(SONNET, "s2", locked=True), "Stay"), {"label": "Stay on Sonnet at medium"})

    def test_max_tier_filters_nothing(self):
        self.options(max_tier="haiku")
        self.assertEqual(self.labels(self.check("claude-haiku-5-5")), self.HAIKU)

    def test_no_usable_setup_asks_nothing(self):
        self.assertEqual(self.check("claude-haiku-5-5", policy={"availableModels": ["haiku"]}), {})
        self.assertEqual(self.check(SONNET, "s2", policy={"maxEffortLevel": "low"}), {})

    def test_max_effort_level_holds_the_efforts_and_drops_a_family_below_its_floor(self):
        caps = {"maxEffortLevel": "xhigh", "modelSettings": {SONNET: {"maxEffortLevel": "medium"}, OPUS: {"maxEffortLevel": "high"}}}
        answer = self.check("claude-haiku-5-5", user=caps)
        self.assertEqual(self.labels(answer), ["Opus (Recommended)", "Fable (the strongest model)", "Stay on Haiku at medium"])
        self.assertEqual(self.labels(self.choice(answer, "Opus")["then"]), ["medium (Recommended, Claude Code's default)", "high"])
        self.assertEqual(self.labels(self.choice(answer, "Fable")["then"])[-1], "xhigh")
        only = self.check("claude-haiku-5-5", "s2", user={"modelSettings": {SONNET: {"maxEffortLevel": "high"}}})
        self.assertEqual(self.choice(only, "Sonnet"), {"label": "Sonnet (at high effort)", "family": "sonnet", "model": "sonnet",
                                                       "done": "This session is now on Sonnet at high.",
                                                       "effort": "high"})  # one effort: no second step

    def test_the_effort_estimate_follows_claude_codes_order(self):
        def stay(**layers) -> str:
            store.save_entry(settings.SWITCHES, "s1", {})
            return self.choice(self.check(SONNET, **layers), "Stay")["label"]
        self.assertEqual(stay(), "Stay on Sonnet at medium")  # the model's default
        self.assertEqual(stay(user={"modelSettings": {"sonnet": {"effortLevel": "low"}}}), "Stay on Sonnet at low")
        self.assertEqual(stay(user={"effortLevel": "high"}), "Stay on Sonnet at medium")  # not for the current models
        self.assertEqual(stay(user={"modelSettings": {SONNET: {"effortLevel": "high"}}}, project={"effortLevel": "low"}),
                         "Stay on Sonnet at low")  # a project file outranks the user's
        self.assertEqual(stay(policy={"effortLevel": "medium"}, local={"modelSettings": {SONNET: {"effortLevel": "low"}}}),
                         "Stay on Sonnet at medium")
        self.assertEqual(stay(policy={}, local={}, user={"modelSettings": {SONNET: {"effortLevel": "high"}}},
                              project={"maxEffortLevel": "medium"}), "Stay on Sonnet at medium")
        self.options(CLAUDE_CODE_EFFORT_LEVEL="medium")
        self.assertEqual(stay(user={"modelSettings": {SONNET: {"effortLevel": "low"}}}, project={}), "Stay on Sonnet at medium")

    def test_an_effort_the_environment_pins_is_never_switched(self):
        self.options(CLAUDE_CODE_EFFORT_LEVEL="medium")
        answer = self.check(SONNET)
        self.assertEqual(answer["options"][:2], [
            {"label": "Opus (Recommended)", "family": "opus", "model": "opus", "done": "This session is now on Opus at medium."},
            {"label": "Fable (the strongest model)", "family": "fable", "model": "fable",
             "done": "This session is now on Fable at medium."}])
        self.assertEqual(self.labels(answer)[2:], ["Stay on Sonnet at medium"])

    def test_an_effort_left_to_the_api_is_estimated_at_the_api_default(self):
        self.options(CLAUDE_CODE_EFFORT_LEVEL="auto")
        self.assertEqual(self.check(OPUS), {})  # medium, the API's default on Opus, meets its floor
        answer = self.check("claude-haiku-5-5", "s2")
        self.assertEqual(answer["options"][:2], [
            {"label": "Opus (Recommended)", "family": "opus", "model": "opus", "done": "This session is now on Opus at medium."},
            {"label": "Fable (the strongest model)", "family": "fable", "model": "fable", "done": "This session is now on Fable at high."}])
        self.assertEqual(self.labels(answer)[2:], ["Sonnet (at high effort)", "Stay on Haiku at medium"])
        self.assertEqual(self.check(SONNET, "s3"), {})  # high, the API's default on Sonnet, meets its floor

    def test_unset_and_any_case_of_the_variable_read_the_same(self):
        for i, value in enumerate(("unset", "AUTO")):
            self.options(CLAUDE_CODE_EFFORT_LEVEL=value)
            self.assertEqual(self.check(SONNET, f"s{i}"), {}, value)  # high meets the floor
        self.options(CLAUDE_CODE_EFFORT_LEVEL="High")
        self.assertEqual(session.effort_on(snapshot("high"), SONNET), "high")

    def test_the_default_effort_follows_the_models_version(self):
        # model-config.md#adjust-effort-level and build-with-claude/effort: medium only from Opus 5.5, Sonnet 5.5,
        # Haiku 5.5 and Fable 5.2 in Claude Code, and on Opus 5.5 and Haiku 5.5 in the API; Haiku 4.5 takes no effort.
        models = (OPUS, "claude-opus-5", SONNET, "claude-sonnet-5", "claude-haiku-5-5", "claude-haiku-4-5-20251001",
                  "claude-fable-5-2", "claude-fable-5-1")
        def efforts() -> list:
            return [session.effort_on(snapshot(), model) for model in models]
        self.assertEqual(efforts(), ["medium", "high", "medium", "high", "medium", None, "medium", "high"])
        self.options(CLAUDE_CODE_EFFORT_LEVEL="auto")
        self.assertEqual(efforts(), ["medium", "high", "high", "high", "medium", None, "high", "high"])
        # Sonnet 5.6 is the first Sonnet the API runs at medium (build-with-claude/effort#default-effort-level).
        self.assertEqual([session.effort_on(snapshot(), m) for m in ("claude-sonnet-5-6", "claude-opus-5-6")], ["medium", "medium"])

    def test_an_earlier_model_takes_its_own_default_or_none_outside_claude_codes_effort_table(self):
        # model-config.md#adjust-effort-level: Opus 4.7 defaults to xhigh, and a model missing from the table takes none.
        models = ("claude-opus-4-8", "claude-opus-4-7", "us.anthropic.claude-opus-4-7-v1:0", "claude-opus-4-6",
                  "claude-sonnet-4-6", "claude-opus-4-5", "claude-sonnet-4-5", "claude-fable-5")
        def efforts() -> list:
            return [session.effort_on(snapshot(), model) for model in models]
        self.assertEqual(efforts(), ["high", "xhigh", "xhigh", "high", "high", None, None, "high"])
        self.options(CLAUDE_CODE_EFFORT_LEVEL="auto")  # the API's default is high on each model that takes effort
        self.assertEqual(efforts(), ["high", "high", "high", "high", "high", None, None, "high"])
        self.options(CLAUDE_CODE_EFFORT_LEVEL="unset")
        modpath.start({"session_id": "s1", "settings": {"policy": {"maxEffortLevel": "high"}}})
        self.assertEqual(session.effort_on(snapshot(), "claude-opus-4-7"), "high")  # Claude Code's xhigh, held to the cap

    def test_a_claude_3_id_is_estimated_with_no_effort_and_as_older_than_its_familys_newest(self):
        modpath.start({"session_id": "s1", "settings": {"user": {"effortLevel": "high"}}})
        self.assertTrue(session.check(snapshot(), "claude-3-5-haiku-20241022"))
        self.assertEqual(store.load_entry(settings.SWITCHES, "s1")["estimate"],
                         {"model": "haiku", "effort": None, "recommended": False})
        self.assertTrue(session.older(snapshot(), "claude-3-5-haiku-20241022"))

    def test_a_sonnet_5_6_session_left_to_the_api_runs_at_medium_so_it_is_offered_the_setups(self):
        self.options(CLAUDE_CODE_EFFORT_LEVEL="auto")
        self.assertTrue(self.check("claude-sonnet-5-6"))
        self.assertEqual(store.load_entry(settings.SWITCHES, "s1")["estimate"],
                         {"model": "sonnet", "effort": "medium", "recommended": False})

    def test_an_effort_left_to_the_api_under_a_cap_is_estimated_at_the_cap(self):
        self.options(CLAUDE_CODE_EFFORT_LEVEL="auto")
        self.assertEqual(self.check(SONNET, policy={"maxEffortLevel": "low"}), {})  # nothing is offered under the cap
        self.assertEqual(store.load_entry(settings.SWITCHES, "s1")["estimate"],
                         {"model": "sonnet", "effort": "low", "recommended": False})

    def test_an_effort_the_session_already_saves_for_a_model_needs_no_effort_command(self):
        answer = self.check(SONNET, user={"modelSettings": {OPUS: {"effortLevel": "high"}}})
        self.assertEqual([o.get("effort") for o in self.choice(answer, "Opus")["then"]["options"]], ["medium", None, "xhigh", "max"])

    def test_a_lagging_alias_sends_the_newest_id_or_is_left_out(self):
        os.environ["AI_AGENT"] = "claude-code_2-1-351_harness"
        self.options(CLAUDE_CODE_USE_BEDROCK="1")
        low = {"user": {"modelSettings": {OPUS: {"effortLevel": "low"}}}}
        answer = self.check(OPUS, **low)
        self.assertEqual([(o["label"], o.get("model")) for o in answer["options"][:3]],
                         [("Opus (Recommended)", None), ("Fable (the strongest model)", "fable"),
                          ("Sonnet (at high effort or higher)", SONNET)])
        answer = self.check(OPUS, "s2", **low, policy={"availableModels": ["opus", "fable", "sonnet", "claude-sonnet-4-5"]})
        self.assertEqual(self.labels(answer), ["Opus (Recommended)", "Fable (the strongest model)", "Stay on Opus at low"])

    def test_a_session_on_an_older_model_of_its_family_is_below_the_setups_and_is_offered_the_newest(self):
        os.environ["AI_AGENT"] = "claude-code_2-1-351_harness"
        self.options(CLAUDE_CODE_USE_BEDROCK="1")  # where the sonnet alias runs Sonnet 4.5
        for session_id, model in (("alias", "sonnet"), ("id", "us.anthropic.claude-sonnet-4-5-20250929-v1:0")):
            answer = launched_at("xhigh", session_id, model)
            self.assertEqual(self.choice(answer, "Sonnet").get("model"), SONNET, model)
        self.assertEqual(launched_at("xhigh", "newest", SONNET), {})
        session.observe(snapshot("seen"), "sonnet", "xhigh")
        self.assertFalse(store.load_entry(settings.SWITCHES, "seen")["setup"]["recommended"])
        self.options(CLAUDE_CODE_USE_BEDROCK="0")  # the Anthropic API's alias runs the newest
        answer = launched_at("xhigh", "api", "claude-sonnet-4-5")
        self.assertEqual(self.choice(answer, "Sonnet").get("model"), "sonnet")
        self.assertEqual(launched_at("xhigh", "api-alias", "sonnet"), {})

    def test_the_sessions_own_alias_is_estimated_as_the_model_the_provider_runs(self):
        # model-config.md alias table; the mod rewrites Agent calls, never the session's own model.
        rows = {"BEDROCK": {"sonnet": None, "haiku": None}, "ANTHROPIC_AWS": {"sonnet": "high", "haiku": None},
                "ANTHROPIC_GOOGLE_CLOUD": {"sonnet": "medium", "haiku": None}, "VERTEX": {"sonnet": "medium", "haiku": None},
                "FOUNDRY": {"sonnet": "medium", "haiku": None}, "MANTLE": {"sonnet": "high", "haiku": None}, None: {}}
        for provider, lagging in rows.items():
            with self.subTest(provider=provider), mock.patch.dict(os.environ, {f"CLAUDE_CODE_USE_{provider}": "1"} if provider else {}):
                for alias in ("opus", "sonnet", "haiku", "fable"):
                    session_id = f"{provider}-{alias}"
                    session.check(snapshot(session_id), alias)
                    self.assertEqual(store.load_entry(settings.SWITCHES, session_id)["estimate"]["effort"],
                                     lagging.get(alias, "medium"), alias)
                if provider != "MANTLE":  # an Agent call on a lagging alias still sends the newest ID
                    self.assertEqual(snapshot().runs_as("haiku"), "claude-haiku-5-5")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_USE_BEDROCK": "1"}):
            answer = session.check(snapshot("stay"), "haiku")
            self.assertEqual(self.labels(answer)[-1], "Stay on Haiku")
            self.assertEqual(report.status(snapshot("stay"))["text"].splitlines()[1],
                             "session: haiku (below the recommended setups), estimated before the first request")

    def test_on_mantle_a_bare_alias_is_the_newest_model_so_a_recommended_effort_asks_nothing(self):
        self.options(CLAUDE_CODE_USE_MANTLE="1")
        self.assertEqual(launched_at("xhigh", "xhigh", "sonnet"), {})
        session.observe(snapshot("seen"), "sonnet", "xhigh")
        self.assertTrue(store.load_entry(settings.SWITCHES, "seen")["setup"]["recommended"])
        medium = launched_at("medium", "medium", "sonnet")
        self.assertEqual([(o["label"], o.get("model")) for o in medium["options"]],
                         [("Opus (Recommended)", "opus"), ("Fable (the strongest model)", "fable"),
                          ("Sonnet (at high effort or higher)", None), ("Stay on Sonnet at medium", None)])
        haiku = launched_at("xhigh", "haiku", "haiku")
        # Mantle's haiku alias runs Haiku 4.5, which takes no effort.
        self.assertEqual([o["label"] for o in haiku["options"]], ["Opus (Recommended)", "Fable (the strongest model)", "Stay on Haiku"])
        self.assertTrue(launched_at("xhigh", "id", "claude-sonnet-4-5"))  # an older full ID still counts as older

    def test_routing_off_the_option_off_or_an_unknown_model_asks_nothing(self):
        self.assertEqual(self.check("gpt-5", "a"), {})
        settings.switch("b", "off")
        self.assertEqual(self.check(SONNET, "b"), {})
        self.options(session_check="off")
        self.assertEqual(self.check(SONNET, "c"), {})
        self.options(session_check="ask", routing_mode="off")
        self.assertEqual(self.check(SONNET, "d"), {})

    def test_it_asks_once_per_session(self):
        self.assertTrue(self.check(SONNET))
        self.assertEqual(self.check(SONNET), {})  # the reload a don't-ask-again write causes runs the check again
        self.assertTrue(self.check(SONNET, "s2"))
        self.assertEqual(session.check(snapshot(None), SONNET), {})

    def test_a_request_records_the_exact_setup(self):
        self.assertEqual(self.check(OPUS), {})
        self.assertEqual(store.load_entry(settings.SWITCHES, "s1")["estimate"],
                         {"model": "opus", "effort": "medium", "recommended": True})
        session.observe(snapshot(), SONNET, "medium")  # the estimate missed: no question mid-work
        entry = store.load_entry(settings.SWITCHES, "s1")
        self.assertEqual(entry["setup"], {"model": "sonnet", "effort": "medium", "recommended": False})
        self.assertEqual(self.check(SONNET), {})
        session.observe(snapshot(), "x", None)
        session.observe(snapshot(None), SONNET, "high")
        self.assertEqual(store.load_entry(settings.SWITCHES, "s1")["setup"]["model"], "sonnet")


class ModCommands(Sandbox):
    def setUp(self):
        super().setUp()
        self.payloads = json.loads((FIXTURES / "mod-payloads.json").read_text(encoding="utf-8"))

    def test_status_answers_the_line_the_text_and_whether_routing_is_on(self):
        out = hooks.HANDLERS["mod-status"](self.payloads["mod-status"])
        self.assertEqual(set(out), {"ok", "line", "text", "routing", "view"})
        self.assertIs(out["routing"], True)
        self.assertIn("session: opus at medium", out["text"])

    def test_a_switch_answers_its_reply(self):
        out = hooks.HANDLERS["mod-status"]({"session_id": "s1", "routing": "off"})
        self.assertEqual((out["line"], out["routing"], out["reply"]),
                         ("off (this session)", False, "Routing is off for this session. To keep it off, set Routing mode in /config."))
        out = hooks.HANDLERS["mod-status"]({"session_id": "s1", "routing": "on"})
        self.assertEqual((out["routing"], out["reply"]), (True, "Routing is on, as Routing mode in /config sets it."))
        self.assertNotIn("reply", hooks.HANDLERS["mod-status"]({"session_id": "s1", "routing": "maybe"}))

    def test_check_answers_the_question_and_end_forgets_the_session(self):
        # A session that runs as an agent is asked nothing: its model came from whoever started it.
        as_agent = {**self.payloads["mod-check"], "agent_type": "model-router:implementer"}
        self.assertEqual(hooks.HANDLERS["mod-check"](as_agent), {"ok": True})
        out = hooks.HANDLERS["mod-check"](self.payloads["mod-check"])
        self.assertEqual(out["ok"], True)
        self.assertEqual(out["options"][-1], {"label": "Stay on Sonnet at medium"})  # the fixture's option is locked
        self.assertEqual(hooks.HANDLERS["mod-check"](self.payloads["mod-check"]), {"ok": True})
        self.assertEqual(hooks.HANDLERS["mod-end"](self.payloads["mod-end"]), {"ok": True})
        self.assertEqual(store.load_entry(settings.SWITCHES, "s1"), {})

    def test_entries_older_than_a_day_are_dropped_on_the_next_write(self):
        settings.switch("old", "off")
        self.advance(settings.SWITCH_KEPT + 60)
        settings.switch("s1", "off")
        self.assertEqual(store.load_entry(settings.SWITCHES, "old"), {})
