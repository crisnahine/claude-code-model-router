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
        with self.subTest(front="model: - x"):
            path.write_bytes(b"---\nname: probe2\ndescription: d\nmodel: - x\n---\nbody\n")
            self.assertEqual((agents.parse(path, "plugin")["name"], agents.parse(path, "project")), ("probe", None))
        for name in ("p" * 257, grin * 129):
            with self.subTest(name=name[:3]):
                path.write_bytes(f"---\nname: {name}\ndescription: d\nmodel: haiku\n---\nbody\n".encode("utf-8"))
                found = agents.parse(path, "plugin")
                self.assertEqual((found["name"], found["model"]), ("probe", "haiku"))
                self.assertIsNone(agents.parse(path, "user"))
        with self.subTest(name="128 emoji"):
            path.write_bytes(f"---\nname: {grin * 128}\ndescription: d\n---\nbody\n".encode("utf-8"))
            self.assertEqual(agents.parse(path, "user")["name"], grin * 128)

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


TRIGGER = "notes: a: b\n"  # a line YAML can't read, so Claude Code reads the frontmatter again with values quoted


def front(value: str, extra: str = "", model: str = "haiku") -> str:
    return f"name: probe2\ndescription: {value}\nmodel: {model}\n{extra}"


class DescriptionShapes(Sandbox):
    """Each description shape falls in one class, as Claude Code 2.1.351 and 2.1.352 were measured to read it, the two
    alike: text, so the agent loads; no text, so a project or user agent is skipped; broken, where YAML reads none of the
    frontmatter, so a plugin agent loads under its filename on the session's model; or unsure, which the reader holds to
    the limits as it does a model it can't read. An entry is a description, or a description and the lines after it."""
    TEXT = (
        "Reviews PRs", "[Draft] Reviews PRs [beta]", "[d] [e]", "{a} {b}", "[a]b[c]", "[a] {b: c}", "[a] [b] # c",
        "['x'] ['y']", "[d] x", "[d", "[d] [e] # c", "[a]]", "{a]", "[a}", "[a]#[b]", "[a #b]", '["]"] [b]', "[d]x",
        "[d]#c", "['a' b]", '["a" b]', "[a, 'b' c]", "Use when: the user asks", "a: b", "d: ", "@d", "`d`", "%d", ",d",
        "]d", "}d", "*a", "&a d", "!!str d", "?d", ":x", '"a": b', "'a': b", '"Reviews PRs"', "'it''s'", "yes", "No",
        "nUll", "TRue", "0X1F", "1_000", "12:30", ".nAn", "~x", "0o8", "- [x]", "- x # c", "? [x]", '"d" x # c',
        "a [b] c", "y]", "a {b: c}", "a *b", "a `b`", '\n  "d: e"', "\n  d:e", "\n  -d", "\n  'd'", "\n  d e",
        "\n\n  Reviews PRs", "\n  # c\n  Reviews PRs", "\n# c\n  Reviews", "\n  &a d", "\n  !!str d", "\n\tReviews",
        "|\n  text", ">-\n  text", "|2\n  text", ">+\n  text", "|-1\n  text", "| # c\n  text", "d\n  more",
        "\n  a\n  - b", "true\n  more", ",d\n  more", "[d] x\n  # c", "a: b\n  # c", "@d\n  # c", "# none\n  text",
        ("[WIP] x", "tools: Read, Grep\ncolor: blue\n"),
        ("Use this agent when: x. <example>Context: y</example>", "tools: Read, Grep\ncolor: blue\n"),
        ("{d: e}", TRIGGER), ("&a [d]", TRIGGER), ("!!seq [d]", "notes: [x] y\n"), ("|", "notes: @x\n"), (">", TRIGGER),
        ("# none", TRIGGER), ("null # c", TRIGGER), ("a b\n  more", TRIGGER), ('"d\n  more"', TRIGGER),
        ("\n  a [b]\n  more", TRIGGER), ("d", "x: &m sonnet\ny: *n\n"), ("d", "x: &m sonnet\ny: *m\n"),
        ("d", "description: e\n"), ("d", "color: blue\ncolor: red\n"),
    )
    NO_TEXT = (
        "{d: e}", "[d]", "[d, e]", "[d] # c", "[a] #[b]", "[]", "{}", "[ ]", "[d]  ", "[d,]", "{d: [e]}", "[{d: e}]",
        "[d, {e}]", "[d] #", "[d]\t# c", "[d] #c", "[it's]", "[a 'b']", '{"d": e}', "&a [d]", "!!seq [d]", "!!str [d]",
        "|", ">", "|+", "''", '""', "null", "Null", "~", "true", "FALSE", "5", "1.5", "0x1F", "0o17", "-0o7", ".inf",
        "-.inf", ".NaN", "1e3", "+1", ".5", "1.", "", "# none", "null # c", "\n  [d]", "\n  {d: e}", "\n  [d] # c",
        "\n  d: e", "\n  - d", "\n  -", "\n  # c\n  d: e", "\n  my key: e", '\n  "d": e', "\n  [a,\n   b]", "\n  &a [d]",
        "\n  !!seq [d]", "\n  null", "\n  true", "\n  42", "\n  ''", "\n- x", "\n  ? d", "[d,\n  e]", "{d:\n  e}",
        ("[d]", TRIGGER), ("[d, e]", TRIGGER), ("[Read, Grep]", "notes: [x] y\n"), ("[d] # c", "notes: @x\n"),
        ("[]", TRIGGER), ("\n  [d]", TRIGGER), ("\n  - d", TRIGGER), ("\n  ? d", TRIGGER),
    )
    BROKEN = (
        "- x", "-", "? d", "?", "d:", "|x\n  text", '"d" x', "'it''s", '"d left open', '"d"\n  more',
        "\n  [WIP] Reviews code for bugs", "\n  [d] x", "\n  {d} x", "\n  [d] [e]", "\n  [d]\n  x", '\n  "d" x',
        '\n  "d"\n  more', "\n  'a'\n  b", "\n  *a", "\n  @d", "\n  a\n  b: c", "\n  a\n  # c\n  b", "\n  a # c\n  b",
        "\n  [a,\n  b] x", "d\n  # c\n  more", "[d] x\n  more", "{a]\n  more", "Use when: x\n  more", "@d\n  more",
        "[d\n  more", "[d] x\n\n  more", "{a} {b}\n  more", "[d]\n  more", "d # c\n  more", "d\n  x: y", "[d,\n  e",
        "|\n    a\n  b", "|\n     \n  text", "|2\n text", ("[WIP] x", "notes: |\n  text\n"), ("|\n  text", TRIGGER),
        ("[WIP] x", "tools: [Read,\n  Grep]\n"), ("d", "notes:\n  a: [x] y\n"), ("{d: e}", "notes:\n  a: [x] y\n"),
        ("a [b]\n  more", TRIGGER), ("# none\n  text", TRIGGER), ("d", "hooks:\n    a: 1\n  b: 2\n"),
        ("d", "hooks:\n  a: 1\n    b: 2\n"), ("d", "tools:\n  - Read\n - Grep\n"), ("d", 'hooks:\n  command: "$X"/x.sh\n'),
        ("d", "hooks:\n  a: b: c\n"), ("d", "hooks:\n  a: @x\n"),
    )
    # A retry reading CRLF lines, a name the retry rewrites, an alias above its anchor, a sign on a hex number, a line
    # whose key isn't plain: shapes whose reading isn't measured, or that Claude Code reads some way this reader can't.
    UNSURE = (
        front("Use when: x").replace("\n", "\r\n"), front("[WIP] x").replace("\n", "\r\n"),
        front("@d").replace("\n", "\r\n"), front("[WIP] x").replace("probe2", "probe2 # c"),
        front("d", "y: *m\nx: &m sonnet\n"), front("d", '"model": haiku\n'), front("d", "notes: [&a x]\n"),
        front("d", "name: probe2\n"), front("d", "model: haiku\n"),
    )

    def written(self, text: str) -> Path:
        path = self.project / ".claude" / "agents" / "probe.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(f"---\n{text}---\nbody\n".encode("utf-8"))
        return path

    def classed(self, text: str) -> tuple:
        """What the reader makes of the frontmatter: the project agent (loaded with its model, skipped, or blind) and the
        plugin agent (its name and model, or blind)."""
        path = self.written(text)
        mine, unread = agents.read(path, "project")
        plugin = agents.parse(path, "plugin")
        project = "blind" if unread or agents.blind(mine) else ("load", mine["model"]) if mine else "skip"
        return project, "blind" if agents.blind(plugin) else (plugin["name"], plugin["model"])

    def check(self, table: tuple, want: tuple) -> None:
        for entry in table:
            text = front(*entry) if isinstance(entry, tuple) else entry if entry.startswith("name:") else front(entry)
            with self.subTest(text=text):
                self.assertEqual(self.classed(text), want)

    def test_a_description_claude_code_reads_as_text_loads_the_agent(self):
        self.check(self.TEXT, (("load", "haiku"), ("probe2", "haiku")))

    def test_a_description_that_is_no_text_skips_a_project_agent_and_not_a_plugin_one(self):
        self.check(self.NO_TEXT, ("skip", ("probe2", "haiku")))

    def test_a_frontmatter_yaml_reads_none_of_skips_a_project_agent_and_names_a_plugin_one_by_its_file(self):
        self.check(self.BROKEN + ("name: probe2\ndescription: d\nmodel: - x\n",), ("skip", ("probe", None)))

    def test_a_shape_this_reader_cant_be_sure_of_is_held_to_the_limits(self):
        self.check(self.UNSURE, ("blind", "blind"))
        # A plugin agent loads whatever its description is, so only the project one is unsure. A repeated key was seen to
        # take its last value, but only with text in both.
        self.check(("-0x1F", "+.nan", ("d", "description: [e]\n"), ("[d]", "description: e\n")),
                   ("blind", ("probe2", "haiku")))

    # Spaces and controls that JavaScript's trim or YAML reads otherwise than a blank or a tab.
    ODD_SPACES = "\x0b\x0c\x1c\x1d\x1e\x1f\xa0\u1680\u2000\u2005\u2009\u200a\u202f\u205f\u3000\ufeff"

    def test_a_space_other_than_a_blank_or_a_tab_leaves_the_file_unread(self):
        """Measured on 2.1.351 and 2.1.352: a line of NBSP, U+3000, U+2009 or VT alone, or one after a flow or quoted
        value, is a line YAML can't read, so the retry runs, and such a space around a name is part of the name."""
        for space in self.ODD_SPACES:
            for text in (front("d\n" + space), front("[d]" + space), front("{a: b}" + space), front('"d"' + space),
                         front("'d'" + space), front("d", space + "\n"), front("d", "x: d" + space + "\n"),
                         front("d").replace("probe2", "probe2" + space), front("d").replace("probe2", space + "probe2")):
                with self.subTest(text=text):
                    self.assertEqual(self.classed(text), ("blind", "blind"))

    def test_text_glued_to_a_closing_quote_fails_yamls_first_read(self):
        """Measured on 2.1.351 and 2.1.352: `'a'#c` and `"a"#c` fail YAML's first read, so the retry runs: it quotes
        `{d: e}` into text and a model with a comment whole, and leaves `[d]` a list."""
        load, skip = (("load", "haiku"), ("probe2", "haiku")), ("skip", ("probe2", "haiku"))
        for glued in ("x: 'a'#c\n", 'x: "a"#c\n'):
            for value, want in (("{d: e}", load), ("[d]", skip), ("d", load), ("5", skip)):
                with self.subTest(glued=glued, value=value):
                    self.assertEqual(self.classed(front(value, glued)), want)
            with self.subTest(glued=glued, model="haiku # c"):
                self.assertEqual(self.classed(front("d", glued, model="haiku # c"))[0], "blind")
        for value, want in (("{d: e}", skip), ("d", load)):  # a blank before the # makes it a comment
            with self.subTest(value=value):
                self.assertEqual(self.classed(front(value, "x: 'a' #c\n", model="haiku # c")), want)

    def test_a_tab_led_line_this_reader_was_not_measured_on_is_unread(self):
        """Measured on 2.1.351 and 2.1.352: a tab-led line under a value that starts below its key fails YAML's first
        read and the retry mends it. A tab-led first line under a key reads, and is held where the retry may change a
        value."""
        for extra in ("x:\n    deep\n\tmore\n", "x:\n\tdeep\n\tmore\n", "x: d\n  more\n\tmore\n", "x: [a,\n\tb]\n",
                      'x: "a\n\tb"\n'):
            for value, want in (("d", ("blind", "blind")), ("{d: e}", ("blind", "blind")), ("[d]", ("skip", "blind"))):
                with self.subTest(extra=extra, value=value):
                    self.assertEqual(self.classed(front(value, extra)), want)
        self.assertEqual(self.classed(front("{d: e}", "x: d\n\tmore\n")), ("blind", "blind"))
        self.assertEqual(self.classed(front("d", "x: d\n\tmore\n")), (("load", "haiku"), ("probe2", "haiku")))

    def test_a_double_quoted_escape_other_than_a_quote_or_a_backslash_is_unread(self):
        """Measured on 2.1.352: `\\q`, `\\u12b` and `\\'` are errors no retry mends. Only `\\"` and `\\\\` are read."""
        for escaped in ('"a\\qb"', '"a\\u12b"', '"a\\\'b"', '"a\\nb"', '"a\\x41"', '"a\\\n  b"', '"a\\'):
            for text in (front(escaped), front("d", f"notes: {escaped}\n"), front("d", f"notes: [{escaped}]\n")):
                with self.subTest(text=text):
                    self.assertEqual(self.classed(text), ("blind", "blind"))
        self.assertEqual(self.classed(front('"a\\"b \\\\ c"')), (("load", "haiku"), ("probe2", "haiku")))

    def test_a_name_with_blanks_inside_its_quotes_names_another_agent(self):
        """Measured on 2.1.352: blanks inside a quoted name stay in it, so `"probe2 "` is no agent probe2. A plain
        name's trailing blanks and blanks after the quotes are not part of it."""
        self.agent("probe2", "opus", self.home / "agents")
        for value, name in (('"probe2 "', "probe2 "), ('" probe2"', " probe2"), ("'probe2 '", "probe2 "),
                            ("' probe2'", " probe2"), ('"probe2\t"', "probe2\t"), ("'probe2\t'", "probe2\t"),
                            ("probe2 ", "probe2"), ('"probe2"  ', "probe2"), ("probe2\t", "probe2")):
            with self.subTest(value=value):
                path = self.written(f"name: {value}\ndescription: d\nmodel: haiku\n")
                self.assertEqual(agents.parse(path, "project")["name"], name)
                found = agents.find("probe2", self.project)
                want = ("project", "haiku") if name == "probe2" else ("user", "opus")
                self.assertEqual((found["source"], found["model"]), want)

    def test_three_shapes_yaml_reads_otherwise_than_text(self):
        """Measured on 2.1.351 and 2.1.352: a comment at the key's column ends a block scalar, so `|` above `# c` is
        empty; text under such a comment, and a value after a tab that the retry rewrites, are not read."""
        for text, want in (("description:\n  |\n# c\nmodel: haiku # c\nname: probe2\n", ("skip", ("probe2", "haiku"))),
                           ("name: probe2\ndescription: |\n# c\nmodel: haiku\n", ("skip", ("probe2", "haiku"))),
                           ('model: haiku # c\ndescription:\t|\n# c\n  "q"\nname: probe2\n', ("blind", "blind")),
                           ("description:\t'a'#c\ncolor:\t[a,\n  b]\nx:\t[a, 'b']\nmodel: haiku # c\nname: probe2\n",
                            ("blind", "blind"))):
            with self.subTest(text=text):
                self.assertEqual(self.classed(text), want)

    def test_a_value_of_many_anchors_is_unread_and_stops_no_hook(self):
        for value in ("&a " * 2000 + "d", "&a !!str d", "!!str &a d", "&a &b [d]"):
            with self.subTest(value=value[:12]):
                self.assertEqual(self.classed(front(value)), ("blind", "blind"))

    def test_a_repeated_tools_line_leaves_the_tools_unread(self):
        found = agents.parse(self.written(front("d", "tools: Read\ntools: Bash\n")), "project")
        self.assertIsNone(found["tools"])
        self.assertFalse(agents.read_only(found))

    def test_a_model_the_retry_quotes_whole_is_unsure_and_one_in_quotes_is_kept(self):
        """Measured with a subagent call: after the retry, `haiku # c` runs as that whole text, and `"haiku" # c` as haiku."""
        self.assertEqual(self.classed(front("[WIP] x", model="haiku # c"))[0], "blind")
        self.assertEqual(self.classed(front("[WIP] x", model='"haiku" # c')), (("load", "haiku"), ("probe2", "haiku")))
        self.assertEqual(self.classed(front("d", model="haiku # c")), (("load", "haiku"), ("probe2", "haiku")))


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

    def test_a_frontmatter_of_brackets_quotes_and_lines_that_open_them_is_read_at_once(self):
        size = 23000
        for label, body in {
            "open brackets": "description: " + "[" * size, "bracket quotes": "description: " + "['" * (size // 2),
            "open map": "description: {" + "a: [" * (size // 4), "escapes": 'description: "' + '\\"' * (size // 2),
            "quote pairs": "description: '" + "''" * (size // 2), "flow lines": "description: [a,\n" + "  a,\n" * (size // 5),
            "quote lines": 'description: "a\n' + "  a\n" * (size // 4), "plain lines": "description: a\n" + "  a\n" * (size // 4),
            "items": "tools:\n" + "- " * (size // 2), "dashes": "description:\n" + "  - - - - -\n" * (size // 12),
            "levels": "hooks:\n" + "".join("  " * (1 + i % 40) + "a:\n" for i in range(size // 50)),
            "block": "description: |\n" + "   x\n" * (size // 5),
            "flow keys": "".join(f"k{i}: [a, 'b', {{c: d}}] # e\n" for i in range(size // 28)),
        }.items():
            with self.subTest(label=label):
                path = self.written(f"name: probe\n{body}\nmodel: haiku\n")
                self.within_the_limit(lambda: agents.read(path, "project"))

    def test_a_long_run_of_blanks_before_an_indicator_is_read_at_once(self):
        for blanks in (" " * 100_000, "\t" * 100_000):
            with self.subTest(blank=repr(blanks[0])):
                self.within_the_limit(lambda: agents._retry_quotes("description", " a" + blanks + "b&"))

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
