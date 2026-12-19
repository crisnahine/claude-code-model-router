"""A call that nothing names a model for: the router picks its level from what the agent can do, never its brief."""
from __future__ import annotations

import os

from support import (HAIKU, LOOKUP, PLUGIN, Sandbox, agents, cfg, health, hooks, ladder, modpath, report,
                               router, settings, spawn)
from modelrouter.config import Level

READER = "tools: Read, Grep, Glob\n"
BRIEF = "make the parser keep quoted fields whole"
OPUS = "claude-opus-5-5"


class AgentTools(Sandbox):
    def parsed(self, extra: str) -> dict:
        self.agent("probe", extra=extra)
        return agents.find("probe", self.project)

    def test_none_of_the_plugins_own_agents_can_start_an_agent(self):
        # The Agent tool's description tells its reader to hand work out, and an agent with that tool reads it too.
        for path in sorted((PLUGIN / "agents").glob("*.md")):
            with self.subTest(agent=path.stem):
                found = agents.parse(path, "plugin")
                self.assertTrue("Agent" in (found["disallowed"] or ()) or "Agent" not in (found["tools"] or ["Agent"]))

    def test_the_tool_lists_are_read_in_every_frontmatter_form(self):
        self.assertEqual(self.parsed("tools: Read, Grep\n")["tools"], ["Read", "Grep"])
        self.assertEqual(self.parsed("tools: [Read, 'Bash(git status)']\n")["tools"], ["Read", "Bash(git status)"])
        self.assertEqual(self.parsed("tools:\n  - Read\n  - Edit\n")["tools"], ["Read", "Edit"])
        self.assertEqual(self.parsed("disallowedTools: Write, Edit\n")["disallowed"], ["Write", "Edit"])
        plain = self.parsed("")
        self.assertEqual((plain["tools"], plain["disallowed"]), (None, None))
        # Each form YAML reads and Claude Code takes (sub-agents.md: "a comma-separated string ... or a YAML list").
        forms = {
            "tools: Read, Bash  # runs the tests\n": ["Read", "Bash"],
            "tools: [Read, Bash] # a flow list with a comment\n": ["Read", "Bash"],
            "tools: [\n  Read,\n  Write\n]\n": ["Read", "Write"],
            "tools: [Read,  # the reader\n        Edit]\n": ["Read", "Edit"],
            "tools:\n  [Read, Bash]\n": ["Read", "Bash"],
            "tools:\n  - Read\n  - Edit  # fixes the code\n": ["Read", "Edit"],
            "tools:\n- Read\n- Bash\n": ["Read", "Bash"],
            "tools:\n  # a reader that can test\n  - Read\n\n  - 'Bash(git status)'\n": ["Read", "Bash(git status)"],
            "tools: \"Read, Bash\"\n": ["Read", "Bash"],
            "tools: 'Read, Edit' # quoted\n": ["Read", "Edit"],
            "tools: Agent(worker, researcher), Read, Bash\n": ["Agent(worker, researcher)", "Read", "Bash"],
            "tools: [\"Bash(git log, git diff)\", Read]\n": ["Bash(git log, git diff)", "Read"],
            "tools: mcp__github__*, Read\n": ["mcp__github__*", "Read"],
            "tools: Read, Grep\r\nmodel: haiku\r\n": ["Read", "Grep"],
            "disallowedTools: Write, Edit  # no file writes\n": ["Write", "Edit"],
        }
        for extra, tools in forms.items():
            with self.subTest(extra=extra):
                found = self.parsed(extra)
                self.assertEqual(found["disallowed" if extra.startswith("disallowed") else "tools"], tools)

    def test_a_tool_list_that_cant_be_read_with_confidence_counts_as_every_tool(self):
        # The safe side: every tool for `tools`, so the agent can change files, and nothing removed for `disallowedTools`.
        for extra in ("tools:\n", "tools: []\n", "tools: ~\n", "tools: null\n", "tools: true\n", "tools: >\n  Read\n",
                      "tools: |\n  Read\n", "tools: *readers\n", "tools: !!str Read\n", "tools: {Read: true}\n",
                      "tools: Read,\n  Grep\n", "tools: [Read, [Grep]]\n", "tools: [Read, Grep\n",
                      "tools:\n  - Read\n  - [Grep]\n", "tools:\n  - Read\n  Grep\n", "tools: Read Grep\n",
                      "tools: Bash(echo #x)\n"):
            with self.subTest(extra=extra):
                found = self.parsed(extra)
                self.assertIsNone(found["tools"])
                self.assertFalse(agents.read_only(found))
        found = self.parsed("tools: Read, Grep\ndisallowedTools: >\n  Bash\n")
        self.assertEqual((found["tools"], found["disallowed"], agents.read_only(found)), (["Read", "Grep"], None, True))
        self.assertFalse(agents.read_only(self.parsed("disallowedTools: [Edit, Write, NotebookEdit,\n")))
        self.assertIsNone(self.parsed('tools: "Read, Grep\n'))  # YAML reads none of it, so Claude Code skips the file

    def test_an_agent_whose_list_carries_a_comment_or_spans_lines_is_routed_by_the_tools_it_has(self):
        for extra in ("tools: Read, Bash  # runs the tests\n", "tools:\n  - Read\n  - Edit  # fixes the code\n",
                      "tools: [\n  Read,\n  Write\n]\n"):
            with self.subTest(extra=extra):
                self.agent("worker", extra=extra)
                self.assertEqual(self.decide("worker", BRIEF)["level"], "standard")

    def test_an_agent_reads_only_when_it_can_edit_write_or_run_nothing(self):
        reads = lambda extra: agents.read_only(self.parsed(extra))  # noqa: E731
        self.assertTrue(reads(READER))
        self.assertTrue(reads("tools: Read, WebFetch, mcp__docs__search\n"))
        for writes in ("tools: Read, Bash\n", "tools: Read, Bash(git status)\n", "tools: Edit\n", "tools: Write\n",
                       "tools: NotebookEdit\n", "tools: Read, PowerShell\n", "tools: Read, Monitor\n", ""):
            self.assertFalse(reads(writes), writes)
        self.assertTrue(reads("disallowedTools: Edit, Write, NotebookEdit, Bash, PowerShell, Monitor\n"))
        self.assertFalse(reads("disallowedTools: Edit, Write, NotebookEdit, Bash\n"))
        self.assertFalse(reads("disallowedTools: Edit, Write\n"))
        self.assertTrue(reads("disallowedTools: Edit, Write, NotebookEdit, Bash(rm:*), PowerShell, Monitor\n"))  # a scoped entry removes the tool
        self.assertTrue(reads("tools: Read, Bash\ndisallowedTools: Bash\n"))
        self.assertFalse(reads("tools: Read, Grep\nmemory: project\n"))  # memory adds Write and Edit
        self.assertTrue(reads("tools: Read, Grep\nmemory: project\ndisallowedTools: Write, Edit\n"))
        self.assertFalse(reads("tools: Read, Grep\nmemory: project\ndisallowedTools: Write\n"))
        self.assertFalse(reads("tools: Read, Grep\nmemory: project\ndisallowedTools: Edit\n"))
        given = agents._given("x", '{"x": {"tools": ["Read"], "memory": "user"}}', self.project, {})
        self.assertFalse(agents.read_only(given))
        # A value Claude Code may not take still counts as a memory field; only a missing or null one doesn't.
        for memory, only_reads in (("false", False), ("null", True)):
            given = agents._given("x", '{"x": {"tools": ["Read"], "memory": %s}}' % memory, self.project, {})
            self.assertEqual(agents.read_only(given), only_reads, memory)
        for builtin, only_reads in (("Explore", True), ("Plan", True), ("general-purpose", False), ("claude", False)):
            self.assertEqual(agents.read_only(agents.find(builtin, self.project)), only_reads, builtin)
        self.assertFalse(agents.read_only({"source": "workflow", "name": "stage", "model": None}))
        for role, only_reads in (("scout", True), ("reviewer", True), ("architect", True), ("verifier", False),
                                 ("implementer", False)):
            self.assertEqual(agents.read_only(agents.find(f"model-router:{role}", self.project)), only_reads, role)


class UnnamedCalls(Sandbox):
    def setUp(self):
        super().setUp()
        self.session_on(OPUS)
        self.agent("reader", extra=READER)
        self.agent("writer")
        self.config = cfg.shipped()

    def at(self, level: Level) -> tuple:
        return ladder.model_for(self.config, level), ladder.effort(self.config, level)

    def mod(self, agent: str, kind: str = "subagent", parent: str = OPUS, **extra) -> dict | None:
        return modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": parent, "kind": kind,
                              "tool_input": {"subagent_type": agent, "prompt": BRIEF, **extra}})

    def test_an_agent_that_only_reads_runs_at_lookup_and_any_other_at_standard(self):
        for agent, level, why in (("reader", Level.lookup, "no model is named, and this agent only reads: lookup"),
                                  ("Explore", Level.lookup, "no model is named, and this agent only reads: lookup"),
                                  ("writer", Level.standard, "no model is named, and this agent can change files: standard"),
                                  ("general-purpose", Level.standard,
                                   "no model is named, and this agent can change files: standard")):
            with self.subTest(agent):
                out = self.pre(agent, BRIEF)
                self.assertEqual((out["updatedInput"]["model"], out["updatedInput"]["effort"]), self.at(level))
                row = self.ledger()[-1]
                self.assertEqual((row["action"], row["level"], row["source"]), ("rewrite", level, "router"))
                self.assertTrue(row["reason"].startswith(why), row["reason"])
                self.assertIn(why, out["additionalContext"])

    def test_the_pick_never_reads_the_brief(self):
        for brief in (LOOKUP, "investigate why auth is flaky and redesign it across every service"):
            d = self.decide("writer", brief)
            self.assertEqual((d["model"], d["effort"], d["level"]), (*self.at(Level.standard), "standard"), brief)

    def test_a_model_from_anywhere_else_wins_over_the_pick(self):
        self.agent("pinned", "sonnet", extra=READER)
        self.assertEqual(self.decide("pinned", BRIEF)["source"], "pin")
        self.assertEqual(self.decide("reader", BRIEF, model="opus")["source"], "caller")
        self.override({"agents": {"reader": {"model": "fable"}}}, user=True)
        self.assertEqual(self.decide("reader", BRIEF)["source"], "rule")
        self.override({"agents": {"reader": {"level": "complex"}}}, user=True)  # a rule's level raises the pick
        d = self.decide("reader", BRIEF)
        self.assertEqual((d["source"], d["level"], d["model"]), ("rule", "complex", self.at(Level.complex)[0]))
        self.override({})
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="sonnet")
        d = self.decide("reader", BRIEF)  # the variable's model, named on the call for a project's agent
        self.assertEqual((d["action"], d["model"]), ("rewrite", "sonnet"))
        # The variable alone doesn't move the built-in Explore and Plan (sub-agents.md), so they keep the pick.
        for builtin in ("Explore", "Plan"):
            d = self.decide(builtin, BRIEF)
            self.assertEqual((d["source"], d["level"], d["model"]), ("router", "lookup", self.at(Level.lookup)[0]), builtin)
            self.assertNotIn("CLAUDE_CODE_SUBAGENT_MODEL", d["reason"])
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="opus", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.assertIn("CLAUDE_CODE_SUBAGENT_MODEL_FORCE", self.decide("reader", BRIEF)["reason"])

    def test_a_workflow_pin_wins_over_the_pick_for_a_stage(self):
        self.options(CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="sonnet")
        answer = self.mod("stage", kind="workflow")
        self.assertNotEqual(answer.get("model"), "haiku")
        self.assertIn("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", answer["reason"])

    def test_an_unfound_agent_and_a_fork_get_a_model_and_only_routing_off_or_your_rule_for_your_agent_leaves_one(self):
        for agent in ("mystery:agent", "fork"):
            self.assertEqual(self.decide(agent, BRIEF)["action"], "rewrite", agent)
        self.assertEqual(self.decide("nobody", BRIEF)["action"], "rewrite")  # only Claude Code may know it
        self.override({"agents": {"reader": {"route": False}, "mine": {"route": False}}}, user=True)
        self.assertEqual(self.decide("reader", BRIEF)["action"], "rewrite")  # a project file of that name
        self.agent("mine", folder=self.home / "agents")
        self.assertEqual(self.decide("mine", BRIEF)["action"], "keep")
        self.override({})
        self.options(routing_mode="off")
        self.assertEqual(self.decide("reader", BRIEF)["action"], "keep")

    def test_the_pick_is_held_to_the_cap_the_allowlist_health_and_the_session_floor(self):
        self.route_around("haiku")
        d = self.decide("reader", BRIEF)
        self.assertEqual((d["model"], d["effort"]), ("sonnet", "medium"))
        self.assertIn("haiku is over the cap or unavailable here", d["reason"])
        self.session_on(OPUS, "s2")
        modpath.start({"session_id": "s2", "settings": {"user": {"availableModels": ["opus", "fable"]}}})
        self.assertEqual(self.decide("reader", BRIEF, session_id="s2")["model"], "opus")
        health.ran("haiku", HAIKU, "haiku", forced=False)
        self.session_on(HAIKU, "s3")
        hook_input = {**self.call("reader", BRIEF, session_id="s3"), "effort": {"level": "xhigh"}}
        snap = settings.Snapshot(hook_input)
        d = router.decide(spawn.facts(hook_input, snap), snap.registry, snap.options)
        self.assertEqual((d["model"], d["effort"]), ("haiku", "xhigh"))  # the session's own model, at its level
        self.assertIn("at least the session's xhigh", d["reason"])

    def test_an_agents_own_effort_is_kept(self):
        self.agent("careful", extra=READER + "effort: max\n")
        d = self.decide("careful", BRIEF)
        self.assertEqual((d["model"], d["effort"]), ("haiku", None))

    def test_the_mod_routes_subagents_teammates_and_workflow_stages(self):
        self.assertEqual((self.mod("reader")["model"], self.mod("reader")["effort"]), self.at(Level.lookup))
        self.assertEqual((self.mod("stage", kind="workflow")["model"], self.mod("stage", kind="workflow")["effort"]),
                         self.at(Level.standard))
        # A teammate keeps one model for all its tasks, so it starts no lower than standard.
        for agent in ("reader", "writer", "auditor"):
            answer = self.mod(agent, kind="teammate")
            self.assertEqual((answer["model"], answer["effort"]), self.at(Level.standard), agent)
        self.assertIn("a teammate starts no lower than standard", self.mod("reader", kind="teammate")["reason"])

    def test_a_nested_call_on_the_fallback_is_routed_too(self):
        hook_input = {**self.call("reader", BRIEF), "agent_id": "sub1"}
        snap = settings.Snapshot(hook_input)
        d = router.decide(spawn.facts(hook_input, snap), snap.registry, snap.options)
        self.assertEqual((d["action"], d["model"], d["effort"]), ("rewrite", *self.at(Level.lookup)))

    def test_the_mod_and_the_fallback_decide_the_same_unnamed_call(self):
        self.agent("careful", extra="effort: low\n")
        for parent in (OPUS, HAIKU):
            self.session_on(parent)
            for agent in ("reader", "writer", "careful", "Explore", "Plan", "general-purpose"):
                for extra in ({}, {"effort": "xhigh"}):
                    with self.subTest(parent=parent, agent=agent, **extra):
                        fallback = self.pre(agent, BRIEF, **extra)
                        row = self.ledger()[-1]
                        self.mod(agent, parent=parent, **extra)
                        seen = {"fallback": row, "mod": self.ledger()[-1]}
                        self.assertEqual((seen["fallback"]["via"], seen["mod"]["via"]), ("fallback", "mod"))
                        picked = {path: (r["action"], r.get("model"), r.get("effort"), r["level"], r["source"],
                                         r["reason"]) for path, r in seen.items()}
                        self.assertEqual(picked["fallback"], picked["mod"])
                        self.assertEqual(picked["mod"][4], "router")
                        if fallback:
                            self.assertEqual(fallback["updatedInput"].get("model"), picked["fallback"][1])

    def test_a_redo_of_an_unnamed_call_climbs_from_what_it_ran_at(self):
        self.pre("reader", BRIEF, description="Find quoting")
        self.done("reader", BRIEF, "claude-haiku-5-5", description="Find quoting")
        again = self.decide("reader", BRIEF, description="Redo: find quoting")
        self.assertEqual((again["model"], again["effort"], again["escalated_from"]), ("haiku", "high", "lookup"))
        self.assertIn("(haiku at medium): one effort step up on haiku", again["reason"])
        unmarked = self.decide("writer", BRIEF, description="Redo: parser fix")  # nothing on record
        self.assertEqual((unmarked["model"], unmarked["effort"], unmarked["escalated_from"]), ("sonnet", "high", "standard"))
        self.assertIn("the run it would get unmarked (sonnet at medium)", unmarked["reason"])

    def test_explain_shows_the_pick(self):
        snap = settings.Snapshot({"session_id": "s1", "cwd": str(self.project)})
        text = report.explain(snap, BRIEF, "reader")
        self.assertIn("Level: **lookup**", text)
        self.assertIn("Why: no model is named, and this agent only reads: lookup.", text)
        self.assertIn("else at the level its tools put it", self.out("policy"))


SESSIONS = {"haiku": HAIKU, "sonnet": "claude-sonnet-5-5", "opus": OPUS, "fable": "claude-fable-5-2", None: None}
STANDARD, SONNET, HAIKU_HIGH = ("sonnet", "medium"), ("sonnet", "low"), ("haiku", "high")
UNNAMED = {"needs": 2, "effort": "low"}


def first_runs(test: Sandbox, table: dict) -> None:
    for n, (session, row) in enumerate(table.items()):
        for tier, expected in zip((None, "haiku", "sonnet", "opus"), row):
            with test.subTest(session=session, max_tier=tier):
                os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
                if tier:
                    test.options(max_tier=tier)
                sid = f"t{n}"
                if SESSIONS[session]:
                    test.session_on(SESSIONS[session], sid)
                d = test.decide("writer", BRIEF, session_id=sid)
                test.assertEqual((d["model"], d["effort"], d["level"], d["source"]), (*expected, "standard", "router"))


def redo_chain(test: Sandbox, sid: str = "s1") -> list:
    """The first run of an unnamed call and the three redos after it."""
    steps = []
    for description in ("Fix quoting", *["Redo: fix quoting"] * 3):
        out = test.pre("writer", BRIEF, description=description, session_id=sid)["updatedInput"]
        steps.append((out["model"], out.get("effort")))
        test.done("writer", BRIEF, f"claude-{out['model']}-5-5", description=description, session_id=sid)
    return steps


def note(test: Sandbox) -> str:
    return hooks.mod_start({"session_id": "s1", "cwd": str(test.project)})["delegate"]["note"]


class NonStringFields(Sandbox):
    """A workflow script can send a `model` or `effort` that is no string; the call is read as naming nothing."""

    def test_a_model_or_effort_that_is_no_string_is_read_as_named_nothing(self):
        self.agent("helper", model="sonnet")
        for field in ("model", "effort"):
            for bad in (5, True, ["opus"], {"a": 1}, None):
                with self.subTest(field=field, bad=bad):
                    out = hooks.pre_agent(self.call("helper", BRIEF, **{field: bad}))
                    self.assertEqual(out["hookSpecificOutput"]["updatedInput"].get("model"), "sonnet")

    def test_the_mod_path_reads_it_the_same_way(self):
        self.agent("helper", model="sonnet")
        for bad in (5, ["opus"]):
            with self.subTest(bad=bad):
                answer = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": OPUS, "kind": "subagent",
                                        "tool_input": {"subagent_type": "helper", "prompt": BRIEF, "model": bad}})
                self.assertEqual(answer["model"], "sonnet")

    def test_a_model_that_is_a_string_still_counts(self):
        self.agent("helper", model="sonnet")
        out = hooks.pre_agent(self.call("helper", BRIEF, model="haiku"))
        self.assertEqual(out["hookSpecificOutput"]["updatedInput"].get("model"), "haiku")


class UnnamedAsShipped(Sandbox):
    """With no `unnamed` setting, a call that names neither runs at standard in every session."""

    def setUp(self):
        super().setUp()
        self.agent("writer")

    def test_each_session_and_max_tier_runs_at_standard(self):
        first_runs(self, {session: (HAIKU_HIGH,) * 4 if session == "haiku" else (STANDARD, HAIKU_HIGH, STANDARD, STANDARD)
                          for session in SESSIONS})

    def test_a_redo_climbs_from_standard(self):
        for n, session in enumerate((OPUS, "claude-fable-5-2")):
            with self.subTest(session=session):
                self.session_on(session, f"r{n}")
                self.assertEqual(redo_chain(self, f"r{n}"), [STANDARD, ("sonnet", "high"), ("opus", "medium"), ("opus", "high")])

    def test_the_shipped_registry_has_no_setting_and_an_odd_one_is_none(self):
        self.assertNotIn("unnamed", cfg.base_config())
        for value in (None, "medium", [], {"needs": "x", "effort": "medium"}, {"needs": 2, "effort": "turbo"},
                      {"needs": 2}):
            with self.subTest(value=value):
                self.override({"unnamed": value}, user=True)
                self.assertIsNone(settings.Snapshot({"session_id": "s1", "cwd": str(self.project)}).registry.unnamed)
        self.assertNotIn("unnamed", self.out("policy"))
        self.assertNotIn("sonnet at low", note(self).lower())

    def test_a_projects_setting_changes_nothing(self):
        self.session_on(OPUS)
        for user in ({}, {"unnamed": UNNAMED}):
            without = self.decide("writer", BRIEF)
            for value in ({"needs": 4, "effort": "max"}, {"needs": 3, "effort": "xhigh"}, UNNAMED):
                with self.subTest(user=user, value=value):
                    self.override(user, user=True)
                    self.override({"unnamed": value})
                    d = self.decide("writer", BRIEF)
                    self.assertEqual((d["model"], d["effort"]), (without["model"], without["effort"]))
                    self.override({})
            self.override({"unnamed": UNNAMED}, user=True)


class UnnamedValues(Sandbox):
    """A malformed `unnamed` value is dropped with one problem line that names the setting."""

    def registry(self, value: object):
        self.override({"unnamed": value}, user=True)
        return settings.Snapshot({"session_id": "s1", "cwd": str(self.project)}).registry

    def test_a_value_that_is_not_an_object_or_is_malformed_is_dropped_with_one_line(self):
        for value in ("x", [1], 3, True, {}, {"needs": 2}, {"effort": "medium"}, {"needs": "2", "effort": "medium"},
                      {"needs": 2, "effort": "nope"}, {"needs": True, "effort": "medium"}):
            with self.subTest(value=value):
                reg = self.registry(value)
                self.assertIsNone(reg.unnamed)
                self.assertEqual(len(reg.problems), 1)
                self.assertIn("unnamed", reg.problems[0])

    def test_a_needs_outside_the_model_strengths_is_dropped_with_one_line(self):
        for needs in (99, 0, -1):
            with self.subTest(needs=needs):
                reg = self.registry({"needs": needs, "effort": "medium"})
                self.assertIsNone(reg.unnamed)
                self.assertEqual(len(reg.problems), 1)
                self.assertIn("unnamed", reg.problems[0])

    def test_a_projects_model_does_not_widen_the_range(self):
        self.override({"models": {"corp-llm-large": {"strength": 5}}})
        reg = self.registry({"needs": 5, "effort": "medium"})
        self.assertIsNone(reg.unnamed)
        self.assertEqual(reg.problems, (f"{cfg.USER_FILE}: unnamed needs 5 is outside the model strengths 1 to 4, dropped",))

    def test_a_needs_only_the_strongest_model_meets_is_dropped_with_one_line(self):
        for needs in (4, 3.5):
            with self.subTest(needs=needs):
                reg = self.registry({"needs": needs, "effort": "medium"})
                self.assertIsNone(reg.unnamed)
                self.assertEqual(reg.problems, (f"{cfg.USER_FILE}: unnamed needs {needs:g} runs on fable, the strongest "
                                                "model, so no session is above it, dropped",))

    def test_a_bad_effort_line_names_the_efforts(self):
        reg = self.registry({"needs": 2, "effort": "nope"})
        self.assertEqual(reg.problems, (f"{cfg.USER_FILE}: unnamed effort is not one of low, medium, high, xhigh, max, "
                                        "dropped",))

    def test_an_extra_key_is_ignored_with_no_line_as_under_levels_and_agents(self):
        reg = self.registry({**UNNAMED, "model": "opus"})
        self.assertEqual((reg.unnamed.needs, reg.unnamed.effort, reg.problems), (2, "low", ()))

    def test_the_weakest_and_the_second_strongest_model_strengths_are_kept(self):
        strengths = sorted(m.strength for m in cfg.shipped().models.values())
        for needs in (strengths[0], strengths[-2]):
            with self.subTest(needs=needs):
                reg = self.registry({"needs": needs, "effort": "medium"})
                self.assertIsNotNone(reg.unnamed)
                self.assertEqual(reg.problems, ())

    def test_an_absent_or_null_value_adds_no_line(self):
        for user in ({}, {"unnamed": None}):
            with self.subTest(user=user):
                self.override(user, user=True)
                reg = settings.Snapshot({"session_id": "s1", "cwd": str(self.project)}).registry
                self.assertIsNone(reg.unnamed)
                self.assertEqual(reg.problems, ())

    def test_a_well_formed_value_is_set_with_no_line(self):
        reg = self.registry(UNNAMED)
        self.assertIsNotNone(reg.unnamed)
        self.assertEqual(reg.problems, ())


class UnnamedSetting(Sandbox):
    """With the user's own `unnamed` setting, a call that names neither model nor effort, on an agent that can change
    files and names no model, runs on Sonnet at low in a session on a model stronger than Sonnet, when Sonnet is open
    and within max_tier."""

    # session: what a first run gets with max_tier unset, haiku, sonnet, opus
    TABLE = {"haiku": (HAIKU_HIGH, HAIKU_HIGH, HAIKU_HIGH, HAIKU_HIGH),
             "sonnet": (STANDARD, HAIKU_HIGH, STANDARD, STANDARD),
             "opus": (SONNET, HAIKU_HIGH, SONNET, SONNET),
             "fable": (SONNET, HAIKU_HIGH, SONNET, SONNET),
             None: (STANDARD, HAIKU_HIGH, STANDARD, STANDARD)}

    def setUp(self):
        super().setUp()
        self.agent("writer")
        self.agent("reader", extra=READER)
        self.mine()

    def mine(self, **values) -> None:
        self.override({"unnamed": UNNAMED, **values}, user=True)

    def picked(self, agent: str = "writer", session_id: str = "s1", **extra) -> tuple:
        d = self.decide(agent, BRIEF, session_id=session_id, **extra)
        return d["model"], d["effort"]

    def test_each_session_and_max_tier(self):
        first_runs(self, self.TABLE)
        self.assertIn("on sonnet at low in a session on a model stronger than sonnet", self.out("policy"))
        self.assertIn("sonnet at low at standard, in a session on a stronger model", note(self))

    def test_the_hook_and_the_mod_send_it(self):
        self.session_on(OPUS)
        out = self.pre("general-purpose", BRIEF)
        self.assertEqual((out["updatedInput"]["model"], out["updatedInput"]["effort"]), SONNET)
        answer = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": OPUS, "kind": "subagent",
                                "tool_input": {"subagent_type": "writer", "prompt": BRIEF}})
        self.assertEqual((answer["model"], answer["effort"]), SONNET)

    def test_a_users_standard_level_is_kept(self):
        self.session_on(OPUS)
        for level, expected in (({"effort": "high"}, ("sonnet", "high")), ({"needs": 1}, ("haiku", "medium")),
                                ({"effort": "medium"}, STANDARD), ({"needs": 2}, STANDARD),
                                ({"needs": 3}, ("opus", "medium"))):
            with self.subTest(level):
                self.mine(levels={"standard": level})
                self.assertEqual(self.picked(), expected)
        self.mine(levels={"lookup": {"needs": 3}})  # a raise below lifts standard with it
        self.assertEqual(self.picked(), ("opus", "medium"))

    def test_a_projects_standard_level_only_raises_it(self):
        self.session_on(OPUS)
        for level, expected in (({"needs": 2}, SONNET), ({"needs": 2, "effort": "high"}, ("sonnet", "high")),
                                ({"effort": "high"}, ("sonnet", "high")), ({"effort": "low"}, SONNET),
                                ({"effort": "xhigh"}, ("sonnet", "xhigh")), ({"needs": 3}, ("sonnet", "high"))):
            with self.subTest(level):
                self.override({"levels": {"standard": level}})
                self.assertEqual(self.picked(), expected)

    def test_sonnet_closed_by_the_lists_leaves_haiku_at_high(self):
        self.session_on(OPUS)
        modpath.start({"session_id": "s1", "settings": {"user": {"availableModels": ["haiku", "opus", "fable"]}}})
        self.assertEqual(self.picked(), HAIKU_HIGH)

    def standard_where(self, value: dict, session: str, lists: dict | None = None, **options) -> tuple:
        """A call the cap or the lists would move off the setting's model gets what it gets with no setting."""
        self.options(**options)
        self.session_on(session)
        if lists:
            modpath.start({"session_id": "s1", "settings": lists})
        self.override({}, user=True)
        without = self.picked()
        self.mine(unnamed=value)
        self.assertEqual(self.picked(), without)
        return without

    def test_a_cap_under_the_settings_model_runs_the_call_at_standard(self):
        self.assertEqual(self.standard_where({"needs": 3, "effort": "low"}, "claude-fable-5-2", max_tier="sonnet"),
                         STANDARD)
        self.assertNotIn("Your `unnamed` setting runs", self.out("policy"))
        self.assertIn("Your `unnamed` setting names opus, which isn't usable here, so a subagent call that names "
                      "neither model nor effort runs at standard.", self.out("policy"))
        self.assertNotIn("opus at low", note(self))
        self.assertEqual(self.standard_where(UNNAMED, OPUS, max_tier="haiku"), HAIKU_HIGH)

    def test_sonnet_denied_runs_the_call_at_standard(self):
        self.assertEqual(self.standard_where(UNNAMED, OPUS, {"policy": {"deniedModels": ["sonnet"]}}),
                         HAIKU_HIGH)
        self.assertNotIn("sonnet at low", note(self))

    def test_opus_left_out_of_available_models_runs_the_call_at_standard(self):
        self.assertEqual(self.standard_where({"needs": 3, "effort": "low"}, "claude-fable-5-2",
                                             {"user": {"availableModels": ["haiku", "sonnet"]}}), STANDARD)

    def test_the_settings_model_open_in_opus_and_fable_sessions(self):
        for session in (OPUS, "claude-fable-5-2"):
            with self.subTest(session=session):
                self.session_on(session)
                self.assertEqual(self.picked(), SONNET)
        self.mine(unnamed={"needs": 3, "effort": "low"})
        self.assertIn("(opus at low at standard, in a session on a stronger model)", note(self))

    def test_only_a_model_or_only_an_effort_keeps_the_fill_in(self):
        self.session_on(OPUS)
        self.assertEqual(self.picked(model="haiku"), ("haiku", "medium"))
        self.assertEqual(self.picked(model="sonnet"), ("sonnet", "medium"))
        self.assertEqual(self.picked(effort="medium"), ("sonnet", None))
        self.agent("steady", extra="effort: low\n")
        self.assertEqual(self.picked("steady"), ("sonnet", None))

    def test_a_rule_a_pin_or_the_variable_wins(self):
        self.session_on(OPUS)
        self.mine(agents={"writer": {"level": "standard"}})  # a level only raises the pick
        self.assertEqual(self.picked(), SONNET)
        self.mine(agents={"writer": {"level": "complex"}})
        self.assertEqual(self.picked(), ("opus", "high"))
        self.mine(agents={"writer": {"model": "haiku"}})
        self.assertEqual(self.picked(), ("haiku", "medium"))
        self.mine()
        for project, expected in (({"level": "standard"}, SONNET), ({"model": "haiku"}, SONNET),
                                  ({"model": "sonnet"}, SONNET), ({"level": "complex"}, ("sonnet", "xhigh"))):
            with self.subTest(project=project):  # a project's rule never runs the call weaker
                self.override({"agents": {"writer": project}})
                self.assertEqual(self.picked(), expected)
        self.override({})
        self.agent("pinned", "haiku")
        self.assertEqual(self.picked("pinned"), ("haiku", "medium"))
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="haiku")
        self.assertEqual(self.picked()[0], "haiku")  # the variable's model, named on the call for a project's agent

    def test_readers_teammates_workflow_stages_and_the_plugins_agents_are_unchanged(self):
        self.session_on(OPUS)
        self.assertEqual(self.picked("reader"), ("haiku", "medium"))
        for agent in ("writer", "reader"):
            answer = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": OPUS,
                                    "kind": "teammate", "tool_input": {"subagent_type": agent, "prompt": BRIEF}})
            self.assertEqual((answer["model"], answer["effort"]), STANDARD, agent)
        stage = modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": OPUS, "kind": "workflow",
                               "tool_input": {"subagent_type": "stage", "prompt": BRIEF}})
        self.assertEqual((stage["model"], stage["effort"]), STANDARD)
        for role in ("implementer", "verifier", "scout", "reviewer", "architect"):
            with self.subTest(role):
                d = self.decide(f"model-router:{role}", BRIEF)
                self.assertEqual(d["source"], "pin")
                self.assertNotEqual((d["model"], d["effort"]), SONNET)

    def test_a_redo_climbs_from_sonnet_at_low(self):
        self.session_on(OPUS)
        self.pre("writer", BRIEF, description="Fix quoting")
        self.done("writer", BRIEF, "claude-sonnet-5-5", description="Fix quoting")
        steps = []
        for _ in range(2):
            out = self.pre("writer", BRIEF, description="Redo: fix quoting")["updatedInput"]
            steps.append((out["model"], out.get("effort")))
            self.done("writer", BRIEF, f"claude-{out['model']}-5-5", description="Redo: fix quoting")
        self.assertEqual(steps[0], ("sonnet", "medium"))
        self.assertEqual(steps[1][0], "sonnet")
        unmarked = self.decide("writer", BRIEF, description="Redo: parser fix")  # nothing on record
        self.assertEqual((unmarked["model"], unmarked["effort"]), ("sonnet", "medium"))
        self.assertIn("the run it would get unmarked (sonnet at low)", unmarked["reason"])


class UnnamedCallNotes(Sandbox):
    def note(self, **env) -> str:
        self.options(**env)
        return hooks.mod_start({"session_id": "s1", "cwd": str(self.project)})["delegate"]["note"]

    def test_the_delegation_note_says_where_a_call_naming_neither_runs(self):
        self.assertIn("A call that names neither runs on its agent's own model, else at the level its tools put it.",
                      self.note())
        self.assertIn("A call that names neither runs on its agent's own model or CLAUDE_CODE_SUBAGENT_MODEL.",
                      self.note(CLAUDE_CODE_SUBAGENT_MODEL="sonnet"))

    def test_the_route_skill_names_the_pick(self):
        skill = (PLUGIN / "skills" / "route" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("the level its tools put it", skill)


class InheritingAgents(Sandbox):
    """`model: inherit` is the agent's own choice, the parent's model, which beats CLAUDE_CODE_SUBAGENT_MODEL (sub-
        agents.md, "Choose a model"); only a definition with no model field gets the pick."""

    def setUp(self):
        super().setUp()
        self.session_on(OPUS)
        self.agent("heir", "inherit", extra=READER, folder=self.home / "agents")  # the user's own inherit is kept

    def test_an_explicit_inherit_is_kept_apart_from_a_missing_model(self):
        heir = agents.find("heir", self.project)
        self.assertEqual((heir["model"], heir["inherits"]), (None, True))
        self.agent("plain")
        self.assertFalse(agents.find("plain", self.project)["inherits"])

    def test_an_agent_that_inherits_runs_on_the_parents_model_and_gets_no_pick(self):
        d = self.decide("heir", BRIEF)
        self.assertEqual((d["action"], d["model"], d["was"], d["level"]), ("rewrite", "opus", "opus", "complex"))
        self.assertIn("the agent's definition says inherit, so it runs on the parent's model, opus", d["reason"])
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="sonnet")  # step 2 beats the variable
        d = self.decide("heir", BRIEF)
        self.assertEqual((d["action"], d["model"], d["was"]), ("rewrite", "opus", "opus"))

    def test_an_agent_that_inherits_is_held_to_the_cap_and_raised_to_a_rules_level(self):
        self.options(max_tier="sonnet")
        d = self.decide("heir", BRIEF)
        self.assertEqual((d["action"], d["model"], d["effort"]), ("rewrite", "sonnet", "medium"))
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        self.session_on(HAIKU)
        self.override({"agents": {"heir": {"level": "complex"}}}, user=True)
        d = self.decide("heir", BRIEF)
        self.assertEqual((d["model"], d["source"], d["level"]), ("opus", "rule", "complex"))

    def test_a_redo_of_an_agent_that_inherits_climbs_from_the_parents_model(self):
        self.pre("heir", BRIEF, description="Find quoting")
        self.done("heir", BRIEF, OPUS, description="Find quoting")
        again = self.decide("heir", BRIEF, description="Redo: find quoting")
        self.assertEqual((again["model"], again["effort"], again["escalated_from"]), ("opus", "high", "complex"))


class RuleLevelsOnThePick(Sandbox):
    def setUp(self):
        super().setUp()
        self.session_on(OPUS)
        self.agent("reader", extra=READER)

    def test_a_users_level_rule_raises_the_pick_and_never_moves_it_to_the_parents_model(self):
        self.session_on("claude-fable-5-2")  # a parent that isn't opus, so the complex pick can't match it by chance
        for level, model, effort, source in (("lookup", "haiku", "medium", "router"),
                                             ("standard", "sonnet", "medium", "rule"),
                                             ("complex", "opus", "high", "rule")):
            with self.subTest(level):
                self.override({"agents": {"reader": {"level": level}}}, user=True)
                d = self.decide("reader", BRIEF)
                self.assertEqual((d["model"], d["effort"], d["level"], d["source"]), (model, effort, level, source))
