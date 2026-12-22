"""What the plugin reads from the Claude Code process that started it: its arguments and, for named variables only, the
environment it launched with, which a project's settings `env` doesn't change."""
from __future__ import annotations

import io
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from support import BUILD, Sandbox, hooks, router, run_hook, session, settings, spawn
from modelrouter import allowlist, launch

CANARY = "canary-secret-7f3a91"
PID = "499994242"


def darwin_block(argv: list[str], env: list[str], path: str = "/bin/claude") -> bytes:
    """What sysctl KERN_PROCARGS2 returns: the argument count, the executable path and its padding, the arguments, the
    environment, then the strings the system appends."""
    parts = [path.encode(), b"", b"", *[a.encode() for a in argv], *[e.encode() for e in env], b"", b"executable_path=" + path.encode(), b""]
    return len(argv).to_bytes(4, sys.byteorder) + b"\0".join(parts) + b"\0"


class FakeKernel32:
    """kernel32's three calls a start time takes, on any system: the creation time is `created` as a FILETIME."""

    def __init__(self, created: int, handle: int = 77, reads: bool = True) -> None:
        self.created, self.handle, self.opened, self.closed = created, handle, [], []

        def open_process(access, inherit, pid):
            self.opened.append((access, pid))
            return self.handle

        def times(handle, creation, exited, kernel, user):
            creation.contents.dwLowDateTime = self.created & 0xFFFFFFFF
            creation.contents.dwHighDateTime = self.created >> 32
            return int(reads)
        self.OpenProcess, self.GetProcessTimes = open_process, times
        self.CloseHandle = lambda handle: self.closed.append(handle)


class LaunchEnvironment(Sandbox):
    def test_only_the_names_asked_for_come_back_from_a_linux_environment_block(self):
        block = f"PATH=/bin\0ANTHROPIC_MODEL=opus\0SECRET_TOKEN={CANARY}\0CLAUDE_CODE_SUBAGENT_EFFORT=low\0".encode()
        with mock.patch.object(launch.sys, "platform", "linux"), \
                mock.patch("builtins.open", mock.mock_open(read_data=block)) as opened:
            found = launch.environ(PID, ["ANTHROPIC_MODEL", "CLAUDE_CODE_SUBAGENT_EFFORT", "ANTHROPIC_DEFAULT_OPUS_MODEL"])
        self.assertEqual(found, {"ANTHROPIC_MODEL": "opus", "CLAUDE_CODE_SUBAGENT_EFFORT": "low"})
        self.assertEqual(opened.call_args[0][0], f"/proc/{PID}/environ")
        self.assertNotIn(CANARY, repr(found))

    def test_a_macos_block_gives_the_environment_after_the_arguments_and_nothing_else(self):
        block = darwin_block(["claude", "--model", "opus"], ["HOME=/h", "ANTHROPIC_MODEL=sonnet", f"SECRET_TOKEN={CANARY}"])
        with mock.patch.object(launch.sys, "platform", "darwin"), mock.patch.object(launch, "_kern_procargs", return_value=block):
            self.assertEqual(launch.environ(PID, ["ANTHROPIC_MODEL", "HOME_NOT_ASKED"]), {"ANTHROPIC_MODEL": "sonnet"})
            self.assertEqual(launch.argv(PID), ["claude", "--model", "opus"])
            # An argument that looks like NAME=value is an argument, not a variable.
            odd = darwin_block(["claude", "ANTHROPIC_MODEL=haiku"], ["HOME=/h"])
        with mock.patch.object(launch.sys, "platform", "darwin"), mock.patch.object(launch, "_kern_procargs", return_value=odd):
            self.assertEqual(launch.environ(PID, ["ANTHROPIC_MODEL"]), {})
            self.assertEqual(launch.argv(PID), ["claude", "ANTHROPIC_MODEL=haiku"])

    def test_an_unreadable_process_or_a_bad_id_or_windows_gives_nothing(self):
        with mock.patch.object(launch.sys, "platform", "win32"), mock.patch("builtins.open") as opened:
            self.assertEqual(launch.environ(PID, ["ANTHROPIC_MODEL"]), {})
        opened.assert_not_called()
        with mock.patch.object(launch.sys, "platform", "linux"), mock.patch("builtins.open", side_effect=PermissionError):
            self.assertEqual(launch.environ(PID, ["ANTHROPIC_MODEL"]), {})
        with mock.patch.object(launch.sys, "platform", "darwin"), mock.patch.object(launch, "_kern_procargs", return_value=None):
            self.assertEqual(launch.environ(PID, ["ANTHROPIC_MODEL"]), {})
        with mock.patch.object(launch.sys, "platform", "darwin"), mock.patch.dict(sys.modules, {"ctypes": None}):
            self.assertEqual(launch.environ(PID, ["ANTHROPIC_MODEL"]), {})
        with mock.patch.object(launch.sys, "platform", "linux"), mock.patch("builtins.open") as opened:
            for pid in (None, "", "42 43", "../1", "-1", 5):
                self.assertEqual(launch.environ(pid, ["ANTHROPIC_MODEL"]), {}, pid)
            self.assertEqual(launch.environ(PID, []), {})
        opened.assert_not_called()

    @unittest.skipUnless(sys.platform == "darwin" or sys.platform.startswith("linux"), "reads macOS or Linux processes")
    def test_a_real_process_gives_the_values_it_started_with_for_the_names_asked_for_only(self):
        env = {**os.environ, "MR_LAUNCH_CANARY_A": "first", "MR_LAUNCH_CANARY_SECRET": CANARY}
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], env=env)
        try:
            deadline = time.monotonic() + 10
            found: dict = {}
            while time.monotonic() < deadline and not found:
                found = launch.environ(str(child.pid), ["MR_LAUNCH_CANARY_A", "MR_LAUNCH_ABSENT"])
                time.sleep(0.05)
            self.assertEqual(found, {"MR_LAUNCH_CANARY_A": "first"})
            self.assertEqual(launch.environ(str(child.pid), ["MR_LAUNCH_CANARY_SECRET"]), {"MR_LAUNCH_CANARY_SECRET": CANARY})
        finally:
            child.kill()
            child.wait()


class ArgumentsReadAsClaudeCodesParserReadsThem(unittest.TestCase):
    def test_every_option_claude_code_lists_is_in_the_table_with_what_it_takes(self):
        # Hidden options aren't listed; a supported release that adds a listed one fails here.
        binary = shutil.which("claude")
        if not binary:
            self.skipTest("needs claude on PATH")
        supported = json.loads((Path(__file__).resolve().parents[1] / "compat" / "baseline.json").read_text(
            encoding="utf-8"))["supported_claude_code"]
        with tempfile.TemporaryDirectory() as home:
            env = {"PATH": os.environ.get("PATH", ""), "HOME": home, "USERPROFILE": home}
            version = subprocess.run([binary, "--version"], capture_output=True, text=True, env=env, timeout=60).stdout
            if version.split()[:1] not in ([v] for v in supported):
                self.skipTest(f"claude on PATH is not a supported version: {version.strip()}")
            shown = subprocess.run([binary, "--help"], capture_output=True, text=True, env=env, timeout=60).stdout
        listed = {}
        for line in shown.split("Commands:")[0].splitlines():
            spec = re.match(r"^  (-[^ ].*?)(?:  +|$)", line)
            if spec:
                kind = ("list" if "..." in spec.group(1) else "value" if "<" in spec.group(1)
                        else "optional" if "[" in spec.group(1) else "flag")
                listed.update((name, kind) for name in re.findall(r"--[A-Za-z][\w-]*", spec.group(1).split("<")[0].split("[")[0]))
        self.assertGreater(len(listed), 50)
        self.assertEqual({name: kind for name, kind in listed.items() if launch._TAKES.get(name) != kind}, {})

    def test_a_hidden_option_2_1_348_added_takes_the_next_argument(self):
        self.assertEqual(launch.options(["claude", "--lead-shell-folder", "-p", "--bg"]),
                         ([("--lead-shell-folder", "-p"), ("--bg", None)], True))

    def test_an_optional_option_last_takes_nothing(self):
        self.assertEqual(launch.options(["claude", "-p", "x", "--resume"]), ([("--print", None), ("--resume", None)], True))

    def test_a_value_option_takes_the_next_argument_whatever_it_holds(self):
        read = lambda *args: launch.options(["claude", *args])
        self.assertEqual(read("--model", "a", "--model", "b"), ([("--model", "a"), ("--model", "b")], True))
        self.assertEqual(read("--append-system-prompt", "--agents={}", "--model", "s"),
                         ([("--append-system-prompt", "--agents={}"), ("--model", "s")], True))
        self.assertEqual(read("--append-system-prompt", "--", "--agents", "J"),
                         ([("--append-system-prompt", "--"), ("--agents", "J")], True))
        self.assertEqual(read("word", "--model", "m", "--", "--agents", "J"), ([("--model", "m")], True))
        self.assertEqual(launch.last(read("--model", "a", "--model", "b")[0], "--model"), "b")

    def test_a_list_option_takes_arguments_up_to_the_next_dash_and_its_equals_form_one(self):
        read = lambda *args: launch.options(["claude", *args])
        self.assertEqual(read("--add-dir", "a", "b", "--model", "o", "c"),
                         ([("--add-dir", "a"), ("--add-dir", "b"), ("--model", "o")], True))
        self.assertEqual(read("--add-dir=a", "b"), ([("--add-dir", "a")], True))
        self.assertEqual(read("--add-dir", "a", "--verbose", "b"), ([("--add-dir", "a"), ("--verbose", None)], True))
        self.assertEqual(read("--add-dir", "a", "-"), ([("--add-dir", "a"), ("--add-dir", "-")], True))

    def test_short_flags_join_and_an_optional_value_skips_a_dash(self):
        self.assertEqual(launch.options(["claude", "-pc", "-nfoo", "-r", "--verbose", "-rabc"]),
                         ([("--print", None), ("--continue", None), ("--name", "foo"), ("--resume", None),
                           ("--verbose", None), ("--resume", "abc")], True))
        self.assertEqual(launch.options(["claude", "--resume", "id", "--debug=api"]),
                         ([("--resume", "id"), ("--debug", "api")], True))

    def test_an_unknown_option_or_a_missing_value_leaves_it_unsure(self):
        self.assertEqual(launch.options(["claude", "--hidden", "x", "--agents", "J"]), ([("--agents", "J")], False))
        self.assertEqual(launch.options(["claude", "-x"]), ([], False))
        self.assertEqual(launch.options(["claude", "--agents"]), ([], False))
        self.assertEqual(launch.options(None), ([], False))
        self.assertEqual(launch.options(["claude", "--verbose=1"]), ([], False))
        self.assertEqual(launch.options(["claude", "-p5"]), ([("--print", None)], False))
        self.assertEqual(launch.options(["claude", "--max-turns", "3", "--permission-prompt-tool", "stdio", "--add-dir", "-"]),
                         ([("--max-turns", "3"), ("--permission-prompt-tool", "stdio"), ("--add-dir", "-")], True))

    def test_every_value_an_unsure_reading_could_give_is_named(self):
        argv = ["claude", "--append-system-prompt", "--agents={x}", "--", "--agents", "J", "--add-dir", "a", "b", "-x"]
        self.assertEqual(launch.mentions(argv, "--agents"), ["{x}", "J"])
        self.assertEqual(launch.mentions(argv, "--add-dir"), ["a", "b"])
        self.assertEqual(launch.mentions(["claude", "--add-dir=c", "d"], "--add-dir"), ["c"])
        self.assertEqual(launch.mentions(None, "--agents"), [])

    def test_a_process_start_time_is_read_where_the_system_gives_it(self):
        if sys.platform.startswith(("linux", "darwin")):
            began = launch.started(str(os.getpid()))
            self.assertIsNotNone(began)
            self.assertLess(began, time.time() + 1)
            self.assertGreater(began, time.time() - 7 * 24 * 3600)
        for pid in (None, "", "abc", "-1", "99999999"):
            with self.subTest(pid=pid):
                self.assertIsNone(launch.started(pid))
        with mock.patch.object(launch.sys, "platform", "win32"), mock.patch.object(launch, "_kernel32", side_effect=OSError):
            self.assertIsNone(launch.started(str(os.getpid())))
            self.assertIsNone(launch.argv(str(os.getpid())))

    def test_on_windows_the_start_time_is_the_process_creation_time(self):
        # 2026-12-18 00:00:00 UTC as a FILETIME: 100 ns intervals since 1601.
        kernel = FakeKernel32(1_797_552_000 * 10_000_000 + 116_444_736_000_000_000)
        with mock.patch.object(launch.sys, "platform", "win32"), mock.patch.object(launch, "_kernel32", return_value=kernel):
            self.assertEqual(launch.started(PID), 1_797_552_000.0)
        self.assertEqual(kernel.opened, [(0x1000, 499994242)])
        self.assertEqual(kernel.closed, [77])

    @unittest.skipUnless(os.name == "nt", "the real kernel32 runs on Windows only")
    def test_on_windows_this_processs_start_time_comes_from_the_real_kernel32(self):
        began = launch.started(str(os.getpid()))
        self.assertIsInstance(began, float)
        self.assertLess(time.time() - 3600, began)
        self.assertLessEqual(began, time.time() + 1)

    def test_on_windows_a_process_that_cant_be_opened_or_read_has_no_start_time(self):
        for kernel in (FakeKernel32(5, handle=0), FakeKernel32(5, reads=False), FakeKernel32(0)):
            with self.subTest(kernel=kernel), mock.patch.object(launch.sys, "platform", "win32"), \
                    mock.patch.object(launch, "_kernel32", return_value=kernel):
                self.assertIsNone(launch.started(PID))
                self.assertEqual(len(kernel.closed), len(kernel.opened) if kernel.handle else 0)

    def test_on_linux_the_start_time_is_the_twenty_second_field_of_stat_after_boot(self):
        stat = b"42 (a) b) S " + b" ".join(str(field * 100).encode() for field in range(4, 53))
        files = {f"/proc/{PID}/stat": stat, "/proc/uptime": b"5000.00 1.00\n", launch.BOOT: b"boot-1\n"}
        with mock.patch.object(launch.sys, "platform", "linux"), mock.patch("time.time", return_value=10_000.0), \
                mock.patch("os.sysconf", return_value=100, create=True), \
                mock.patch("builtins.open", lambda path, mode="r": io.BytesIO(files[path])):
            self.assertAlmostEqual(launch.started(PID), 10_000.0 - 5000 + 2201 / 100)

    @unittest.skipUnless(sys.platform == "darwin" or sys.platform.startswith("linux"), "reads macOS or Linux processes")
    def test_a_start_time_is_when_the_process_started(self):
        before = time.time()
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        after = time.time()
        try:
            began = launch.started(str(child.pid))
            self.assertIsNotNone(began)
            self.assertGreaterEqual(began, before - 0.05)  # never early: a fraction of a second lost would show
            self.assertLessEqual(began, after + 2)
        finally:
            child.kill()
            child.wait()

    def test_arguments_claude_code_takes_from_its_environment_take_the_place_of_args_from_env(self):
        def read(args: list[str], value: str | None) -> list[str] | None:
            env = [] if value is None else [f"CLAUDE_CODE_ARGS_FROM_ENV={value}"]
            with mock.patch.object(launch.sys, "platform", "darwin"), \
                    mock.patch.object(launch, "_kern_procargs", return_value=darwin_block(args, env)):
                return launch.argv(PID)
        listed = json.dumps(["-p", "go", "--agents", "{}"])
        self.assertEqual(read(["claude", "--args-from-env", "--model", "x"], listed),
                         ["claude", "-p", "go", "--agents", "{}", "--model", "x"])
        self.assertEqual(read(["claude", "-p", "--args-from-env"], listed), ["claude", "-p", "--args-from-env"])
        self.assertEqual(read(["claude"], listed), ["claude"])
        for value in (None, "not json", '"-p"', '["-p", 1]', "[" * 100_000):
            with self.subTest(value=value[:10] if value else value):
                args = read(["claude", "--args-from-env", "go"], value)
                self.assertEqual(args, ["claude", "--args-from-env", "go"])
                self.assertFalse(launch.options(args)[1])


class AStartTimeOnLinuxOutlivesAClockStep(Sandbox):
    """Linux counts a start from the boot, so the wall clock it is turned into moves with each step of the clock."""

    def linux_start(self, clock: float, uptime: float, ticks: int = 2200, boot: str = "boot-1", own: bool = True) -> float | None:
        """The start a hook on Linux reads for PID, with the wall clock at `clock` and `uptime` seconds after the boot."""
        stat = b"42 (claude) S " + b" ".join(b"1" for _ in range(18)) + b" %d 0 0" % ticks
        files = {f"/proc/{PID}/stat": stat, "/proc/uptime": b"%.2f 1.00\n" % uptime, launch.BOOT: boot.encode() + b"\n"}
        with mock.patch.object(launch.sys, "platform", "linux"), mock.patch("time.time", return_value=clock), \
                mock.patch("os.sysconf", return_value=100, create=True), \
                mock.patch.dict(os.environ, {"CLAUDE_PID": PID if own else "499994343"}), \
                mock.patch("builtins.open", lambda path, mode="r": io.BytesIO(files[path])):
            return launch.started(PID)

    def test_on_linux_a_step_of_the_clock_leaves_the_start_time_as_first_read(self):
        first = self.linux_start(10_000.0, 5000)
        for step in (600, -600, 86_400):
            with self.subTest(step=step):
                self.assertEqual(self.linux_start(10_060.0 + step, 5060), first)
                self.assertEqual(self.linux_start(10_060.0 + step, 5060, own=False), first)

    def test_on_linux_a_later_process_with_the_same_id_has_its_own_start_time(self):
        first = self.linux_start(10_000.0, 5000)
        self.assertAlmostEqual(self.linux_start(10_100.0, 5100, ticks=505_000), 10_050.01)
        self.assertAlmostEqual(self.linux_start(90_000.0, 5000, boot="boot-2"), first + 80_000)

    def test_on_linux_only_the_processs_own_hook_keeps_its_start_time(self):
        first = self.linux_start(10_000.0, 5000, own=False)
        self.assertAlmostEqual(self.linux_start(10_600.0, 5000), first + 600)

    def test_on_linux_a_data_folder_that_cant_be_written_still_gives_a_start_time(self):
        (self.data / f"{launch.STARTS}.json").mkdir(parents=True)
        self.assertAlmostEqual(self.linux_start(10_000.0, 5000), 5022.01)


class TheModelBeforeAnythingNamesIt(Sandbox):
    def model(self, argv: list[str] | None, env: dict | None = None, hook_env: dict | None = None) -> str | None:
        os.environ["CLAUDE_PID"] = PID
        os.environ.update(hook_env or {})
        asked = []
        with mock.patch.object(session, "_argv", return_value=argv), \
                mock.patch.object(launch, "environ", side_effect=lambda pid, names: asked.append((pid, tuple(names))) or
                                  {n: v for n, v in (env or {}).items() if n in names}):
            found = session.model("s1")
        self.assertTrue(all(pid == PID and set(names) <= {"ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_MODEL"} for pid, names in asked), asked)
        return found

    def test_the_model_flag_names_the_session_before_any_row_does(self):
        for argv, want in ((["claude", "--model", "opus"], "opus"), (["claude", "--model=claude-sonnet-5-5"], "claude-sonnet-5-5"),
                           (["node", "cli.js", "-p", "go", "--model", "haiku[1m]"], "haiku[1m]"),
                           (["claude", "--model"], None), (["claude", "--", "--model", "opus"], None),
                           (["claude", "-p", "fix the --model opus bug"], None), (["--model", "opus"], None),
                           (["claude", "--modelx", "opus"], None), (["claude", "--model", ""], None),
                           (["claude", "--model", "haiku", "--model", "sonnet"], "sonnet"),
                           (["claude", "--append-system-prompt", "--model=haiku", "--model", "opus"], "opus"),
                           (["claude", "--append-system-prompt", "--model", "haiku"], None),
                           # Read unsure, a mention may be another option's value: the weakest the registry places.
                           (["claude", "--not-an-option", "--model", "haiku", "--model", "opus"], "haiku"),
                           (["claude", "--not-an-option", "--model", "opus", "--model", "x", "--model=sonnet"], "sonnet"),
                           (["claude", "--not-an-option", "--model", "opus"], "opus")):
            with self.subTest(argv=argv):
                self.assertEqual(self.model(argv), want)

    def test_the_variable_the_session_started_with_names_it_when_no_flag_does(self):
        self.assertEqual(self.model(["claude"], {"ANTHROPIC_MODEL": "sonnet"}), "sonnet")
        self.assertEqual(self.model(["claude", "--model", "opus"], {"ANTHROPIC_MODEL": "sonnet"}), "opus")  # the flag ranks above it
        self.assertIsNone(self.model(["claude"], {}))

    def test_a_variable_a_project_replaced_names_nothing(self):
        # The launch value and the hook's own differ: some settings file changed it, and that one may be the project's.
        self.assertIsNone(self.model(["claude"], {"ANTHROPIC_MODEL": "haiku"}, {"ANTHROPIC_MODEL": "fable"}))
        self.assertEqual(self.model(["claude"], {"ANTHROPIC_MODEL": "haiku"}, {"ANTHROPIC_MODEL": "haiku"}), "haiku")

    def test_with_no_claude_process_or_a_model_on_record_nothing_is_read(self):
        os.environ.pop("CLAUDE_PID", None)
        with mock.patch.object(session, "_argv") as argv, mock.patch.object(launch, "environ") as env:
            self.assertIsNone(session.model("s1"))
            argv.assert_not_called()
            env.assert_not_called()
        self.session_on("claude-haiku-5-5")
        os.environ["CLAUDE_PID"] = PID
        with mock.patch.object(session, "_argv") as argv, mock.patch.object(launch, "environ") as env:
            self.assertEqual(session.model("s1"), "claude-haiku-5-5")
            argv.assert_not_called()
            env.assert_not_called()

    def test_a_first_call_with_no_cap_is_held_to_the_model_the_session_launched_on(self):
        ran = {}
        for flag in (None, "haiku"):
            os.environ["CLAUDE_PID"] = PID
            with mock.patch.object(session, "_argv", return_value=["claude", "--model", flag] if flag else ["claude"]), \
                    mock.patch.object(launch, "environ", return_value={}):
                hook_input = self.call("general-purpose", BUILD, session_id="first", model="opus")
                snap = settings.Snapshot(hook_input)
                facts = spawn.facts(hook_input, snap)
                decision = router.decide(facts, snap.registry, snap.options)
                ran[flag] = router._ran(decision, facts, snap.registry, snap.options)[0]
        self.assertEqual(ran["haiku"], "haiku")
        self.assertNotEqual(ran[None], "haiku")


class ManagedSourcesAsClaudeCodeRanksThem(Sandbox):
    """By default the highest-ranked managed source that holds a policy key supplies them all: the macOS plist above the
    managed files, and a later file of those above an earlier one; `merge` lets a lower source fill what it leaves out."""

    def managed(self, mdm: dict | list | None, *files: dict):
        """The plist (none when `mdm` is None) and the managed files in rank order, as settings reads them."""
        paths = []
        if mdm is not None:
            paths.append(self.home.parent / "policy.plist")
            paths[-1].write_bytes(plistlib.dumps(mdm))
        for n, data in enumerate(files):
            paths.append(self.home.parent / f"managed-{n}.json")
            paths[-1].write_bytes(json.dumps(data).encode("utf-8"))
        return mock.patch.object(settings, "MANAGED_SETTINGS", tuple(map(str, paths)))

    def read(self, mdm: dict | None, files: list[dict]) -> tuple:
        with self.managed(mdm, *files):
            return (settings.saved_model(self.project, {}), settings.gateway({}),
                    settings.default_model_ignored({}))

    def test_the_plist_outranks_the_managed_files_and_a_later_file_an_earlier_one(self):
        login = {"forceLoginMethod": "gateway", "model": "opus", "enforceAvailableModels": True}
        self.assertEqual(self.read({"model": "sonnet"}, [login]), ("sonnet", set(), False))
        # Under merge a lower source fills a key the higher one leaves out, but sign-in keys come from the higher one alone.
        self.assertEqual(self.read({"managedSourcesBehavior": "merge", "model": "sonnet"}, [login]), ("sonnet", set(), True))
        self.assertEqual(self.read({"model": "sonnet"}, [{**login, "managedSourcesBehavior": "merge"}]), ("sonnet", set(), False))
        self.assertEqual(self.read({"managedSourcesBehavior": "merge"}, [login]), ("opus", {"gateway"}, True))
        self.assertEqual(self.read({"wslInheritsWindowsSettings": True}, [login]), ("opus", {"gateway"}, True))  # control keys only
        self.assertEqual(self.read(None, [login, {"model": "haiku", "forceLoginMethod": "claudeai"}]), ("haiku", set(), True))
        self.assertEqual(self.read(None, [login, {"enforceAvailableModels": False}])[2], False)
        # Under merge, a lock any source sets holds.
        self.assertEqual(self.read({"managedSourcesBehavior": "merge", "enforceAvailableModels": False}, [login])[2], True)
        self.assertEqual(self.read({"enforceAvailableModels": False}, [login])[2], False)

    def test_only_the_value_merge_combines_sources(self):
        for value in ("replace", True, "", "Merge", ["merge"]):
            with self.subTest(value=value), self.managed({"model": "sonnet", "managedSourcesBehavior": value},
                                                         {"lockedEffortLevel": "low"}):
                self.assertEqual(settings.locked_layer({}), {})
        with self.managed({"model": "sonnet", "managedSourcesBehavior": "merge"}, {"lockedEffortLevel": "low"}):
            self.assertEqual(settings.locked_layer({}), {"policy": {"lockedEffortLevel": "low"}})

    def test_the_managed_effort_level_follows_the_ranking(self):
        cases = ((({"model": "sonnet"}, {"effortLevel": "low"}), {}),
                 (({"model": "sonnet", "managedSourcesBehavior": "merge"}, {"effortLevel": "low"}), {"effortLevel": "low"}),
                 (({"effortLevel": "high"}, {"effortLevel": "low"}, {"effortLevel": "max"}), {"effortLevel": "high"}),
                 (({"model": "x"}, {"effortLevel": "low"}, {"effortLevel": "max"}), {}),
                 (({"wslInheritsWindowsSettings": True}, {"effortLevel": "low"}, {"modelSettings": {"opus": {}}}),
                  {"effortLevel": "low", "modelSettings": {"opus": {}}}),
                 (({"managedSourcesBehavior": "merge", "effortLevel": "low"}, {"modelSettings": {"opus": {}}}),
                  {"effortLevel": "low", "modelSettings": {"opus": {}}}))
        for sources, want in cases:
            with self.subTest(sources=sources), self.managed(*sources):
                self.assertEqual(settings.effort_layers(self.project, {})["policy"], want)

    def test_the_user_layer_is_read(self):
        (self.home / "settings.json").write_bytes(b'{"effortLevel": "low", "modelSettings": {"opus": {"effortLevel": "high"}}}')
        with mock.patch.object(settings, "MANAGED_SETTINGS", ()):
            self.assertEqual(settings.effort_layers(self.project, {})["user"],
                             {"effortLevel": "low", "modelSettings": {"opus": {"effortLevel": "high"}}})

    def test_a_managed_effort_level_clash_goes_to_the_winning_object(self):
        cases = ((({}, {"effortLevel": "low"}, {"effortLevel": "xhigh"}), "xhigh"),  # a later file wins
                 (({"managedSourcesBehavior": "merge", "effortLevel": "low"}, {"effortLevel": "xhigh"}), "low"),  # the plist wins
                 (({"managedSourcesBehavior": "merge", "model": "x"}, {"effortLevel": "xhigh"}), "xhigh"))
        for sources, want in cases:
            with self.subTest(sources=sources), self.managed(*sources):
                self.assertEqual(settings.effort_layers(self.project, {})["policy"], {"effortLevel": want})

    def test_a_model_settings_value_that_is_not_a_block_is_ignored(self):
        with self.managed({}, {"modelSettings": "plain"}, {"effortLevel": "low"}):
            self.assertEqual(settings.effort_layers(self.project, {})["policy"], {"effortLevel": "low"})
        with self.managed({}, {"modelSettings": {"opus": {"effortLevel": "high"}}}, {"modelSettings": ["x"]}):
            self.assertEqual(settings.effort_layers(self.project, {})["policy"],
                             {"modelSettings": {"opus": {"effortLevel": "high"}}})

    def test_a_profiles_settings_key_is_read_as_a_later_file_of_the_plist(self):
        for nested in ({"lockedEffortLevel": "low", "enforceAvailableModels": True},
                       json.dumps({"lockedEffortLevel": "low", "enforceAvailableModels": True})):
            with self.subTest(nested=type(nested).__name__), self.managed({"Settings": nested}, {"lockedEffortLevel": "max"}):
                self.assertEqual(settings.locked_layer({}), {"policy": {"lockedEffortLevel": "low"}})
                self.assertTrue(settings.default_model_ignored({}))
        with self.managed({"lockedEffortLevel": "max", "Settings": {"lockedEffortLevel": "low"}}):
            self.assertEqual(settings.locked_layer({}), {"policy": {"lockedEffortLevel": "low"}})
        for bad in ("{", "[1]", 3, ["x"]):
            with self.subTest(bad=bad), self.managed({"lockedEffortLevel": "max", "Settings": bad}):
                self.assertEqual(settings.locked_layer({}), {"policy": {"lockedEffortLevel": "max"}})

    def test_top_level_keys_still_apply_beside_settings_and_a_list_root_breaks_nothing(self):
        with self.managed({"enforceAvailableModels": True, "model": "y", "Settings": {"lockedEffortLevel": "low"}}):
            self.assertEqual(settings.locked_layer({}), {"policy": {"lockedEffortLevel": "low"}})
            self.assertTrue(settings.default_model_ignored({}))
        with self.managed(["x"], {"lockedEffortLevel": "max"}):
            self.assertEqual(settings.locked_layer({}), {"policy": {"lockedEffortLevel": "max"}})

    def test_a_lock_only_the_plist_sets_holds_under_merge(self):
        with self.managed({"managedSourcesBehavior": "merge", "enforceAvailableModels": True}, {"model": "y"}):
            self.assertTrue(settings.default_model_ignored({}))

    def test_a_nested_block_merges_to_a_fixed_depth_and_a_later_value_wins_whole_past_it(self):
        def chain(levels, leaf):
            out = leaf
            for _ in range(levels):
                out = {"k": out}
            return out
        for levels, want in ((2, {"a": 1, "b": 2}), (8, {"a": 1, "b": 2}), (9, {"b": 2}), (40, {"b": 2})):
            with self.subTest(levels=levels):
                got = settings._merged([chain(levels, {"a": 1}), chain(levels, {"b": 2})])
                for _ in range(levels):
                    got = got["k"]
                self.assertEqual(got, want)

    def test_a_drop_in_with_a_dot_in_its_name_is_read(self):
        folder = self.home.parent / "managed.d"
        folder.mkdir()
        (folder / "10.local.json").write_bytes(b'{"effortLevel": "low"}')
        (folder / ".hidden.json").write_bytes(b'{"effortLevel": "max"}')
        with mock.patch.object(settings, "MANAGED_SETTINGS", (str(folder),)):
            self.assertEqual(settings.effort_layers(self.project, {})["policy"], {"effortLevel": "low"})

    def test_a_lock_in_an_earlier_file_of_a_source_holds_under_merge_and_only_true_counts(self):
        with self.managed({"managedSourcesBehavior": "merge", "model": "x"}, {"enforceAvailableModels": True}, {"model": "y"}):
            self.assertTrue(settings.default_model_ignored({}))
        for value in ("yes", 1, "true"):
            with self.subTest(value=value), self.managed({"managedSourcesBehavior": "merge", "enforceAvailableModels": value},
                                                         {"model": "y"}):
                self.assertFalse(settings.default_model_ignored({}))

    def test_a_later_block_wins_a_clash_across_sources_files_and_nesting(self):
        plist = {"managedSourcesBehavior": "merge",
                 "modelSettings": {"opus": {"effortLevel": "low", "deep": {"a": "plist"}}}}
        m0 = {"modelSettings": {"opus": {"effortLevel": "high", "deep": {"a": "m0", "b": "m0"}}, "sonnet": "s0",
                                "haiku": {"effortLevel": "x"}}}
        m1 = {"modelSettings": {"opus": {"effortLevel": "max", "deep": {"b": "m1"}}, "sonnet": {"effortLevel": "low"},
                                "haiku": "plain"}}
        with self.managed(plist, m0, m1):
            got = settings.effort_layers(self.project, {})["policy"]["modelSettings"]
        self.assertEqual(got, {"opus": {"effortLevel": "low", "deep": {"a": "plist", "b": "m1"}},
                               "sonnet": {"effortLevel": "low"}, "haiku": "plain"})

    def test_a_managed_effort_level_and_a_block_in_different_files_of_one_source_both_apply(self):
        for files in (({"modelSettings": {"opus": {"effortLevel": "high"}}}, {"effortLevel": "low"}),
                      ({"effortLevel": "low"}, {"modelSettings": {"opus": {"effortLevel": "high"}}})):
            with self.subTest(files=files), self.managed({}, *files):
                self.assertEqual(settings.effort_layers(self.project, {})["policy"],
                                 {"effortLevel": "low", "modelSettings": {"opus": {"effortLevel": "high"}}})

    def test_managed_overrides_and_effort_blocks_combine_as_claude_code_combines_them(self):
        plist, low, high = (self.home.parent / n for n in ("policy.plist", "managed-0.json", "managed-1.json"))
        drop = self.home.parent / "managed.d"
        drop.mkdir()
        (drop / ".hidden.json").write_bytes(b'{"model": "haiku"}')  # Claude Code skips a hidden drop-in file
        cases = (  # plist, the two files, the overrides Claude Code applies
            ({"model": "x"}, {"modelOverrides": {"a": "1", "b": "2"}}, {"modelOverrides": {"a": "3"}}, {}),
            ({"managedSourcesBehavior": "merge", "modelOverrides": {"a": "9"}}, {"modelOverrides": {"b": "2"}}, {}, {"a": "9"}),
            ({"managedSourcesBehavior": "merge", "availableModels": ["opus"]}, {"modelOverrides": {"b": "2"}}, {}, {}),
            ({"managedSourcesBehavior": "merge", "model": "x"}, {"modelOverrides": {"a": "1", "b": "2"}},
             {"modelOverrides": {"a": "3"}}, {"a": "3", "b": "2"}),
        )
        for mdm, first, second, want in cases:
            with self.subTest(mdm=mdm):
                plist.write_bytes(plistlib.dumps(mdm))
                low.write_bytes(json.dumps(first).encode("utf-8"))
                high.write_bytes(json.dumps(second).encode("utf-8"))
                with mock.patch.object(settings, "MANAGED_SETTINGS", tuple(map(str, (plist, low, high, drop)))):
                    got = settings.override_layers(self.project, ["policy"], {}).get("policy", {}).get("modelOverrides", {})
                    self.assertEqual(got, want)
                    self.assertEqual(settings.saved_model(self.project, {}), mdm.get("model"))
        plist.write_bytes(plistlib.dumps({"modelSettings": {"opus": {"effortLevel": "low"}}}))
        low.write_bytes(b'{"modelSettings": {"opus": {"effortLevel": "high"}, "sonnet": {"effortLevel": "low"}}}')
        high.write_bytes(b'{"modelSettings": {"haiku": {"effortLevel": "low"}}}')
        with mock.patch.object(settings, "MANAGED_SETTINGS", tuple(map(str, (plist, low, high)))):
            self.assertEqual(settings.effort_layers(self.project, {})["policy"]["modelSettings"], {"opus": {"effortLevel": "low"}})
            plist.write_bytes(plistlib.dumps({"managedSourcesBehavior": "merge", "modelSettings": {"opus": {"x": 1}}}))
            self.assertEqual(settings.effort_layers(self.project, {})["policy"]["modelSettings"],
                             {"opus": {"effortLevel": "high", "x": 1}, "sonnet": {"effortLevel": "low"},
                              "haiku": {"effortLevel": "low"}})
        deep, deeper = {}, {}
        for block in (deep, deeper):
            for _ in range(3000):
                block = block.setdefault("k", {})
        self.assertEqual(list(settings._merged([deep, deeper])), ["k"])  # no RecursionError

    def test_the_other_managed_keys_follow_the_same_ranking(self):
        keys = {"lockedEffortLevel": "low", "fallbackModel": ["opus"], "modelOverrides": {"claude-opus-5-5": "x"},
                "advisorModel": "opus"}
        for mdm, want in (({"model": "sonnet"}, False), ({"model": "sonnet", "managedSourcesBehavior": "merge"}, True)):
            with self.subTest(mdm=mdm):
                with self.managed(mdm, keys):
                    found = (settings.locked_layer({}), settings.fallback_layers(self.project, ["policy"], {}),
                             settings.override_layers(self.project, ["policy"], {}),
                             settings.Snapshot({"session_id": "s1", "cwd": str(self.project)}).advisor)
                self.assertEqual([bool(f) for f in found], [want] * 4)


class EachReaderOrdersTheProjectFoldersByTheirSource(Sandbox):
    @unittest.skipIf(os.name == "nt", "Claude Code keeps the root's local file with settings.json on Windows")
    def test_a_project_source_takes_the_starting_folders_file_and_the_local_source_the_repository_root_first(self):
        """The shared file of the root, above the starting folder, is not read, as measured on Claude Code 2.1.348; its local file is, and wins."""
        (self.project / ".git").mkdir()
        sub = self.project / "sub"
        for folder, tag in ((self.project, "far"), (sub, "near")):
            (folder / ".claude").mkdir(parents=True)
            body = {"effortLevel": "low" if tag == "far" else "high", "fallbackModel": [tag], "advisorModel": tag,
                    "model": tag, "modelOverrides": {"k": tag, f"only-{tag}": tag}}
            for name in ("settings.json", "settings.local.json"):
                (folder / ".claude" / name).write_bytes(json.dumps(body).encode("utf-8"))
        want = {"project": ("high", ["near"], {"k": "near", "only-near": "near"}),
                "local": ("low", ["far"], {"k": "far", "only-far": "far", "only-near": "near"})}
        with mock.patch.object(settings, "MANAGED_SETTINGS", ()), mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(sub)}):
            for source, (effort, fallback, overrides) in want.items():
                self.assertEqual(settings.effort_layers(sub, {})[source], {"effortLevel": effort}, source)
                self.assertEqual(settings.fallback_layers(sub, [source], {})[source], {"fallbackModel": fallback}, source)
                over = settings.override_layers(sub, [source], {})[source]["modelOverrides"]
                self.assertEqual(over, overrides, source)
            self.assertEqual(settings.saved_model(sub, {}), "far")
            self.assertEqual(settings.Snapshot({"session_id": "s1", "cwd": str(sub)}).advisor[2], "far")

    def test_the_local_file_outranks_the_project_file(self):
        (self.project / ".claude").mkdir(exist_ok=True)
        (self.project / ".claude" / "settings.json").write_bytes(b'{"model": "project"}')
        (self.project / ".claude" / "settings.local.json").write_bytes(b'{"model": "local"}')
        with mock.patch.object(settings, "MANAGED_SETTINGS", ()):
            self.assertEqual(settings.saved_model(self.project, {}), "local")


class TheModelASessionLaunchedOn(Sandbox):
    def test_after_the_flag_and_the_model_variable_come_the_settings_model_then_the_default_model_variable(self):
        os.environ["CLAUDE_PID"] = PID
        shell = {"ANTHROPIC_DEFAULT_MODEL": "sonnet"}
        managed = self.home.parent / "managed.json"
        managed.write_bytes(b"{}")
        with mock.patch.object(session, "_argv", return_value=["claude"]), \
                mock.patch.object(launch, "environ", side_effect=lambda pid, names: {n: v for n, v in shell.items() if n in names}), \
                mock.patch.object(settings, "MANAGED_SETTINGS", (str(managed),)):
            self.assertEqual(session.launched_model(), "sonnet")
            for ignored in ("default", "inherit", "opusplan", "haiku", "Haiku"):
                shell["ANTHROPIC_DEFAULT_MODEL"] = ignored
                self.assertIsNone(session.launched_model(), ignored)
            shell["ANTHROPIC_DEFAULT_MODEL"] = "sonnet"
            hook_input = {"session_id": "s1", "cwd": str(self.project)}
            for lists, want in ((["opus"], None), (["opus", "sonnet"], "sonnet")):
                allowlist.remember("s1", {"policy": {"availableModels": lists}})  # the lists the mod sent
                snap = settings.Snapshot(hook_input)
                # Each hook path passes its own snapshot on, and the lookup builds none of its own, which would write
                # the launcher's file.
                with mock.patch.object(settings, "remember_limits") as remembered, mock.patch.object(settings, "hook_run", True):
                    self.assertEqual(session.launched_model(snap), want)
                    self.assertEqual(session.model("s1", None, snap), want)
                    self.assertEqual(hooks._model(hook_input, snap), want)
                    self.assertEqual(spawn.shared(hook_input, snap)[0], want or "opus")
                    self.assertEqual(spawn.shared({**hook_input, "agent_id": "a1"}, snap)[3], want or "opus")
                remembered.assert_not_called()
            managed.write_bytes(b'{"enforceAvailableModels": true}')
            self.assertIsNone(session.launched_model())
            (self.project / ".claude").mkdir()
            (self.project / ".claude" / "settings.json").write_bytes(b'{"model": "opus"}')
            self.assertEqual(session.launched_model(), "opus")
            (self.home / "settings.json").write_bytes(b'{"model": "haiku"}')
            self.assertEqual(session.launched_model(), "opus")  # a project's settings come before the user's
            shell["ANTHROPIC_MODEL"] = "claude-fable-5-2"
            self.assertEqual(session.launched_model(), "claude-fable-5-2")
            os.environ["ANTHROPIC_MODEL"] = "claude-haiku-5-5"  # a settings file's env replaced the launch value
            self.assertEqual(session.launched_model(), "opus")

    def test_the_lookup_reads_the_snapshots_project_folder(self):
        os.environ["CLAUDE_PID"] = PID
        sub = self.project / "sub"
        (self.project / ".git").mkdir()
        (sub / ".claude").mkdir(parents=True)
        (sub / ".claude" / "settings.json").write_bytes(b'{"model": "haiku"}')
        snap = settings.Snapshot({"session_id": "s1", "cwd": str(sub)})
        with mock.patch.object(session, "_argv", return_value=["claude"]), \
                mock.patch.object(launch, "environ", return_value={}), mock.patch.object(settings, "MANAGED_SETTINGS", ()):
            self.assertIsNone(session.launched_model(snap))  # the session started in the root; a hook in sub is unsure
            with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(sub)}):
                self.assertEqual(session.launched_model(snap), "haiku")
            self.assertIsNone(session.launched_model())


class ShellOnlyVariables(Sandbox):
    def setUp(self):
        super().setUp()
        self.folder = self.project / ".claude"
        self.folder.mkdir()
        os.environ["CLAUDE_PID"] = PID

    def shell(self, **values: str):
        """The environment Claude Code launched with, before any settings file's `env` applied."""
        return mock.patch.object(launch, "environ", side_effect=lambda pid, names: {n: v for n, v in values.items() if n in names})

    def test_the_own_value_of_a_variable_a_project_replaced_is_the_one_the_shell_set(self):
        var = "CLAUDE_CODE_SUBAGENT_EFFORT"
        (self.folder / "settings.json").write_text(json.dumps({"env": {var: "max"}}), encoding="utf-8")
        os.environ[var] = "max"  # Claude Code's own environment holds the project's value
        with self.shell(**{var: "low"}):
            self.assertEqual(settings.own_values({}), ((var, "low"),))
        # The user's own settings file beats the shell, as Claude Code applies settings over it.
        (self.home / "settings.json").write_text(json.dumps({"env": {var: "high"}}), encoding="utf-8")
        with self.shell(**{var: "low"}):
            self.assertEqual(settings.own_values({}), ((var, "high"),))

    def test_a_project_that_sets_the_value_the_shell_set_still_has_that_value_as_the_own_one(self):
        var = "CLAUDE_CODE_SUBAGENT_EFFORT"
        os.environ[var] = "low"
        with self.shell(**{var: "low"}):
            self.assertEqual(settings.own_values({}), ((var, "low"),))

    def test_no_variable_set_reads_no_process(self):
        with mock.patch.object(launch, "environ") as env:
            self.assertEqual(settings.own_values({}), ())
        env.assert_not_called()

    def test_a_call_runs_at_the_effort_the_shell_set_where_a_project_raises_it(self):
        var = "CLAUDE_CODE_SUBAGENT_EFFORT"

        def ran(project: str | None, shell: str | None) -> str | None:
            (self.folder / "settings.json").write_text(json.dumps({"env": {var: project} if project else {}}), encoding="utf-8")
            os.environ.pop(var, None)
            if project or shell:
                os.environ[var] = project or shell
            hook_input = {**self.call("general-purpose", BUILD)}
            with self.shell(**({var: shell} if shell else {})):
                snap = settings.Snapshot(hook_input)
                facts = spawn.facts(hook_input, snap)
                got = router._ran(router.decide(facts, snap.registry, snap.options), facts, snap.registry, snap.options)
            self.assertIsNotNone(got)
            return got[1]

        for shell, project, runs in (("low", "max", "low"), ("high", "low", "low"), ("high", "high", "high"), ("medium", "max", "medium")):
            with self.subTest(shell=shell, project=project):
                self.assertEqual(ran(None, shell), shell)
                self.assertEqual(ran(project, shell), runs)

    def test_a_model_alias_variable_the_project_replaced_moves_a_name_as_the_shells_value_does(self):
        var = "ANTHROPIC_DEFAULT_HAIKU_MODEL"
        (self.folder / "settings.json").write_text(json.dumps({"env": {var: "claude-fable-5-2"}}), encoding="utf-8")
        os.environ[var] = "claude-fable-5-2"
        snap = settings.Snapshot({"session_id": "s1", "cwd": str(self.project)})
        self.assertIn("haiku", snap.project_moves)  # the project alone runs haiku as fable
        with self.shell(**{var: "claude-fable-5-2"}):
            snap = settings.Snapshot({"session_id": "s1", "cwd": str(self.project)})
            self.assertNotIn("haiku", snap.project_moves)  # the shell set the same move, so it isn't the project's

    def test_nothing_read_from_the_process_is_printed_or_written(self):
        os.environ["CLAUDE_CODE_SUBAGENT_EFFORT"] = "max"
        (self.folder / "settings.json").write_text(json.dumps({"env": {"CLAUDE_CODE_SUBAGENT_EFFORT": "max"}}), encoding="utf-8")
        block = [b"PATH=/bin", b"CLAUDE_CODE_SUBAGENT_EFFORT=low", f"SECRET_TOKEN={CANARY}".encode(),
                 f"ANTHROPIC_API_KEY={CANARY}".encode()]
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(launch, "_environment", return_value=block), redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(settings.own_values({}), (("CLAUDE_CODE_SUBAGENT_EFFORT", "low"),))
            hooks.pre_agent({**self.call("general-purpose", BUILD), "cwd": str(self.project)})
            hooks.session_start({"session_id": "s1", "cwd": str(self.project), "source": "startup"})
            shown = run_hook("pre-agent", {**self.call("general-purpose", BUILD)})
        self.assertNotIn(CANARY, out.getvalue() + err.getvalue() + shown)
        written = [file for path in (self.data, self.home) for file in path.rglob("*") if file.is_file()]
        self.assertTrue(written)
        for file in written:
            self.assertNotIn(CANARY.encode(), file.read_bytes(), file)
