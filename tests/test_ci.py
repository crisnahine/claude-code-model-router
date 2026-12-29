"""Checks on the CI workflows and the version check they run."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from support import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import facts  # noqa: E402
import live_probe  # noqa: E402
import skill_probe  # noqa: E402
from headless import VERSION_TIMEOUT  # noqa: E402

CHECK = ROOT / "tools" / "plugin_version.py"
MANIFEST = Path("plugins/model-router/.claude-plugin/plugin.json")


def supported() -> str:
    """The newest Claude Code, which the plugin is checked against."""
    return json.loads((ROOT / "compat" / "baseline.json").read_text(encoding="utf-8"))["claude_code_version"]


def oldest() -> str:
    """The oldest Claude Code the plugin loads in, which CI runs beside the newest."""
    return json.loads((ROOT / MANIFEST).read_text(encoding="utf-8"))["engines"]["claude-code"].removeprefix(">=")


class PluginVersion(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo, True)
        self.git("init", "-q")
        (self.repo / "tools").mkdir()
        shutil.copy(CHECK, self.repo / "tools")  # it reads the repository that it lies in
        self.commit("0.2.9")
        self.base = self.git("rev-parse", "HEAD").strip()

    def git(self, *args):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
            cwd=self.repo, capture_output=True, text=True, check=True,
        ).stdout

    def commit(self, version, extra="", readme="", page=""):
        path = self.repo / MANIFEST
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"name": "model-router", "version": version, "extra": extra}, indent=2) + "\n")
        (self.repo / "plugins/model-router/README.md").write_text(readme)
        (self.repo / "page.md").write_text(page)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "change")

    def run_check(self, *args, cwd="."):
        result = subprocess.run([sys.executable, str(self.repo / "tools" / CHECK.name), *(args or [self.base])], cwd=self.repo / cwd,
                                capture_output=True, text=True)
        return result.returncode, result.stdout or result.stderr

    def test_an_unknown_base_gets_a_usage_line(self):
        code, said = self.run_check("nosuchref")
        self.assertEqual(code, 2)
        self.assertIn("usage: plugin_version", said)

    def test_the_check_reads_its_repository_from_any_folder(self):
        self.commit("0.2.9", extra="x")
        for folder in ("plugins", tempfile.gettempdir()):
            code, said = self.run_check(cwd=folder)
            self.assertEqual(code, 1, (folder, said))
            self.assertIn("0.2.9 is not above 0.2.9", said)

    def test_a_version_that_cant_be_compared_is_named_in_one_line(self):
        self.commit("0.4.0-beta", extra="x")
        odd = self.git("rev-parse", "HEAD").strip()
        self.git("rm", "-q", str(MANIFEST))
        self.git("commit", "-q", "-m", "no manifest")
        bare = self.git("rev-parse", "HEAD").strip()
        self.commit("0.5.0", extra="y")
        for base, why in ((odd, "0.4.0-beta"), (bare, "has no")):
            code, said = self.run_check(base)
            self.assertEqual((code, said.count("\n")), (1, 1), said)
            self.assertIn(why, said)

    def test_a_change_of_the_readme_or_outside_the_plugin_keeps_the_version(self):
        for change in ({"readme": "new words"}, {"page": "new words"}):
            self.commit("0.2.9", **change)
            self.assertEqual(self.run_check(), (0, "No plugin change.\n"), change)

    def test_a_change_with_the_base_version_fails(self):
        for version in ("0.2.9", "0.2.8.5"):
            self.commit(version, extra="x")
            code, said = self.run_check()
            self.assertEqual(code, 1)
            self.assertIn(f"{version} is not above 0.2.9", said)

    def test_a_higher_version_passes(self):
        for version in ("0.2.9.1", "0.2.10", "0.3.0"):
            self.commit(version)
            self.assertEqual(self.run_check(), (0, f"Version {version} is new.\n"))


PROBES = ["python tools/live_probe.py", "python tools/skill_probe.py", "python tools/live_check.py --scripted"]
# Each gate as CI runs it, by job. The docs check and the benchmarks page's check run inside the unit tests.
GATES = {
    "version": ['python3 tools/plugin_version.py "origin/$BASE"', 'python3 tools/won.py --release "origin/$BASE"'],
    "test": ["python tools/run_tests.py --part ${{ matrix.part }}"],
    "mod": ["""node --experimental-strip-types --test --test-concurrency="$(node -p 'os.availableParallelism()')" --test-shard=${{ matrix.part }} "tests/mod/*.test.ts\""""],
    "scripts": ["sh tools/bundle.sh --check", 'MODEL_ROUTER_SHELLS="dash bash busybox" python3 tools/run_tests.py test_guard'],
    "node18": ["sh tests/mod/node18.sh", "python3 tools/skill_probe.py"],
    "typecheck": ["sh tests/mod/typecheck.sh"],
    "validate": ["claude plugin validate --strict .", "claude plugin validate --strict plugins/model-router",
                 "claude plugin test plugins/model-router"],
    "probe": [*PROBES, "python tools/facts.py planted-programs", *PROBES,
        """node --experimental-strip-types --test --test-concurrency="$(node -p 'os.availableParallelism()')" "tests/mod/*.test.ts\""""],
    "facts": ["python3 tools/facts.py"],
    "live": ["python tools/live_check.py --shell powershell", "python tools/live_check.py --shell bash"],
}
# Every condition in the workflows, by job. A job or a step that is skipped counts as passed on GitHub.
CONDITIONS = [
    ("ci.yml", "version", "github.event_name == 'pull_request'"),
    ("ci.yml", "probe", "runner.os == 'macOS'"),  # the one case of the facts that finds more where `sh` is Bash
    *[("ci.yml", "probe", "success() || failure()")] * 4,  # the oldest version is probed also where the newest failed
    ("ci.yml", "probe", "(success() || failure()) && runner.os == 'macOS'"),  # the other two have a job of their own for the mod tests
    ("ci.yml", "live", "github.event_name == 'workflow_dispatch' && inputs.live"),
    ("ci.yml", "live", "success() || failure()"),
    ("ci.yml", "all", "always()"),
    ("upstream-watch.yml", "newest", "always()"),
]
# What each may do with GitHub: its own block of rights first, then the ones a job has in its place.
EVENTS = {
    "ci.yml": """push:
  branches: [main]
pull_request:
workflow_dispatch:
  inputs:
    live:
      description: Run one live session on a model on Windows, billed to the credential in the model-eval environment
      type: boolean
      default: false
schedule:
  - cron: "41 15 * * 1"
""",
    "pages.yml": """push:
  branches: [main]
  paths:
    - "site/**"
    - "docs/assets/**"
    - ".github/workflows/pages.yml"
workflow_dispatch:
""",
    "upstream-watch.yml": """schedule:
  - cron: "17 14 * * *"
workflow_dispatch:
""",
}
RIGHTS = {
    "ci.yml": ["contents: read\n"],
    "pages.yml": ["contents: read\n", "pages: write\nid-token: write\n"],
    "upstream-watch.yml": ["contents: read\n", "contents: read\nissues: write\n"],
}
SYSTEMS = "os: [ubuntu-latest, macos-latest, windows-latest]\n"
MATRICES = {
    "test": "include:\n" + "".join(f'  - os: {system}\n    python: "{python}"\n    part: {part}/{parts}\n' for system, python, parts in (
        ("macos-latest", "3.9", 2), ("ubuntu-latest", "3.13", 2), ("windows-latest", "3.13", 1), ("ubuntu-latest", "3.15", 2)) for part in range(1, parts + 1)),
    "mod": "include:\n" + "".join(f'  - os: {system}\n    node: "{node}"\n    part: {part}/{parts}\n' for system, node, parts in (
        ("ubuntu-latest", "22", 1), ("windows-latest", "22", 4), ("ubuntu-latest", "24", 1)) for part in range(1, parts + 1)),
    "probe": SYSTEMS,
}


def blocks(text: str, key: str) -> list[str]:
    """What lies under each `key` of a workflow, moved to the left, without comments."""
    found = re.findall(rf"^( *){key}:.*\n((?:\1 +.*\n)+)", text, re.M)
    return [textwrap.dedent(re.sub(r"(?m)^ *#.*\n", "", body)) for _, body in found]


class Workflows(unittest.TestCase):
    def workflows(self) -> dict:
        """The text of each workflow, by its file's name."""
        return {path.name: path.read_text(encoding="utf-8") for path in sorted((ROOT / ".github/workflows").glob("*.yml"))}

    def jobs(self, name: str = "ci.yml") -> dict:
        """The text of each job in a workflow, by its name."""
        text = self.workflows()[name]
        return dict(re.findall(r"^  ([\w-]+):\n((?:(?: {4}.*)?\n)+)", text[text.index("\njobs:\n"):], re.M))

    def test_every_gate_runs_as_it_is_named_and_in_this_order(self):
        jobs = self.jobs()
        for name, gates in GATES.items():
            with self.subTest(job=name):
                lines = [re.sub(r"^(?:- )?run: ", "", line.strip()) for line in jobs[name].splitlines()]
                self.assertEqual([line for line in lines if line in gates], gates)
        for gate in ("claude plugin validate --strict .", "claude plugin validate --strict plugins/model-router", "TYPES_COMMIT=main sh tests/mod/typecheck.sh"):
            self.assertIn(f"        run: {gate}\n", self.jobs("upstream-watch.yml")["newest"])

    def test_no_job_or_step_can_be_skipped_or_fail_unseen(self):
        conditions, hidden = [], []
        for name in self.workflows():
            for job, text in self.jobs(name).items():
                conditions += [(name, job, said) for said in re.findall(r"^ +(?:- )?if: (.+)$", text, re.M)]
                # GitHub's own shells stop at the first command that fails, and a `shell:` with a command of its own may not.
                hidden += [(name, job, line.strip()) for line in text.splitlines()
                           if re.search(r"continue-on-error|\|\| *(?:true\b|:|exit 0)|\bset \+|^ +(?:true|:|exit 0)$|\bshell: (?!bash(?:  #.*)?$)", line)]
        self.assertEqual(conditions, CONDITIONS)
        self.assertEqual(hidden, [])

    def test_each_workflow_starts_when_the_docs_say(self):
        # With a filter on `pull_request`, the check that the ruleset requires would never come for a pull request outside it.
        self.assertEqual({name: blocks(text, "on") for name, text in self.workflows().items()}, {name: [events] for name, events in EVENTS.items()})

    def test_each_workflow_has_no_more_rights_than_it_needs(self):
        workflows = self.workflows()
        self.assertEqual({name: blocks(text, "permissions") for name, text in workflows.items()}, RIGHTS)
        for name, text in workflows.items():
            self.assertEqual(text.count("permissions:"), len(RIGHTS[name]), name)
            # A step that runs what npm serves finds no token in the folder.
            taken = re.findall(r"uses: actions/checkout@.*\n(?: {8}with:\n((?: {10}.*\n)+))?", text)
            self.assertEqual([given for given in taken if "persist-credentials: false\n" not in given], [], name)

    def test_the_jobs_run_on_each_system_and_version_the_docs_promise(self):
        jobs = self.jobs()
        self.assertEqual({name: blocks(text, "matrix")[0] for name, text in jobs.items() if "matrix:" in text}, MATRICES)
        for name in MATRICES:
            self.assertIn("    runs-on: ${{ matrix.os }}\n", jobs[name])
        systems = {name: re.findall(r"^    runs-on: (.*)$", text, re.M) for name, text in jobs.items() if name not in MATRICES}
        self.assertEqual({name: found for name, found in systems.items() if found != ["ubuntu-latest"]}, {"live": ["windows-latest"]})
        self.assertEqual(re.findall(r"python-version: (.*)", jobs["test"]), ["${{ matrix.python }}"])
        self.assertEqual(re.findall(r"node-version: (.*)", jobs["mod"]), ["${{ matrix.node }}"])
        nodes = {(name, job): re.findall(r'node-version: "(.*)"', text) for name in self.workflows() for job, text in self.jobs(name).items()}
        # A test that needs Node.js is skipped without a word where there is none, or an older one. So each job either brings its own or is named here.
        self.assertEqual({where: found for where, found in nodes.items() if found != ["22"]},
                         {("ci.yml", "mod"): [], ("ci.yml", "node18"): ["18.0.0"], ("ci.yml", "all"): [], ("pages.yml", "build"): [], ("pages.yml", "deploy"): [], ("upstream-watch.yml", "check"): []})

    def test_the_version_job_sees_every_commit_and_the_branch_that_a_pull_request_goes_to(self):
        job = self.jobs()["version"]
        self.assertIn("          fetch-depth: 0\n          persist-credentials: false\n", job)
        self.assertIn("          BASE: ${{ github.base_ref }}\n", job)

    @unittest.skipUnless(os.name == "posix" and shutil.which("bash") and shutil.which("node"), "needs bash and Node.js")
    def test_the_scheduled_runs_install_the_highest_published_version_and_the_others_the_supported_one(self):
        pick = textwrap.dedent(self.jobs()["probe"].split("- name: Pick the newest Claude Code", 1)[1].split("run: |\n", 1)[1].split("      - name:", 1)[0])
        install = textwrap.dedent(self.jobs("upstream-watch.yml")["newest"].split("- name: Install the newest", 1)[1].split("run: |\n", 1)[1].split("      - name:", 1)[0])
        listed = ["2.1.9", "2.1.400", "2.1.1000-beta.1", "2.0.999", "2.1.57"]  # npm lists them by date
        with tempfile.TemporaryDirectory() as tmp:
            npm = Path(tmp) / "npm"
            npm.write_text(f"#!/bin/sh\n[ \"$1\" = view ] && echo '{json.dumps(listed)}' || echo \"$*\" >> \"$GITHUB_OUTPUT\"\n", encoding="utf-8")
            npm.chmod(0o755)
            for script, event, wanted in ((pick, "schedule", "version=2.1.400"), (pick, "push", "version=2.1.357"), (install, "", "install -g @anthropic-ai/claude-code@2.1.400")):
                out = Path(tmp) / "out"
                subprocess.run(["bash", "-e", "-c", script], check=True, env={**os.environ, "PATH": f"{tmp}{os.pathsep}{os.environ['PATH']}", "GITHUB_OUTPUT": str(out), "EVENT": event, "SUPPORTED": "2.1.357"})
                self.assertEqual(out.read_text(encoding="utf-8"), wanted + "\n", event)
                out.unlink()
        job = self.jobs()["probe"]
        self.assertIn("          EVENT: ${{ github.event_name }}\n", job)
        # Each version gets every check, and nothing changes it meanwhile.
        steps = re.findall(r"^        run: ((?:npm|python) .*)$", job, re.M)
        self.assertEqual(steps, ["npm install -g @anthropic-ai/claude-code@${{ steps.claude.outputs.version }}", *PROBES, "python tools/facts.py planted-programs",
                                 "npm install -g @anthropic-ai/claude-code@${{ env.OLDEST }}", *PROBES])

    def test_every_action_is_pinned_to_a_commit(self):
        used = [(path.name, line) for path in sorted((ROOT / ".github/workflows").glob("*.yml"))
                for line in re.findall(r"^\s+(?:- )?uses: (.+)$", path.read_text(encoding="utf-8"), re.M)]
        self.assertGreater(len(used), 20)
        self.assertEqual([(name, line) for name, line in used if not re.fullmatch(r"[\w./-]+@[0-9a-f]{40} # v[\d.]+", line)], [])

    def test_the_check_the_ruleset_requires_waits_for_every_job_but_the_paid_one(self):
        jobs = self.jobs()
        needs = re.search(r"^    needs: \[(.*)\]$", jobs["all"], re.M).group(1).split(", ")
        self.assertEqual(sorted([*needs, "live", "all"]), sorted(jobs))
        self.assertEqual(dict(re.findall(r"^ +(RESULTS|MAY_SKIP): \$\{\{ (.*) \}\}$", jobs["all"], re.M)),
                         {"RESULTS": "toJSON(needs)", "MAY_SKIP": "github.event_name != 'pull_request' && 'version' || ''"})

    @unittest.skipUnless(os.name == "posix" and shutil.which("jq") and shutil.which("bash"), "needs jq and bash")
    def test_the_check_the_ruleset_requires_passes_only_where_every_job_did(self):
        script = textwrap.dedent(self.jobs()["all"].split("run: |\n", 1)[1])
        for changed, may_skip, passes in (({}, "", True), ({"typecheck": "failure"}, "", False), ({"probe": "cancelled"}, "", False),
                                          ({"mod": "skipped"}, "", False), ({"version": "skipped"}, "", False),
                                          ({"version": "skipped"}, "version", True), ({"version": "failure"}, "version", False),
                                          ({"version": "skipped", "mod": "skipped"}, "version", False)):
            with self.subTest(changed=changed, may_skip=may_skip):
                results = {name: {"result": changed.get(name, "success"), "outputs": {}} for name in GATES}
                done = subprocess.run(["bash", "-e", "-c", script], capture_output=True, text=True,
                                      env={**os.environ, "RESULTS": json.dumps(results, indent=2), "MAY_SKIP": may_skip})
                self.assertEqual(done.returncode == 0, passes, done.stdout + done.stderr)

    def test_the_type_check_installs_its_packages_without_running_their_scripts(self):
        script = (ROOT / "tests" / "mod" / "typecheck.sh").read_text(encoding="utf-8")
        installs = re.findall(r"^npm install .*", script, re.M)
        self.assertEqual([line for line in installs if "--ignore-scripts" not in line], [])
        self.assertEqual(len(installs), 2)

    def test_the_settings_hooks_are_checked_against_the_oldest_node_the_docs_promise(self):
        # esbuild lowers syntax to Node.js 18 and leaves a call to a newer API as it is, so one job runs the hooks and their tests there.
        promised = re.search(r"Node\.js (\d+) or later for more than the limits", (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")).group(1)
        self.assertIn(f'node-version: "{promised}.0.0"\n', self.jobs()["node18"])
        types = (ROOT / "tests" / "mod" / "typecheck.sh").read_text(encoding="utf-8")
        # The types of a later 18 have what the first one lacks or passes over, such as `recursive` for readdir.
        self.assertRegex(types, rf'npm install [^\n]*--prefix "\$work/node{promised}" [^\n]*@types/node@{promised}\.0\.')
        self.assertEqual(re.findall(r'"typeRoots": \["\$work/node(\d*)/', types), [promised])
        self.assertEqual(re.findall(r'^"\$work/(.*)node_modules/\.bin/tsc" -p ', types, re.M), ["", f"node{promised}/"])

    def test_only_a_pull_request_run_is_cancelled_by_a_newer_one(self):
        self.assertEqual(blocks(self.workflows()["ci.yml"], "concurrency"), ["group: ci-${{ github.event_name == 'pull_request' && github.ref || github.run_id }}\n"
                                                                             "cancel-in-progress: ${{ github.event_name == 'pull_request' }}\n"])

    def test_validate_and_the_probes_run_the_supported_version(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'^  SUPPORTED: "([^"]+)"', ci, re.M), [supported()])
        self.assertEqual(re.findall(r'^  OLDEST: "([^"]+)"', ci, re.M), [oldest()])
        # An expression, since PowerShell, the Windows runners' own shell, doesn't read $SUPPORTED.
        self.assertEqual(set(re.findall(r"npm install -g @anthropic-ai/claude-code(.*)", ci)), {"@${{ env.SUPPORTED }}", "@${{ steps.claude.outputs.version }}", "@${{ env.OLDEST }}"})
        self.assertIn('version="$SUPPORTED"', ci[ci.index("\n  probe:"):ci.index("\n  live:")])

    def test_only_the_live_job_is_given_a_credential_and_a_person_approves_it(self):
        ci = self.workflows()["ci.yml"]
        self.assertEqual({name for name, text in self.jobs().items() if re.search(r"\bsecrets\b", text)}, {"live"})
        self.assertNotRegex(ci[:ci.index("\njobs:\n")], r"\bsecrets\b")
        self.assertNotIn("claude plugin eval", ci)
        self.assertIn("    environment: model-eval\n", self.jobs()["live"])

    def test_the_live_job_has_room_for_both_sessions_and_each_step_for_its_own(self):
        job = self.jobs()["live"]
        limits = [int(n) * 60 for n in re.findall(r"^ +timeout-minutes: (\d+)$", job, re.M)]
        one = live_probe.SESSION_TIMEOUT + VERSION_TIMEOUT
        # The job's own limit comes first, then one per live step; the rest of the job gets 5 minutes.
        self.assertEqual(len(limits), 3, limits)
        self.assertGreaterEqual(limits[0], 2 * one + 300)
        self.assertTrue(all(step >= one for step in limits[1:]) and sum(limits[1:]) + 300 <= limits[0], limits)

    @unittest.skipUnless(os.name == "posix" and shutil.which("bash") and shutil.which("jq"), "needs bash and jq")
    def test_the_upstream_watch_opens_one_issue_when_something_is_pending_and_none_otherwise(self):
        watch = (ROOT / ".github/workflows/upstream-watch.yml").read_text(encoding="utf-8")
        script = textwrap.dedent(watch.split("- name: Open or update the review issue\n", 1)[1].split("run: |\n", 1)[1].split("\n  newest:", 1)[0])
        for pending, open_issue, wanted in ((True, "", "issue create"), (True, "7", "issue edit 7"), (False, "", None)):
            with self.subTest(pending=pending, open_issue=open_issue), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                (work / "changes.json").write_text(json.dumps({"pending": pending}), encoding="utf-8")
                (work / "report.md").write_text("what changed\n", encoding="utf-8")
                (work / "gh").write_text(f'#!/bin/sh\necho "$*" >> calls\n[ "$2" != list ] || echo "{open_issue}"\n', encoding="utf-8")
                (work / "gh").chmod(0o755)
                done = subprocess.run(["bash", "-e", "-c", script], cwd=work, capture_output=True, text=True,
                                      env={**os.environ, "PATH": f"{work}{os.pathsep}{os.environ['PATH']}"})
                self.assertEqual(done.returncode, 0, done.stderr)
                calls = (work / "calls").read_text(encoding="utf-8").splitlines() if (work / "calls").exists() else []
                self.assertEqual(len(calls), 2 if wanted else 0, calls)
                if wanted:
                    self.assertTrue(calls[1].startswith(wanted), calls)
                    self.assertIn("\n~~~~\nwhat changed\n~~~~\n", (work / "body.md").read_text(encoding="utf-8"))

    def test_the_probe_job_has_a_time_limit_that_fits_every_session_it_can_start(self):
        limit = {name: int(re.search(r"^    timeout-minutes: (\d+)$", self.jobs()[name], re.M).group(1)) * 60 for name in ("probe", "node18")}
        skill = len(skill_probe.sessions("x")) * skill_probe.SESSION_TIMEOUT + VERSION_TIMEOUT
        # The live probe's five passes, with the version calls and the four that install the plugins of each crew pass, then the live check.
        live = 6 * live_probe.SESSION_TIMEOUT + 10 * VERSION_TIMEOUT
        planted = 2 * 3 * facts.SESSION_TIMEOUT
        self.assertGreaterEqual(limit["probe"], 2 * (live + skill) + planted + 900 + 300)  # one round for each version, a case of the facts, then the mod tests
        self.assertGreaterEqual(limit["node18"], skill + 300)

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

    def test_pages_deploys_the_whole_folder_of_assets(self):
        pages = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"^      - run: .*\bcp -R (\S+) (\S+)$", pages, re.M), [("docs/assets/.", "site/assets/")])
        self.assertRegex(pages, r"uses: actions/upload-pages-artifact@.*\n        with:\n          path: site\n")
        self.assertEqual(blocks(pages, "concurrency"), ["group: pages\ncancel-in-progress: false\n"])
        self.assertRegex(pages, r"\n  deploy:\n    needs: build\n")


class SupportedVersion(unittest.TestCase):
    """The plugin supports the newest Claude Code of each app: the release in compat/baseline.json, and the desktop app's copy, which can be behind that but never under the manifest's floor."""

    def read(self, path: str) -> str:
        return (ROOT / path).read_text(encoding="utf-8")

    def test_the_manifest_floor_is_the_oldest_version_ci_runs(self):
        numbers = [[int(part) for part in version.split(".")] for version in (oldest(), supported())]
        self.assertEqual([len(each) for each in numbers], [3, 3])
        self.assertLessEqual(*numbers)

    def test_the_pages_that_state_requirements_name_the_supported_version(self):
        line = (rf"This version was checked on {re.escape(supported())}, the newest Claude Code in the terminal"
                r"(?:, VS Code and the desktop app| and VS Code, and on (\d+\.\d+\.\d+), the newest in the desktop app,) when the checks began")
        found = {path: re.search(line, self.read(path)) for path in ("README.md", "plugins/model-router/README.md", "docs/GUIDE.md", "CONTRIBUTING.md", "site/index.html")}
        self.assertEqual([path for path, one in found.items() if not one], [])
        self.assertEqual(len({one[0] for one in found.values()}), 1, "the pages differ")
        desktop = found["README.md"][1]
        if desktop:
            low, own, high = [[int(part) for part in version.split(".")] for version in (oldest(), desktop, supported())]
            self.assertTrue(low <= own < high, desktop)

    def test_the_testing_page_and_the_docs_table_name_the_supported_version(self):
        self.assertIn(f"on Claude Code {supported()}", self.read("docs/TESTING.md"))
        table = self.read("docs/CLAUDE_CODE_DOCS.md")
        self.assertIn(f"requires Claude Code {oldest()} or later", table)
        self.assertRegex(table, rf"\n\| `engines` [^\n]*\| Asks for `>={re.escape(oldest())}`[^|\n]* CI runs it and {re.escape(supported())} \|")

    def test_a_bug_report_says_which_plugin_which_claude_code_and_where(self):
        form = self.read(".github/ISSUE_TEMPLATE/bug.yml")
        asked = {re.search(r"id: (\S+)", part).group(1): "required: true" in part for part in form.split("\n  - type: ") if "\n    id: " in part}
        self.assertEqual([name for name in ("model-router", "claude-code", "where", "models") if not asked.get(name)], [])

    def test_no_text_of_the_forms_and_workflows_breaks_its_yaml_with_a_colon(self):
        # GitHub drops a form it can't read without a word. A text with a colon and a blank after it needs quotes.
        for path in sorted((ROOT / ".github").rglob("*.yml")):
            text = re.sub(r"(?m)^( *)(?:- )?[\w-]+: [|>]-?\n(?:\1 +.*\n|\n)+", "", path.read_text(encoding="utf-8"))
            with self.subTest(path=path.name):
                self.assertEqual(re.findall(r"(?m)^ *(?:- )?[\w-]+: (?![\"'#{\[]).*?\S: .*$", text), [])

    def test_the_release_notes_hold_no_link_to_a_heading_of_their_own(self):
        # The newest section becomes the text of the GitHub release, where a heading gets no anchor.
        newest = self.read("CHANGELOG.md").split("\n## ", 2)[1]
        self.assertEqual(re.findall(r"\]\(#[^)]*\)", newest), [])

    def test_the_pinned_mod_types_are_taken_again_for_each_supported_version(self):
        # A commit hash names no version, so the line above it does, which a move to a new release has to change too.
        pin = re.search(r"^# (.*)\nTYPES_COMMIT=\$\{TYPES_COMMIT:-[0-9a-f]{40}\}$", self.read("tests/mod/typecheck.sh"), re.M)
        self.assertIn(f"Claude Code {supported()}", pin and pin.group(1))

    def test_the_refresh_skill_is_granted_the_commands_it_runs_as_it_loads_and_no_other(self):
        # A grant ends with the turn that loads the skill, and covers one part of a pipe, so a step can't count on one.
        _, head, body = self.read(".claude/skills/refresh/SKILL.md").split("---", 2)
        self.assertEqual(sorted(re.findall(r"^  - Bash\((.*)\)$", head, re.M)), sorted(re.findall(r"!`([^`]+)`", body)))


if __name__ == "__main__":
    unittest.main()
