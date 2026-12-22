"""Checks on the CI workflows and the version check they run."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECK = ROOT / "tools" / "plugin_version.py"
MANIFEST = Path("plugins/model-router/.claude-plugin/plugin.json")


def window() -> list:
    """The two Claude Code versions the plugin supports, older first."""
    return json.loads((ROOT / "compat" / "baseline.json").read_text(encoding="utf-8"))["supported_claude_code"]


class PluginVersion(unittest.TestCase):
    def setUp(self):
        # Versions moved around before the first release, then one release was tagged and two changes followed.
        self.repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo, True)
        self.git("init", "-q")
        for step, version in enumerate(("0.1.0", "0.2.0", "0.1.1", "0.1.0")):
            self.set_version(version, extra=str(step))
            self.commit()
        self.git("tag", "v0.1.0")
        for version in ("0.1.3", "0.1.2"):
            self.set_version(version)
            self.commit()
        self.base = self.git("rev-parse", "HEAD").strip()

    def git(self, *args):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
            cwd=self.repo, capture_output=True, text=True, check=True,
        ).stdout

    def set_version(self, version, extra=""):
        path = self.repo / MANIFEST
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"name": "model-router", "version": version, "extra": extra}, indent=2) + "\n")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")

    def run_check(self):
        result = subprocess.run([sys.executable, str(CHECK), self.base], cwd=self.repo, capture_output=True, text=True)
        return result.returncode, result.stdout

    def test_a_missing_or_unknown_base_gets_a_usage_line(self):
        for args in ([], ["nosuchref"]):
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, str(CHECK), *args], cwd=self.repo, capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
                self.assertIn("usage: plugin_version", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_no_plugin_change_passes(self):
        self.assertEqual(self.run_check(), (0, "No plugin change.\n"))

    def test_a_readme_only_change_keeps_the_version(self):
        (self.repo / "plugins/model-router/README.md").write_text("new words\n")
        self.commit()
        self.assertEqual(self.run_check()[0], 0)

    def test_a_change_with_the_base_version_fails(self):
        self.set_version("0.1.2", extra="x")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("0.1.2 was already carried", out)

    def test_a_version_carried_since_the_first_release_fails_even_untagged(self):
        self.set_version("0.1.3", extra="x")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("0.1.3 was already carried", out)

    def test_a_version_carried_only_before_the_first_release_passes(self):
        # Nothing was released then, so only an install made from the branch itself holds a copy under it.
        for version in ("0.2.0", "0.1.1"):
            self.set_version(version, extra="x")
            self.commit()
            code, out = self.run_check()
            self.assertEqual((code, out), (0, f"Version {version} was last carried before the first release, v0.1.0.\n"))

    def test_a_version_carried_between_two_releases_fails_since_the_first_one_counts(self):
        for version in ("0.1.5", "0.1.6"):
            self.set_version(version)
            self.commit()
        self.git("tag", "v0.1.9")
        self.set_version("0.1.7")
        self.commit()
        self.base = self.git("rev-parse", "HEAD").strip()
        self.set_version("0.1.5", extra="x")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("0.1.5 was already carried", out)

    def test_the_version_the_base_holds_fails_though_no_commit_since_the_first_release_changed_it(self):
        self.git("tag", "-d", "v0.1.0")
        self.git("tag", "v1")
        self.set_version("0.1.2", extra="x")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("0.1.2 was already carried", out)

    def test_the_first_releases_own_version_fails(self):
        self.set_version("0.1.0", extra="x")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("already tagged v0.1.0", out)

    def test_a_tagged_version_fails(self):
        self.git("tag", "v0.3.0", self.base)
        self.set_version("0.3.0")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("already tagged v0.3.0", out)

    def test_a_version_only_a_merged_branch_carried_passes(self):
        # The base branch's own tip never held it, so no install made from the base branch has a copy under it.
        main = self.git("rev-parse", "--abbrev-ref", "HEAD").strip()
        self.git("checkout", "-q", "-b", "side")
        for version in ("0.3.0", "0.1.4"):
            self.set_version(version)
            self.commit()
        self.git("checkout", "-q", main)
        self.git("merge", "-q", "--no-ff", "side", "-m", "merge")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.set_version("0.3.0", extra="x")
        self.commit()
        self.assertEqual(self.run_check(), (0, "Version 0.3.0 is new.\n"))
        self.set_version("0.1.4", extra="y")
        self.commit()
        self.assertIn("0.1.4 was already carried", self.run_check()[1])

    def test_a_new_version_passes(self):
        self.set_version("0.2.1")
        self.commit()
        self.assertEqual(self.run_check(), (0, "Version 0.2.1 is new.\n"))

    def test_a_version_bump_that_is_not_committed_is_not_read(self):
        self.set_version("0.1.2", extra="x")
        self.commit()
        self.set_version("0.2.1")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("0.1.2 was already carried", out)


class Workflows(unittest.TestCase):
    def test_the_type_check_also_runs_the_mod_field_check_on_the_types_it_downloads(self):
        # No CI job has Claude Code's own types installed, so without this the field check skips everywhere.
        script = (ROOT / "tests" / "mod" / "typecheck.sh").read_text(encoding="utf-8")
        self.assertIn('MODEL_ROUTER_MOD_TYPES="$work/claude-code.d.ts" python3 -m unittest test_model_router.ModApiTypes',
                      script)

    def test_the_type_check_installs_its_packages_without_running_their_scripts(self):
        script = (ROOT / "tests" / "mod" / "typecheck.sh").read_text(encoding="utf-8")
        self.assertRegex(script, r"npm install [^\n]*--ignore-scripts")

    def test_only_a_pull_request_run_is_cancelled_by_a_newer_one(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        block = re.search(r"^concurrency:\n((?:[ \t]+\S.*\n)+)", ci, re.M).group(1)
        group = re.search(r"group: (.*)", block).group(1)
        cancel = re.search(r"cancel-in-progress: (.*)", block).group(1)
        self.assertIn("github.event_name == 'pull_request'", group)
        self.assertIn("github.ref", group)
        self.assertIn("github.run_id", group)
        self.assertEqual(cancel, "${{ github.event_name == 'pull_request' }}")
        self.assertLess(ci.index("\npermissions:"), ci.index("\nconcurrency:"))
        self.assertLess(ci.index("\nconcurrency:"), ci.index("\njobs:"))

    def test_one_ubuntu_cell_runs_a_python_newer_than_the_matrix_lists(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        cells = re.findall(r'- os: (\S+)\n\s+python: "([\d.]+)"', ci)
        self.assertIn(("ubuntu-latest", "3.15"), cells)

    def test_validate_runs_on_both_versions_of_the_window(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        matrix = re.findall(r'"([^"]+)"', re.search(r"claude-code: \[([^\]]*)\]", ci[:ci.index("\n  probe:")]).group(1))
        self.assertEqual(matrix, window())

    def test_validate_runs_the_render_tests_and_the_testing_page_names_the_window(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        job = ci[ci.index("\n  validate:"):ci.index("\n  probe:")]
        self.assertRegex(job, r"- name: Render tests\n\s+run: claude plugin test plugins/model-router\n\s+- name:")
        self.assertNotRegex(job, r"\bif:|continue-on-error")  # a step or job that may skip or fail quietly
        testing = (ROOT / "docs/TESTING.md").read_text(encoding="utf-8")
        row = next(line for line in testing.splitlines() if line.startswith("| Render tests |"))
        self.assertIn(f"on Claude Code {window()[0]} and {window()[1]} ", row)
        self.assertIn("in CI's `validate` job", row)

    def test_the_probe_runs_on_both_versions_of_the_window(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        job = ci[ci.index("\n  probe:"):ci.index("\n  live:")]
        matrix = re.findall(r'"([^"]+)"', re.search(r"claude-code: \[([^\]]*)\]", job).group(1))
        self.assertEqual(matrix, window())

    def test_the_live_job_runs_on_the_newest_version_of_the_window(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn(f"claude-code@{window()[1]}\n", ci[ci.index("\n  live:"):])

    def test_a_test_that_runs_an_eval_fixture_skips_off_posix(self):
        # CI runs these files on Windows, where the `python3` a fixture calls may not be there.
        import ast
        import collections
        missing = []
        for path in sorted((ROOT / "tests").glob("test_*.py")):
            text = path.read_text(encoding="utf-8")
            lines, tree = text.splitlines(), ast.parse(text)
            functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
            called = collections.defaultdict(set)
            for node in functions:
                called[node.name] |= {getattr(call.func, "attr", getattr(call.func, "id", None))
                                      for call in ast.walk(node) if isinstance(call, ast.Call)}
            bodies = ["\n".join(lines[node.lineno - 1:node.end_lineno]) for node in functions]
            # A helper that runs a fixture counts for every test that calls it, directly or through another helper.
            runners = {node.name for node, body in zip(functions, bodies)
                       if "fixture.sh" in body and re.search(r'subprocess\.run\(\["(?:sh|bash)"', body)}
            while grown := {name for name, calls in called.items() if calls & runners} - runners:
                runners |= grown
            skips = {target.id for node in tree.body if isinstance(node, ast.Assign)
                     and 'os.name == "posix"' in ast.get_source_segment(text, node.value)
                     for target in node.targets if isinstance(target, ast.Name)}
            for node in functions:
                if not node.name.startswith("test_") or node.name not in runners:
                    continue
                marks = "\n".join(lines[min([node.lineno, *(mark.lineno for mark in node.decorator_list)]) - 1:node.lineno])
                if 'os.name == "posix"' not in marks and not any(getattr(mark, "id", None) in skips for mark in node.decorator_list):
                    missing.append(f"{path.name}:{node.name}")
        self.assertEqual(missing, [])

    def test_a_cpu_time_limit_in_a_test_scales_with_the_slowdown(self):
        bare = [f"{path.name}:{n}" for path in sorted((ROOT / "tests").glob("test_*.py"))
                for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
                if "process_time() - " in line and "assertLess" in line and "SLOWDOWN" not in line]
        self.assertEqual(bare, [])

    def test_text_read_by_the_plugin_and_the_tools_names_its_encoding(self):
        # Without one, Python on Windows reads with the system's code page, and a UTF-8 file or git's output can fail to decode.
        import ast
        unnamed = []
        for path in sorted([*(ROOT / "plugins/model-router").rglob("*.py"), *(ROOT / "tools").glob("*.py")]):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if not isinstance(node, ast.Call):
                    continue
                name = getattr(node.func, "attr", getattr(node.func, "id", ""))
                given = {key.arg for key in node.keywords}
                mode = next((arg.value for arg in node.args[1:2] if isinstance(arg, ast.Constant)), "r")
                reads_text = (name in ("read_text", "write_text") and len(node.args) < (name == "write_text") + 1
                              or name == "open" and isinstance(node.func, ast.Name) and "b" not in str(mode)
                              or name in ("run", "Popen", "check_output") and given & {"text", "universal_newlines"})
                if reads_text and "encoding" not in given:
                    unnamed.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno}")
        self.assertEqual(unnamed, [])

    def test_the_live_probe_runs_on_all_three_systems(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        job = ci[ci.index("\n  probe:"):ci.index("\n  live:")]
        self.assertIn("os: [ubuntu-latest, macos-latest, windows-latest]", job)
        self.assertIn("run: python tools/live_probe.py", job)
        self.assertNotIn("secrets.", job)  # it plays the model itself, so it needs no key

    def test_the_probe_job_runs_the_skill_probe_on_every_system(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        job = ci[ci.index("\n  probe:"):ci.index("\n  live:")]
        step = job[job.index("- name: Skill probe, no mod"):]
        self.assertTrue(step.startswith("- name: Skill probe, no mod\n        run: python tools/skill_probe.py\n"))

    def test_the_probe_job_runs_the_live_check_scripted(self):
        # The live check's own code runs on all three systems before a live run spends anything.
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        job = ci[ci.index("\n  probe:"):ci.index("\n  live:")]
        self.assertLess(job.index("run: python tools/live_probe.py"), job.index("run: python tools/live_check.py --scripted"))

    def test_the_live_job_runs_only_when_dispatched_with_live_and_approved(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        trigger = ci[ci.index("  workflow_dispatch:"):ci.index("  schedule:")]
        self.assertIn("live:", trigger)
        self.assertIn("type: boolean", trigger)
        self.assertIn("default: false", trigger)
        job = ci[ci.index("\n  live:"):]
        self.assertIn("if: github.event_name == 'workflow_dispatch' && inputs.live\n", job)
        self.assertIn("needs: probe\n", job)
        self.assertIn("runs-on: windows-latest\n", job)
        self.assertIn("environment: model-eval\n", job)  # its reviewer approves each run
        self.assertIn("run: python tools/live_check.py --shell powershell", job)
        self.assertIn("run: python tools/live_check.py --shell bash", job)
        self.assertNotIn("upload-artifact", job)

    def test_the_live_job_has_room_for_both_sessions_and_each_step_for_its_own(self):
        if str(ROOT / "tools") not in sys.path:
            sys.path.insert(0, str(ROOT / "tools"))
        import live_check
        job = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        job = job[job.index("\n  live:"):]
        limits = [int(n) * 60 for n in re.findall(r"^ +timeout-minutes: (\d+)$", job, re.M)]
        one = live_check.SESSION_TIMEOUT + live_check.VERSION_TIMEOUT
        # The job's own limit comes first, then one per live step; the rest of the job gets 5 minutes.
        self.assertEqual(len(limits), 3, limits)
        self.assertGreaterEqual(limits[0], 2 * one + 300)
        self.assertTrue(all(step >= one for step in limits[1:]) and sum(limits[1:]) + 300 <= limits[0], limits)

    def test_only_the_live_checks_get_the_subscription_token(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        start = ci.index("\n  live:")
        self.assertNotIn("CLAUDE_CODE_OAUTH_TOKEN", ci[:start])
        steps = ci[start:].split("\n      - ")
        given = [step for step in steps if "CLAUDE_CODE_OAUTH_TOKEN" in step]
        self.assertEqual(len(given), 2)
        self.assertTrue(all("run: python tools/live_check.py --shell" in step for step in given))

    def test_the_weekly_run_installs_the_highest_published_version_in_every_probe_cell(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        job = ci[ci.index("\n  probe:"):ci.index("\n  live:")]
        self.assertIn("npm view @anthropic-ai/claude-code versions --json", job)
        self.assertNotIn("'latest'", job)
        self.assertNotIn("claude-code@latest", job)
        self.assertIn("claude-code@${{ steps.claude.outputs.version }}", job)
        self.assertLess(job.index("id: claude"), job.index("claude-code@${{ steps.claude.outputs.version }}"))

    def test_the_upstream_watch_installs_the_highest_published_version(self):
        watch = (ROOT / ".github/workflows/upstream-watch.yml").read_text(encoding="utf-8")
        job = watch[watch.index("\n  newest:"):]
        self.assertIn("npm view @anthropic-ai/claude-code versions --json", job)
        self.assertNotIn("claude-code@latest", job)

    def test_no_job_runs_a_paid_eval_that_goes_green_without_a_key(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertNotIn("claude plugin eval", ci)
        before_live = ci[:ci.index("\n  live:")]
        self.assertNotIn("ANTHROPIC_API_KEY", before_live)  # only the live job's steps are given a credential

    def test_the_probe_job_has_a_time_limit_that_fits_every_session_it_can_start(self):
        if str(ROOT / "tools") not in sys.path:
            sys.path.insert(0, str(ROOT / "tools"))
        import live_probe
        import skill_probe
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        job = ci[ci.index("\n  probe:"):ci.index("\n  live:")]
        limit = int(re.search(r"^    timeout-minutes: (\d+)$", job, re.M).group(1)) * 60
        # The probe's Bash, refusal and PowerShell passes, then the live check twice, each with its session and version call.
        worst = 5 * (live_probe.SESSION_TIMEOUT + live_probe.VERSION_TIMEOUT)
        # The skill probe's sessions on Windows, where three shells start the first one again.
        with unittest.mock.patch.object(skill_probe.os, "name", "nt"):
            sessions = len(skill_probe.sessions(dict.fromkeys(("work", "far", "copy", "extra", "flag"), "x")))
        worst += sessions * (skill_probe.SESSION_TIMEOUT + skill_probe.VERSION_TIMEOUT)
        self.assertGreaterEqual(limit, worst + 300)
        self.assertLessEqual(limit, 60 * 60)

    def test_the_testing_page_gives_the_unit_test_and_probe_jobs_their_own_time_limits(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        limits = {name: int(re.search(r"^    timeout-minutes: (\d+)$", body, re.M).group(1))
                  for name, body in re.findall(r"^  ([\w-]+):\n((?:(?: {4}.*)?\n)+)", ci[ci.index("\njobs:\n"):], re.M)}
        page = (ROOT / "docs" / "TESTING.md").read_text(encoding="utf-8")
        said = {"probe": re.search(r"the CI `probe` job has (\d+) minutes", page),
                "test": re.search(r"15 minutes for most and (\d+) for the unit tests", page)}
        self.assertEqual({name: int(found.group(1)) for name, found in said.items()},
                         {name: limits[name] for name in said})

    def test_every_job_has_a_time_limit(self):
        missing, count = [], 0
        for path in sorted((ROOT / ".github/workflows").glob("*.yml")):
            text = path.read_text(encoding="utf-8")
            jobs = re.findall(r"^  ([\w-]+):\n((?:(?: {4}.*)?\n)+)", text[text.index("\njobs:\n"):], re.M)
            count += len(jobs)
            missing += [f"{path.name}: {name}" for name, body in jobs if not re.search(r"^    timeout-minutes: \d+$", body, re.M)]
        self.assertGreaterEqual(count, 11)
        self.assertEqual(missing, [])

    def test_the_upstream_watch_updates_only_the_issue_it_opened(self):
        # Anyone can open an issue with the same title; the job's own issues are opened as github-actions.
        watch = (ROOT / ".github/workflows/upstream-watch.yml").read_text(encoding="utf-8")
        lookups = re.findall(r"gh issue list [^\n]*", watch)
        self.assertEqual(len(lookups), 1)
        self.assertIn("--author app/github-actions ", lookups[0])
        self.assertIn("GH_TOKEN: ${{ github.token }}", watch)

    def test_pages_deploys_every_asset_the_site_check_accepts(self):
        # tools/docs_assets.py accepts any file in docs/assets that the page names, whatever its type.
        pages = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"cp (?:-\w+ )*docs/assets/\S* site/assets/", pages), ["cp -R docs/assets/. site/assets/"])

    def test_the_version_job_runs_the_version_check(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn('python3 tools/plugin_version.py "origin/$BASE"', ci)


class SupportWindow(unittest.TestCase):
    """The plugin supports the newest Claude Code release and the one before it, named once in compat/baseline.json."""

    PAGES = ("README.md", "plugins/model-router/README.md", "docs/GUIDE.md", "CONTRIBUTING.md", "site/index.html", "site/llms.txt",
             "docs/FAQ.md", "docs/assets/badge-claude-code.svg")

    def read(self, path: str) -> str:
        return (ROOT / path).read_text(encoding="utf-8")

    def test_the_window_is_two_published_versions_oldest_first(self):
        older, newer = window()
        key = lambda v: tuple(int(n) for n in v.split("."))
        self.assertRegex(older, r"^\d+\.\d+\.\d+$")
        self.assertRegex(newer, r"^\d+\.\d+\.\d+$")
        self.assertLess(key(older), key(newer))

    def test_the_manifest_floor_is_the_older_version(self):
        manifest = json.loads(self.read("plugins/model-router/.claude-plugin/plugin.json"))
        self.assertEqual(manifest["engines"]["claude-code"], ">=" + window()[0])

    def test_every_page_that_names_a_floor_names_the_older_version(self):
        older = window()[0]
        for path in self.PAGES:
            text = self.read(path)
            with self.subTest(path=path):
                self.assertEqual(set(re.findall(r"(\d+\.\d+\.\d+) or later", text)), {older})

    def test_the_pages_that_state_requirements_name_both_versions(self):
        older, newer = window()
        sentence = f"supports Claude Code {newer} and {older}, the two newest releases when this version's checks began"
        for path in ("README.md", "plugins/model-router/README.md", "docs/GUIDE.md", "CONTRIBUTING.md", "site/index.html"):
            with self.subTest(path=path):
                self.assertIn(sentence, self.read(path))

    def test_the_testing_page_and_the_docs_table_name_the_window(self):
        older, newer = window()
        self.assertIn(f"on Claude Code {older} and {newer}", self.read("docs/TESTING.md"))
        self.assertIn(f"requires Claude Code {older} or later", self.read("docs/CLAUDE_CODE_DOCS.md"))

    def test_no_page_names_a_claude_code_version_below_the_window_as_supported(self):
        older = tuple(int(n) for n in window()[0].split("."))
        for path in self.PAGES:
            for found in re.findall(r"[Ss]upports [^.\n]{0,120}?(\d+\.\d+\.\d+)", self.read(path)):
                with self.subTest(path=path, version=found):
                    self.assertGreaterEqual(tuple(int(n) for n in found.split(".")), older)

    def test_the_release_steps_give_the_command_that_sorts_published_versions(self):
        for path in ("docs/RELEASING.md", ".claude/skills/refresh/SKILL.md"):
            with self.subTest(path=path):
                text = self.read(path)
                self.assertIn("supported_claude_code", text)
                self.assertIn("npm view @anthropic-ai/claude-code versions --json | node -e", text)
                self.assertIn("whatever its tag", text)
        self.assertIn("supported_claude_code", self.read("docs/RELEASING.md").split("4. ", 1)[1].split("5. ", 1)[0])

    def test_the_baseline_records_the_newer_window_version(self):
        baseline = json.loads(self.read("compat/baseline.json"))
        self.assertEqual(baseline["claude_code_version"], window()[1])

    def test_the_refresh_skill_may_run_the_command_it_names(self):
        self.assertIn("Bash(npm view:*)", self.read(".claude/skills/refresh/SKILL.md").split("---", 2)[1])


if __name__ == "__main__":
    unittest.main()
