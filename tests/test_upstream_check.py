"""Tests for tools/upstream_check.py, the maintainer's daily comparison with compat/baseline.json."""
from __future__ import annotations

import http.client
import http.server
import io
import json
import re
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from support import ROOT, SLOWDOWN

sys.path.insert(0, str(ROOT / "tools"))
import upstream_check as up  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"

DOCS = "https://code.claude.com/docs/en/"
TABLE = ("| Model alias | Behavior |\n| --- | --- |\n| **`default`** | x |\n| **`best`** | x |\n"
         "| **`fable`** | x |\n| **`sonnet`** | x |\n| **`opus`** | x |\n| **`haiku`** | x |\n"
         "| **`sonnet[1m]`** | x |\n| **`opusplan`** | x |\n| **`saga`** | x |\n")
INDEX = (FIXTURES / "llms.txt").read_text(encoding="utf-8") + f"- [Model configuration]({up.MODEL_CONFIG_PAGE}): Aliases.\n"


def fake(url: str) -> str:
    if url == up.CHANGELOG_PAGE:
        return (FIXTURES / "changelog.md").read_text(encoding="utf-8")
    if url == up.DOCS_INDEX:
        return INDEX
    if url == up.DEPRECATIONS_PAGE:
        return (FIXTURES / "model-deprecations.md").read_text(encoding="utf-8")
    if url == up.NPM_PACKAGE:
        return json.dumps({"dist-tags": {"latest": "2.1.99"}, "versions": {"2.1.99": {}, "2.1.332": {}, "2.1.331": {}, "3.0.0-beta.1": {}}})
    return TABLE if url == up.MODEL_CONFIG_PAGE else f"the text of {url}"


class Parsers(unittest.TestCase):
    def test_parse_fixtures(self):
        releases = up.parse_changelog((FIXTURES / "changelog.md").read_text(encoding="utf-8"))
        self.assertEqual(releases[:2], [{"version": "2.1.331", "date": "November 23, 2026"},
                                        {"version": "2.1.330", "date": "November 20, 2026"}])
        self.assertEqual(len(releases), 3)
        self.assertIn(DOCS + "hooks.md", up.parse_llms_index(INDEX))
        life = up.parse_deprecations((FIXTURES / "model-deprecations.md").read_text(encoding="utf-8"))
        self.assertEqual(life["claude-opus-5-5"]["state"], "Active")
        self.assertEqual(life["claude-sonnet-4-5-20250929"],
                         {"state": "Deprecated", "deprecated": "September 30, 2026", "retires": "November 30, 2026",
                          "replacement": "claude-sonnet-5-5"})

    def test_a_retirement_with_two_suggested_replacements_names_both(self):
        page = ("| claude-opus-4-5-20251101 | Deprecated | November 23, 2026 | January 22, 2027 |\n\n"
                "| January 22, 2027 | `claude-opus-4-5-20251101` | `claude-opus-5-6` or `claude-opus-5-5` |\n")
        self.assertEqual(up.parse_deprecations(page)["claude-opus-4-5-20251101"]["replacement"], "claude-opus-5-6 or claude-opus-5-5")

    def test_a_release_without_a_date_line_still_counts(self):
        self.assertEqual(up.parse_changelog("**2.1.9**\n\n* Fixed a thing\n\n**Added**\n"),
                         [{"version": "2.1.9", "date": ""}])

    def test_aliases_and_families(self):
        aliases = up.parse_model_aliases(TABLE)
        self.assertIn("sonnet[1m]", aliases)
        self.assertEqual(up.model_families(aliases), ["fable", "haiku", "opus", "saga", "sonnet"])
        self.assertGreater(up.version_key("2.1.330"), up.version_key("2.1.99"))

    def test_the_pages_routing_rests_on_are_watched(self):
        # The effort order, the cache rules, fast mode, the advisor and headless runs all decide what the router may do.
        for slug in ("env-vars", "prompt-caching", "fast-mode", "advisor", "headless", "best-practices", "workflows",
                     "hooks", "plugins/manifest-reference", "plugins/mods/api", "errors", "amazon-bedrock"):
            self.assertTrue(up.watched(DOCS + slug + ".md"), slug)
        self.assertFalse(up.watched(DOCS + "voice.md"))
        for url in up.PLATFORM_PAGES:
            self.assertTrue(up.watched(url), url)

    def test_every_page_the_docs_take_a_fact_from_is_watched(self):
        # The benchmark's page describes one run on one version. The changelog is read by release.
        pages = [ROOT / "README.md", *(p for p in (ROOT / "docs").glob("*.md") if p.name != "BENCHMARKS.md")]
        cited = {slug for page in pages for slug in re.findall(re.escape(DOCS) + r"([\w/-]+)", page.read_text(encoding="utf-8"))}
        self.assertGreater(len(cited), 20)
        self.assertEqual({slug for slug in cited if not up.watched(slug)} - {"changelog"}, set())

    def test_the_shipped_baseline_lists_the_registry_models(self):
        baseline = json.loads((ROOT / "compat" / "baseline.json").read_text(encoding="utf-8"))
        self.assertEqual(set(up.model_families(baseline["aliases"])), set(json.loads(up.REGISTRY.read_text())["models"]))
        self.assertTrue(baseline["watched"] and all(up.watched(url) for url in baseline["watched"]))


def state(**given) -> dict:
    """What a review holds or a fetch finds: nothing of note, but for what is given."""
    return {"claude_code_version": "2.1.100", "newest": "2.1.100", "releases": [], "pages": [], "watched": {}, "lifecycle": {},
            "aliases": ["haiku", "sonnet", "opus", "fable"], **given}


class Diff(unittest.TestCase):
    def test_a_body_change_to_a_watched_page_is_flagged_and_other_pages_only_when_added_or_removed(self):
        changes = up.diff(state(pages=[DOCS + "hooks.md", DOCS + "voice.md"], watched={DOCS + "hooks.md": "a"}), state(
            releases=[{"version": "2.1.101", "date": ""}, {"version": "2.1.99", "date": ""}], pages=[DOCS + "hooks.md", DOCS + "plugins/new.md", DOCS + "other.md"],
            watched={DOCS + "hooks.md": "b", DOCS + "plugins/new.md": "a"}))
        self.assertEqual([r["version"] for r in changes["new_releases"]], ["2.1.101"])
        self.assertEqual(changes["watched_pages_touched"], [DOCS + "hooks.md", DOCS + "plugins/new.md"])
        self.assertIn(f"Docs pages added (2):\n- {DOCS}other.md\n- {DOCS}plugins/new.md\n", up.report(changes))
        self.assertIn(f"Docs pages removed (1):\n- {DOCS}voice.md\n", up.report(changes))
        self.assertFalse(up.has_pending(up.diff(state(), state(pages=[DOCS + "new.md"]))))  # a page the plugin isn't built on opens no issue by itself

    def test_an_alias_that_came_or_went_is_named_and_is_pending_alone(self):
        for aliases, wanted in ((["haiku", "sonnet", "opus", "fable", "saga"], ("New", "saga")), (["haiku", "sonnet", "opus"], ("Registry", "fable"))):
            changes = up.diff(state(), state(aliases=aliases))
            self.assertTrue(up.has_pending(changes))
            self.assertEqual(re.findall(r"^(New|Registry) model.*: (.+)$", up.report(changes), re.M), [wanted])

    def test_a_model_that_retires_moves_its_date_or_leaves_the_table_is_flagged_once(self):
        active = {"claude-sonnet-4-5": {"state": "Active", "retires": "Not before X"}, "claude-opus-5-5": {"state": "Active", "retires": "Not before X"}}
        leaving = {**active, "claude-sonnet-4-5": {"state": "Deprecated", "retires": "To be announced"}}
        moved = {**active, "claude-sonnet-4-5": {"state": "Deprecated", "retires": "November 30, 2026"}}
        for was, now, found, said in (
                (active, leaving, "newly_deprecated", "claude-sonnet-4-5: Deprecated, retires To be announced"),
                (leaving, moved, "retirement_changed", "claude-sonnet-4-5: retirement moved from To be announced to November 30, 2026"),
                (moved, {"claude-opus-5-5": active["claude-opus-5-5"]}, "models_dropped", "Models the status table no longer lists: claude-sonnet-4-5")):
            with self.subTest(found):
                changes = up.diff(state(lifecycle=was), state(lifecycle=now))
                self.assertEqual([key for key in ("newly_deprecated", "retirement_changed", "models_dropped") if changes[key]], [found])
                self.assertTrue(up.has_pending(changes))
                self.assertIn(said, up.report(changes))
                self.assertFalse(up.has_pending(up.diff(state(lifecycle=now), state(lifecycle=now))))

    def test_a_new_version_of_a_model_is_named_and_is_pending_alone(self):
        """docs/STRATEGY.md asks for trials as soon as one is out."""
        was = {"claude-sonnet-5-6": {"state": "Active", "retires": "Not before X"}}
        changes = up.diff(state(lifecycle=was), state(lifecycle={**was, "claude-sonnet-5-7": was["claude-sonnet-5-6"]}))
        self.assertTrue(up.has_pending(changes))
        self.assertIn("New models: claude-sonnet-5-7", up.report(changes))
        self.assertEqual([key for key in ("newly_deprecated", "retirement_changed", "models_dropped") if changes[key]], [], "it is no retirement")
        gone = up.diff(state(lifecycle=was), state(lifecycle={**was, "claude-sonnet-5-7": {"state": "Retired", "retires": "X"}}))
        self.assertNotIn("New models", up.report(gone))


class Command(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.baseline, self.changes = Path(self.tmp.name) / "baseline.json", Path(self.tmp.name) / "changes.json"
        self.review("2.1.330")

    def review(self, version: str) -> None:
        self.baseline.write_text(json.dumps(state(claude_code_version=version)), encoding="utf-8")

    def run_check(self, *argv: str, get=fake) -> str:
        with mock.patch.object(up, "http_get", side_effect=get), redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(up.main(["--baseline", str(self.baseline), *argv]), 0)
        return buf.getvalue()

    def pending(self) -> bool:
        return json.loads(self.changes.read_text())["pending"]

    def test_it_writes_whether_anything_is_pending(self):
        self.assertIn("Baseline written for Claude Code 2.1.331", self.run_check("--write"))
        kept = json.loads(self.baseline.read_text())
        self.assertEqual([url for url in kept["pages"] if url in kept["watched"]], [url for url in kept["pages"] if up.watched(url)])
        self.assertIn(DOCS + "prompt-library.md", set(kept["pages"]) - set(kept["watched"]))
        out = self.run_check("--json-out", str(self.changes))
        self.assertEqual(out, "Last reviewed Claude Code version: 2.1.331\nNewest version published on npm: 2.1.332\nNo new releases.\n\nNothing to review.\n")
        self.assertIs(self.pending(), False)
        self.baseline.write_text(json.dumps({**json.loads(self.baseline.read_text()), "claude_code_version": "2.1.330"}))
        self.assertIn("- 2.1.331 (November 23, 2026)", self.run_check("--json-out", str(self.changes)))
        self.assertIs(self.pending(), True)

    def test_a_write_never_lowers_the_version(self):
        self.review("2.1.332")
        self.assertIn("2.1.332", self.run_check("--write"))
        self.assertEqual(json.loads(self.baseline.read_text(encoding="utf-8"))["claude_code_version"], "2.1.332")

    def test_a_watched_page_whose_text_changed_is_pending(self):
        self.run_check("--write")
        out = self.run_check("--json-out", str(self.changes),
                             get=lambda url: "new text" if url == DOCS + "hooks.md" else fake(url))
        self.assertIs(self.pending(), True)
        self.assertIn(DOCS + "hooks.md", out)

    def failed_check(self, *argv: str, get) -> tuple[int, str, str]:
        with mock.patch.object(up, "http_get", side_effect=get), redirect_stdout(io.StringIO()) as out, \
                redirect_stderr(io.StringIO()) as err:
            code = up.main(["--baseline", str(self.baseline), *argv])
        return code, out.getvalue(), err.getvalue()

    def test_a_wrong_path_is_said_in_one_line_before_any_page_is_loaded(self):
        def loaded(url):
            raise AssertionError(f"{url} was loaded")

        missing = str(Path(self.tmp.name) / "none" / "changes.json")
        code, out, err = self.failed_check("--json-out", missing, get=loaded)
        self.assertEqual((code, out, err.count("\n")), (1, "", 1), err)
        self.assertIn("is not a folder", err)
        for text in ("{", None):
            if text is None:
                self.baseline.unlink()
            else:
                self.baseline.write_text(text, encoding="utf-8")
            with self.subTest(text=text):
                code, out, err = self.failed_check("--json-out", str(self.changes), get=loaded)
                self.assertEqual((code, out, err.count("\n")), (1, "", 1), err)

    def test_an_empty_feed_is_an_error_not_data(self):
        for feed in (up.CHANGELOG_PAGE, up.DOCS_INDEX, up.MODEL_CONFIG_PAGE, up.DEPRECATIONS_PAGE, up.NPM_PACKAGE):
            def down(url, feed=feed):
                return "<html>Down for maintenance</html>" if url == feed else fake(url)

            with self.subTest(feed=feed):
                self.assertEqual(self.failed_check("--write", get=down)[0], 1)
                self.assertEqual(self.failed_check("--json-out", str(self.changes), get=down)[0], 1)
            self.assertEqual(json.loads(self.baseline.read_text(encoding="utf-8")), state(claude_code_version="2.1.330"))
            self.assertFalse(self.changes.exists())

    def test_a_failed_check_is_one_line_in_the_report_and_fails_ci(self):
        def offline(url):
            raise OSError("no network")

        self.run_check("--write")
        code, out, err = self.failed_check(get=offline)
        self.assertEqual((code, out, err), (0, "Upstream check failed: no network\n", ""))
        code, out, err = self.failed_check("--json-out", str(self.changes), get=offline)
        self.assertEqual((code, out, err), (1, "", "Upstream check failed: no network\n"))


class Requests(unittest.TestCase):
    def serve(self, raw: dict, delay: float) -> str:
        """Serves each path's raw bytes one at a time, `delay` seconds apart, or a dripped 200 body."""

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path not in raw:
                    self.send_response(200)
                    self.end_headers()
                try:
                    for byte in raw.get(self.path, b"x" * 1000):
                        self.wfile.write(bytes([byte]))
                        self.wfile.flush()
                        time.sleep(delay)
                except OSError:
                    pass  # the client gave up

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def test_a_request_that_keeps_dripping_stops_at_its_deadline(self):
        base = self.serve({}, delay=0.05)
        started = time.monotonic()
        with mock.patch.object(up, "HTTP_TIMEOUT", 0.5), self.assertRaises(OSError):
            up.http_get(base + "/slow")
        self.assertLess(time.monotonic() - started, 2 * SLOWDOWN)

    def test_a_body_cut_short_is_a_failed_request(self):
        base = self.serve({"/cut": b"HTTP/1.0 200 OK\r\nContent-Length: 100\r\n\r\n" + b"x" * 10, "/whole": b"HTTP/1.0 200 OK\r\nContent-Length: 5\r\n\r\ncaf\xc3\xa9"}, delay=0)
        self.assertEqual(up.http_get(base + "/whole"), "caf\u00e9")
        with self.assertRaises(http.client.IncompleteRead):
            up.http_get(base + "/cut")


if __name__ == "__main__":
    unittest.main()
