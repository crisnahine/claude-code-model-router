"""What the hook reads on Windows that it reads another way on macOS and Linux: the Claude Code process's command line and
the managed settings Windows keeps in the registry. Windows' own calls are faked here, so these run on any system; the
tests that call the real ones run on Windows only."""
from __future__ import annotations

import contextlib
import ctypes
import json
import os
import struct
import subprocess
import sys
import time
import types
import unittest
from unittest import mock

import test_session_plugins as plugin_cases
from support import Sandbox
from modelrouter import hooks, launch, settings

PID = "499994242"
READ_ARGV = launch.argv
WORD = ctypes.sizeof(ctypes.c_void_p)
MISMATCH = -1073741820  # STATUS_INFO_LENGTH_MISMATCH as a signed NTSTATUS

# The command lines the C runtime from 2008 on splits, and how: Microsoft's own table, then the first argument's rule,
# empty arguments, quotes left open and backslashes away from quotes.
CRT_TABLE = [
    ('claude "a b c" d e', ["claude", "a b c", "d", "e"]),
    ('claude "ab\\"c" "\\\\" d', ["claude", 'ab"c', "\\", "d"]),
    ('claude a\\\\\\b d"e f"g h', ["claude", "a\\\\\\b", "de fg", "h"]),
    ('claude a\\\\\\"b c d', ["claude", 'a\\"b', "c", "d"]),
    ('claude a\\\\\\\\"b c" d e', ["claude", "a\\\\b c", "d", "e"]),
    ('claude a"b"" c d', ["claude", 'ab" c d']),
    ('"C:\\Program Files\\claude.exe" -p go', ["C:\\Program Files\\claude.exe", "-p", "go"]),
    ('C:\\a\\"b c" d', ["C:\\a\\b c", "d"]),
    ('"a"b c', ["ab", "c"]),
    (' claude x', ["", "claude", "x"]),
    ('claude\t-p\t\tx  ', ["claude", "-p", "x"]),
    ('claude "" x', ["claude", "", "x"]),
    ('claude ""', ["claude", ""]),
    ('claude "a b', ["claude", "a b"]),
    ('claude a""b', ["claude", "ab"]),
    ('claude a\\\\', ["claude", "a\\\\"]),
    ('claude "a\\\\"', ["claude", "a\\"]),
    ('claude """"', ["claude", '"']),
    ('claude "a""b"', ["claude", 'a"b']),
    ('claude a"b c"d e', ["claude", "ab cd", "e"]),
    ('claude --add-dir "C:\\Users\\a b\\x\\\\" -p', ["claude", "--add-dir", "C:\\Users\\a b\\x\\", "-p"]),
    ("", [""]),
]
# Lines whose split may differ in CommandLineToArgvW: an empty line, quotes in the first argument, two quotes inside quotes.
EDGES = {"", 'C:\\a\\"b c" d', '"a"b c', 'claude a"b"" c d', 'claude """"', 'claude "a""b"'}


class FakeWindows:
    """kernel32, ntdll and shell32 as the command-line reader calls them, for a process with command line `line`. `split`
    stands in for CommandLineToArgvW."""

    def __init__(self, line: str = "claude -p", opens: bool = True, split=None, status: int = 0, moved: bool = False) -> None:
        self.opened, self.closed, self.freed, self.opens = [], [], [], opens

        def open_process(access, inherit, pid):
            self.opened.append((access, pid))
            return 77 if opens else 0

        def query(handle, kind, buffer, length, returned):
            if status or kind != 60:
                return status or -1
            text = line.encode("utf-16-le", "surrogatepass")
            head = 2 * WORD
            returned[0] = head + len(text)
            if length < head + len(text):
                return MISMATCH
            at = ctypes.addressof(buffer)
            struct.pack_into("<HH", buffer, 0, len(text), len(text))
            ctypes.c_void_p.from_address(at + WORD).value = at + head + (4096 if moved else 0)
            ctypes.memmove(at + head, text, len(text))
            return 0

        def argv_w(text, count):
            found = split(text) if split else launch.crt_split(text)
            if found is None:
                return None
            count[0] = len(found)
            return found

        self.OpenProcess, self.NtQueryInformationProcess, self.CommandLineToArgvW = open_process, query, argv_w
        self.CloseHandle, self.LocalFree = lambda handle: self.closed.append(handle), lambda memory: self.freed.append(memory)


@contextlib.contextmanager
def on_windows(fake: FakeWindows):
    """Inside the block, the readers run as on Windows against `fake`."""
    with mock.patch.multiple(launch, _kernel32=lambda: fake, _ntdll=lambda: fake, _shell32=lambda: fake), \
            mock.patch.object(launch.sys, "platform", "win32"):
        yield


class TheCRuntimeSplit(unittest.TestCase):
    def test_each_line_splits_as_the_c_runtime_splits_it(self):
        for line, args in CRT_TABLE:
            with self.subTest(line=line):
                self.assertEqual(launch.crt_split(line), args)

    @unittest.skipUnless(os.name == "nt", "shell32 runs on Windows only")
    def test_the_real_shell32_split_differs_only_on_a_first_argument_with_quotes_or_two_quotes_inside_quotes(self):
        # Where the two differ the reader gives no arguments, so a plain line must split the same both ways.
        differ = {line for line, args in CRT_TABLE if launch._windows_split(line) != args}
        self.assertLessEqual(differ, EDGES)


class WindowsCommandLine(unittest.TestCase):
    def test_a_line_both_splits_agree_on_gives_its_arguments(self):
        fake = FakeWindows('"C:\\Program Files\\claude.exe" -p --add-dir "C:\\a b" --model opus')
        with on_windows(fake):
            self.assertEqual(launch.argv(PID), ["C:\\Program Files\\claude.exe", "-p", "--add-dir", "C:\\a b", "--model", "opus"])
        self.assertEqual(fake.opened, [(0x1000, 499994242)])
        self.assertEqual(fake.closed, [77])
        self.assertEqual(len(fake.freed), 1)

    def test_a_line_the_two_splits_read_apart_gives_nothing(self):
        fake = FakeWindows('claude a"b"" c d', split=lambda text: ["claude", 'ab"', "c", "d"])
        with on_windows(fake):
            self.assertIsNone(launch.argv(PID))

    def test_a_process_that_cant_be_opened_or_read_gives_nothing(self):
        for fake in (FakeWindows(opens=False), FakeWindows(status=-1073741790), FakeWindows(moved=True),
                     FakeWindows("claude \ud800x"), FakeWindows(split=lambda text: None)):
            with self.subTest(fake=fake), on_windows(fake):
                self.assertIsNone(launch.argv(PID))
                self.assertEqual(len(fake.closed), 1 if fake.opens else 0)
        with mock.patch.object(launch.sys, "platform", "win32"), mock.patch.object(launch, "_kernel32", side_effect=OSError):
            self.assertIsNone(launch.argv(PID))
        with on_windows(FakeWindows()):
            for pid in ("0", "99999999999", None, "-1"):
                self.assertIsNone(launch.argv(pid), pid)

    def test_args_from_env_reads_as_unsure_since_no_launch_environment_is_read(self):
        with on_windows(FakeWindows("claude.exe --args-from-env go")):
            args = launch.argv(PID)
            self.assertEqual(launch.environ(PID, ["CLAUDE_CODE_ARGS_FROM_ENV"]), {})
        self.assertEqual(args, ["claude.exe", "--args-from-env", "go"])
        self.assertFalse(launch.options(args)[1])


FILETIME_EPOCH = 116_444_736_000_000_000  # 1970 as a FILETIME, which counts 100 ns from 1601
KEY = "SOFTWARE\\Policies\\ClaudeCode"  # the key Claude Code 2.1.352 reads in both hives


class FakeRegistry(types.ModuleType):
    """winreg on any system: `keys` maps (hive, key) to its values as (name, data, type), or to an OSError opening it
    raises. Each hive also has SOFTWARE and SOFTWARE\\Policies, and every key was last written at `written`, in seconds
    since the epoch."""

    HKEY_LOCAL_MACHINE, HKEY_CURRENT_USER = "HKLM", "HKCU"
    KEY_READ, KEY_WOW64_64KEY = 0x20019, 0x0100
    REG_SZ, REG_EXPAND_SZ, REG_BINARY, REG_DWORD, REG_MULTI_SZ = 1, 2, 3, 4, 7

    def __init__(self, keys: dict, written: float = 1_000_000.0) -> None:
        super().__init__("winreg")
        self.keys, self.written, self.access = keys, written, []

    class Key:
        def __init__(self, values: list) -> None:
            self.values = values

        def __enter__(self):
            return self

        def __exit__(self, *exc) -> None:
            pass

    def OpenKey(self, hive, key, reserved=0, access=0):
        self.access.append(access)
        found = self.keys.get((hive, key))
        if found is None and key not in ("SOFTWARE", "SOFTWARE\\Policies"):  # both hives always have these two
            raise FileNotFoundError(key)
        if isinstance(found, BaseException):
            raise found
        return self.Key(found or [])

    def QueryInfoKey(self, key):
        return 0, len(key.values), int(self.written * 1e7) + FILETIME_EPOCH

    def EnumValue(self, key, index):
        return key.values[index]


def policy(hklm=None, hkcu=None, written: float = 1_000_000.0) -> FakeRegistry:
    """A registry whose HKLM and HKCU keys hold a `Settings` value of each object given, as REG_SZ JSON text."""
    keys = {}
    for hive, data in (("HKLM", hklm), ("HKCU", hkcu)):
        if data is not None:
            keys[(hive, KEY)] = [("Settings", json.dumps(data), FakeRegistry.REG_SZ)]
    return FakeRegistry(keys, written)


@contextlib.contextmanager
def registry(fake: FakeRegistry | None):
    """Inside the block the hook reads `fake` as Windows' registry, or a registry winreg can't load for None."""
    with mock.patch.object(settings, "REGISTRY", True), mock.patch.dict(sys.modules, {"winreg": fake}):
        yield


@contextlib.contextmanager
def wsl():
    """Inside the block the hook runs as on Linux under WSL."""
    with mock.patch.object(settings, "REGISTRY", False), mock.patch.object(settings, "WSL", True):
        yield


class TheRegistryValueAsClaudeCodeReadsIt(unittest.TestCase):
    def shape(self, values) -> list | None:
        with registry(FakeRegistry({("HKLM", KEY): values})):
            return settings._registry(settings.HKLM)

    def test_json_text_in_a_string_value_named_settings_is_read_and_nothing_else_is(self):
        sz, expand = FakeRegistry.REG_SZ, FakeRegistry.REG_EXPAND_SZ
        table = [
            ([("Settings", '{"a": 1}', sz)], [{"a": 1}]),
            ([("Other", "x", sz), ("Settings", '{"p": "%HOME%"}', expand)], [{"p": "%HOME%"}]),
            ([("Other", "x", sz)], []),
            ([], []),
            ([("settings", '{"a": 1}', sz)], None),
            ([("Settings", 1, FakeRegistry.REG_DWORD)], None),
            ([("Settings", ['{"a": 1}'], FakeRegistry.REG_MULTI_SZ)], None),
            ([("Settings", b'{"a": 1}', FakeRegistry.REG_BINARY)], None),
            ([("Settings", "", sz)], None),
            ([("Settings", "   ", sz)], None),
            ([("Settings", "not json", sz)], None),
            ([("Settings", "[1]", sz)], None),
            ([("Settings", "null", sz)], None),
            ([("Settings", '{"a": NaN}', sz)], None),
            ([("Settings", "[" * 100_000 + "]" * 100_000, sz)], None),
            ([("Settings", '{"a": "' + "x" * settings.SETTINGS_MAX_BYTES + '"}', sz)], None),
            ([(f"V{i}", "", sz) for i in range(settings.REGISTRY_VALUES + 1)], None),
            (PermissionError("denied"), None),
        ]
        for values, read in table:
            with self.subTest(values=repr(values)[:60]):
                self.assertEqual(self.shape(values), read)

    def test_a_key_that_isnt_there_holds_nothing_and_one_that_cant_be_listed_is_unsure(self):
        with registry(FakeRegistry({})):
            self.assertEqual(settings._registry(settings.HKCU), [])

        class Broken(FakeRegistry):
            def EnumValue(self, key, index):
                raise OSError("gone")
        with registry(Broken({("HKCU", KEY): [("Settings", "{}", 1)]})):
            self.assertIsNone(settings._registry(settings.HKCU))
        with registry(None):
            self.assertIsNone(settings._registry(settings.HKLM))

    def test_the_64_bit_view_is_read(self):
        fake = policy({"a": 1})
        with registry(fake):
            settings._registry(settings.HKLM)
        self.assertTrue(fake.access and all(access & fake.KEY_WOW64_64KEY for access in fake.access))

    def test_off_windows_no_registry_is_read(self):
        with mock.patch.object(settings, "REGISTRY", False), mock.patch.dict(sys.modules, {"winreg": None}):
            self.assertEqual(settings._registry_paths(), ())
            self.assertEqual(settings._read(settings.HKLM, {}), [])


class RegistryPolicyRanks(Sandbox):
    """HKLM ranks with the macOS plist above the managed files, and HKCU applies alone below them, only where no source
    above it holds a policy key or can't be read, never under a merge and never for sign-in keys."""

    def setUp(self):
        super().setUp()
        self.file = self.home.parent / "managed-settings.json"
        patch = mock.patch.object(settings, "MANAGED_SETTINGS", (str(self.file),))
        patch.start()
        self.addCleanup(patch.stop)

    def model(self, fake: FakeRegistry, file: dict | None = None) -> tuple:
        if file is None:
            self.file.unlink(missing_ok=True)
        else:
            self.file.write_bytes(json.dumps(file).encode("utf-8"))
        with registry(fake):
            return settings.saved_model(self.project, {}), settings.gateway({}), settings.default_model_ignored({})

    def test_hklm_outranks_the_managed_file_and_a_merge_lets_the_file_fill_in(self):
        self.assertEqual(self.model(policy({"model": "sonnet"}), {"model": "opus", "enforceAvailableModels": True}),
                         ("sonnet", set(), False))
        self.assertEqual(self.model(policy({"managedSourcesBehavior": "merge", "model": "sonnet"}),
                                    {"model": "opus", "enforceAvailableModels": True}), ("sonnet", set(), True))
        self.assertEqual(self.model(policy(None), {"model": "opus"})[0], "opus")
        self.assertEqual(self.model(policy({"forceLoginMethod": "gateway"}), {"model": "opus"}), (None, {"gateway"}, False))

    def test_hkcu_applies_only_where_no_source_above_it_holds_a_policy_key(self):
        user = {"model": "haiku", "forceLoginMethod": "gateway", "enforceAvailableModels": True}
        self.assertEqual(self.model(policy(None, user)), ("haiku", set(), True))
        self.assertEqual(self.model(policy(None, user), {"model": "opus"}), ("opus", set(), False))
        self.assertEqual(self.model(policy({"model": "sonnet"}, user)), ("sonnet", set(), False))
        self.assertEqual(self.model(policy({"managedSourcesBehavior": "merge"}, user)), ("haiku", set(), True))
        self.assertEqual(self.model(policy({"managedSourcesBehavior": "merge", "model": "sonnet"}, user)),
                         ("sonnet", set(), False))
        self.assertEqual(self.model(FakeRegistry({("HKLM", KEY): PermissionError("x"),
                                                  ("HKCU", KEY): [("Settings", json.dumps(user), 1)]})), (None, set(), False))

    def test_an_unreadable_registry_counts_as_a_policy_the_hook_cant_read(self):
        for fake in (None, FakeRegistry({("HKCU", KEY): [("Settings", "{", 1)]}), policy(None, {"policyHelper": {"path": "x"}})):
            with self.subTest(fake=fake), registry(fake):
                self.assertTrue(settings._unread_policy({}, (b"disableBundledSkills",)))
        with registry(policy({"model": "opus"}, {"model": "haiku"})):
            self.assertFalse(settings._unread_policy({}, (b"disableBundledSkills",)))

    def test_a_lock_to_plugins_in_either_hive_turns_custom_skills_off(self):
        for hklm, hkcu, on in ((None, None, True), ({"strictPluginOnlyCustomization": ["skills"]}, None, False),
                               (None, {"strictPluginOnlyCustomization": True}, False),
                               ({"strictPluginOnlyCustomization": ["hooks"]}, None, True), ({"model": "x"}, {}, True)):
            with self.subTest(hklm=hklm, hkcu=hkcu), registry(policy(hklm, hkcu)):
                self.assertEqual(settings.custom_skills_on({}), on)
        with registry(FakeRegistry({("HKLM", KEY): PermissionError("x")})):
            self.assertFalse(settings.custom_skills_on({}))

    def test_bundled_skills_turned_off_in_either_hive_are_off(self):
        argv = mock.patch.object(settings.launch, "argv", lambda pid: ["claude.exe", "-p"])
        with argv:
            for hklm, hkcu, on in ((None, None, True), ({"disableBundledSkills": True}, None, False),
                                   (None, {"env": {"claude_code_disable_bundled_skills": "1"}}, False),
                                   ({"disableBundledSkills": False}, {"model": "x"}, True)):
                with self.subTest(hklm=hklm, hkcu=hkcu), registry(policy(hklm, hkcu)), \
                        mock.patch.object(settings, "ANY_CASE", True):
                    self.assertEqual(settings.bundled_on(self.project, ("CLAUDE_CODE_DISABLE_BUNDLED_SKILLS",), {}), on)

    def test_a_plugin_switch_in_hklm_counts_and_one_hkcu_names_is_unsure(self):
        switches = {"enabledPlugins": {"q@m": False, "r@m": True}}
        with registry(policy(switches)):
            self.assertEqual(settings.plugin_switches(self.project, [], read={}), {"q@m": False, "r@m": True})
            self.assertEqual(settings.managed_plugins({}), ["q@m", "r@m"])
        with registry(policy(None, switches)):
            self.assertEqual(settings.plugin_switches(self.project, [], read={}), {"q@m": None, "r@m": None})
            self.assertEqual(settings.managed_plugins({}), ["q@m", "r@m"])
        with registry(FakeRegistry({("HKCU", KEY): OSError("x")})):
            self.assertIsNone(settings.plugin_switches(self.project, [], read={}))

    def test_a_registry_key_written_since_the_start_leaves_the_switches_unsure(self):
        switches, start = {"enabledPlugins": {"q@m": True}}, time.time() + 100  # after every file here was made
        with registry(policy(switches, written=start - 1)):
            self.assertEqual(settings.plugin_switches(self.project, [], since=start, read={}), {"q@m": True})
        with registry(policy(switches, written=start + 1)):
            self.assertIsNone(settings.plugin_switches(self.project, [], since=start, read={}))
        for written, switched in ((start - 1, {}), (start + 1, None)):  # no ClaudeCode key: the one above it counts
            with self.subTest(written=written), registry(FakeRegistry({}, written=written)):
                self.assertEqual(settings.plugin_switches(self.project, [], since=start, read={}), switched)

    def test_a_variable_a_registry_policy_sets_to_the_value_here_is_managed(self):
        os.environ["CLAUDE_CODE_SUBAGENT_MODEL"] = "haiku"
        with registry(policy(None, {"env": {"CLAUDE_CODE_SUBAGENT_MODEL": "haiku"}})):
            self.assertEqual(settings.pin_sources([], {})[::2], (frozenset({"CLAUDE_CODE_SUBAGENT_MODEL"}), False))
        with registry(FakeRegistry({("HKLM", KEY): OSError("x")})):
            self.assertTrue(settings.pin_sources([], {})[2])

    def test_a_source_whose_policy_keys_are_all_null_is_passed_over(self):
        # A null removes the key, so such a document isn't present and HKCU still applies beneath it.
        user = {"model": "haiku", "forceLoginMethod": "gateway", "enforceAvailableModels": True}
        self.assertEqual(self.model(policy(None, user), {"model": None}), ("haiku", set(), True))
        self.assertEqual(self.model(policy({"model": None, "wslInheritsWindowsSettings": True}, user)),
                         ("haiku", set(), True))
        self.assertEqual(self.model(policy({"model": None}), {"model": "opus"}), ("opus", set(), False))
        self.assertEqual(self.model(policy(None, user), {"model": None, "fallbackModel": ["x"]}), (None, set(), False))


class WslLeavesTheWindowsPolicyUnsure(Sandbox):
    """On WSL Claude Code may read the Windows policy (HKLM, the C:\\Program Files\\ClaudeCode files and HKCU) through
    /mnt/c and reg.exe, ranked around /etc/claude-code by `wslInheritsWindowsSettings`. The hook runs neither, so both
    hives read as unsure, and each reader that can answer unsure does."""

    def setUp(self):
        super().setUp()
        self.file = self.home.parent / "managed-settings.json"
        patch = mock.patch.object(settings, "MANAGED_SETTINGS", (str(self.file),))
        patch.start()
        self.addCleanup(patch.stop)

    def test_wsl_is_told_by_proc_version_naming_microsoft_or_wsl(self):
        version = self.home.parent / "version"
        for text, found in (("Linux version 5.15.153.1-microsoft-standard-WSL2 (root@x) #1 SMP", True),
                            ("Linux version 4.4.0-19041-Microsoft (Microsoft@Microsoft.com) #1", True),
                            ("Linux version 6.6.36.3-custom-WSL2 (me@box) #1 SMP", True),
                            ("Linux version 6.8.0-1017-azure (buildd@lcy02-amd64-033) #20-Ubuntu SMP", False)):
            with self.subTest(text=text):
                version.write_bytes(text.encode())
                self.assertEqual(settings._on_wsl(str(version)), found)
        self.assertFalse(settings._on_wsl(str(self.home.parent / "missing")))

    def test_both_hives_read_as_unsure_though_winreg_loads(self):
        with wsl(), mock.patch.dict(sys.modules, {"winreg": policy({"model": "opus"}, {"model": "haiku"})}):
            self.assertEqual(settings._registry_paths(), (settings.HKLM, settings.HKCU))
            self.assertIsNone(settings._read(settings.HKLM, {}))
            self.assertIsNone(settings._read(settings.HKCU, {}))

    def test_each_reader_that_can_answer_unsure_does(self):
        os.environ["CLAUDE_CODE_SUBAGENT_MODEL"] = "haiku"
        argv = mock.patch.object(settings.launch, "argv", lambda pid: ["claude", "-p"])
        for on_wsl in (False, True):
            with self.subTest(on_wsl=on_wsl), argv, mock.patch.object(settings, "REGISTRY", False), \
                    mock.patch.object(settings, "WSL", on_wsl):
                self.assertEqual(settings._unread_policy({}, (b"disableBundledSkills",)), on_wsl)
                self.assertEqual(settings.custom_skills_on({}), not on_wsl)
                self.assertEqual(settings.bundled_on(self.project, ("CLAUDE_CODE_DISABLE_BUNDLED_SKILLS",), {}), not on_wsl)
                self.assertEqual(settings.plugin_switches(self.project, [], read={}) is None, on_wsl)
                self.assertEqual(settings.pin_sources([], {})[2], on_wsl)

    def test_the_linux_file_still_ranks_alone(self):
        self.file.write_bytes(b'{"model": "opus"}')
        with wsl():
            self.assertEqual(settings.saved_model(self.project, {}), "opus")


class TheStrictSkillRuleWithWindowsReaders(plugin_cases.SessionPluginCase):
    """Without the mod, under a limit, a session whose command line and registry policy read holds a skill as on macOS
    and Linux: a start copy settles its name over a nested one, and a lock or a registry it can't read refuses."""

    def setUp(self):
        super().setUp()
        (self.project / ".git").mkdir()
        self.put(plugin_cases.FORK.format("opus").encode(), self.project / "apps" / "web" / ".claude" / "skills", name="deploy")
        self.start_copy = self.put(plugin_cases.FORK.format("haiku").encode(), name="deploy")
        self.started(["C:\\Program Files\\claude.exe", "-p", "--add-dir", "C:\\a b"])

    def at(self, name: str = "deploy") -> str:
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill", "tool_input": {"skill": name}})
        spec = (out or {}).get("hookSpecificOutput") or {}
        return spec.get("permissionDecisionReason", "") if spec.get("permissionDecision") == "deny" else ""

    def test_a_start_copy_that_fits_runs_where_the_registry_holds_no_lock(self):
        for fake in (policy(), policy({"model": "opus"}, {"strictPluginOnlyCustomization": ["hooks"]})):
            with self.subTest(fake=fake), registry(fake):
                self.assertEqual(self.at(), "")

    def test_a_start_copy_over_the_limit_is_refused(self):
        self.start_copy.write_bytes(plugin_cases.FORK.format("claude-fable-5-2").encode())
        with registry(policy()):
            self.assertTrue(self.at())

    def test_a_lock_in_either_hive_or_a_registry_it_cant_read_refuses(self):
        for fake in (policy({"strictPluginOnlyCustomization": ["skills"]}), policy(None, {"strictPluginOnlyCustomization": True}),
                     policy({"policyHelper": {"path": "C:\\x.exe"}}), FakeRegistry({("HKLM", KEY): PermissionError("x")}), None):
            with self.subTest(fake=fake), registry(fake):
                self.assertTrue(self.at())

    def test_the_command_line_read_through_the_windows_reader_holds_and_args_from_env_refuses(self):
        self.started(None)
        for line, refused in (('"C:\\Program Files\\claude.exe" -p --add-dir "C:\\a b"', False),
                              ("claude.exe --args-from-env", True)):
            with self.subTest(line=line), mock.patch.object(launch, "argv", READ_ARGV), on_windows(FakeWindows(line)), \
                    registry(policy()):
                self.assertEqual(bool(self.at()), refused)

    def test_on_wsl_a_start_copy_that_fits_is_refused_since_the_windows_policy_is_unread(self):
        with mock.patch.object(settings, "REGISTRY", False):
            self.assertEqual(self.at(), "")
            with mock.patch.object(settings, "WSL", True):
                self.assertTrue(self.at())

    def test_setting_sources_without_user_refuses_a_personal_copy(self):
        self.start_copy.unlink()
        self.put(plugin_cases.FORK.format("haiku").encode(), self.home / "skills", name="deploy")
        with registry(policy()):
            self.assertEqual(self.at(), "")
            self.started(["C:\\claude.exe", "-p", "--setting-sources", "project"])
            self.assertTrue(self.at())


@unittest.skipUnless(os.name == "nt", "the real kernel32 and ntdll run on Windows only")
class RealWindowsProcess(unittest.TestCase):
    def child(self, args: list[str], env: dict | None = None) -> subprocess.Popen:
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", *args], env=env)
        self.addCleanup(proc.wait)
        self.addCleanup(proc.kill)
        return proc

    def test_a_child_gives_the_arguments_it_was_started_with(self):
        args = ["a b", 'c"d', "e\\\\", "", "--add-dir", "C:\\x y\\"]
        proc = self.child(args)
        deadline, found = time.monotonic() + 10, None
        while time.monotonic() < deadline and found is None:
            found = launch.argv(str(proc.pid))
            time.sleep(0.05)
        self.assertEqual(found, [sys.executable, "-c", "import time; time.sleep(30)", *args])

    def test_a_child_gives_no_launch_environment(self):
        # Windows keeps a process's current environment, which Claude Code rewrites with the settings' env.
        proc = self.child([], {**os.environ, "MR_LAUNCH_PROBE_A": "first"})
        self.assertEqual(launch.environ(str(proc.pid), ["MR_LAUNCH_PROBE_A"]), {})

    def test_a_process_that_isnt_there_gives_nothing(self):
        self.assertIsNone(launch.argv("4294967294"))
        self.assertEqual(launch.environ("4294967294", ["PATH"]), {})


if __name__ == "__main__":
    unittest.main()
