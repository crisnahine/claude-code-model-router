"""The docs assets are current and valid. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import contextlib
import dataclasses
import html
import io
import json
import re
import statistics
import sys
import tempfile
import unittest
import unittest.mock
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "bench"))
import analyze  # noqa: E402
import docs_assets  # noqa: E402
import docs_pages  # noqa: E402


def check() -> tuple:
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        code = docs_assets.main(["--check"])
    return code, err.getvalue()


def without_fences(text: str) -> str:
    return re.sub(r"^```.*?^```", "", text, flags=re.M | re.S)


def links(text: str) -> list:
    """The relative link targets in a Markdown page, outside code."""
    found = re.findall(r'\]\(([^)\s]+)\)|(?:href|src)="([^"]+)"', re.sub(r"`[^`\n]*`", "", without_fences(text)))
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


class DocsAssets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snap = docs_assets.snapshot()

    def build(self, **changes):
        return docs_assets.build(dataclasses.replace(self.snap, **changes))

    def test_the_page_heads_come_from_the_snapshots_page_index(self):
        pages = [p if p[0] != "docs/BENCHMARKS.md" else (p[0], "New title", *p[2:]) for p in self.snap.pages]
        files = self.build(pages=pages)
        self.assertIn('Next: <a href="BENCHMARKS.md">New title</a>', files["docs/CLAUDE_CODE_DOCS.md"])
        self.assertIn("\n# Benchmarks\n", files["docs/BENCHMARKS.md"])

    def test_build_makes_what_it_is_given_and_reads_no_file(self):
        files = self.build(texts={"README.md": self.snap.texts["README.md"]})
        self.assertEqual({p for p in files if not p.startswith("docs/assets/")}, {"README.md"})

    def test_a_page_head_comes_from_the_page_index_and_replaces_the_old_one(self):
        pages = [p if p[0] != "docs/TESTING.md" else (p[0], "New title", *p[2:]) for p in docs_pages.PAGES]
        old = docs_pages.with_head("docs/BENCHMARKS.md", "# Benchmarks\n")
        page = docs_pages.with_head("docs/BENCHMARKS.md", old, pages)
        self.assertIn('Next: <a href="TESTING.md">New title</a>', page)
        self.assertNotIn("<img", page)
        self.assertEqual(page.count("<!-- Page head"), 1)
        self.assertTrue(page.endswith("<!-- End of page head. -->\n\n# Benchmarks\n"))

    def test_analyze_keeps_a_head_that_ends_where_the_index_says(self):
        head = docs_pages.page_head("docs/BENCHMARKS.md")
        self.assertTrue(head.startswith(docs_pages.HEAD_START) and head.endswith(docs_pages.HEAD_END))
        self.assertIs(analyze.HEAD_END, docs_pages.HEAD_END)

    def test_the_committed_assets_match_the_script(self):
        code, err = check()
        self.assertEqual(code, 0, "python3 tools/docs_assets.py --check:\n" + err)

    def test_every_page_in_the_index_exists_and_carries_its_head(self):
        for path, *_ in docs_pages.PAGES:
            text = (ROOT / path).read_text(encoding="utf-8")
            self.assertTrue(text.startswith(docs_pages.page_head(path)), path)

    def test_every_docs_page_is_in_the_index(self):
        listed = {row[0] for row in docs_pages.PAGES}
        found = {p.relative_to(ROOT).as_posix() for p in (ROOT / "docs").glob("*.md")}
        self.assertEqual(found - listed, set())

    def test_every_relative_link_and_anchor_resolves(self):
        # The changelog records each release as it shipped, so it can name files removed since.
        pages = [p[0] for p in docs_pages.PAGES if p[0] != "CHANGELOG.md"]
        pages += ["README.md", "plugins/model-router/README.md", "CODE_OF_CONDUCT.md"]
        broken = []
        for page in pages:
            text = (ROOT / page).read_text(encoding="utf-8")
            for target in links(text):
                path, _, anchor = target.partition("#")
                file = (ROOT / page).parent / path if path else ROOT / page
                if not file.exists():
                    broken.append(f"{page}: {target}")
                elif anchor and file.suffix == ".md" and anchor not in anchors(file.read_text(encoding="utf-8")):
                    broken.append(f"{page}: {target}")
        self.assertEqual(broken, [])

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
        for path in ("README.md", "site/index.html", "site/llms.txt", "docs/assets/badge-claude-code.svg"):
            self.assertIn("3.0.0 or later", files[path], path)
            self.assertNotRegex(files[path], r"\b2\.1\.\d+ or later", path)

    def test_the_site_asks_for_no_asset_that_docs_assets_lacks(self):
        self.assertEqual(docs_assets.site_asset_problems('<img src="assets/ladder.svg">'), [])
        self.assertEqual(docs_assets.site_asset_problems('<meta content="https://x.io/r/assets/gone.png">'),
                         ["site/index.html: assets/gone.png is not in docs/assets"])

    def test_the_site_carries_no_crawler_file_and_no_release_date_as_a_page_date(self):
        files = self.build(released="2030-01-01")
        self.assertNotIn("site/robots.txt", files)
        self.assertNotIn("lastmod", files["site/sitemap.xml"])
        self.assertNotIn("dateModified", files["site/index.html"])

    def test_the_redo_diagram_names_the_redo_mark(self):
        source = self.build()["docs/assets/redo-escalation.svg"]
        self.assertIn('"Redo:"', source)
        self.assertNotIn("issued again", source)

    def test_no_generated_svg_animates(self):
        for path, body in self.build().items():
            if path.endswith(".svg"):
                self.assertNotIn("animation", body, path)

    def test_the_version_badge_alt_text_follows_the_plugin_version(self):
        files = self.build(version="9.8.7", released="2030-01-01")
        for path in ("README.md", "site/index.html"):
            self.assertIn('badge-version.svg', files[path], path)
            self.assertIn('alt="version 9.8.7"', files[path], path)

    def test_each_diagrams_alt_text_on_the_site_is_its_svg_label(self):
        texts = dict(self.snap.texts)
        texts["site/index.html"] = re.sub(r'(<img src="assets/ladder\.svg"[^>]*? alt=")[^"]*"', r'\1A redo adds effort first."',
                                          texts["site/index.html"])
        files = self.build(texts=texts)
        diagrams = [p for p in files if p.startswith("docs/assets/") and not p.startswith("docs/assets/badge-")]
        self.assertEqual(len(diagrams), 5)
        for path in diagrams:
            name = path.rsplit("/", 1)[1]
            label = html.unescape(re.search(r'aria-label="([^"]*)"', files[path]).group(1))
            alts = re.findall(rf'<img src="assets/{re.escape(name)}"[^>]*? alt="([^"]*)"', files["site/index.html"])
            self.assertEqual([html.unescape(a) for a in alts], [label], name)

    def test_the_sites_structured_data_parses_and_follows_the_plugin(self):
        def apps(page):
            blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]
            self.assertEqual(len(blocks), 1)
            return next(n for n in blocks[0]["@graph"] if n["@type"] == "SoftwareApplication")
        self.assertEqual(apps(self.build()["site/index.html"])["softwareVersion"], docs_assets.version())
        app = apps(self.build(version="9.8.7", released="2030-01-01", claude_code="3.0.0")["site/index.html"])
        self.assertEqual((app["softwareVersion"], app["datePublished"]), ("9.8.7", "2026-11-23"))
        self.assertTrue(app["softwareRequirements"].startswith("Claude Code 3.0.0 or later;"))
        self.assertFalse({"dateModified", "downloadUrl", "operatingSystem"} & set(app))
        ladder = "Five levels: " + ", ".join(f"{lv} on {m} at {e}" for lv, m, e, *_ in docs_assets.LADDER)
        self.assertIn(ladder, app["featureList"])

    def test_the_llms_index_gives_the_levels_from_the_ladder(self):
        texts = dict(self.snap.texts)
        texts["site/llms.txt"] = re.sub(r"(?m)^- Levels: [^.\n]*\.", "- Levels: lookup on Opus at low.", texts["site/llms.txt"])
        levels = ", ".join(f"{lv} on {m} at {e}" for lv, m, e, *_ in docs_assets.LADDER)
        self.assertIn(f"\n- Levels: {levels}. ", self.build(texts=texts)["site/llms.txt"])

    def test_the_faq_gives_the_hook_times_the_performance_page_measured(self):
        rows = re.findall(r"(?m)^\| `[a-z-]+`, [^|]+\| (\d+) \| (\d+) \|$", (ROOT / "docs/PERFORMANCE.md").read_text(encoding="utf-8"))
        old, new = ([int(row[i]) for row in rows] for i in (0, 1))
        self.assertEqual(len(rows), 16)
        faq = (ROOT / "docs/FAQ.md").read_text(encoding="utf-8")
        self.assertIn(f"{min(new)} to {max(new)} ms on Python 3.13", faq)
        self.assertIn(f"{min(old)} to {max(old)} ms on Apple's Python 3.9.6", faq)

    def test_the_readme_site_and_llms_index_give_the_results_totals(self):
        # These summaries are written by hand, so nothing but this holds them to bench/results.
        totals: dict = {}
        for row in analyze.load(sorted((ROOT / "bench" / "results").glob("*.jsonl"))).rows:
            runs, solved, cost, wall = totals.get(row["config"], (0, 0, 0.0, 0.0))
            totals[row["config"]] = (runs + 1, solved + bool(row["passed"]), cost + row["total_cost_usd"],
                                     wall + row["wall_ms"] / 1000)
        texts = {name: (ROOT / name).read_text(encoding="utf-8") for name in ("README.md", "site/index.html", "site/llms.txt")}
        for config, (runs, solved, spent, secs) in totals.items():
            row = f"| {solved} of {runs} | ${spent / solved:.4f} | ${spent:.2f} | {secs:,.0f} s |"
            self.assertTrue(row in texts["README.md"], f"README.md lacks {row} ({config})")
        for router, baseline in (("plugin", "defaults"), ("plugin-held", "defaults")):
            (_, _, cost, wall), (_, _, base_cost, base_wall) = totals[router], totals[baseline]
            for config in (router, baseline):
                runs, solved, spent, secs = totals[config]
                wanted = {"site/index.html": [f"${spent:.2f}", f"{secs:,.0f} s", f"{solved} of {runs}"],
                          "site/llms.txt": [f"${spent:.2f}", f"{solved} of {runs}"]}
                for name, figures in wanted.items():
                    for figure in figures:
                        self.assertTrue(figure in texts[name], f"{name} lacks {figure} ({config})")
            for name in ("README.md", "site/index.html"):
                for ratio in (cost / base_cost, wall / base_wall):
                    self.assertTrue(f"{ratio:.2f} times" in texts[name], f"{name} lacks {ratio:.2f} times ({router} against {baseline})")

    def test_the_pages_give_the_wall_time_without_wakeup_waits_and_the_median_task_ratio(self):
        rows = analyze.load(sorted((ROOT / "bench" / "results").glob("*.jsonl"))).rows
        tasks = sorted({r["task"] for r in rows})

        def seconds(row, bare):
            return (row["wall_ms"] - ((row["wakeup_wait_ms"] or 0) if bare else 0)) / 1000

        def summed(config):
            return sum(seconds(r, True) for r in rows if r["config"] == config)

        def ratios(config, bare):
            def mid(arm, task):
                return statistics.median(seconds(r, bare) for r in rows if r["config"] == arm and r["task"] == task)
            return [mid(config, t) / mid("defaults", t) for t in tasks]

        def by_task(config, bare):
            return statistics.median(ratios(config, bare))

        def spread(bare):
            every = ratios("plugin", bare)
            lone = [statistics.median(every[:i] + every[i + 1:]) for i in range(len(every))]
            return f"the {by_task('plugin', bare):.2f} to between {min(lone):.2f} and {max(lone):.2f}"

        def count(config, key):
            return sum(bool(r[key]) for r in rows if r["config"] == config)

        names = ("README.md", "site/index.html", "site/llms.txt", "docs/FAQ.md", "bench/README.md", "CHANGELOG.md")
        texts = {name: (ROOT / name).read_text(encoding="utf-8") for name in names}
        waited = count("plugin", "wakeup_wait_ms"), count("defaults", "wakeup_wait_ms")
        held_set = count("plugin-held", "wakeups_set")
        held_stopped = count("plugin-held", "wakeups_cancelled")

        def verb(name):
            return "cancel" if name == "site/llms.txt" else "cancelled"

        def held(name):
            return "<code>plugin-held</code>" if name == "site/index.html" else "`plugin-held`"

        # The pages say the plugin's runs cancelled none of the wakeups they set.
        self.assertEqual(count("plugin", "wakeups_cancelled"), 0)
        self.assertGreater(count("plugin", "wakeups_set"), 0)
        slower = [sum(x > 1 for x in ratios("plugin", bare)) for bare in (False, True)]
        whole = sum(r["wall_ms"] for r in rows if r["config"] == "plugin") / sum(
            r["wall_ms"] for r in rows if r["config"] == "defaults")
        wanted = {name: [f"{summed('plugin') / summed('defaults'):.2f} times",
                         f"Neither the {whole:.2f} nor the {summed('plugin') / summed('defaults'):.2f} total is beyond noise",
                         "which resumes the session later",
                         f"slower on {slower[0]} of the {len(tasks)} tasks ({slower[1]} without the waits)",
                         f"{by_task('plugin', False):.2f} ({by_task('plugin', True):.2f} without)",
                         f"had {waited[0]} runs sit on a wakeup against {waited[1]} for",
                         "so it is only a hint", f"{held(name)} runs {verb(name)} {held_stopped} of {held_set}"]
                  for name in names}
        for name in names:
            if name == "site/llms.txt":
                wanted[name][5] = f"has {waited[0]} runs that sit on a wakeup against {waited[1]} for"
                wanted[name].append("cancel none of the wakeups they set")
            else:
                wanted[name].append("cancelled none of the wakeups they set")
        for name in ("README.md", "site/index.html"):
            wanted[name].append(f"{summed('plugin-held') / summed('defaults'):.2f} times without the wakeup waits, both "
                                "within noise")
            wanted[name] += [f"{by_task('plugin-held', bare):.2f}" for bare in (False, True)]
        for name in ("README.md", "site/index.html", "site/llms.txt", "bench/README.md"):
            wanted[name] += [spread(False), spread(True)]
        wanted["site/index.html"] += [f"{summed(c):,.0f} s" for c in ("plugin", "defaults")]
        for name, figures in wanted.items():
            for figure in figures:
                self.assertTrue(figure in texts[name], f"{name}: {figure}")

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

    def test_an_invalid_or_inaccessible_svg_is_reported(self):
        ok = '<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="a"><title>a</title></svg>'
        self.assertEqual(docs_assets.problems_in_svg("ok.svg", ok), [])
        self.assertIn("not valid XML", docs_assets.problems_in_svg("a.svg", "<svg>")[0])
        self.assertIn("aria-label", docs_assets.problems_in_svg("b.svg", ok.replace(' aria-label="a"', ""))[0])

    def test_a_registry_level_that_drifts_from_the_ladder_stops_the_build(self):
        registry = json.loads((ROOT / "plugins/model-router/config/models.json").read_text(encoding="utf-8"))
        registry["levels"]["lookup"]["effort"] = "xhigh"
        with self.assertRaises(SystemExit) as raised:
            docs_assets.check_ladder_against_registry(registry)
        self.assertIn("LADDER differs", str(raised.exception))

    def test_a_site_url_move_rewrites_the_body_and_the_sitemap(self):
        page = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        url = docs_assets.SITE_URL.search(page).group(1)
        old = "https://old.example.com/"
        head, sep, tail = page.partition("-->")
        texts = {"site/index.html": head + sep + tail.replace(url, old),
                 "site/sitemap.xml": f"<urlset><url><loc>{old}</loc></url></urlset>"}
        files = docs_assets.site_files(self.snap.texts["docs/FAQ.md"], texts, "2.0.0", "2030-01-01", "2.1.0")
        moved_tail = files["site/index.html"].partition("-->")[2]
        self.assertIn(url, moved_tail)
        self.assertNotIn(old, moved_tail)
        self.assertIn(f"<loc>{url}</loc>", files["site/sitemap.xml"])

    def test_a_site_url_move_rewrites_the_llms_index(self):
        page = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        llms = (ROOT / "site" / "llms.txt").read_text(encoding="utf-8")
        url = docs_assets.SITE_URL.search(page).group(1)
        old = "https://old.example.com/"
        head, sep, tail = page.partition("-->")
        texts = {"site/index.html": head + sep + tail.replace(url, old),
                 "site/sitemap.xml": f"<urlset><url><loc>{old}</loc></url></urlset>",
                 "site/llms.txt": llms.replace(url, old)}
        moved = docs_assets.site_files(self.snap.texts["docs/FAQ.md"], texts, "2.0.0", "2030-01-01", "2.1.0")["site/llms.txt"]
        self.assertIn(f"Site: {url}", moved)
        self.assertNotIn(old, moved)

    def test_a_link_url_with_an_ampersand_is_escaped_once(self):
        self.assertIn('<a href="https://example.com/?a=1&amp;b=2">x</a>', docs_assets.md_html("[x](https://example.com/?a=1&b=2)"))

    def test_a_heading_inside_a_code_fence_stays_in_its_answer(self):
        faq = "# FAQ\n\n## First?\nSee below.\n\n```md\n## Not a question\n```\n\n## Second?\nYes.\n"
        self.assertEqual(docs_assets.faq_entries(faq), [("First?", "See below. ```md ## Not a question ```"), ("Second?", "Yes.")])

    def test_the_site_hero_warns_of_the_strict_refusal_before_the_install_command(self):
        page = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        hero = page[page.index('<div class="hero"'):page.index('id="cmd"')]
        self.assertIn("refused after about 100,000 characters", hero)
        self.assertIn("until it starts an agent", hero)

    def test_a_low_contrast_ink_is_reported_and_the_palette_is_restored(self):
        self.assertEqual(docs_assets.palette_problems(), [])
        with unittest.mock.patch.dict(docs_assets.LIGHT, {"ink": docs_assets.LIGHT["card"]}):
            problems = docs_assets.palette_problems()
        self.assertIn("light: ink on card is 1.00:1, under 7", problems)
        self.assertEqual(docs_assets.palette_problems(), [])

    def test_pill_text_under_normal_text_contrast_is_reported(self):
        self.assertEqual(docs_assets.pill_problems(docs_assets.pill(0, 0, "redo", cls="rt", tcls="tag")), [])
        self.assertEqual(docs_assets.pill_problems(docs_assets.pill(0, 0, "on", cls="r1", tcls="tag")),
                         ["light: on pill text on r1 is 4.20:1, under 4.5"])
        for name in ("ladder.svg", "redo-escalation.svg", "stop-checks.svg", "precedence.svg", "two-paths.svg"):
            source = (ROOT / "docs" / "assets" / name).read_text(encoding="utf-8")
            self.assertEqual(docs_assets.pill_problems(source), [], name)

    def test_the_site_says_a_delegating_session_starts_with_no_note(self):
        page = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        card = re.search(r"<h3>Guides the pick</h3><p>(.*?)</p>", page).group(1)
        self.assertIn("the session starts with no note", card)
        self.assertNotIn("session note", page)

    def test_a_label_past_its_limit_is_reported_on_the_layout(self):
        docs_assets.LAYOUT.clear()
        self.addCleanup(docs_assets.LAYOUT.clear)
        docs_assets.room("ladder.svg: test", 80, 90)
        docs_assets.room("ladder.svg: test", 100, 90)
        self.assertEqual(docs_assets.LAYOUT, ["ladder.svg: test: text ends at 100, past 90"])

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
        self.stops(lambda: docs_assets.with_cards(f"# Docs\n{docs_assets.CARDS_START}\n<table>\n"),
                   "docs/README.md", docs_assets.CARDS_END)

    def test_a_site_page_with_a_marker_missing(self):
        page = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        site = lambda text: docs_assets.site_files("", {"site/index.html": text}, "0.0.0", "2030-01-01", "2.1.0")  # noqa: E731
        self.stops(lambda: site(docs_assets.SITE_URL.sub("", page)), "site/index.html", "SITE_URL")
        for mark in docs_assets.FAQ_HTML:
            self.stops(lambda: site(page.replace(mark, "")), "site/index.html", mark)

    def test_a_results_file_with_a_torn_last_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            torn = Path(tmp) / "results" / "a-lookup.jsonl"
            torn.parent.mkdir()
            first = json.dumps({"task": "lookup-todo-count", "schema": analyze.run.ROW_SCHEMA})
            torn.write_text(first + '\n{"task": "look', encoding="utf-8")
            self.stops(lambda: analyze.load([torn]), f"{torn.resolve()}:2")


def cited_tests(page: str) -> set:
    """The tests a page names: a Python one by its name in code, a Node.js one as Node "its title"."""
    return ({t.rsplit(".", 1)[-1] for t in re.findall(r"`([\w.]+)`", page) if t.rsplit(".", 1)[-1].startswith("test_")}
            | set(re.findall(r'Node "([^"]+)"', page)))


def defined_tests() -> set:
    python = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "tests").glob("*.py")))
    node = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "tests" / "mod").glob("*.test.ts")))
    titles = re.findall(r"""^test\((?:'((?:\\.|[^'\\])*)'|"((?:\\.|[^"\\])*)"|`([^`]*)`)""", node, re.M)
    return (set(re.findall(r"^\s*def (test\w*)\(", python, re.M))
            | {(a or b or c).replace("\\'", "'").replace('\\"', '"') for a, b, c in titles})


class CitedTests(unittest.TestCase):
    # Citations of tests that went with the Python runtime. A page that is rewritten lowers its number, and no new one may come.
    OWED = {"CLAUDE_CODE_DOCS.md": 291, "PERFORMANCE.md": 5, "SECURITY.md": 391, "TESTING.md": 2}

    def test_every_test_a_page_cites_exists(self):
        defined = defined_tests()
        for path in sorted([*(ROOT / "docs").glob("*.md"), ROOT / "README.md", ROOT / "CONTRIBUTING.md"]):
            with self.subTest(path.name):
                dead = sorted(cited_tests(path.read_text(encoding="utf-8")) - defined)
                self.assertEqual(len(dead), self.OWED.get(path.name, 0), f"{path.name} cites tests that don't exist: {dead[:20]}")

    def test_the_pages_that_prove_their_claims_cite_tests(self):
        for name in ("SECURITY.md", "CLAUDE_CODE_DOCS.md"):
            self.assertGreater(len(cited_tests((ROOT / "docs" / name).read_text(encoding="utf-8"))), 100, name)


class Diagrams(unittest.TestCase):
    SVG = "{http://www.w3.org/2000/svg}"

    def parse(self, name: str):
        return ET.parse(ROOT / "docs" / "assets" / name).getroot()

    def test_each_diagram_is_a_titled_svg_that_its_page_links(self):
        for page, names in (("ARCHITECTURE.md", ("two-paths.svg", "ladder.svg", "redo-escalation.svg")),
                            ("GUIDE.md", ("precedence.svg", "stop-checks.svg"))):
            linked = (ROOT / "docs" / page).read_text(encoding="utf-8")
            for name in names:
                root = self.parse(name)
                self.assertTrue(all(root.get(key) for key in ("viewBox", "width", "height")), name)
                self.assertTrue(root.find(f"{self.SVG}title").text.strip(), name)
                self.assertIn(f"](assets/{name})", linked)
                self.assertIn("prefers-color-scheme: dark", (ROOT / "docs" / "assets" / name).read_text(encoding="utf-8"), name)

    def test_the_two_paths_diagram_names_every_settings_hook_and_files_that_exist(self):
        plugin = ROOT / "plugins" / "model-router"
        root = self.parse("two-paths.svg")
        words = " ".join((cell.text or "").strip() for cell in root.iter(f"{self.SVG}text")).split()
        for event in json.loads((plugin / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]:
            self.assertIn(event, words)
            self.assertRegex(root.get("aria-label"), rf"\b{event}\b")
        named = set(re.findall(r"(?:hooks|scripts)/[\w./-]*\w", root.get("aria-label") + " " + " ".join(words)))
        self.assertGreater(len(named), 4)
        self.assertEqual([name for name in sorted(named) if not (plugin / name).exists()], [])


if __name__ == "__main__":
    unittest.main()
