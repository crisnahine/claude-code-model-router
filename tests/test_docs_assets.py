"""The docs assets are current and valid. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import contextlib
import dataclasses
import html
import io
import json
import re
import sys
import tempfile
import unittest
import unittest.mock
import xml.etree.ElementTree as ET
from pathlib import Path

from support import PLUGIN, ROOT

sys.path.insert(0, str(ROOT / "tools"))
import docs_assets  # noqa: E402
import docs_pages  # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"


def without_fences(text: str) -> str:
    return re.sub(r"^```.*?^```", "", text, flags=re.M | re.S)


def links(text: str) -> list:
    """The relative link targets in a Markdown page, outside code."""
    found = re.findall(r'\]\(<?([^)\s>]+)>?(?:\s+"[^"]*")?\)|^\[[^\]]+\]: <?([^\s>]+)|(?:href|src|srcset)="([^"]+)"',
                       re.sub(r"`[^`\n]*`", "", without_fences(text)), re.M)
    return [t for pair in found for t in pair if t and not re.match(r"[a-z]+:", t)]


def anchors(text: str) -> set:
    """The anchors GitHub gives a Markdown page: one per heading, numbered when repeated, and each <a id>."""
    found, seen = set(re.findall(r'<a (?:id|name)="([^"]+)"', text)), {}
    for heading in re.findall(r"^#{1,6} (.+?)#*$", without_fences(text), re.M):
        heading = re.sub(r"\[([^\]]*)\]\([^)]*\)|<[^>]+>|`", r"\1", heading.strip())
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        found.add(slug if slug not in seen else f"{slug}-{seen[slug]}")
        seen[slug] = seen.get(slug, 0) + 1
    return found


# What docs/ARCHITECTURE.md names that no code of the plugin holds, and why.
NOT_IN_CODE = {
    "clear-words": "a case of tools/facts.py, which spells it with `_`",
    "clear-words-later": "the same",
    "ultrathink": "a word of the person's, which the code has in patterns alone",
}


def strip_words(code: str) -> str:
    """TypeScript without its comments and without the words of a text that has more than one."""
    def left(found: re.Match) -> str:
        text = found[0]
        if text.startswith("/"):
            return " "
        return text if " " not in text else " ".join(re.findall(r"\$\{([^}]*)\}", text)) if text.startswith("`") else "''"
    return re.sub(r"/\*.*?\*/|//[^\n]*|'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|`(?:\\.|[^`\\\n])*`", left, code, flags=re.S)


def code_of(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return strip_words(text) if path.suffix == ".ts" else re.sub(r"(?m)^\s*#.*$", "", text)


def stands(name: str, code: str) -> bool:
    return re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", code) is not None


class DocsAssets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snap = docs_assets.snapshot()

    @staticmethod
    def pages() -> list:
        """Every page but the changelog, which records each release as it shipped, so it can name files removed since."""
        return [*(p[0] for p in docs_pages.PAGES if p[0] != "CHANGELOG.md"), "README.md", "plugins/model-router/README.md", "CODE_OF_CONDUCT.md", "CLAUDE.md"]

    def build(self, **changes):
        return docs_assets.build(dataclasses.replace(self.snap, **changes))

    def test_a_page_head_replaces_the_old_one(self):
        page = docs_pages.with_head("docs/BENCHMARKS.md", f"{docs_pages.HEAD_START} of old. -->\n{docs_pages.HEAD_END}# Benchmarks\n")
        self.assertEqual(page, docs_pages.page_head("docs/BENCHMARKS.md") + "# Benchmarks\n")

    def test_the_committed_assets_match_the_script(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            code = docs_assets.main(["--check"])
        self.assertEqual(code, 0, "python3 tools/docs_assets.py --check:\n" + err.getvalue())

    def test_every_docs_page_is_in_the_index(self):
        listed = {row[0] for row in docs_pages.PAGES}
        found = {p.relative_to(ROOT).as_posix() for p in (ROOT / "docs").glob("*.md")}
        self.assertEqual(found - listed, set())

    def test_every_relative_link_and_anchor_resolves(self):
        broken = []
        for page in [*self.pages(), "bench/README.md"]:
            text = (ROOT / page).read_text(encoding="utf-8")
            for target in links(text):
                path, _, anchor = target.partition("#")
                file = (ROOT / page).parent / path if path else ROOT / page
                if not file.exists():
                    broken.append(f"{page}: {target}")
                elif anchor and file.suffix == ".md" and anchor not in anchors(file.read_text(encoding="utf-8")):
                    broken.append(f"{page}: {target}")
        self.assertEqual(broken, [])

    def test_a_link_with_a_title_in_brackets_or_by_reference_is_read(self):
        self.assertEqual(links('[a](A.md "title") [b](<B.md>) [c][c] [d](D.md#x)\n\n[c]: C.md\n`[e](E.md)` [f](https://x.io/F.md) <source srcset="g.svg">'),
                         ["A.md", "B.md", "D.md#x", "C.md", "g.svg"])

    def test_every_full_address_of_a_file_here_names_one(self):
        addresses = [(page, path, anchor)
                     for page in [*self.pages(), "site/index.html", "site/llms.txt", "plugins/model-router/.claude-plugin/plugin.json"]
                     for path, anchor in re.findall(r"https://github\.com/crisnahine/claude-code-model-router/(?:blob|tree)/main/([\w./-]*\w)(?:#([\w-]+))?",
                                                    (ROOT / page).read_text(encoding="utf-8"))]
        self.assertGreater(len(addresses), 20)
        self.assertEqual([(page, path) for page, path, _ in addresses if not (ROOT / path).exists()], [])
        self.assertEqual([(page, path, anchor) for page, path, anchor in addresses
                          if anchor and anchor not in anchors((ROOT / path).read_text(encoding="utf-8"))], [])

    def test_every_link_inside_the_site_has_its_place(self):
        site = (ROOT / "site/index.html").read_text(encoding="utf-8")
        ids = re.findall(r'\bid="([^"]+)"', site)
        self.assertEqual(sorted({name for name in ids if ids.count(name) > 1}), [])
        self.assertEqual([target for target in re.findall(r'href="#([^"]*)"', site) if target not in ids], [])

    def test_every_settings_snippet_on_a_page_is_json(self):
        found = {(page, text) for page in self.pages() for found in re.findall(r"(?ms)^[ \t]*```json\n(.*?)^[ \t]*```|`(\{[^`]*\})`|'(\{[^'`]*\})'", (ROOT / page).read_text(encoding="utf-8")) for text in found if text}
        self.assertGreater(len(found), 8)
        for page, text in sorted(found):
            with self.subTest(page=page, text=text):
                json.loads(text)

    def test_every_path_of_this_repository_in_code_exists(self):
        # A command to run, or a file named in backticks. A page about the user's own project names `.claude/`, which isn't here.
        missing = []
        for page in self.pages():
            for code in re.findall(r"^```.*?^```|`[^`\n]+`", (ROOT / page).read_text(encoding="utf-8"), re.M | re.S):
                for path in re.findall(r"(?<![\w./-])(?:tools|tests|bench|compat|docs|site|plugins|\.github)/[\w./*-]*", code):
                    # `bench/results/` is there once a round has written its rows.
                    if not path.startswith("bench/results/") and not list(ROOT.glob(path.rstrip("./"))):
                        missing.append(f"{page}: {path}")
        self.assertEqual(missing, [])

    def test_the_pages_on_the_code_and_on_the_benchmark_name_each_file(self):
        page, plugin = (ROOT / "docs/ARCHITECTURE.md").read_text(encoding="utf-8"), ROOT / "plugins/model-router"
        # The mod's part also has the drawings. A name such as `guide.ts` stands in two folders, so each is looked for in its own part.
        for folder, part in (("hooks/core", "hooks/core"), ("hooks/mod", "hooks/mod"), ("hooks/view", "hooks/mod"), ("classic", "classic")):
            told = page.split(f"\n### `{part}`", 1)[1].split("\n## ", 1)[0].split("\n### ", 1)[0]
            files = {path.name for path in (plugin / folder).glob("*.ts")}
            self.assertGreater(len(files), 5)
            self.assertEqual(files - set(re.findall(r"`([\w.]+)`", told)), set(), folder)
        told = (ROOT / "bench/README.md").read_text(encoding="utf-8").split("\n## ", 1)[0]
        self.assertEqual({path.name for path in (ROOT / "bench").glob("*.*")} - set(re.findall(r"`([\w.]+)`", told)), {"README.md"})

    def test_each_function_that_the_architecture_page_places_in_a_file_is_there(self):
        page = (ROOT / "docs/ARCHITECTURE.md").read_text(encoding="utf-8")
        placed = re.findall(r"`([A-Za-z]+)` in `(\w+\.ts)`", page)
        self.assertGreater(len(placed), 10)
        self.assertEqual([f"{name} in {file}" for name, file in placed if not any(stands(name, code_of(path)) for path in PLUGIN.rglob(file))], [])

    def test_each_name_on_the_architecture_page_stands_in_the_source(self):
        """A single word in backticks is a file here, or stands in the plugin's code outside of comments and sentences."""
        page = without_fences((ROOT / "docs/ARCHITECTURE.md").read_text(encoding="utf-8"))
        names = {name.replace("()", "").lstrip("/") for name in re.findall(r"`([^`\s<]+)`", page)}
        self.assertGreater(len(names), 250)
        code = "\n".join(code_of(path) for path in sorted(PLUGIN.rglob("*")) if path.suffix in (".ts", ".sh", ".json") and ".test." not in path.name and "evals" not in path.parts)
        files = [path.relative_to(ROOT).parts for path in [*ROOT.glob("*"), *ROOT.glob("tools/*"), *ROOT.glob("tests/mod/*"), *ROOT.glob("plugins/*"), *PLUGIN.rglob("*")]]
        paths = {"/".join(parts[at:]) for parts in files for at in range(len(parts))}
        gone = {name for name in names if not stands(name, code) and name.rstrip("/") not in paths}
        self.assertEqual(sorted(gone - {*NOT_IN_CODE}), [], "docs/ARCHITECTURE.md names what the source doesn't have")
        self.assertEqual(sorted({*NOT_IN_CODE} - gone), [], "NOT_IN_CODE lists a name that the page or the source took up again")

    def test_a_name_in_a_comment_or_a_sentence_is_none_of_the_code(self):
        code = strip_words("/** Calls `gone`. */\nconst kept = 'a-key' // gone\nconst url = 'http://x' + \"it's gone\" + `${told} gone`\n/* gone\n gone */ type Kind = { field: 1 }\n")
        self.assertEqual([name for name in ("gone", "kept", "a-key", "told", "Kind", "field", "kep") if stands(name, code)], ["kept", "a-key", "told", "Kind", "field"])

    def test_the_performance_page_counts_the_hooks_of_a_tool_call(self):
        hooks = json.loads((ROOT / "plugins/model-router/hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]
        words = ("no", "one", "two", "three", "four", "five", "six")

        def count(tool: str, *more: str) -> str:
            groups = [group for event in ("PreToolUse", "PostToolUse") for group in hooks[event] if re.fullmatch(group.get("matcher") or ".*", tool)]
            return words[sum(len(group["hooks"]) for group in [*groups, *(group for event in more for group in hooks[event])])]
        self.assertIn(f"An `Agent` call has {count('Agent', 'SubagentStart', 'SubagentStop')} of them, a `Skill` call {count('Skill')}, a `Workflow` call "
                      f"{count('Workflow')} and a `SendMessage` call {count('SendMessage')}. Every other tool call has {count('Read')}, `step`.", (ROOT / "docs/PERFORMANCE.md").read_text(encoding="utf-8"))

    def test_the_contributing_page_lists_the_command_of_every_free_gate(self):
        rows = re.findall(r"^\| ([^|]+) \| (`[^|]+`) \|", (ROOT / "docs/TESTING.md").read_text(encoding="utf-8").split("\n## ", 1)[0], re.M)
        listed = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8").split("\n## Checks\n", 1)[1].split("```bash\n", 1)[1].split("```", 1)[0]
        self.assertGreater(len(rows), 10)
        self.assertEqual(sorted(command for _, cell in rows for command in re.findall(r"`([^`]+)`", cell)), sorted(listed.splitlines()))

    def test_a_stale_file_fails_the_check_and_a_write_fixes_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("old", encoding="utf-8")
            self.assertEqual(docs_assets.sync({"README.md": "new"}, True, root), ["README.md: out of date, run python3 tools/docs_assets.py"])
            self.assertEqual((root / "README.md").read_text(encoding="utf-8"), "old")
            self.assertEqual(docs_assets.sync({"README.md": "new"}, False, root), [])
            self.assertEqual((root / "README.md").read_text(encoding="utf-8"), "new")
            self.assertEqual(docs_assets.sync({"README.md": "new"}, True, root), [])

    def test_an_argument_it_does_not_know_writes_nothing(self):
        with unittest.mock.patch.object(docs_assets, "sync") as sync, contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(docs_assets.main(["--help"]), 2)
        sync.assert_not_called()
        self.assertIn("--check", err.getvalue())

    def test_the_claude_code_floor_comes_from_the_manifest(self):
        files = self.build(claude_code="3.0.0")
        for path in ("README.md", "plugins/model-router/README.md", "docs/FAQ.md", "docs/GUIDE.md", "CONTRIBUTING.md", "site/index.html",
                     "site/llms.txt", "docs/assets/badge-claude-code.svg"):
            self.assertIn("3.0.0 or later", files[path], path)
            self.assertNotRegex(files[path], r"\b2\.1\.\d+ or later", path)

    def test_the_site_asks_for_no_asset_that_docs_assets_lacks(self):
        # They are copied from docs/assets when Pages deploys.
        named = set(re.findall(r"\bassets/([\w.-]+\.\w+)", (ROOT / "site/index.html").read_text(encoding="utf-8")))
        self.assertLess({"logo-mark.svg", "works.svg"}, named)
        self.assertEqual([name for name in named if not (ROOT / "docs/assets" / name).exists()], [])

    def test_each_chart_of_a_round_is_on_a_page(self):
        pages = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "README.md", *(ROOT / "docs").glob("*.md"), ROOT / "site/index.html"))
        left = [path.name for path in (ROOT / "docs/assets").glob("bench-*.svg") if f"assets/{path.name}" not in pages]
        self.assertEqual(left, [], "the first page shows this chart of the newest round alone, so take the older one out")

    def test_no_file_among_the_assets_is_left_over(self):
        places = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / "plugins/model-router/README.md", *(ROOT / "docs").glob("*.md"), ROOT / "site/index.html", *(ROOT / "tools").glob("docs_*.py")]
        text = "\n".join(path.read_text(encoding="utf-8") for path in places)
        self.assertEqual([path.name for path in sorted((ROOT / "docs/assets").iterdir()) if path.name not in text], [])

    def test_no_flag_that_a_reader_types_from_the_site_breaks_after_its_hyphens(self):
        page = (ROOT / "site/index.html").read_text(encoding="utf-8")
        self.assertIn("\n.whole { white-space: nowrap; }", page)
        shown = [code for code in re.findall(r"<code[^>]*>(.*?)</code>", page) if re.search(r"--(marketplace|agent|version)", code)]
        bare = [re.sub(r"<[^>]*>", "", code) for code in shown]
        self.assertEqual(bare, [*["/plugin install model-router --marketplace crisnahine/claude-code-model-router"] * 2, "claude --agent", "claude --version"])
        for code in shown:
            self.assertRegex(code, r'<span class="whole">--(marketplace|agent|version)</span>')

    def test_the_version_badge_alt_text_follows_the_plugin_version(self):
        files = self.build(version="9.8.7", released="2030-01-01")
        for path in ("README.md", "site/index.html"):
            self.assertIn('badge-version.svg', files[path], path)
            self.assertIn('alt="version 9.8.7"', files[path], path)

    def test_each_diagrams_alt_text_on_the_site_is_its_svg_label(self):
        texts = dict(self.snap.texts)
        texts["site/index.html"] = re.sub(r'(<img src="assets/works\.svg"[^>]*? alt=")[^"]*"', r'\1Each level has a model."',
                                          texts["site/index.html"])
        files = self.build(texts=texts)
        shown = re.findall(r'<div class="figure"[^>]*>.*?<img src="assets/([\w-]+\.svg)"[^>]*? alt="([^"]*)"', files["site/index.html"])
        self.assertIn("works.svg", dict(shown))
        for name, alt in shown:
            label = html.unescape(re.search(r'aria-label="([^"]*)"', files[f"docs/assets/{name}"]).group(1))
            self.assertEqual(html.unescape(alt), label, name)

    def test_no_heading_stands_twice_on_the_site(self):
        headings = re.findall(r"<h[1-3][^>]*>(.*?)</h[1-3]>", self.build()["site/index.html"])
        self.assertEqual(sorted({one for one in headings if headings.count(one) > 1}), [])

    def test_the_sites_structured_data_parses_and_follows_the_plugin(self):
        def apps(page):
            blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]
            self.assertEqual(len(blocks), 1)
            return next(n for n in blocks[0]["@graph"] if n["@type"] == "SoftwareApplication")
        app = apps(self.build(version="9.8.7", released="2030-01-01", claude_code="3.0.0")["site/index.html"])
        self.assertEqual((app["softwareVersion"], app["datePublished"]), ("9.8.7", "2026-11-23"))
        self.assertTrue(app["softwareRequirements"].startswith("Claude Code 3.0.0 or later;"))

    def test_the_llms_index_gives_the_work_in_the_words_claude_reads(self):
        text = self.build()["site/llms.txt"]
        for work, *_ in docs_assets.WORKS:
            self.assertIn(work, text)

    def test_the_lists_of_options_and_commands_are_the_plugins_own(self):
        llms, readme = ((ROOT / path).read_text(encoding="utf-8") for path in ("site/llms.txt", "plugins/model-router/README.md"))
        options = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["userConfig"]
        first = {name: json.dumps(field["default"]).strip('"') for name, field in options.items()}
        choices = {name: sorted(field.get("options", ["true", "false"]), key=lambda value: value != first[name]) for name, field in options.items()}
        said = re.findall(r"(\w+) \(([\w, ]+)\)", re.search(r"^- Options, .*$", llms, re.M).group(0))
        self.assertEqual({name: values.split(", ") for name, values in said}, choices)
        self.assertEqual(dict(re.findall(r"`(\w+)` \(`(\w+)`\)", re.search(r"^\*\*What you set\.\*\*.*$", readme, re.M).group(0))), first)
        listed = re.search(r"^export const ARGUMENTS = '\[(.*)\]'$", (PLUGIN / "hooks/mod/command.ts").read_text(encoding="utf-8"), re.M).group(1)
        words = re.findall(r"[a-z ]+", re.search(r"^- Commands: /model-router, with (.*?)\. ", llms, re.M).group(1).replace(" or ", ", "))
        self.assertLessEqual({*listed.split(" | "), "help"}, {word.strip() for word in words})

    def test_the_readmes_name_each_agent_with_its_model(self):
        models = {path.stem: re.search(r"^model: (\w+)$", path.read_text(encoding="utf-8"), re.M).group(1).title() for path in (PLUGIN / "agents").glob("*.md")}
        for page, line in (("README.md", r"^- \*\*Five agents.*$"), ("plugins/model-router/README.md", r"^\*\*What it adds\.\*\*.*$")):
            said = re.search(line, (ROOT / page).read_text(encoding="utf-8"), re.M).group(0)
            told = {name.split(":")[-1]: model for names, model in re.findall(r"((?:`[\w:-]+`(?:,? and |, )?)+)(?: run)? ?on (\w+)", said) for name in re.findall(r"`([\w:-]+)`", names)}
            self.assertEqual(told, models, page)

    def test_every_structured_data_reference_names_a_node(self):
        graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',
                                     self.build()["site/index.html"], re.S).group(1))["@graph"]
        refs = re.findall(r'\{"@id": "([^"]+)"\}', json.dumps(graph))
        self.assertTrue(refs)
        self.assertLessEqual(set(refs), {n["@id"] for n in graph})

    def test_a_site_rewrite_whose_text_is_gone_stops_the_build(self):
        texts = dict(self.snap.texts)
        texts["site/index.html"] = texts["site/index.html"].replace('"softwareVersion"', '"version"')
        with self.assertRaises(SystemExit) as raised:
            self.build(texts=texts)
        self.assertIn("softwareVersion", str(raised.exception))

    def test_a_rule_whose_words_or_model_moved_away_from_the_picture_stops_the_build(self):
        docs_assets.check_works_against_guide(self.snap.guide)
        for old, new in (("to find one thing, read out", "to search, read out"), ("['sonnet', 'to find or list", "['opus', 'to find or list"), ("a cause nobody has found", "an unknown cause")):
            self.assertIn(old, self.snap.guide)
            with self.assertRaises(SystemExit) as raised:
                docs_assets.check_works_against_guide(self.snap.guide.replace(old, new))
            self.assertIn("WORKS differs", str(raised.exception))

    def test_a_link_url_with_an_ampersand_is_escaped_once(self):
        self.assertIn('<a href="https://example.com/?a=1&amp;b=2">x</a>', docs_assets.md_html("[x](https://example.com/?a=1&b=2)"))

    def test_bold_words_of_an_answer_are_bold_on_the_site(self):
        self.assertEqual(docs_assets.md_html("choose **Default** in `a**b**`"), "choose <strong>Default</strong> in <code>a**b**</code>")

    def test_a_heading_inside_a_code_fence_stays_in_its_answer(self):
        faq = "# FAQ\n\n## First?\nSee below.\n\n```md\n## Not a question\n```\n\n## Second?\nYes.\n"
        self.assertEqual(docs_assets.faq_entries(faq), [("First?", "See below. ```md ## Not a question ```"), ("Second?", "Yes.")])

    def test_the_site_hero_says_what_the_plugin_does_not_do_before_the_install_command(self):
        page = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        hero = page[page.index('<div class="hero"'):page.index('id="cmd"')]
        self.assertIn("It doesn't make Claude start agents", hero)

    def test_a_low_contrast_ink_is_reported(self):
        with unittest.mock.patch.dict(docs_assets.LIGHT, {"ink": docs_assets.LIGHT["card"]}):
            self.assertIn("light: ink on card is 1.00:1, under 7", docs_assets.palette_problems())
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(docs_assets.main(["--check"]), 1)
        self.assertIn("light: ink on card is 1.00:1, under 7", err.getvalue())

    def test_a_low_contrast_model_color_or_text_on_the_faint_surface_is_reported(self):
        light = docs_assets.LIGHT
        with unittest.mock.patch.dict(light, {"rungs": [light["card"], *light["rungs"][1:]], "muted": light["faint"]}):
            problems = docs_assets.palette_problems()
        self.assertIn("light: rung 1 on card is 1.00:1, under 3", problems)
        self.assertIn("light: muted on faint is 1.00:1, under 4.5", problems)

    def test_the_site_says_where_claude_reads_the_guide(self):
        page = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        card = re.search(r"<h3>Guides the pick</h3><p>(.*?)</p>", page).group(1)
        self.assertRegex(card, r"\bguide under its list of agents\b")

    def test_each_glossary_section_lists_its_terms_in_alphabetical_order(self):
        for section in (ROOT / "docs/GLOSSARY.md").read_text(encoding="utf-8").split("\n## ")[1:]:
            terms = [t.lower() for t in re.findall(r"(?m)^\*\*(.+?)\*\*:", section)]
            self.assertEqual(terms, sorted(terms), section.split("\n")[0])


class BrokenInputs(unittest.TestCase):
    """A missing marker or a torn file stops the tools with the file and what is missing, not a traceback."""

    def stops(self, call, *named):
        with self.assertRaises(SystemExit) as caught:
            call()
        for text in named:
            self.assertIn(text, str(caught.exception))

    def test_a_page_head_with_no_end_marker(self):
        self.stops(lambda: docs_pages.with_head("docs/FAQ.md", f"{docs_pages.HEAD_START} cut off\n# FAQ\n"),
                   "docs/FAQ.md", docs_pages.HEAD_END.strip())

    def test_cards_with_no_end_marker(self):
        self.stops(lambda: docs_assets.between(f"# Docs\n{docs_assets.CARDS_START}\n<table>\n", (docs_assets.CARDS_START, docs_assets.CARDS_END), "", "docs/README.md"),
                   "docs/README.md", docs_assets.CARDS_END)


    def test_an_input_that_isnt_there(self):
        with tempfile.TemporaryDirectory() as tmp, unittest.mock.patch.object(docs_assets, "ROOT", Path(tmp)), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(docs_assets.main(["--check"]), 1)
        self.assertEqual(err.getvalue().count("\n"), 1, err.getvalue())
        self.assertIn("plugin.json", err.getvalue())


def cited_tests(page: str) -> set:
    """The tests a page names: a Python one by its name in code, a Node.js one as Node "its title"."""
    return ({t.rsplit(".", 1)[-1] for t in re.findall(r"`([\w.]+)`", page) if t.rsplit(".", 1)[-1].startswith("test_")}
            | set(re.findall(r'Node "([^"]+)"', page)))


def defined_tests() -> set:
    python = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "tests").glob("*.py")))
    node = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "tests" / "mod").glob("*.test.ts")))
    table = (ROOT / "tests" / "mod" / "readers.test.ts").read_text(encoding="utf-8")
    [made] = re.findall(r"^  test\(`([^`$]*)\$\{name\}`", table, re.M)
    titles = re.findall(r"""^test\((?:'((?:\\.|[^'\\])*)'|"((?:\\.|[^"\\])*)"|`([^`]*)`)""", node, re.M)
    return (set(re.findall(r"^\s*def (test\w*)\(", python, re.M))
            | {(a or b or c).replace("\\'", "'").replace('\\"', '"') for a, b, c in titles}
            | {made + name.replace("\\'", "'") for name in re.findall(r"^  \{ name: '((?:\\.|[^'\\])*)'", table, re.M)})


class CitedTests(unittest.TestCase):
    def test_every_test_a_page_cites_exists(self):
        defined = defined_tests()
        for path in sorted([*(ROOT / "docs").glob("*.md"), ROOT / "README.md", ROOT / "CONTRIBUTING.md"]):
            with self.subTest(path.name):
                dead = sorted(cited_tests(path.read_text(encoding="utf-8")) - defined)
                if dead:
                    self.fail("\n  ".join([f"{path.name} cites tests that don't exist:", *dead]))

    def test_the_pages_that_prove_their_claims_cite_tests(self):
        for name in ("SECURITY.md", "CLAUDE_CODE_DOCS.md"):
            self.assertGreater(len(cited_tests((ROOT / "docs" / name).read_text(encoding="utf-8"))), 100, name)


class Diagrams(unittest.TestCase):
    def test_no_line_of_a_diagram_runs_over_the_edge_of_its_card(self):
        for draw in (docs_assets.diagram_works, docs_assets.diagram_redo, docs_assets.diagram_precedence, docs_assets.diagram_stop_checks):
            root = ET.fromstring(draw())
            boxes = [[float(box.get(k)) for k in ("x", "y", "width", "height")] for box in root.iter(f"{SVG}rect") if "card" in box.get("class", "")]
            for line in root.iter(f"{SVG}text"):
                x, y, kind = float(line.get("x")), float(line.get("y")), line.get("class", "").split()
                if line.get("text-anchor"):
                    continue
                _, left, across = min((w * h, left, w) for left, top, w, h in boxes if left <= x <= left + w and top <= y <= top + h)
                end = x + docs_assets.width_of(line.text, float(line.get("font-size")), "mono" in kind, "b" in kind)
                self.assertLessEqual(end, left + across - 4, f"{draw.__name__}: {line.text}")

    def test_no_line_of_a_diagram_runs_into_a_card_beside_it(self):
        for draw in (docs_assets.diagram_works, docs_assets.diagram_redo, docs_assets.diagram_precedence, docs_assets.diagram_stop_checks, docs_assets.diagram_two_paths):
            root = ET.fromstring(draw())
            boxes = [[float(box.get(k)) for k in ("x", "y", "width", "height")] for box in root.iter(f"{SVG}rect") if "card" in box.get("class", "")]
            for line in root.iter(f"{SVG}text"):
                x, y, size, kind = float(line.get("x")), float(line.get("y")), float(line.get("font-size")), line.get("class", "").split()
                end = x + docs_assets.width_of(line.text, size, "mono" in kind, "b" in kind)
                hit = [box for box in boxes if x < box[0] < end and box[1] < y and y - size < box[1] + box[3]]
                self.assertFalse(hit if not line.get("text-anchor") else [], f"{draw.__name__}: {line.text}")

    def test_each_diagram_is_a_titled_svg_that_its_page_links(self):
        for page, names in (("ARCHITECTURE.md", ("two-paths.svg", "works.svg", "redo-escalation.svg")),
                            ("GUIDE.md", ("precedence.svg", "stop-checks.svg"))):
            linked = (ROOT / "docs" / page).read_text(encoding="utf-8")
            for name in names:
                root = ET.parse(ROOT / "docs" / "assets" / name).getroot()
                self.assertTrue(root.get("aria-label") and root.find(f"{SVG}title").text, name)
                self.assertIn(f"](assets/{name})", linked)

    def test_the_picture_of_who_decides_the_model_refuses_a_forced_one_outside_the_limits(self):
        svg = docs_assets.diagram_precedence()
        self.assertIn("one outside your limits is refused", svg)
        self.assertIn("is refused, unless your organization's managed settings set it", svg.replace("&#x27;", "'"))

    def test_the_picture_of_who_decides_the_model_says_which_agents_the_variable_does_not_move(self):
        svg = docs_assets.diagram_precedence()
        self.assertIn("where neither names one, except for Explore, Plan and 3 more built-ins", svg)
        source = (PLUGIN / "hooks/core/claude.ts").read_text(encoding="utf-8")
        others = re.findall(r"'([\w-]+)':", re.search(r"^const OWN\b.*$", source, re.M).group(0))
        self.assertEqual(len(others), 3)
        said = f"which leaves out the built-in Explore, Plan, {others[0]}, {others[1]} and {others[2]}"
        self.assertIn(f"CLAUDE_CODE_SUBAGENT_MODEL, {said}", svg)
        self.assertIn(f"CLAUDE_CODE_SUBAGENT_MODEL ({said})", (ROOT / "site/llms.txt").read_text(encoding="utf-8"))

    def test_the_picture_of_a_redo_says_that_a_stronger_model_takes_a_limit_the_user_set(self):
        svg = docs_assets.diagram_redo()
        self.assertEqual(svg.count("goes to the next stronger model where a max_tier you set allows one, else one more effort step"), 2)

    def test_the_two_paths_diagram_names_every_settings_hook_and_files_that_exist(self):
        root = ET.parse(ROOT / "docs" / "assets" / "two-paths.svg").getroot()
        words = " ".join((cell.text or "").strip() for cell in root.iter(f"{SVG}text")).split()
        for event in json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]:
            self.assertIn(event, words)
            self.assertRegex(root.get("aria-label"), rf"\b{event}\b")
        named = set(re.findall(r"(?:hooks|scripts)/[\w./-]*\w|\bclassic\b", root.get("aria-label") + " " + " ".join(words)))
        self.assertGreater(len(named), 4)
        self.assertIn("classic", named)
        self.assertEqual([name for name in sorted(named) if not (PLUGIN / name).exists()], [])
        self.assertIn("With a person: status line and pane.", " ".join(words), "all that the mod shows only to a person at the prompt")


if __name__ == "__main__":
    unittest.main()
