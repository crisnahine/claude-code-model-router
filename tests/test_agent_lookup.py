"""Tests for agent lookup: plugin manifests, and the agent files of a project and a user."""
from __future__ import annotations

import json
import time

from support import SLOWDOWN, Sandbox
from modelrouter import agents


class ManifestAgents(Sandbox):
    def install(self, manifest: dict | None, entry: dict | None = None):
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        root.mkdir(parents=True)
        if manifest is not None:
            (root / ".claude-plugin").mkdir()
            (root / ".claude-plugin" / "plugin.json").write_text(json.dumps(manifest))
        market = self.home / "plugins" / "marketplaces" / "market"
        (market / ".claude-plugin").mkdir(parents=True)
        (market / ".claude-plugin" / "marketplace.json").write_text(json.dumps(
            {"name": "market", "plugins": [{"name": "acme", "source": "./acme", **(entry or {})}]}))
        plugins = self.home / "plugins"
        (plugins / "known_marketplaces.json").write_text(json.dumps({"market": {"installLocation": str(market)}}))
        (plugins / "installed_plugins.json").write_text(json.dumps(
            {"version": 2, "plugins": {"acme@market": [{"installPath": str(root)}]}}))
        return root

    def test_agents_the_manifest_lists_are_found_and_replace_the_agents_folder(self):
        root = self.install({"name": "acme", "agents": ["./custom/reviewer.md"]})
        self.agent("reviewer", "opus", root / "custom")
        self.agent("stale", "haiku", root / "agents")
        self.assertEqual(agents.find("acme:reviewer", self.project)["model"], "opus")
        self.assertIsNone(agents.find("acme:stale", self.project))

    def test_agents_a_marketplace_entry_lists_are_found(self):
        root = self.install({"name": "acme"}, {"agents": "./extra/tester.md"})
        self.agent("tester", "sonnet", root / "extra")
        self.assertEqual(agents.find("acme:tester", self.project)["model"], "sonnet")

    def test_a_listed_agent_outside_the_plugin_root_is_skipped(self):
        root = self.install({"name": "acme", "agents": ["../../outside/reviewer.md", "./custom/tester.md"]})
        self.agent("reviewer", "opus", root.parent.parent / "outside")
        self.agent("tester", "sonnet", root / "custom")
        self.assertIsNone(agents.find("acme:reviewer", self.project))
        self.assertEqual(agents.find("acme:tester", self.project)["model"], "sonnet")


class SkippedAgentFiles(Sandbox):
    def test_a_null_model_is_no_model_and_a_quoted_one_is_a_name(self):
        folder = self.project / ".claude" / "agents"
        folder.mkdir(parents=True)
        for value, model in (("null", None), ("~", None), ("Null  # none", None), ('"null"', "null"), ("opus", "opus")):
            (folder / "probe.md").write_text(f"---\nname: probe\ndescription: does a job\nmodel: {value}\n---\nbody\n")
            found = agents.parse(folder / "probe.md", "project")
            self.assertEqual((found["model"], found["inherits"]), (model, False), value)

    def test_a_hash_stuck_to_null_makes_the_model_text_not_no_model(self):
        folder = self.project / ".claude" / "agents"
        folder.mkdir(parents=True)
        for value in ("null#x", "~#x", "Null#x"):
            (folder / "probe.md").write_text(f"---\nname: probe\ndescription: does a job\nmodel: {value}\n---\nbody\n")
            self.assertEqual(agents.parse(folder / "probe.md", "project")["model"], value, value)

    def test_a_quoted_model_with_an_escaped_quote_is_no_model_rather_than_a_wrong_one(self):
        folder = self.project / ".claude" / "agents"
        folder.mkdir(parents=True)
        for value in ("'it''s'", "'a''b' # c", '"a\\"b # c"', '"a\\" # b"'):
            (folder / "probe.md").write_text(f"---\nname: probe\ndescription: does a job\nmodel: {value}\n---\nbody\n")
            self.assertIsNone(agents.parse(folder / "probe.md", "project")["model"], value)

    def test_a_hash_is_a_comment_only_after_a_blank_and_outside_quotes(self):
        folder = self.project / ".claude" / "agents"
        folder.mkdir(parents=True)
        for value, name in (('"general-purpose#x"', "general-purpose#x"), ("'general-purpose#x'", "general-purpose#x"),
                            ("general-purpose#x", "general-purpose#x"), ("general-purpose # x", "general-purpose"),
                            ('"general-purpose" # x', "general-purpose"), ('"general-purpose', None),
                            ('"general-purpose"#x', None)):
            with self.subTest(value=value):
                (folder / "probe.md").write_text(f"---\nname: {value}\ndescription: does a job\nmodel: opus\n---\nbody\n")
                self.assertEqual((agents.parse(folder / "probe.md", "project") or {}).get("name"), name)
        (folder / "probe.md").write_text('---\nname: "general-purpose#x"\ndescription: does a job\nmodel: opus\n---\nbody\n')
        self.assertNotEqual((agents.find("general-purpose", self.project) or {}).get("source"), "project")

    def test_a_long_description_does_not_hide_the_agents_own_model_from_the_cap(self):
        self.agent("wordy", "opus", description="x" * 6400)
        self.assertEqual(agents.find("wordy", self.project)["model"], "opus")
        self.options(max_tier="sonnet")
        self.assertEqual(self.pre("wordy", "Fix the typo in README.")["updatedInput"]["model"], "sonnet")

    def test_a_project_file_with_no_name_is_skipped_so_a_user_agent_of_its_stem_is_found(self):
        folder = self.project / ".claude" / "agents"
        folder.mkdir(parents=True)
        (folder / "probe.md").write_text("---\ndescription: does a job\nmodel: haiku\n---\nbody\n")
        self.assertIsNone(agents.find("probe", self.project))
        self.agent("probe", "opus", self.home / "agents")
        found = agents.find("probe", self.project)
        self.assertEqual((found["source"], found["model"]), ("user", "opus"))

    def test_a_file_whose_name_claude_code_refuses_or_that_has_no_description_is_skipped(self):
        # sub-agents.md, "Subagent files Claude Code skips"
        folder = self.project / ".claude" / "agents"
        folder.mkdir(parents=True)
        # The name and description forms are as Claude Code 2.1.345 and 2.1.346 read them.
        none = ("", "description:\n", "description:   \n", 'description: ""\n', "description: ~\n", "description: null\n",
                "description: true\n", "description: 5\n", "description: 1.5\n", "description: # none\n")
        for i, head in enumerate(("name: -probe\ndescription: does a job\n", "name: a:probe\ndescription: does a job\n",
                                  f"name: {'p' * 257}\ndescription: does a job\n", "name: 12345\ndescription: does a job\n",
                                  "name: true\ndescription: does a job\n", *("name: probe\n" + d for d in none))):
            path = folder / f"skipped{i}.md"
            path.write_text(f"---\n{head}model: haiku\n---\nbody\n")
            self.assertIsNone(agents.parse(path, "project"), head)
            self.assertIsNotNone(agents.parse(path, "plugin"), head)
        for i, described in enumerate(("description: >\n  does a job\n", "description: |\n  does a job\n",
                                       "description:\n  does a job\n", "description: yes\n", 'description: "does a job"\n',
                                       "description: does a job  # why\n", "model: haiku\ndescription: 5 jobs\n")):
            kept = folder / f"kept{i}.md"
            kept.write_text(f"---\nname: {'p' * 256}\n{described}---\nbody\n")
            self.assertEqual(agents.parse(kept, "user")["name"], "p" * 256, described)

    def test_a_file_whose_frontmatter_yaml_cannot_read_is_a_plugin_agent_of_its_stem_and_no_other(self):
        """Measured on Claude Code 2.1.351: it reads none of such a frontmatter, or of a missing one, so a plugin's agent
        goes by its file's stem on the session's model, and a project's or user's is skipped. So does a name of more than
        256 UTF-16 units. A list item on a key's line was measured on 2.1.352 too."""
        folder = self.project / ".claude" / "agents"
        folder.mkdir(parents=True)
        path, grin = folder / "probe.md", "\U0001F600"
        for front in ('description: "d left open\n', "description: 'it''s\n", 'description: "d \\" x\n',
                      'description: "d" x\n', 'description: "d\n  e" x\n', 'description: "d"\n  more\n',
                      "description: 'd'\n  x: y\n", "description: d\n  x: y\n", "description: d\n\tx: y\n",
                      "description: d\n  x:\n", "description: d\n- item\n", 'description: "d"\n- item\n',
                      "description: |\n  a\n- item\n", "tools: [Read]\n  x: y\ndescription: d\n", "description: - reviews code\n",
                      "description: -\n", 'description: "d\ne"\n', None, "no close"):
            with self.subTest(front=front):
                text = "plain text, no frontmatter\n" if front is None else "---\nname: probe2\nmodel: haiku\n" + (
                    "description: d\n" if front == "no close" else f"{front}---\n") + "body\n"
                path.write_bytes(text.encode("utf-8"))
                found = agents.parse(path, "plugin")
                self.assertEqual((found["name"], found["model"], found.get("model_unread")), ("probe", None, None))
                self.assertIsNone(agents.parse(path, "project"))
        path.write_bytes(b"---\nname: probe2\ndescription: d\nmodel: - x\n---\nbody\n")
        self.assertEqual((agents.parse(path, "plugin")["name"], agents.parse(path, "project")), ("probe", None))
        for name in ("p" * 257, grin * 129):
            path.write_bytes(f"---\nname: {name}\ndescription: d\nmodel: haiku\n---\nbody\n".encode("utf-8"))
            self.assertEqual((agents.parse(path, "plugin")["name"], agents.parse(path, "plugin")["model"]), ("probe", "haiku"))
            self.assertIsNone(agents.parse(path, "user"))
        path.write_bytes(f"---\nname: {grin * 128}\ndescription: d\n---\nbody\n".encode("utf-8"))
        self.assertEqual(agents.parse(path, "user")["name"], grin * 128)

    def test_a_description_that_is_a_map_or_a_list_is_no_text(self):
        """Measured on Claude Code 2.1.351 and 2.1.352: it skips a project agent whose description is one, and reads one
        that YAML only takes as text after it quotes the value."""
        folder = self.project / ".claude" / "agents"
        folder.mkdir(parents=True)
        for value, kept in (("{d: e}", False), ("[d]", False), ("[d, e]", False), ("[]", False), ("[d] # c", False),
                            ('{"d": e}', False), ("\n  d: e", False), ("\n  - d", False), ("\n  -", False),
                            ("\n  # c\n  d: e", False), ("\n  my key: e", False), ('\n  "d": e', False),
                            ("[d] x", True), ('\n  "d: e"', True), ("\n  d:e", True), ("\n  -d", True), ("\n  d e", True)):
            with self.subTest(value=value):
                (folder / "probe.md").write_bytes(f"---\nname: probe\ndescription: {value}\nmodel: haiku\n---\nx\n".encode())
                self.assertEqual(agents.parse(folder / "probe.md", "project") is not None, kept)

    def test_frontmatter_yaml_reads_keeps_its_name_and_model(self):
        """Measured on Claude Code 2.1.351, beside the shapes above that it can't read."""
        folder = self.project / ".claude" / "agents"
        folder.mkdir(parents=True)
        for front in ('description: "d\n  more"\n', "description: 'it''s'\n", 'description: "d \\\\"\n',
                      "description: d\n\tmore\n", "description: d\n  x:y\n", "description: |\n  a: b\n",
                      "tools:\n- Read\ndescription: d\n", "tools:\n# c\n- Read\ndescription: d\n", "description: d\n  # c\n",
                      'description: "d" # c\n', 'description: "d"#c\n', "description: d\n  - x\n",
                      "tools: [Read,\n  Grep]\ndescription: d\n", "description: d: a: b\n", "description:\n  d: e\n",
                      'description: d "x\n'):
            with self.subTest(front=front):
                (folder / "probe.md").write_bytes(f"---\nname: probe2\n{front}model: haiku\n---\nbody\n".encode("utf-8"))
                found = agents.parse(folder / "probe.md", "plugin")
                self.assertEqual((found["name"], found["model"]), ("probe2", "haiku"))


class AgentFilesThatAreRead(Sandbox):
    LIMIT = 3.0 * SLOWDOWN  # seconds: far over a linear read on a slow runner, far under a backtracking one

    def written(self, head: str, eol: str = "\n"):
        folder = self.project / ".claude" / "agents"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "probe.md"
        path.write_bytes(f"---\n{head}---\nbody\n".replace("\n", eol).encode())
        return path

    def parsed(self, head: str, source: str = "project", eol: str = "\n") -> dict | None:
        return agents.parse(self.written(head, eol), source)

    def within_the_limit(self, call):
        start = time.perf_counter()
        found = call()
        self.assertLess(time.perf_counter() - start, self.LIMIT)
        return found

    def test_a_description_of_one_long_number_is_read_at_once(self):
        path = self.written("name: probe\ndescription: " + "1" * 23500 + "a\n")  # about 10 s before
        self.assertEqual(self.within_the_limit(lambda: agents.parse(path, "project"))["name"], "probe")

    def test_a_field_padded_with_blanks_before_a_stray_quote_is_read_at_once(self):
        path = self.written("name: probe\ndescription: does a job\nmodel:" + " " * 1500 + "x'y\n")  # about 15 s before
        found = self.within_the_limit(lambda: agents.parse(path, "project"))
        self.assertEqual((found["name"], found["model"]), ("probe", "x'y"))

    def test_a_head_of_blank_lines_with_no_closing_fence_is_read_at_once(self):
        head = "---" + "\n" * 60000  # more than a file's head, so the old pattern takes about 15 s
        self.assertIsNone(self.within_the_limit(lambda: agents.frontmatter(head)))

    def test_the_numbers_that_are_no_text_are_the_same_with_the_faster_pattern(self):
        for number in ("5", "-5", "+5", "1.5", "5.", ".5", "-.5", "1e5", "1.5e-3", "-.5E+3", "5.e5", "0", "00", "1" * 50):
            self.assertTrue(agents._NO_STRING.fullmatch(number), number)
        for text in ("e5", ".", "-", "+", "1e", "1e+", "1.5.2", "1-2", "1 2", "5a", "a5", ".e5", "1..5", "--1", "1e5e5"):
            self.assertFalse(agents._NO_STRING.fullmatch(text), text)

    def test_the_line_ends_of_a_file_make_no_difference_to_its_model(self):
        for value, model in (("null", None), ("~", None), ("Null  # none", None), ('"null"', "null"), ("haiku", "haiku"),
                             ("haiku  # cheap", "haiku"), ("inherit", None)):
            for eol in ("\n", "\r\n"):
                with self.subTest(value=value, eol=repr(eol)):
                    found = self.parsed(f"name: probe\ndescription: does a job\nmodel: {value}\n", eol=eol)
                    self.assertEqual(found["model"], model)

    def test_a_key_that_is_not_model_does_not_null_the_model(self):
        found = self.parsed("name: probe\ndescription: does a job\nModel: null\nmodel: haiku\n")
        self.assertEqual(found["model"], "haiku")
