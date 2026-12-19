"""A plugin loaded for one session (`--plugin-dir`, `--plugin-dir-no-mcp`, `--plugin-url`, `CLAUDE_CODE_PLUGIN_DIRS`, or
over a stream-json input), from a skills folder or synced from claude.ai has no install record, so the Skill hook finds its
fork skills where Claude Code loads them, and refuses where it can't while the mod isn't there to hold the fork. Measured on
Claude Code 2.1.351 and 2.1.352 against a local endpoint, except the synced and project skills folder ones."""
from __future__ import annotations

import io
import json
import os
import shutil
import sys
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from test_skill_forks import SkillCase
from modelrouter import hooks, settings, skills, store
from modelrouter import mod as modpath

FORK = "---\ndescription: d\ncontext: fork\nmodel: {}\n---\nx\n"
PLAIN = "---\ndescription: d\n---\nx\n"
STREAM = ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose"]
UNSURE = ["claude bg-spare", "--bg-spare", "/tmp/x.sock"]
NAMED = FORK.replace("---\n", "---\nname: {}\n", 1)


class SessionPluginCase(SkillCase):
    def setUp(self):
        super().setUp()
        self.options(max_tier="sonnet")
        os.environ["CLAUDE_PID"] = "4242"
        self.started(["claude"])
        self.began(time.time() + 60)
        self.other = Path(self.tmp.name) / "other"

    def started(self, argv: list[str] | None) -> None:
        """Claude Code's launch arguments for the rest of the test."""
        patch = mock.patch.object(skills.launch, "argv", lambda pid: argv)
        patch.start()
        self.addCleanup(patch.stop)

    def began(self, when: float | None) -> None:
        """When Claude Code's process started, for the rest of the test."""
        self.when = when
        patch = mock.patch.object(skills.launch, "started", lambda pid: when)
        patch.start()
        self.addCleanup(patch.stop)

    def newer(self, *paths: Path):
        """Inside the block, each of `paths` reads as made, moved or changed after the start, as a rename or a link
        swapped in shows."""
        real, moved = skills._newest, {str(p) for p in paths}
        return mock.patch.object(skills, "_newest", lambda p: self.when + 5 if str(p) in moved else real(p))

    def at(self, times: dict[Path, float], rest: float | None = None):
        """Inside the block, each of `times` reads as changed at its time, and with `rest` every other path at that."""
        real, given = skills._newest, {str(path): when for path, when in times.items()}
        return mock.patch.object(skills, "_newest", lambda p: given.get(str(p), real(p) if rest is None else rest))

    def start(self) -> None:
        """The session start hook, which records what the skill lookup's top folders and session plugin folders are."""
        hooks.session_start({"session_id": "s1", "cwd": str(self.project), "source": "startup"})

    def mod_ran(self, session: str = "s1") -> None:
        """The mod's session start, as router.ts sends it."""
        modpath.start({"session_id": session})

    def plugin(self, folder: Path, name: str | None, model: str = "opus", text: str = FORK) -> Path:
        """A plugin at `folder`, with a manifest naming it `name` (none for None), whose skill `deploy` forks on `model`."""
        (folder / "skills" / "deploy").mkdir(parents=True, exist_ok=True)
        (folder / "skills" / "deploy" / "SKILL.md").write_bytes(text.format(model).encode("utf-8"))
        if name is not None:
            (folder / ".claude-plugin").mkdir(exist_ok=True)
            (folder / ".claude-plugin" / "plugin.json").write_bytes(json.dumps({"name": name}).encode("utf-8"))
        return folder

    def agent(self, root: Path, name: str, model: str) -> None:
        (root / "agents").mkdir(parents=True, exist_ok=True)
        (root / "agents" / f"{name}.md").write_bytes(f"---\nname: {name}\ndescription: d\nmodel: {model}\n---\nb\n".encode())


class APluginDirFolderIsSearched(SessionPluginCase):
    def test_a_fork_above_the_cap_is_refused_by_each_flag_form(self):
        root = self.plugin(self.other / "devp", "devp")
        for argv in (["claude", "--plugin-dir", str(root)], ["claude", f"--plugin-dir={root}"],
                     ["claude", "--plugin-dir-no-mcp", str(root)], ["claude", "--model", "opus", "--plugin-dir", str(root)]):
            with self.subTest(argv=argv):
                self.started(argv)
                text = self.asked("devp:deploy")
                self.assertIn("devp:deploy", text)
                self.assertIn("opus", text)
                self.assertIn("max_tier", text)

    def test_a_fork_inside_the_cap_runs(self):
        root = self.plugin(self.other / "devp", "devp", "haiku")
        self.started(["claude", "--plugin-dir", str(root)])
        self.assertEqual(self.asked("devp:deploy"), "")

    def test_each_of_two_flags_loads_its_own_plugin(self):
        first = self.plugin(self.other / "devp", "devp", "haiku")
        second = self.plugin(self.other / "devq", "devq")
        self.started(["claude", "--plugin-dir", str(first), "--plugin-dir", str(second)])
        self.assertEqual(self.verdict("devp:deploy"), "")
        self.assertEqual(self.verdict("devq:deploy"), "deny")

    def test_a_plugin_goes_by_its_manifests_name_or_else_its_folders(self):
        bare = self.plugin(self.other / "devq", None)
        named = self.plugin(self.other / "devp", "devx")
        self.started(["claude", "--plugin-dir", str(bare), "--plugin-dir", str(named)])
        self.assertEqual(self.verdict("devq:deploy"), "deny")
        self.assertEqual(self.verdict("devx:deploy"), "deny")
        self.assertEqual(self.verdict("other:deploy"), "")

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a folder's name")
    def test_a_folder_name_with_a_colon_is_the_plugins_whole_name(self):
        root = self.plugin(self.other / "x:y", None)
        self.started(["claude", "--plugin-dir", str(root)])
        self.assertIn("x:y:deploy", self.asked("x:y:deploy"))
        self.assertEqual(self.verdict("x:deploy"), "")

    def test_a_folder_of_plugins_loads_each_one_with_a_manifest(self):
        plugs = self.other / "plugs"
        self.plugin(plugs / "devp", "devp", "haiku")
        self.plugin(plugs / "devq", "devq")
        self.started(["claude", "--plugin-dir", str(plugs)])
        self.assertEqual(self.verdict("devp:deploy"), "")
        self.assertEqual(self.verdict("devq:deploy"), "deny")

    def test_a_relative_folder_is_read_from_where_the_session_started(self):
        self.plugin(self.other / "devp", "devp")
        self.started(["claude", "--plugin-dir", os.path.join("..", "other", "devp")])
        self.assertEqual(self.verdict("devp:deploy"), "deny")

    def test_a_dot_dot_names_the_plugin_after_the_folder_it_leads_to(self):
        root = self.plugin(self.other / "devq", None)
        (root / "sub").mkdir()
        self.started(["claude", "--plugin-dir", str(root / "sub" / "..")])
        self.assertEqual(self.verdict("devq:deploy"), "deny")
        os.environ["CLAUDE_PROJECT_DIR"] = str(root / "sub")
        self.started(["claude", "--plugin-dir", ".."])
        self.assertEqual(self.verdict("devq:deploy"), "deny")

    @unittest.skipIf(os.name == "nt", "a symlink needs a privilege on Windows")
    def test_a_linked_folder_goes_by_the_links_name(self):
        root = self.plugin(self.other / "devq", None)
        os.symlink(root, self.other / "link")
        self.started(["claude", "--plugin-dir", str(self.other / "link")])
        self.assertEqual(self.verdict("link:deploy"), "deny")
        self.assertEqual(self.verdict("devq:deploy"), "")

    def test_a_relative_folder_in_a_session_that_moved_refuses_plugin_skills(self):
        self.plugin(self.other / "devp", "devp", "haiku")
        self.started(["claude", "-w", "wt", "--plugin-dir", os.path.join("..", "other", "devp")])
        self.assertIn("--plugin-dir", self.asked("devp:deploy"))
        self.assertEqual(self.verdict("forky"), "deny")
        self.put("")
        self.assertEqual(self.asked("forky"), "")

    def test_a_session_plugin_runs_over_an_installed_one_of_its_name(self):
        installed = self.plugin(self.home / "plugins" / "cache" / "mk" / "devp" / "1.0.0", "devp", "haiku")
        self.installed(installed, "devp@mk")
        self.assertEqual(self.verdict("devp:deploy"), "")
        self.started(["claude", "--plugin-dir", str(self.plugin(self.other / "devp", "devp"))])
        self.assertEqual(self.verdict("devp:deploy"), "deny")

    def test_a_typed_command_of_a_session_plugin_is_blocked(self):
        self.started(["claude", "--plugin-dir", str(self.plugin(self.other / "devp", "devp"))])
        out = hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "hook_event_name": "UserPromptExpansion",
                                 "expansion_type": "slash_command", "command_name": "devp:deploy", "command_args": "",
                                 "command_source": "plugin", "prompt": "/devp:deploy"}) or {}
        self.assertEqual(out.get("decision"), "block")
        self.assertIn("opus", out.get("reason", ""))

    def test_a_bare_name_reaches_a_plugins_skill_only_by_its_name(self):
        root = self.plugin(self.other / "devp", "devp")
        (root / "skills" / "beta").mkdir()
        (root / "skills" / "beta" / "SKILL.md").write_bytes(FORK.format("opus").replace("---\n", "---\nname: gamma\n", 1).encode())
        self.started(["claude", "--plugin-dir", str(root)])
        self.assertEqual(self.verdict("deploy"), "")
        self.assertEqual(self.verdict("beta"), "")
        self.assertIn("gamma", self.asked("gamma"))
        self.assertEqual(self.verdict("devp:gamma"), "deny")
        self.assertEqual(self.verdict("devp:beta"), "deny")

    def test_a_name_of_another_case_finds_the_skill_by_path_only_on_a_disk_that_ignores_case(self):
        self.put(FORK.format("opus").encode(), name="gamma")
        self.assertEqual(self.verdict("gamma"), "deny")
        ignores = (self.project / ".claude" / "SKILLS").exists()
        self.assertEqual(self.verdict("Gamma"), "deny" if ignores else "")

    def test_a_name_matches_in_its_own_case_only(self):
        root = self.plugin(self.other / "devp", "devp")
        (root / "skills" / "oscar").mkdir()
        (root / "skills" / "oscar" / "SKILL.md").write_bytes(FORK.format("opus").replace("---\n", "---\nname: Papa\n", 1).encode())
        self.started(["claude", "--plugin-dir", str(root)])
        self.assertEqual(self.verdict("Papa"), "deny")
        self.assertEqual(self.verdict("papa"), "")
        self.assertEqual(self.verdict("devp:papa"), "")
        self.assertEqual(self.verdict("Devp:deploy"), "")

    def test_a_plugin_command_goes_by_its_name_with_or_without_the_plugins(self):
        command = "---\nname: plug-named\ncontext: fork\nmodel: opus\n---\nx\n".encode()
        installed = self.plugin(self.home / "plugins" / "cache" / "mk" / "acme" / "1.0", "acme", "haiku", PLAIN)
        self.installed(installed, "acme@mk")
        session = self.plugin(self.other / "devp", "devp", "haiku", PLAIN)
        self.started(["claude", "--plugin-dir", str(session)])
        for root, plugin in ((installed, "acme"), (session, "devp")):
            (root / "commands").mkdir()
            (root / "commands" / "pcmd.md").write_bytes(command)
            for name in ("plug-named", f"{plugin}:plug-named", f"{plugin}:pcmd"):
                with self.subTest(name=name):
                    self.assertIn(name, self.asked(name))
            (root / "commands" / "pcmd.md").unlink()
        self.assertEqual(self.verdict("pcmd"), "")

    def test_with_no_limit_a_session_plugins_skill_is_not_refused(self):
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        root = self.plugin(self.other / "devp", "devp")
        for argv in (["claude", "--plugin-dir", str(root)], ["claude", "--plugin-url", "https://x.test/a.zip"]):
            with self.subTest(argv=argv):
                self.started(argv)
                self.assertEqual(self.verdict("devp:deploy"), "")


class ThePluginDirsVariableIsSearched(SessionPluginCase):
    def test_each_folder_it_lists_is_searched(self):
        first = self.plugin(self.other / "devp", "devp", "haiku")
        second = self.plugin(self.other / "devq", "devq")
        for value in (os.pathsep.join([str(first), str(second)]), f"{os.pathsep}{os.pathsep} {second} {os.pathsep}"):
            with self.subTest(value=value), mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": value}):
                self.assertEqual(self.verdict("devp:deploy"), "")
                self.assertEqual(self.verdict("devq:deploy"), "deny")

    def test_a_folder_under_the_home_folder_may_start_with_a_tilde(self):
        self.plugin(Path(self.tmp.name) / "pl" / "devq", "devq")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": "~/pl/devq"}):
            self.assertEqual(self.verdict("devq:deploy"), "deny")

    def test_a_relative_folder_is_skipped_as_claude_code_skips_it(self):
        self.plugin(self.other / "devq", "devq")
        third = self.plugin(self.other / "devr", "devr")
        value = os.pathsep.join([os.path.join("..", "other", "devq"), str(third)])
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": value}):
            self.assertEqual(self.verdict("devq:deploy"), "")
            self.assertEqual(self.verdict("devr:deploy"), "deny")

    def test_a_dot_dot_in_an_entry_is_read_as_the_folder_it_leads_to(self):
        root = self.plugin(self.other / "devq", None)
        (root / "sub").mkdir()
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": str(root / "sub" / "..")}):
            self.assertEqual(self.verdict("devq:deploy"), "deny")

    @unittest.skipUnless(os.name == "nt", "a rooted path with no drive is a Windows form")
    def test_an_entry_rooted_with_no_drive_is_on_the_start_folders_drive(self):
        root = self.plugin(self.other / "devq", "devq")
        rooted = os.path.splitdrive(str(root))[1]
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": rooted}):
            self.assertEqual(self.verdict("devq:deploy"), "deny")

    def test_a_folder_of_plugins_loads_each_one_with_a_manifest(self):
        self.plugin(self.other / "plugs" / "devq", "devq")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": str(self.other / "plugs")}):
            self.assertEqual(self.verdict("devq:deploy"), "deny")

    def test_it_is_read_where_no_launch_argument_can_be(self):
        self.started(None)
        self.plugin(self.other / "devq", "devq")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": str(self.other / "devq")}):
            self.assertEqual(self.verdict("devq:deploy"), "deny")


class APluginTheRouterCantReadRefuses(SessionPluginCase):
    def setUp(self):
        super().setUp()
        self.installed(self.plugin(self.home / "plugins" / "cache" / "mk" / "acme" / "1.0", "acme", "haiku"), "acme@mk")
        self.put("context: fork\nmodel: haiku\n")

    def test_a_plugin_url_refuses_every_plugin_skill_under_a_limit(self):
        self.assertEqual(self.verdict("acme:deploy"), "")
        for argv in (["claude", "--plugin-url", "https://x.test/a.zip"], ["claude", "--plugin-url=file:///tmp/a.zip"]):
            with self.subTest(argv=argv):
                self.started(argv)
                text = self.asked("acme:deploy")
                self.assertIn("acme:deploy", text)
                self.assertIn("--plugin-url", text)
                self.assertIn("max_tier", text)
                self.assertEqual(self.verdict("devz:deploy"), "deny")
                self.assertEqual(self.verdict("forky"), "")

    def test_the_routers_own_skills_still_run(self):
        self.started(["claude", "--plugin-url", "https://x.test/a.zip"])
        self.assertEqual(self.verdict("model-router:route"), "")

    def test_only_the_routers_exact_name_is_its_own(self):
        for argv in (["claude", "--plugin-url", "https://x.test/a.zip"], STREAM):
            self.started(argv)
            for name in ("Model-Router:deploy", "MODEL-ROUTER:evil"):
                with self.subTest(argv=argv[1], name=name):
                    self.assertEqual(self.verdict(name), "deny")

    def test_an_archive_refuses_every_plugin_skill_under_a_limit(self):
        self.other.mkdir()
        (self.other / "devz.zip").write_bytes(b"PK\x05\x06" + bytes(18))
        self.started(["claude", "--plugin-dir", str(self.other / "devz.zip")])
        self.assertIn("archive", self.asked("acme:deploy"))
        self.started(["claude"])
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": str(self.other / "devz.zip")}):
            self.assertEqual(self.verdict("acme:deploy"), "deny")
        self.assertEqual(self.verdict("acme:deploy"), "")

    def test_more_plugin_folders_than_are_searched_refuse_plugin_skills(self):
        many = os.pathsep.join(str(self.other / f"p{n}") for n in range(21))
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": many}):
            self.assertIn("more than 20 folders", self.asked("acme:deploy"))
            self.assertEqual(self.verdict("forky"), "")

    def test_a_skills_folder_too_big_to_read_says_so(self):
        with mock.patch.object(skills, "SCAN_ENTRIES", 3):
            for n in range(4):
                (self.home / "skills" / f"s{n}").mkdir(parents=True)
            text = self.asked("acme:deploy")
        self.assertIn("a skills folder", text)
        self.assertNotIn("more than 20", text)


class WithoutTheModUnseenPluginsRefuse(SessionPluginCase):
    """Where plugins may reach the session unseen, over a stream-json input or launch arguments that can't be read for
    sure, a plugin's skill is refused under a limit unless the mod announced this session from this process."""

    def setUp(self):
        super().setUp()
        self.installed(self.plugin(self.home / "plugins" / "cache" / "mk" / "acme" / "1.0", "acme", "haiku", PLAIN), "acme@mk")
        self.put("context: fork\nmodel: haiku\n")

    def test_a_stream_json_session_refuses_a_plugin_skill_found_nowhere(self):
        for argv in (STREAM, [*STREAM, "--await-initialize"], ["claude", "-p", "--input-format=stream-json"]):
            with self.subTest(argv=argv):
                self.started(argv)
                text = self.asked("devp:deploy")
                self.assertIn("devp:deploy", text)
                self.assertIn("stream-json", text)

    def test_a_stream_json_session_refuses_a_found_one_too(self):
        self.started(STREAM)
        self.assertEqual(self.verdict("acme:deploy"), "deny")

    def test_a_bare_name_and_the_routers_own_skills_still_run(self):
        self.started(STREAM)
        self.assertEqual(self.verdict("forky"), "")
        self.assertEqual(self.verdict("model-router:route"), "")

    def test_once_the_mod_announced_the_session_they_run(self):
        self.started(STREAM)
        self.mod_ran()
        self.assertEqual(self.verdict("atlassian:assess-release"), "")
        self.assertEqual(self.verdict("acme:deploy"), "")

    def test_the_mod_of_another_session_or_process_does_not_count(self):
        self.started(STREAM)
        self.mod_ran("s2")
        self.assertEqual(self.verdict("acme:deploy"), "deny")
        self.mod_ran()
        with mock.patch.dict(os.environ, {"CLAUDE_PID": "4343"}):
            self.assertEqual(self.verdict("acme:deploy"), "deny")

    def test_unsure_arguments_refuse_a_plugin_skill_found_or_not(self):
        self.started(UNSURE)
        text = self.asked("devp:deploy")
        self.assertIn("--bg", text)
        self.assertIn("max_tier", text)
        self.assertEqual(self.verdict("acme:deploy"), "deny")
        self.mod_ran()
        self.assertEqual(self.verdict("acme:deploy"), "")

    def test_a_plugin_dir_gone_since_the_start_refuses_plugin_skills(self):
        self.started(["claude", "--plugin-dir", str(self.other / "devp")])
        patch = self.newer(Path(self.tmp.name))
        patch.start()
        self.addCleanup(patch.stop)
        text = self.asked("acme:deploy")
        self.assertIn("acme:deploy", text)
        self.assertIn("--plugin-dir", text)
        self.assertEqual(self.verdict("forky"), "")
        self.mod_ran()
        self.assertEqual(self.verdict("acme:deploy"), "")

    def test_folders_added_over_the_input_refuse_a_bare_name_with_no_skill_folder(self):
        self.started([*STREAM, "--await-initialize", "--initialize-fields=additionalDirectories"])
        self.assertIn("additionalDirectories", self.asked("deploy"))
        (self.project / ".git").mkdir()
        nested = self.project / "sub" / ".claude" / "skills" / "deploy"
        nested.mkdir(parents=True)
        (nested / "SKILL.md").write_bytes(PLAIN.encode())
        self.assertEqual(self.verdict("deploy"), "deny")
        (self.project / ".claude" / "commands").mkdir(parents=True)
        (self.project / ".claude" / "commands" / "deploy.md").write_bytes(PLAIN.encode())
        self.assertEqual(self.verdict("deploy"), "deny")
        self.assertEqual(self.verdict("forky"), "")
        self.put(FORK.format("haiku").encode(), self.home / "skills", name="deploy")
        self.assertEqual(self.verdict("deploy"), "")
        (self.home / "skills" / "deploy" / "SKILL.md").unlink()
        self.mod_ran()
        self.assertEqual(self.verdict("deploy"), "")


class TheModsRecord(SessionPluginCase):
    """The mod's start vouches for one Claude Code process, by its id and start time, holding the limits this hook holds."""

    def setUp(self):
        super().setUp()
        self.installed(self.plugin(self.home / "plugins" / "cache" / "mk" / "acme" / "1.0", "acme", "haiku", PLAIN), "acme@mk")
        self.started(STREAM)

    def mod_under(self, pid: str = "4242", **options: str) -> None:
        with mock.patch.dict(os.environ, {"CLAUDE_PID": pid, **{f"CLAUDE_PLUGIN_OPTION_{k.upper()}": v for k, v in options.items()}}):
            self.mod_ran()

    def test_a_process_with_another_start_time_does_not_count(self):
        self.began(1000.0)
        self.mod_ran()
        self.began(2000.0)
        self.assertEqual(self.verdict("acme:deploy"), "deny")
        self.began(1000.4)
        self.assertEqual(self.verdict("acme:deploy"), "")

    def test_a_mod_that_holds_other_limits_does_not_count(self):
        self.options(min_tier="sonnet")
        for mod in ({"max_tier": "none"}, {"max_tier": "opus"}, {"min_tier": "none"}, {"max_tier": " Sonnet "}):
            with self.subTest(mod=mod):
                self.mod_under(**{"max_tier": "sonnet", "min_tier": "sonnet", **mod})
                want = "" if mod["max_tier" if "max_tier" in mod else "min_tier"].strip() == "Sonnet" else "deny"
                self.assertEqual(self.verdict("acme:deploy"), want)

    def test_a_cap_the_mod_cant_hold_does_not_count(self):
        (self.home / "model-router.json").write_bytes(json.dumps({"models": {"mymodel": {
            "id": "my-model", "strength": 2.5, "family": "x"}}}).encode())
        self.options(max_tier="mymodel")
        self.assertEqual(self.verdict("acme:deploy"), "deny")
        self.mod_under(max_tier="mymodel")
        self.assertEqual(self.verdict("acme:deploy"), "deny")

    def test_two_processes_of_one_session_each_keep_their_record(self):
        self.mod_under("4343")
        self.mod_ran()
        self.mod_under("4343")
        self.assertEqual(self.verdict("acme:deploy"), "")

    def test_the_record_outlives_many_ended_sessions(self):
        self.mod_ran()
        # Each short session's process is alive at its own start and gone by the next one's.
        live = {"4242"}
        with mock.patch.object(skills.launch, "started", lambda pid: self.when if pid in live else None):
            for n in range(store.KEEP_ENTRIES + 5):
                live = {"4242", str(5000 + n)}
                with mock.patch.dict(os.environ, {"CLAUDE_PID": str(5000 + n)}):
                    modpath.start({"session_id": f"other{n}"})
        self.assertEqual(self.verdict("acme:deploy"), "")
        self.assertLess(len(store.load_state_file(store.data_dir() / "mods.json")), 3)

    def test_with_no_start_time_no_record_is_kept_and_none_counts(self):
        self.began(None)
        self.mod_ran()
        self.assertEqual(self.verdict("acme:deploy"), "deny")
        self.assertFalse((store.data_dir() / "mods.json").exists())

    def test_a_record_written_by_hand_counts_as_the_mod(self):
        # The data folder is the user's own, so the hook trusts what it finds there (SECURITY.md, "What it stores").
        self.assertEqual(self.verdict("acme:deploy"), "deny")
        store.data_dir().mkdir(parents=True, exist_ok=True)
        (store.data_dir() / "mods.json").write_bytes(json.dumps(
            {"s1": {"4242": {"began": self.when, "max": "sonnet", "min": None, "at": 0}, "_at": 0}}).encode())
        self.assertEqual(self.verdict("acme:deploy"), "")

    def test_a_record_of_a_process_that_ended_goes(self):
        self.mod_ran()
        with mock.patch.object(skills.launch, "started", lambda pid: None if pid == "4242" else 5.0):
            self.mod_under("4343")
        self.assertEqual(list(store.load_entry("mods", "s1")), ["4343", "_at"])


class AFileChangedSinceTheStartRefuses(SessionPluginCase):
    """Claude Code runs the copy of a skill it read until it reads it again: a plugin's at a reload, a project's within
    seconds. Without the mod, a skill file or a folder on the way to it changed since then refuses."""

    def test_a_project_skill_changed_since_the_start(self):
        self.put("context: fork\nmodel: haiku\n")
        self.assertEqual(self.verdict("forky"), "")
        self.began(time.time() - 3600)
        self.assertIn("forky", self.asked("forky"))
        self.mod_ran()
        self.assertEqual(self.verdict("forky"), "")

    def test_a_session_plugins_skill_or_folder_changed_since_the_start(self):
        root = self.plugin(self.other / "devp", "devp", "haiku")
        self.started(["claude", "--plugin-dir", str(root)])
        self.assertEqual(self.verdict("devp:deploy"), "")
        for held in (root / "skills" / "deploy", root / "skills", root, self.other):
            with self.subTest(held=held.name), self.newer(held):
                self.assertEqual(self.verdict("devp:deploy"), "deny")
        self.began(time.time() - 3600)
        self.assertEqual(self.verdict("devp:deploy"), "deny")

    @unittest.skipIf(os.name == "nt", "Python's os.stat gives no status change time on Windows, and a program can set "
                     "every file time back")
    def test_a_change_counts_by_its_status_time_too(self):
        path = self.put("context: fork\nmodel: haiku\n")
        self.began(time.time() - 30)
        for held in (path, path.parent, path.parent.parent, path.parent.parent.parent):
            os.utime(held, (time.time() - 3600, time.time() - 3600))
        self.assertEqual(self.verdict("forky"), "deny")

    def swapped(self, folder: Path, link: bool = False) -> None:
        """With a project skill on haiku and an added folder's skill of its name on opus, recorded at the start, `folder`
        is replaced by a copy, or by a link to one."""
        added = self.other / ".claude" / "skills" / "deploy"
        added.mkdir(parents=True)
        (added / "SKILL.md").write_bytes(FORK.format("opus").encode())
        self.put(FORK.format("haiku").encode(), name="deploy")
        self.started(["claude", "--add-dir", str(self.other)])
        self.start()
        self.assertEqual(self.verdict("deploy"), "")
        copy = Path(self.tmp.name) / "copy"
        shutil.copytree(folder, copy, symlinks=True)
        os.rename(folder, Path(self.tmp.name) / "was")
        if not link:
            os.rename(copy, folder)
            return
        try:
            os.symlink(copy, folder, target_is_directory=True)
        except OSError:
            self.skipTest("this system makes no symlink here")

    def test_a_skills_folder_swapped_in_after_the_start(self):
        self.swapped(self.project / ".claude" / "skills")
        self.assertEqual(self.verdict("deploy"), "deny")

    def test_a_claude_folder_swapped_in_after_the_start(self):
        self.swapped(self.project / ".claude")
        self.assertEqual(self.verdict("deploy"), "deny")

    def test_a_skills_folder_linked_in_after_the_start(self):
        self.swapped(self.project / ".claude" / "skills", link=True)
        self.assertEqual(self.verdict("deploy"), "deny")

    def test_the_refusal_names_the_folder_that_changed(self):
        self.put("context: fork\nmodel: haiku\n")
        with self.newer(self.project / ".claude" / "skills"):
            text = self.asked("forky")
        self.assertIn(".claude/skills changed", text)
        self.assertNotIn("SKILL.md", text)
        self.assertIn("restart Claude Code", text)

    def test_the_refusal_names_a_long_path_in_full(self):
        path = self.put("context: fork\nmodel: haiku\n", self.home / "skills", name="s" * 60)
        with self.newer(path):
            self.assertIn(path.as_posix() + " changed", self.asked("s" * 60))

    def test_a_plugin_swapped_in_before_the_start_was_recorded_counts_by_its_time(self):
        self.began(time.time() - 3600)
        dev = self.plugin(self.other / "devp", "devp", "haiku")
        self.started(["claude", "--plugin-dir", str(dev)])
        with self.at({dev: self.when + 0.5}, rest=self.when - 100):
            self.start()
            self.assertEqual(self.verdict("devp:deploy"), "deny")

    def test_the_config_folder_claude_code_writes_in_as_it_starts_stays_recorded(self):
        self.began(time.time() - 3600)
        self.put(FORK.format("haiku").encode(), self.home / "skills", name="mine")
        with self.at({self.home: self.when + 0.5}, rest=self.when - 100):
            self.start()
            self.assertEqual(self.verdict("mine"), "")

    def test_a_commands_folder_moved_in_after_the_start(self):
        listed = self.other / ".claude" / "skills" / "deploy"
        listed.mkdir(parents=True)
        (listed / "SKILL.md").write_bytes(FORK.format("opus").encode())
        (self.project / ".claude" / "commands").mkdir(parents=True)
        (self.project / ".claude" / "commands" / "deploy.md").write_bytes(FORK.format("haiku").encode())
        self.settings_file({"permissions": {"additionalDirectories": [str(self.other)]}}, "settings.local.json")
        self.assertEqual(self.verdict("deploy"), "")
        with self.newer(self.project / ".claude" / "commands"):
            self.assertEqual(self.verdict("deploy"), "deny")

    def test_with_no_start_time_nothing_counts_as_changed(self):
        self.put("context: fork\nmodel: haiku\n")
        self.began(None)
        self.assertEqual(self.verdict("forky"), "")


class AWriteBesideTheSkillsChangesNothing(SessionPluginCase):
    """Claude Code writes files in the config folder, a project's `.claude` and the synced plugin folders while a session
    runs. On the way to a skill found, a folder the session start recorded counts as changed only where it is another
    folder now."""

    NAMES = ("mine", "forkme", "forky", "acme:deploy", "devs:deploy")

    def setUp(self):
        super().setUp()
        self.put(PLAIN.encode(), self.home / "skills", name="mine")
        self.put(FORK.format("haiku").encode(), self.home / "skills", name="forkme")
        self.put("context: fork\nmodel: haiku\n")
        self.settings_file({}, "settings.local.json")
        self.installed(self.plugin(self.home / "plugins" / "cache" / "mk" / "acme" / "1.0", "acme", "haiku"), "acme@mk")
        self.bucket = self.home / "plugins" / "synced" / "org_acct"
        self.plugin(self.bucket / "devs", "devs", "haiku")
        for name in (".last-complete-round", ".marketplaces.json"):
            (self.bucket / name).write_bytes(b"{}")
        self.start()

    def runs(self, *changed: Path) -> None:
        with self.newer(*changed):
            for name in self.NAMES:
                with self.subTest(name=name):
                    self.assertEqual(self.verdict(name), "")

    def replace(self, path: Path, text: bytes = b"{}") -> None:
        (path.parent / f"{path.name}.tmp").write_bytes(text)
        os.replace(path.parent / f"{path.name}.tmp", path)

    def test_a_settings_file_made_or_replaced_in_the_config_folder(self):
        (self.home / "settings.json").write_bytes(b"{}")
        self.replace(self.home / "settings.json", b'{"env": {}}')
        self.runs(self.home)

    def test_claude_json_renamed_into_the_config_folder(self):
        self.replace(self.home / ".claude.json")
        self.runs(self.home)

    def test_a_local_settings_file_replaced_in_the_projects_claude_folder(self):
        self.replace(self.project / ".claude" / "settings.local.json")
        self.runs(self.project / ".claude")

    def test_a_sync_round_rewriting_its_plugin_folders_own_files(self):
        for name in (".last-complete-round", ".marketplaces.json"):
            self.replace(self.bucket / name, b"[]")
        self.runs(self.bucket)

    def test_new_top_folders_in_a_fresh_config_folder(self):
        for name in ("projects", "sessions", "shell-snapshots"):
            (self.home / name).mkdir()
        (self.home / ".last-cleanup").write_bytes(b"")
        self.runs(self.home)

    def test_a_record_key_with_a_nul_refuses_and_does_not_fail(self):
        path = store.data_dir() / "agent-folders-4242.json"
        data, real = json.loads(path.read_text()), self.bucket / "devs"
        for key, verdict in ((str(real), ""), (f"{real}\u0000", "deny")):
            with self.subTest(key=key):
                data["skills"]["groups"]["x"] = {key: list(skills.agents._identity(real))}
                path.write_text(json.dumps(data))
                self.assertEqual(self.verdict("gamma"), verdict)

    def test_a_plugin_gone_from_the_synced_folder_still_refuses(self):
        shutil.rmtree(self.bucket / "devs")
        self.assertEqual(self.verdict("acme:deploy"), "deny")
        self.mod_ran()
        self.assertEqual(self.verdict("acme:deploy"), "")

    def test_a_plugin_swapped_into_a_folder_of_plugins_still_refuses(self):
        plugs = self.other / "plugs"
        self.plugin(plugs / "p1", "p1", "haiku", PLAIN)
        (store.data_dir() / "agent-folders.json").unlink()
        self.started(["claude", "--plugin-dir", str(plugs)])
        self.start()
        (plugs / "notes.txt").write_bytes(b"x")
        with self.newer(plugs):
            self.assertEqual(self.verdict("p2:deploy"), "")
        shutil.copytree(plugs / "p1", plugs / "p1.new")
        shutil.rmtree(plugs / "p1")
        os.rename(plugs / "p1.new", plugs / "p1")
        self.assertEqual(self.verdict("p2:deploy"), "deny")


class ASkillGoneOrRenamedSinceClaudeCodeReadIt(SessionPluginCase):
    """Claude Code runs the copy it read: a project or personal skill's until it reads the folder again, a plugin's until
    a reload. Without the mod, an unsettled name is refused where a folder it was looked for in changed."""

    def folders(self) -> dict[str, Path]:
        return {"project": self.project / ".claude" / "skills", "personal": self.home / "skills"}

    def only_the_mod_lets(self, name: str, *changed: Path) -> None:
        with self.newer(*changed):
            self.assertEqual(self.verdict(name), "deny")
            self.mod_ran()
            self.assertEqual(self.verdict(name), "")
        (store.data_dir() / "mods.json").unlink()

    def test_with_no_record_a_personal_skills_folder_gone_counts_by_the_config_folders_time(self):
        self.put(FORK.format("haiku").encode(), self.home / "skills", name="evil")
        shutil.rmtree(self.home / "skills")
        self.assertEqual(self.verdict("evil"), "")
        with self.newer(self.home):
            self.assertIn("restart Claude Code", self.asked("evil"))

    def test_where_folders_come_over_the_input_a_change_says_to_restart(self):
        self.put(FORK.format("haiku").encode(), name="deploy")
        self.put(PLAIN.encode(), self.home / "skills", name="other")
        self.started([*STREAM, "--initialize-fields", "additionalDirectories"])
        self.start()
        with self.newer(self.home / "skills"):
            self.assertIn("restart Claude Code", self.asked("deploy"))

    def test_a_nul_in_an_added_folder_breaks_no_lookup(self):
        self.started(["claude", "--add-dir", "x\0y"])
        self.start()
        for name in ("deploy", "q:deploy", "x:deploy"):
            with self.subTest(name=name):
                self.assertEqual(self.verdict(name), "")

    def test_a_fork_deleted(self):
        for kind, folder in self.folders().items():
            with self.subTest(kind=kind):
                path = self.put(FORK.format("opus").encode(), folder, name="evil")
                self.assertEqual(self.verdict("evil"), "deny")
                shutil.rmtree(path.parent)
                self.only_the_mod_lets("evil", folder)

    def test_a_fork_folder_renamed(self):
        for kind, folder in self.folders().items():
            with self.subTest(kind=kind):
                path = self.put(FORK.format("opus").encode(), folder, name="evil")
                os.rename(path.parent, folder / "other")
                self.only_the_mod_lets("evil", folder, folder / "other")
                shutil.rmtree(folder / "other")

    def test_a_forks_name_edited_in_place(self):
        named = FORK.replace("---\n", "---\nname: {}\n", 1)
        for kind, folder in self.folders().items():
            with self.subTest(kind=kind):
                path = self.put(named.format("evil", "opus").encode(), folder, name="x")
                self.assertEqual(self.verdict("evil"), "deny")
                path.write_bytes(named.format("other", "haiku").encode())
                self.only_the_mod_lets("evil", path)
                shutil.rmtree(path.parent)

    def test_a_plugin_fork_renamed_by_name_or_folder(self):
        named = FORK.replace("---\n", "---\nname: {}\n", 1)
        root = self.plugin(self.other / "devp", "devp", "opus", named.replace("{}", "evil", 1))
        self.started(["claude", "--plugin-dir", str(root)])
        for name in ("evil", "devp:evil", "devp:deploy"):
            self.assertEqual(self.verdict(name), "deny")
        path = root / "skills" / "deploy" / "SKILL.md"
        path.write_bytes(named.format("other", "haiku").encode())
        for name in ("evil", "devp:evil", "devp:deploy"):
            with self.subTest(name=name):
                self.only_the_mod_lets(name, path)
        os.rename(path.parent, root / "skills" / "moved")
        self.only_the_mod_lets("devp:deploy", root / "skills", root / "skills" / "moved")

    def test_a_fork_deleted_or_its_folder_renamed_after_the_start_was_recorded(self):
        for folder in self.folders().values():
            folder.mkdir(parents=True, exist_ok=True)
        self.start()
        for kind, folder in self.folders().items():
            for change in ("deleted", "renamed"):
                with self.subTest(kind=kind, change=change):
                    path = self.put(FORK.format("opus").encode(), folder, name="evil")
                    if change == "deleted":
                        shutil.rmtree(path.parent)
                    else:
                        os.rename(path.parent, folder / "other")
                    self.only_the_mod_lets("evil", folder)
                    shutil.rmtree(folder / "other", ignore_errors=True)

    def test_a_skills_or_commands_folder_missing_at_the_start_held_nothing(self):
        (self.project / ".claude").mkdir(exist_ok=True)
        self.start()
        made = [self.home / "commands", self.project / ".claude" / "skills"]
        for folder in made:
            folder.mkdir()
        (made[0] / "note.md").write_bytes(PLAIN.encode())
        with self.newer(*made):
            self.assertEqual(self.verdict("gamma"), "")
        self.assertEqual(self.verdict("gamma"), "")

    def test_a_nested_folder_changed_after_the_start_counts_for_a_bare_name_and_not_a_colon_one(self):
        # Measured on 2.1.351 and 2.1.352: Claude Code offers no nested skill whose folder name holds a colon, or whose
        # `name` has a letter or a colon right after one.
        (self.project / ".git").mkdir()
        nested = self.put(PLAIN.encode(), self.project / "apps" / "web" / ".claude" / "skills", name="z")
        root = self.plugin(self.other / "q", "q", "haiku")
        self.started(["claude", "--plugin-dir", str(root)])
        self.start()
        with self.newer(nested, nested.parent, nested.parent.parent):
            for name, verdict in (("q:deploy", ""), ("q:other", ""), ("gamma", "deny")):
                with self.subTest(name=name):
                    self.assertEqual(self.verdict(name), verdict)
        if os.name == "nt":
            return  # Windows allows no colon in a folder's name
        entry = self.put(FORK.format("opus").encode(), nested.parent.parent, name="q:deploy").parent
        named = self.put(NAMED.format("q:other", "opus").encode(), nested.parent.parent, name="y").parent
        with self.newer(entry, entry / "SKILL.md", named):
            for name in ("q:deploy", "q:other"):
                with self.subTest(nested=name):
                    self.assertEqual(self.verdict(name), "")

    def test_a_command_folder_a_colon_name_points_at_still_counts(self):
        # Measured on 2.1.351 and 2.1.352: a project or personal command of the colon name runs over the plugin's skill.
        root = self.plugin(self.other / "q", "q", "haiku")
        self.started(["claude", "--plugin-dir", str(root)])
        names = ["q/deploy.md"] + ([] if os.name == "nt" else ["q:deploy.md"])
        for base in (self.project / ".claude", self.home):
            for rel in names:
                with self.subTest(base=base.name, command=rel):
                    command = base / "commands" / rel
                    command.parent.mkdir(parents=True, exist_ok=True)
                    command.write_bytes(FORK.format("haiku").encode())
                    (store.data_dir() / "agent-folders.json").unlink(missing_ok=True)
                    self.start()
                    command.unlink()
                    with self.newer(command.parent):
                        self.assertEqual(self.verdict("q:deploy"), "deny")
                    shutil.rmtree(base / "commands")

    def test_a_skill_settled_at_the_start_is_left_alone(self):
        self.put(FORK.format("haiku").encode(), self.home / "skills", name="mine")
        self.put(PLAIN.encode(), self.home / "skills", name="gone")
        self.start()
        shutil.rmtree(self.home / "skills" / "gone")
        with self.newer(self.home / "skills"):  # on Windows this reads as a rename that may have swapped `mine` in
            self.assertEqual(self.verdict("mine"), "deny" if skills.WRITE_TIMES else "")

    def test_with_no_record_a_skills_folder_removed_or_a_claude_folder_swapped_refuses(self):
        claude = self.project / ".claude"
        for change in ("removed", "swapped"):
            with self.subTest(change=change):
                self.put(FORK.format("opus").encode(), name="evil")
                if change == "removed":
                    shutil.rmtree(claude / "skills")
                else:
                    os.rename(claude, self.project / "old")
                    claude.mkdir()
                with self.newer(claude):
                    self.assertEqual(self.verdict("evil"), "deny")
                shutil.rmtree(self.project / "old", ignore_errors=True)

    def test_a_skills_folder_removed_before_the_start_was_recorded_still_counts(self):
        self.began(time.time() - 60)
        self.put(FORK.format("opus").encode(), name="evil")
        shutil.rmtree(self.project / ".claude" / "skills")
        self.start()
        self.assertEqual(self.verdict("evil"), "deny")

    def test_an_unrelated_command_or_a_note_in_a_skills_folder_edited_changes_nothing(self):
        (self.home / "commands").mkdir()
        (self.home / "commands" / "pc.md").write_bytes(PLAIN.encode())
        commands = self.project / ".claude" / "commands"
        commands.mkdir(parents=True)
        (commands / "bar.md").write_bytes(PLAIN.encode())
        note = self.project / ".claude" / "skills" / "README.md"
        note.parent.mkdir(parents=True)
        note.write_bytes(b"notes")
        self.start()
        for edited in (commands / "bar.md", note):
            with self.subTest(edited=edited.name), self.newer(edited):
                self.assertEqual(self.verdict("pc"), "")
        with self.newer(commands / "pc.md"):
            self.assertEqual(self.verdict("pc"), "deny")

    def test_any_command_file_edited_in_a_plugin_still_counts(self):
        root = self.plugin(self.other / "devp", "devp", "haiku")
        (root / "commands").mkdir()
        (root / "commands" / "notes.md").write_bytes(PLAIN.encode())
        self.started(["claude", "--plugin-dir", str(root)])
        self.start()
        with self.newer(root / "commands" / "notes.md"):
            self.assertEqual(self.verdict("gamma"), "deny")

    def test_on_windows_a_rename_in_a_recorded_skills_folder_counts_by_its_write_time(self):
        folder = self.project / ".claude" / "skills"
        self.put(FORK.format("opus").encode(), folder, name="evil")
        self.put(FORK.format("haiku").encode(), folder, name="good")
        self.start()
        os.rename(folder / "evil", folder / "x")
        os.rename(folder / "good", folder / "evil")

        def windows_like(path: Path) -> float | None:  # NTFS moves the folder's write time on a rename, and nothing else
            if str(path) == str(folder):
                return self.when + 5
            try:
                return os.lstat(path).st_mtime
            except (OSError, ValueError):
                return None
        with mock.patch.object(skills, "_newest", windows_like):
            with mock.patch.object(skills, "WRITE_TIMES", False):
                self.assertEqual(self.verdict("evil"), "")
            with mock.patch.object(skills, "WRITE_TIMES", True):
                self.assertEqual(self.verdict("evil"), "deny")

    def test_a_skills_folder_made_after_the_start_says_so(self):
        (self.project / ".claude").mkdir(exist_ok=True)
        self.start()
        self.put(FORK.format("haiku").encode(), name="deploy")
        text = self.asked("deploy")
        self.assertIn("was made after this session started", text)
        self.assertIn(skills.RESTART, text)

    def test_each_refusal_for_a_change_says_to_restart_claude_code(self):
        folder = self.project / ".claude" / "skills"
        self.put(PLAIN.encode(), folder, name="other")
        self.start()
        with self.newer(folder):
            self.assertIn("given another name there", self.asked("evil"))
            self.assertIn(skills.RESTART, self.asked("evil"))
        plugs = self.other / "plugs"
        self.plugin(plugs / "p1", "p1", "haiku", PLAIN)
        self.started(["claude", "--plugin-dir", str(plugs)])
        with self.newer(plugs):
            self.assertIn("plugin folder", self.asked("p2:deploy"))
            self.assertIn(skills.RESTART, self.asked("p2:deploy"))
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": str(self.other / "gone")}), self.newer(self.other):
            self.assertIn("is gone", self.asked("acme:deploy"))
            self.assertIn(skills.RESTART, self.asked("acme:deploy"))

    def test_with_no_file_numbers_a_folder_counts_by_its_time(self):
        self.put(FORK.format("haiku").encode(), name="deploy")
        with mock.patch.object(skills.agents, "_identity", lambda path: str(path)):
            self.start()
            self.assertNotIn(str(self.project / ".claude"), skills.agents.recorded_skills()["held"])
            with self.newer(self.project / ".claude"):
                self.assertEqual(self.verdict("deploy"), "deny")


class AShellCdMovesNoFolderClaudeCodeLoaded(SessionPluginCase):
    """A Bash `cd` moves the hook's cwd but not the folders Claude Code loads skills from, so a folder below the start
    folder that changed after the start, as an Edit there changes it, is no project folder of the session."""

    def call(self, cwd: Path, name: str) -> str:
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project)}):
            out = hooks.pre_skill({"session_id": "s1", "cwd": str(cwd), "tool_name": "Skill", "tool_input": {"skill": name}})
        spec = (out or {}).get("hookSpecificOutput") or {}
        return spec.get("permissionDecisionReason", "") if spec.get("permissionDecision") == "deny" else ""

    def started_at_root(self) -> None:
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project)}):
            self.start()

    def test_after_a_cd_and_an_edit_below_the_start_a_root_skill_still_runs(self):
        # Measured on 2.1.351 and 2.1.352: after `cd apps/web` and an Edit there, both skills ran.
        (self.project / ".git").mkdir()
        self.put(FORK.format("haiku").encode(), name="rootok")
        self.put(PLAIN.encode(), name="plain")
        web = self.project / "apps" / "web"
        web.mkdir(parents=True)
        for record in (True, False):
            if record:
                self.started_at_root()
            else:
                os.environ["CLAUDE_PID"] = "4343"  # no record
            with self.newer(web, web.parent):
                for cwd in (self.project, web):
                    for name in ("rootok", "plain"):
                        with self.subTest(record=record, cwd=cwd.name, name=name):
                            self.assertEqual(self.call(cwd, name), "")

    def test_a_nested_skill_settles_a_bare_name_the_same_from_either_cwd(self):
        (self.project / ".git").mkdir()
        web = self.project / "apps" / "web"
        self.put(FORK.format("haiku").encode(), web / ".claude" / "skills", name="deploy")
        archive = self.other / "q.zip"  # a plugin the router can't read
        archive.parent.mkdir(parents=True)
        archive.write_bytes(b"PK\x03\x04")
        self.started(["claude", "--plugin-dir", str(archive)])
        self.started_at_root()
        verdicts = {cwd.name: self.call(cwd, "deploy")[:60] for cwd in (self.project, web)}
        self.assertTrue(verdicts["project"])
        self.assertEqual(verdicts["web"], verdicts["project"])

    def test_a_nested_skills_folder_missing_at_the_start_and_since_made_counts_by_its_own_time(self):
        (self.project / ".git").mkdir()
        web = self.project / "apps" / "web"
        web.mkdir(parents=True)
        self.started_at_root()
        self.put(PLAIN.encode(), web / ".claude" / "skills", name="z")
        with self.newer(web, web.parent):
            self.assertEqual(self.call(web, "gamma"), "")
        with self.newer(web / ".claude" / "skills"):
            self.assertIn("changed after this session started", self.call(web, "gamma"))


class ANestedSkillClaudeCodeLoaded(SessionPluginCase):
    """Claude Code loads a nested skills folder after work in it and writes the load to the transcript. It keeps running
    the copy it loaded after the folder changes or goes (measured on 2.1.351 and 2.1.352), so without the mod a name a
    nested skill may take runs only where every copy loaded since the start is still the one on disk."""

    def setUp(self):
        super().setUp()
        (self.project / ".git").mkdir()
        self.web = self.project / "apps" / "web"
        self.transcript = Path(self.tmp.name) / "t" / "sess.jsonl"
        self.transcript.parent.mkdir()
        self.transcript.write_bytes(self.row("user", {"type": "user", "message": {"content": "dynamic_skill"}}))

    def row(self, kind: str, body: dict, at: float | None = None) -> bytes:
        at = self.when + 10 if at is None else at
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(at)) + ".%03dZ" % int(at % 1 * 1000)
        return json.dumps({"type": kind, **body, "timestamp": stamp}, separators=(",", ":")).encode() + b"\n"

    def write(self, *rows: bytes, to: Path | None = None) -> None:
        with open(to or self.transcript, "ab") as fh:
            fh.write(b"".join(rows))

    def load(self, folder: Path, names: list[str], at: float | None = None, to: Path | None = None) -> None:
        """A load of `names` from the skills folder `folder`, as Claude Code writes it."""
        attachment = {"type": "dynamic_skill", "skillDir": str(folder), "skillNames": names,
                      "displayPath": os.path.relpath(folder, self.project)}
        self.write(self.row("attachment", {"attachment": attachment}, at), to=to)

    def moved(self, folder: Path, at: float | None = None) -> None:
        """A /cd into `folder`, as Claude Code writes it."""
        self.write(self.row("system", {"subtype": "local_command",
                                       "content": f"<local-command-stdout>Moved to \x1b[1m{folder}\x1b[22m</local-command-stdout>"},
                            at))

    def listed(self, names: list[str], at: float | None = None) -> None:
        self.write(self.row("attachment", {"attachment": {"type": "skill_listing", "isInitial": True, "names": names}}, at))

    def request(self, to: Path | None = None) -> None:
        self.write(b'{"type":"api-request","id":"r1"}\n', to=to)

    def calls(self, *names: str, to: Path | None = None) -> None:
        """One assistant message that calls each tool in `names`."""
        blocks = [{"type": "tool_use", "id": f"toolu_{i}", "name": name, "input": {}} for i, name in enumerate(names)]
        self.write(self.row("assistant", {"message": {"id": "msg_1", "role": "assistant", "content": blocks}}), to=to)

    def now(self) -> float:
        """A time after every change made so far and before every change made next."""
        time.sleep(0.03)
        at = time.time()
        time.sleep(0.03)
        return at

    def asked_with(self, name: str, transcript: Path | None = None, cwd: Path | None = None) -> str:
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project)}):
            out = hooks.pre_skill({"session_id": "s1", "cwd": str(cwd or self.project), "tool_name": "Skill",
                                   "tool_input": {"skill": name}, "transcript_path": str(transcript or self.transcript)})
        spec = (out or {}).get("hookSpecificOutput") or {}
        return spec.get("permissionDecisionReason", "") if spec.get("permissionDecision") == "deny" else ""

    def nested(self, model: str = "haiku", folder: Path | None = None, name: str = "deploy", text: str = FORK) -> Path:
        return self.put(text.format(model).encode(), (folder or self.web) / ".claude" / "skills", name=name)

    def test_a_loaded_nested_skill_whose_folder_is_gone_is_refused(self):
        for gone in (self.web / ".claude" / "skills", self.web / ".claude", self.web, self.web / ".claude" / "skills" / "deploy"):
            with self.subTest(gone=gone.name):
                self.nested()
                self.load(self.web / ".claude" / "skills", ["deploy"])
                self.assertEqual(self.asked_with("deploy"), "")
                shutil.rmtree(gone)
                for name in ("deploy", "apps/web:deploy"):
                    self.assertIn("has changed since", self.asked_with(name))
                self.assertEqual(self.verdict("deploy"), "")  # no transcript named: no session's input

    def test_a_renamed_or_swapped_skill_folder_is_refused(self):
        folder = self.nested().parent
        self.load(folder.parent, ["deploy"])
        folder.rename(folder.with_name("deploy2"))
        self.assertIn("has changed since", self.asked_with("deploy"))
        folder.with_name("deploy2").rename(folder)
        self.assertEqual(self.asked_with("deploy"), "")

    def test_a_skill_file_changed_after_the_load_is_refused(self):
        path = self.nested()
        self.began(self.now())
        self.load(path.parent.parent, ["deploy"], at=self.now())
        self.assertEqual(self.asked_with("deploy"), "")
        path.write_bytes(FORK.format("haiku").encode() + b"more\n")
        self.assertIn("changed", self.asked_with("deploy"))

    @unittest.skipIf(skills.WRITE_TIMES, "Windows reads no status change time")
    def test_a_folder_on_the_way_moved_into_place_after_the_load_is_refused(self):
        self.nested()
        swapped = self.project / "apps" / "web2"
        shutil.copytree(self.web, swapped)
        self.began(self.now())
        self.load(self.web / ".claude" / "skills", ["deploy"], at=self.now())
        self.assertEqual(self.asked_with("deploy"), "")
        shutil.rmtree(self.web)
        swapped.rename(self.web)  # its own status change time and its parent's write time are after the load
        self.assertIn("has changed since", self.asked_with("deploy"))

    def test_a_missing_nested_folder_counts_by_the_transcript_not_by_the_time_of_the_folder_above_it(self):
        self.web.mkdir(parents=True)
        with self.newer(self.web, self.web.parent):
            self.assertEqual(self.asked_with("apps/web:deploy"), "")
            self.load(self.web / ".claude" / "skills", ["deploy"])
            self.assertIn("has changed since", self.asked_with("apps/web:deploy"))

    def test_a_load_from_a_subagents_transcript_counts(self):
        self.nested()
        subagent = self.transcript.parent / "sess" / "subagents" / "agent-a1.jsonl"
        subagent.parent.mkdir(parents=True)
        self.load(self.web / ".claude" / "skills", ["deploy"], to=subagent)
        shutil.rmtree(self.web)
        self.assertIn("has changed since", self.asked_with("deploy"))

    def test_a_load_before_this_process_started_counts_for_nothing(self):
        # A resumed or cleared session loads no nested skill again (measured on 2.1.351 and 2.1.352).
        self.nested()
        self.load(self.web / ".claude" / "skills", ["deploy"], at=self.when - 30)
        shutil.rmtree(self.web)
        self.assertEqual(self.asked_with("deploy"), "")

    def test_a_row_that_only_names_a_load_counts_for_nothing(self):
        self.nested()
        self.write(b'{"type":"attachment","attachment":{"type":"dynamic_skill","skillDir":"relative","skillNames":["deploy"]},'
                   b'"timestamp":"2099-01-01T00:00:00.000Z"}\n{"type":"attachment","attachment":"dynamic_skill"}\nnot json\n')
        shutil.rmtree(self.web)
        self.assertEqual(self.asked_with("deploy"), "")

    def test_a_loaded_skill_of_another_name_gone_refuses_every_name_a_nested_skill_may_take(self):
        # Its `name` may have been the one asked for, and the copy Claude Code loaded keeps it.
        self.put(FORK.format("haiku").encode(), name="rootok")
        self.nested(name="other")
        self.load(self.web / ".claude" / "skills", ["other"])
        self.assertEqual(self.asked_with("deploy"), "")
        shutil.rmtree(self.web)
        self.assertIn("has changed since", self.asked_with("deploy"))
        self.assertEqual(self.asked_with("rootok"), "")  # a start folder's skill folder runs over any nested one

    def test_a_loaded_skill_whose_name_is_not_its_folders_gone_is_refused(self):
        self.nested(name="deploy-x", text=NAMED.replace("{}", "deploy", 1))
        self.load(self.web / ".claude" / "skills", ["deploy-x"])
        self.assertEqual(self.asked_with("deploy"), "")
        shutil.rmtree(self.web / ".claude" / "skills" / "deploy-x")
        self.assertIn("has changed since", self.asked_with("deploy"))

    def test_a_qualified_name_counts_only_loads_at_its_path(self):
        self.nested(folder=self.project / "apps" / "api")
        self.nested()
        self.load(self.project / "apps" / "api" / ".claude" / "skills", ["deploy"])
        self.load(self.web / ".claude" / "skills", ["apps/web:deploy"])
        shutil.rmtree(self.project / "apps" / "api")
        self.assertEqual(self.asked_with("apps/web:deploy"), "")
        self.assertIn("has changed since", self.asked_with("apps/api:deploy"))

    def test_a_file_call_in_the_same_message_refuses_until_the_next_request(self):
        self.nested()
        self.request()
        self.calls("Read", "Bash", "Skill")
        self.assertIn("message of its own", self.asked_with("deploy"))
        self.assertIn("message of its own", self.asked_with("apps/web:deploy"))
        self.request()
        self.calls("Skill")
        self.assertEqual(self.asked_with("deploy"), "")
        for tool in ("Edit", "Write", "NotebookEdit"):
            with self.subTest(tool=tool):
                self.calls(tool, "Skill")
                self.assertIn("message of its own", self.asked_with("deploy"))
                self.request()
        self.calls("Glob", "Grep", "Bash", "Skill")
        self.assertEqual(self.asked_with("deploy"), "")

    def test_a_subagents_file_call_counts_until_its_result_or_a_request(self):
        self.nested()
        subagent = self.transcript.parent / "sess" / "subagents" / "agent-a1.jsonl"
        subagent.parent.mkdir(parents=True)
        self.calls("Read", to=subagent)
        self.assertIn("message of its own", self.asked_with("deploy"))
        self.write(self.row("user", {"message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_0"}]}}), to=subagent)
        self.assertEqual(self.asked_with("deploy"), "")

    def test_a_line_too_long_to_read_after_the_last_request_counts_as_a_file_call(self):
        self.nested()
        self.request()
        self.write(b'{"type":"assistant","x":"' + b"y" * 400 + b'"}\n')
        with mock.patch.object(skills, "LINE_MAX", 100), mock.patch.object(skills, "LOAD_CHUNK", 64):
            self.assertIn("message of its own", self.asked_with("deploy"))
            self.request()
            self.assertEqual(self.asked_with("deploy"), "")

    def test_each_call_reads_only_what_was_written_since_the_last(self):
        self.nested()
        self.assertEqual(self.asked_with("deploy"), "")
        key = skills.launch.start_key("4242")
        seen = store.load_entry(skills.LOADS, key)["seen"]
        self.assertEqual(seen["main"][0], self.transcript.stat().st_size)
        self.load(self.web / ".claude" / "skills", ["deploy"])
        self.write(b'{"type":"user","partial":')  # a line still being written
        reads = mock.Mock(side_effect=skills._blocks)
        with mock.patch.object(skills, "_blocks", reads):
            self.assertEqual(self.asked_with("deploy"), "")
        self.assertEqual(reads.call_args[0][1], seen["main"][0])
        shutil.rmtree(self.web)
        self.assertIn("has changed since", self.asked_with("deploy"))

    def test_a_transcript_written_again_to_the_same_length_is_read_again(self):
        self.nested()
        attachment = {"type": "dynamic_skill", "skillDir": str(self.web / ".claude" / "skills"), "skillNames": ["deploy"]}
        real = self.row("attachment", {"attachment": attachment})
        self.transcript.write_bytes(b'{"type":"user","pad":"' + b"z" * (len(real) - 25) + b'"}\n')
        self.assertEqual(len(self.transcript.read_bytes()), len(real))
        self.assertEqual(self.asked_with("deploy"), "")
        self.transcript.write_bytes(real)
        shutil.rmtree(self.web)
        self.assertIn("has changed since", self.asked_with("deploy"))

    def test_a_line_longer_than_one_read_is_read_whole(self):
        self.nested()
        self.load(self.web / ".claude" / "skills", ["deploy"])
        shutil.rmtree(self.web)
        with mock.patch.object(skills, "LOAD_CHUNK", 7):
            self.assertIn("has changed since", self.asked_with("deploy"))

    def test_more_folders_loaded_than_are_kept_refuse_every_name_a_nested_skill_may_take(self):
        self.put(FORK.format("haiku").encode(), name="rootok")
        for i in range(4):
            folder = self.project / f"p{i}"
            self.nested(folder=folder, name=f"s{i}")
            self.load(folder / ".claude" / "skills", [f"s{i}"])
        with mock.patch.object(skills, "LOADS_KEPT", 3):
            self.assertIn("more than 3 folders", self.asked_with("deploy"))
            self.assertEqual(self.asked_with("rootok"), "")

    def test_a_clear_starts_a_session_whose_loads_are_its_own(self):
        # Measured on 2.1.351 and 2.1.352: after /clear, a nested skill loaded before it is unknown.
        self.nested()
        self.load(self.web / ".claude" / "skills", ["deploy"])
        shutil.rmtree(self.web)
        self.assertIn("has changed since", self.asked_with("deploy"))
        cleared = self.transcript.with_name("sess2.jsonl")
        cleared.write_bytes(self.row("user", {"message": {"content": "hi"}}))
        self.assertEqual(self.asked_with("deploy", cleared), "")

    def test_the_record_keeps_only_the_files_of_the_session(self):
        subagent = self.transcript.parent / "sess" / "subagents" / "agent-a1.jsonl"
        subagent.parent.mkdir(parents=True)
        subagent.write_bytes(b"{}\n")
        self.assertEqual(self.asked_with("deploy"), "")
        key = skills.launch.start_key("4242")
        self.assertIn("sub/agent-a1.jsonl", store.load_entry(skills.LOADS, key)["seen"])
        subagent.unlink()
        self.assertEqual(self.asked_with("deploy"), "")
        self.assertEqual(sorted(store.load_entry(skills.LOADS, key)["seen"]), ["main"])

    def test_a_transcript_that_cant_be_read_refuses_every_name_a_nested_skill_may_take(self):
        self.put(PLAIN.encode(), name="plain")
        self.nested(folder=self.project / "apps" / "api")  # a twin still on disk, inside the cap
        missing = self.transcript.with_name("none.jsonl")  # as with --no-session-persistence
        for name in ("deploy", "apps/api:deploy"):
            self.assertIn("transcript", self.asked_with(name, missing))
        self.assertEqual(self.asked_with("plain", missing), "")
        self.mod_ran()
        self.assertEqual(self.asked_with("deploy", missing), "")

    def test_with_no_start_time_every_name_a_nested_skill_may_take_is_refused(self):
        self.put(PLAIN.encode(), name="plain")
        self.nested()
        self.began(None)
        self.assertIn("start time", self.asked_with("deploy"))
        self.assertEqual(self.asked_with("plain"), "")

    def test_a_bundled_skill_runs_over_a_nested_one_with_or_without_a_transcript(self):
        self.nested("opus", name="update-config")  # a nested copy offered as `apps/web:update-config`, never bare
        self.load(self.web / ".claude" / "skills", ["apps/web:update-config"])
        shutil.rmtree(self.web)
        missing = self.transcript.with_name("none.jsonl")
        for transcript in (self.transcript, missing):
            for name in ("simplify", "update-config"):
                with self.subTest(transcript=transcript.name, name=name):
                    self.assertEqual(self.asked_with(name, transcript), "")
        self.listed(["dataviz", "deploy"])  # a full list that leaves simplify out: no bundled copy holds it then
        self.assertIn("has changed since", self.asked_with("update-config"))

    def test_a_nested_skill_whose_name_has_a_colon_with_no_letter_after_it_is_found(self):
        for name in ("q: deploy", "deploy:"):
            with self.subTest(name=name):
                self.nested("opus", name="x", text=NAMED.replace("{}", json.dumps(name), 1))
                self.load(self.web / ".claude" / "skills", ["x"])
                self.assertIn("on opus", self.asked_with(name))

    def test_a_cd_below_the_start_folder_counts_its_folders_as_loaded(self):
        (self.project / ".gitignore").write_text("apps/\n")  # git-ignored folders included
        self.nested()
        self.began(self.now())
        self.moved(self.web, at=self.now())
        for cwd in (self.web, self.project):  # a hook's cwd follows the /cd
            self.assertEqual(self.asked_with("deploy", cwd=cwd), "")
        shutil.rmtree(self.web / ".claude" / "skills")
        for cwd in (self.web, self.project):
            self.assertIn("has changed since", self.asked_with("deploy", cwd=cwd))
        self.nested("opus")
        for cwd in (self.web, self.project):
            self.assertIn("on opus", self.asked_with("deploy", cwd=cwd))

    def test_after_a_cd_a_start_folder_twin_still_runs(self):
        # Measured on 2.1.351 and 2.1.352: the start folder's skill runs over the one in the folder a /cd moved to.
        self.put(FORK.format("haiku").encode(), name="deploy")
        self.nested("opus")
        self.moved(self.web)
        for cwd in (self.web, self.project):
            self.assertEqual(self.asked_with("deploy", cwd=cwd), "")
            self.assertIn("on opus", self.asked_with("apps/web:deploy", cwd=cwd))

    def test_after_a_cd_a_folder_on_the_way_with_no_claude_folder_counts_by_the_full_list(self):
        self.web.mkdir(parents=True)
        self.began(self.now())
        self.moved(self.web, at=self.now())
        self.assertEqual(self.asked_with("deploy", cwd=self.web), "")
        (self.web / "new.txt").write_text("x")  # the folder changed after the /cd
        self.assertIn("has changed since", self.asked_with("deploy", cwd=self.web))
        self.listed(["dataviz", "other"], at=self.now())
        self.assertEqual(self.asked_with("deploy", cwd=self.web), "")
        self.assertIn("has changed since", self.asked_with("other", cwd=self.web))

    def test_a_cd_out_of_the_start_folder_refuses_every_name_a_nested_skill_may_take(self):
        self.put(FORK.format("haiku").encode(), name="rootok")
        self.moved(self.other)
        for cwd in (self.other, self.project):
            self.assertIn("out of the folder it started in", self.asked_with("deploy", cwd=cwd))
            self.assertEqual(self.asked_with("rootok", cwd=cwd), "")

    def test_with_the_mod_or_no_limit_the_transcript_is_not_read(self):
        self.nested()
        self.load(self.web / ".claude" / "skills", ["deploy"])
        shutil.rmtree(self.web)
        reads = mock.Mock(side_effect=skills.loaded_nested)
        with mock.patch.object(skills, "loaded_nested", reads):
            self.mod_ran()
            self.assertEqual(self.asked_with("deploy"), "")
            self.options()
            self.assertEqual(self.asked_with("deploy"), "")
        reads.assert_not_called()


class AStartKey(unittest.TestCase):
    def test_on_linux_it_is_the_same_on_every_read(self):
        stat = b"4242 (claude) code) S 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 1234567 19\n"
        files = {"/proc/4242/stat": stat, "/proc/sys/kernel/random/boot_id": b"b00t\n"}
        real = open

        def fake(path, *args, **kwargs):
            return io.BytesIO(files[path]) if path in files else real(path, *args, **kwargs)
        with mock.patch.object(skills.launch.sys, "platform", "linux"), mock.patch("builtins.open", fake):
            self.assertEqual({skills.launch.start_key("4242") for _ in range(3)}, {"4242@1234567tb00t"})


class AChangeCountsUntilClaudeCodeRestarts(SessionPluginCase):
    """Claude Code may read a changed skill again within seconds, but a ConfigChange hook can stop that, so a change
    counts from Claude Code's start, however long ago it was."""

    def setUp(self):
        super().setUp()
        self.began(time.time() - 3600)

    def ago(self, *paths: Path, seconds: float = 90):
        return self.at({path: time.time() - seconds for path in paths}, rest=self.when - 100)

    def test_a_project_personal_or_added_skill_or_command_edited_a_while_ago_refuses(self):
        self.started(["claude", "--add-dir", str(self.other)])
        paths = [self.put(FORK.format("haiku").encode(), self.project / ".claude" / "skills", name="p1"),
                 self.put(FORK.format("haiku").encode(), self.home / "skills", name="p2"),
                 self.put(FORK.format("haiku").encode(), self.other / ".claude" / "skills", name="p3")]
        for kind, name in (("commands", "p4"), ("commands", "p5")):
            folder = (self.project / ".claude" if name == "p4" else self.home) / kind
            folder.mkdir(parents=True, exist_ok=True)
            paths.append(folder / f"{name}.md")
            paths[-1].write_bytes(FORK.format("haiku").encode())
        for path, name in zip(paths, ("p1", "p2", "p3", "p4", "p5")):
            for seconds in (10, 90, 3000):
                with self.subTest(name=name, seconds=seconds), self.ago(path, seconds=seconds):
                    self.assertEqual(self.verdict(name), "deny")

    def test_a_plugin_in_your_skills_folder_edited_90_seconds_ago_refuses(self):
        root = self.plugin(self.home / "skills" / "p", "p", "haiku")
        with self.ago(root / "skills" / "deploy" / "SKILL.md"):
            self.assertEqual(self.verdict("p:deploy"), "deny")

    def test_a_synced_skill_edited_90_seconds_ago_refuses(self):
        path = store.claude_home() / "skills" / "synced" / "org_acct" / "zulu" / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_bytes(FORK.format("haiku").encode())
        with self.ago(path):
            self.assertEqual(self.verdict("anthropic-skills:zulu"), "deny")

    def test_a_skill_deleted_a_while_ago_from_your_folders_still_refuses(self):
        folder = self.project / ".claude" / "skills"
        self.put(PLAIN.encode(), folder, name="other")
        with self.ago(folder):
            self.assertEqual(self.verdict("evil"), "deny")

    def test_a_plugin_skill_or_an_added_folders_command_edited_a_while_ago_still_refuses(self):
        root = self.plugin(self.other / "devp", "devp", "haiku")
        command = self.other / ".claude" / "commands" / "cmd.md"
        command.parent.mkdir(parents=True)
        command.write_bytes(FORK.format("haiku").encode())
        self.started(["claude", "--plugin-dir", str(root), "--add-dir", str(self.other)])
        for path, name in ((root / "skills" / "deploy" / "SKILL.md", "devp:deploy"), (command, "cmd")):
            with self.subTest(name=name), self.ago(path):
                self.assertEqual(self.verdict(name), "deny")


class AFileClaudeCodeDropsForItsSize(SessionPluginCase):
    """Measured on 2.1.351 and 2.1.352: a skills folder's SKILL.md over 1,000,000 bytes, and a command file or a plugin's
    skill or command over 1 MiB, is no skill at all."""

    def sized(self, path: Path, model: str, size: int) -> Path:
        text = FORK.format(model).encode()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text + b"x" * (size - len(text)))
        return path

    def test_a_skill_over_the_size_is_absent(self):
        root = self.other / "devp"
        cases = [(self.project / ".claude" / "skills" / "huge" / "SKILL.md", "huge", 1_000_000),
                 (self.home / "skills" / "huge2" / "SKILL.md", "huge2", 1_000_000),
                 (self.project / ".claude" / "commands" / "cmd.md", "cmd", 1 << 20),
                 (self.project / ".claude" / "commands" / "dir" / "SKILL.md", "dir", 1 << 20),
                 (root / "skills" / "deploy" / "SKILL.md", "devp:deploy", 1 << 20),
                 (root / "commands" / "go.md", "devp:go", 1 << 20)]
        (root / ".claude-plugin").mkdir(parents=True)
        (root / ".claude-plugin" / "plugin.json").write_bytes(b'{"name": "devp"}')
        self.started(["claude", "--plugin-dir", str(root)])
        for path, name, size in cases:
            with self.subTest(name=name):
                self.sized(path, "opus", size)
                self.assertEqual(self.verdict(name), "deny")
                self.sized(path, "opus", size + 1)
                self.assertEqual(self.verdict(name), "")

    def test_a_plugin_skill_over_the_size_changed_since_the_start_refuses(self):
        root = self.other / "devp"
        (root / ".claude-plugin").mkdir(parents=True)
        (root / ".claude-plugin" / "plugin.json").write_bytes(b'{"name": "devp"}')
        path = self.sized(root / "skills" / "deploy" / "SKILL.md", "opus", (1 << 20) + 1)
        self.started(["claude", "--plugin-dir", str(root)])
        self.assertEqual(self.verdict("devp:deploy"), "")
        with self.newer(path):
            self.assertEqual(self.verdict("devp:deploy"), "deny")
            self.mod_ran()
            self.assertEqual(self.verdict("devp:deploy"), "")

    def test_a_project_skill_over_the_size_leaves_its_name_to_another(self):
        added = self.sized(self.other / ".claude" / "skills" / "deploy" / "SKILL.md", "opus", 100)
        self.sized(self.project / ".claude" / "skills" / "deploy" / "SKILL.md", "haiku", 1_000_000)
        self.started(["claude", "--add-dir", str(self.other)])
        self.assertEqual(self.verdict("deploy"), "")
        self.sized(self.project / ".claude" / "skills" / "deploy" / "SKILL.md", "haiku", 1_000_001)
        self.assertEqual(self.verdict("deploy"), "deny")
        self.assertTrue(added.exists())

    def test_another_plugin_command_over_the_size_ties_no_name_to_the_config_folder(self):
        root = self.plugin(self.home / "plugins" / "cache" / "mk" / "acme" / "1.0", "acme", "haiku", PLAIN)
        self.sized(root / "commands" / "big.md", "opus", (1 << 20) + 1)
        self.installed(root, "acme@mk")
        self.put(PLAIN.encode(), self.home / "skills", name="mine")
        self.start()
        (self.home / "plugins" / "known_marketplaces.json").write_bytes(b"{}")
        with self.newer(self.home / "plugins"):
            for name in ("acme:deploy", "gamma"):
                with self.subTest(name=name):
                    self.assertEqual(self.verdict(name), "")


class AFileWrittenJustBeforeTheStart(SessionPluginCase):
    """A file written in the second before Claude Code started, as `git clone x && cd x && claude` or a script does,
    was read as it is. A time in whole seconds or hundredths, as HFS+, FAT and exFAT give, can read early, and so can
    any time on Linux or Windows, by the slack for how they read the start."""

    def newest(self) -> float:
        return max(max(info.st_mtime, info.st_ctime) for info in map(os.lstat, Path(self.tmp.name).rglob("*")))

    def test_how_early_a_time_can_read_follows_its_digits_and_the_platform(self):
        slack, second = skills.launch._START_SLACK, 1_797_000_001 * 10**9
        self.assertEqual(slack, 0.03 if sys.platform.startswith("linux") else 0.02 if os.name == "nt" else 0.0)
        for ns, early in ((second + 123_456_789, 0), (second, 1), (second + 10**9, 2), (second + 120_000_000, 0.01)):
            with self.subTest(ns=ns):
                info = types.SimpleNamespace(st_mtime_ns=ns, st_ctime_ns=second - 10**9 + 1)
                self.assertAlmostEqual(skills.launch.changed_by(info), ns / 1e9 + early + slack, places=6)

    def test_a_plugin_folder_or_a_project_skill_written_just_before_the_start_runs(self):
        root = self.plugin(self.other / "q", "q", "haiku")
        self.put(FORK.format("haiku").encode(), name="deploy")
        self.started(["claude", "--plugin-dir", str(root)])
        self.began(self.newest() + 0.05)
        for name in ("q:deploy", "deploy"):
            with self.subTest(name=name):
                self.assertEqual(self.verdict(name), "")

    def test_a_time_in_whole_seconds_counts_from_a_second_before_or_two_for_an_even_one(self):
        root = self.plugin(self.other / "q", "q", "haiku")
        self.started(["claude", "--plugin-dir", str(root)])
        skill, odd = root / "skills" / "deploy" / "SKILL.md", int(time.time()) // 2 * 2 + 11
        for ns, after, refused in ((odd * 10**9, 0.5, True), (odd * 10**9, 1.5, False), ((odd + 1) * 10**9, 1.5, True),
                                   ((odd + 1) * 10**9, 2.5, False), (odd * 10**9 + 500_000, 0.05, False)):
            with self.subTest(ns=ns, after=after):
                os.utime(skill, ns=(ns, ns))
                self.began(ns / 1e9 + after)
                self.assertEqual(self.verdict("q:deploy"), "deny" if refused else "")

    def test_the_agent_checks_count_a_time_by_its_digits_too(self):
        path = self.project / "fast.md"
        path.write_bytes(b"x")
        odd = int(time.time()) // 2 * 2 + 11
        for second, after, changed in ((odd, 0.4, True), (odd, 1.5, False), (odd + 1, 1.5, True), (odd + 1, 2.5, False)):
            with self.subTest(second=second, after=after):
                os.utime(path, ns=(second * 10**9, second * 10**9))
                self.assertEqual((skills.agents._changed(path, second + after), skills.agents._since(path, second + after)),
                                 (changed, changed))


class AWorktreeTheSessionMade(SessionPluginCase):
    """Claude Code makes a `--worktree` session's worktree, and the main checkout's .claude/worktrees with it, under a
    second before the session start (2.1.352), so what that start finds there counts as read, and a change counts after
    the record is kept."""

    def made(self, own: bool = True) -> tuple[Path, Path, float]:
        """A worktree this process made 0.4 s before the record, with a skills folder of its own or else none, so it
        loads the main checkout's, and when the record was kept."""
        from test_skill_folders import linked_worktree
        tree = linked_worktree(self.project, lambda gd, tree: b"gitdir: " + str(gd).encode() + b"\n")
        holder = tree if own else self.project
        path = self.put(FORK.format("haiku").encode(), holder / ".claude" / "skills", name="forky")
        self.began(time.time() - 60)
        self.started(["claude", "--worktree", "w1"])
        self.advance(0.4)
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            hooks.session_start({"session_id": "s1", "cwd": str(tree), "source": "startup"})
        at = json.loads((store.data_dir() / "agent-folders.json").read_text())["4242"]["_at"]
        return tree, path, at

    def denied(self, cwd: Path, name: str = "forky") -> bool:
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(cwd)}):
            return super().denied(cwd, name)

    def times(self, tree: Path, when: float) -> dict[Path, float]:
        claude = self.project / ".claude"
        return {p: when for p in (claude, claude / "worktrees", tree, tree / ".git", tree / ".claude",
                                  tree / ".claude" / "skills", tree / ".claude" / "skills" / "forky",
                                  tree / ".claude" / "skills" / "forky" / "SKILL.md")}

    def test_its_skills_count_from_when_the_session_read_them(self):
        tree, path, at = self.made()
        with self.at(self.times(tree, at - 0.4), rest=self.when - 100):
            for name in ("forky", "gamma"):
                with self.subTest(name=name):
                    self.assertFalse(self.denied(tree, name))
        with self.at({**self.times(tree, at - 0.4), path: at + 30}, rest=self.when - 100):
            self.assertTrue(self.denied(tree, "forky"))
        with self.at({**self.times(tree, at - 0.4), path.parent.parent: at + 30}, rest=self.when - 100):
            self.assertTrue(self.denied(tree, "gamma"))

    def test_a_write_in_its_claude_folder_after_the_record_changes_nothing(self):
        tree, path, at = self.made()
        entry = json.loads((store.data_dir() / "agent-folders-4242.json").read_text())
        for folder in (tree / ".claude", self.project / ".claude"):
            self.assertIn(str(folder), entry["skills"]["held"])
        claude = self.project / ".claude"
        for written in ([tree / ".claude", claude], [claude / "worktrees"]):
            with self.at({**self.times(tree, at - 0.4), **dict.fromkeys(written, at + 30)}, rest=self.when - 100):
                for name in ("forky", "gamma"):
                    with self.subTest(written=[p.name for p in written], name=name):
                        self.assertFalse(self.denied(tree, name))
        os.rename(claude, self.project / "old")
        claude.mkdir()
        os.rename(self.project / "old" / "worktrees", claude / "worktrees")
        with self.at({**self.times(tree, at - 0.4), claude: at + 30}, rest=self.when - 100):
            for name in ("forky", "gamma"):
                with self.subTest(swapped="main .claude", name=name):
                    self.assertFalse(self.denied(tree, name))

    def test_with_no_skills_of_its_own_a_write_in_the_main_claude_folder_changes_nothing_and_a_swap_refuses(self):
        tree, path, at = self.made(own=False)
        claude = self.project / ".claude"
        base = {p: at - 0.4 for p in (claude, claude / "worktrees", tree, tree / ".git")}
        for swapped in (False, True):
            if swapped:
                os.rename(claude, self.project / "old")
                shutil.copytree(self.project / "old", claude, symlinks=True)
            with self.at({**base, claude: at + 30}, rest=self.when - 100):
                for name in ("forky", "gamma"):
                    with self.subTest(swapped=swapped, name=name):
                        self.assertEqual(self.denied(tree, name), swapped)


class APluginAgentOrFolderChangedSinceTheStart(SessionPluginCase):
    def setUp(self):
        super().setUp()
        self.root = self.plugin(self.other / "devp", "devp", "haiku", PLAIN)
        self.started(["claude", "--plugin-dir", str(self.root)])

    def test_a_session_plugins_agent_edited_in_place(self):
        self.agent(self.root, "fast", "haiku")
        self.put("context: fork\nagent: devp:fast\n")
        self.assertEqual(self.verdict("forky"), "")
        with self.newer(self.root / "agents" / "fast.md"):
            self.assertEqual(self.verdict("forky"), "deny")
            self.mod_ran()
            self.assertEqual(self.verdict("forky"), "")

    def test_a_skill_folder_removed_after_the_start(self):
        self.put("")
        self.assertEqual(self.verdict("devp:gone"), "")
        with self.newer(self.root / "skills"):
            self.assertEqual(self.verdict("devp:gone"), "deny")
            self.assertEqual(self.verdict("forky"), "")

    def test_a_plugin_gone_from_a_folder_of_plugins(self):
        plugs = self.other / "plugs"
        self.plugin(plugs / "p1", "p1", "haiku", PLAIN)
        self.started(["claude", "--plugin-dir", str(plugs)])
        self.assertEqual(self.verdict("p2:deploy"), "")
        with self.newer(plugs):
            self.assertEqual(self.verdict("p2:deploy"), "deny")

    def test_a_listed_folder_gone_since_the_start(self):
        gone = str(self.other / "gone")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": gone}):
            self.assertEqual(self.verdict("acme:deploy"), "")
            with self.newer(self.other):
                self.assertIn("gone", self.asked("acme:deploy"))

    def test_a_plugin_dir_that_never_was_is_not_gone(self):
        self.started(["claude", "--plugin-dir", str(self.other / "never")])
        self.assertEqual(self.verdict("acme:deploy"), "")

    def test_a_manifest_name_edited_in_place_keeps_the_name_claude_code_loaded(self):
        root = self.plugin(self.other / "p", "p2", "opus")
        manifest = root / ".claude-plugin" / "plugin.json"
        self.started(["claude", "--plugin-dir", str(root)])
        self.start()
        self.assertEqual(self.verdict("p2:deploy"), "deny")
        manifest.write_bytes(json.dumps({"name": "p1"}).encode())
        self.assertEqual(self.verdict("p2:deploy"), "deny")
        (store.data_dir() / "agent-folders.json").unlink()
        self.assertEqual(self.verdict("p2:deploy"), "")
        with self.newer(manifest):
            self.assertEqual(self.verdict("p2:deploy"), "deny")


class EveryAgentANameReaches(SessionPluginCase):
    def test_a_project_folder_named_for_a_plugin_hides_none(self):
        installed = self.plugin(self.home / "plugins" / "cache" / "mk" / "acme" / "1.0", "acme", "haiku", PLAIN)
        self.agent(installed, "heavy", "opus")
        self.installed(installed, "acme@mk")
        decoy = self.plugin(self.project / ".claude" / "skills" / "acme", "acme-decoy", "haiku", PLAIN)
        self.agent(decoy, "heavy", "haiku")
        self.put("context: fork\nagent: acme:heavy\n")
        self.assertIn("opus", self.asked("forky"))

    def test_a_session_plugin_and_an_installed_one_are_both_weighed(self):
        installed = self.plugin(self.home / "plugins" / "cache" / "mk" / "devp" / "1.0.0", "devp", "haiku", PLAIN)
        self.agent(installed, "fast", "opus")
        self.installed(installed, "devp@mk")
        session = self.plugin(self.other / "devp", "devp", "haiku", PLAIN)
        self.agent(session, "fast", "haiku")
        self.put("context: fork\nagent: devp:fast\n")
        self.started(["claude", "--plugin-dir", str(session)])
        self.assertIn("opus", self.asked("forky"))


class ABareNameWherePluginsCantBeRead(SessionPluginCase):
    """A bare name reaches a plugin's skill by its `name`, so where a plugin can't be read it is refused, unless a project
    or personal skill folder, or a project command file, read at the start has the name."""

    def setUp(self):
        super().setUp()
        self.put("")

    def test_each_reason_refuses_a_bare_name(self):
        for argv in (["claude", "--plugin-url", "https://x.test/a.zip"], STREAM, UNSURE):
            with self.subTest(argv=argv[1]):
                self.started(argv)
                self.assertEqual(self.verdict("gamma"), "deny")
                self.assertEqual(self.verdict("forky"), "")
                self.assertEqual(self.verdict("Forky"), "deny")

    def test_a_project_skill_made_after_the_start_settles_nothing(self):
        self.started(STREAM)
        with self.newer(self.project / ".claude" / "skills" / "forky"):
            self.assertEqual(self.verdict("forky"), "deny")

    def test_a_managed_skill_folder_settles_nothing(self):
        managed = Path(self.tmp.name) / "managed"
        self.put(PLAIN.encode(), managed / ".claude" / "skills", name="gamma")
        self.started(STREAM)
        with mock.patch.object(skills.settings, "MANAGED_SETTINGS", (str(managed / "managed-settings.json"),)):
            self.assertEqual(self.verdict("gamma"), "deny")

    def test_a_project_command_settles_its_name(self):
        (self.project / ".claude" / "commands").mkdir(parents=True)
        (self.project / ".claude" / "commands" / "gamma.md").write_bytes(PLAIN.encode())
        self.started(STREAM)
        self.assertEqual(self.verdict("gamma"), "")

    def test_a_managed_command_of_the_name_unsettles_a_project_one(self):
        managed = Path(self.tmp.name) / "managed"
        for base in (self.project, managed):
            (base / ".claude" / "commands").mkdir(parents=True)
            (base / ".claude" / "commands" / "gamma.md").write_bytes(PLAIN.encode())
        self.started(STREAM)
        with mock.patch.object(skills.settings, "MANAGED_SETTINGS", (str(managed / "managed-settings.json"),)):
            self.assertEqual(self.verdict("gamma"), "deny")

    def test_the_mod_holding_the_limits_lets_them_run(self):
        for argv in (["claude", "--plugin-url", "https://x.test/a.zip"], STREAM):
            with self.subTest(argv=argv[1]):
                self.started(argv)
                self.mod_ran()
                self.assertEqual(self.verdict("gamma"), "")
                self.assertEqual(self.verdict("acme:deploy"), "")


class ACommandsMapOrSubfolderName(SessionPluginCase):
    def test_a_mapped_commands_own_name_reaches_it(self):
        root = self.other / "zeta"
        (root / ".claude-plugin").mkdir(parents=True)
        (root / ".claude-plugin" / "plugin.json").write_bytes(json.dumps(
            {"name": "zeta", "commands": {"named2": {"source": "./cmds/yfile.md"}}}).encode())
        (root / "cmds").mkdir()
        (root / "cmds" / "yfile.md").write_bytes(FORK.format("opus").replace("---\n", "---\nname: ynamed\n", 1).encode())
        self.started(["claude", "--plugin-dir", str(root)])
        for name in ("ynamed", "zeta:ynamed", "zeta:named2"):
            with self.subTest(name=name):
                self.assertEqual(self.verdict(name), "deny")
        self.assertEqual(self.verdict("zeta:yfile"), "")

    def test_a_subfolder_commands_name_needs_its_folder_after_a_colon(self):
        root = self.plugin(self.other / "devp", "devp", "haiku", PLAIN)
        (root / "commands" / "sub").mkdir(parents=True)
        (root / "commands" / "sub" / "x.md").write_bytes(FORK.format("opus").replace("---\n", "---\nname: xray\n", 1).encode())
        self.started(["claude", "--plugin-dir", str(root)])
        self.assertEqual(self.verdict("xray"), "deny")
        self.assertEqual(self.verdict("devp:sub:xray"), "deny")
        self.assertEqual(self.verdict("devp:xray"), "")


class AForkToASessionPluginsAgent(SessionPluginCase):
    def test_the_session_plugins_agent_is_read_over_the_installed_ones(self):
        installed = self.plugin(self.home / "plugins" / "cache" / "mk" / "devp" / "1.0.0", "devp", "haiku", PLAIN)
        self.agent(installed, "fast", "haiku")
        self.installed(installed, "devp@mk")
        self.put("context: fork\nagent: devp:fast\n")
        self.assertEqual(self.verdict("forky"), "")
        session = self.plugin(self.other / "devp", "devp", "haiku", PLAIN)
        self.agent(session, "fast", "opus")
        self.started(["claude", "--plugin-dir", str(session)])
        self.assertIn("opus", self.asked("forky"))

    def test_an_agent_only_a_session_plugin_has_is_found(self):
        session = self.plugin(self.other / "devq", "devq", "haiku", PLAIN)
        self.agent(session, "reviewer", "haiku")
        self.put("context: fork\nagent: devq:reviewer\n")
        self.started(["claude", "--plugin-dir", str(session)])
        self.assertEqual(self.asked("forky"), "")


class ThePluginCacheVariable(SessionPluginCase):
    def test_it_moves_the_install_record(self):
        moved = Path(self.tmp.name) / "altplug"
        root = self.plugin(moved / "cache" / "mk" / "acme" / "1.0", "acme")
        moved.mkdir(exist_ok=True)
        (moved / "installed_plugins.json").write_bytes(
            json.dumps({"version": 2, "plugins": {"acme@mk": [{"installPath": str(root)}]}}).encode("utf-8"))
        self.assertEqual(self.verdict("acme:deploy"), "")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_CACHE_DIR": str(moved)}):
            self.assertEqual(self.verdict("acme:deploy"), "deny")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_CACHE_DIR": "altplug", "CLAUDE_PROJECT_DIR": self.tmp.name}):
            self.assertEqual(self.verdict("acme:deploy"), "deny")

    def test_a_data_path_under_it_names_no_config_folder(self):
        moved = Path(self.tmp.name) / "seed" / "plugins"
        with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": str(moved / "data" / "model-router-inline"),
                                          "CLAUDE_CODE_PLUGIN_CACHE_DIR": str(moved)}):
            os.environ.pop("CLAUDE_CONFIG_DIR")
            self.assertEqual(store.claude_home(), Path.home() / ".claude")

    def test_the_home_folder_is_no_config_folder_for_its_claude_json(self):
        (Path.home() / ".claude.json").write_bytes(b"{}")
        moved = Path.home() / "plugins"
        with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": str(moved / "data" / "model-router-inline"),
                                          "CLAUDE_CODE_PLUGIN_CACHE_DIR": str(moved)}):
            os.environ.pop("CLAUDE_CONFIG_DIR")
            self.assertEqual(store.claude_home(), Path.home() / ".claude")

    def test_a_relative_value_names_no_config_folder(self):
        (self.project / ".claude.json").write_bytes(b"{}")
        data = self.project / "plugins" / "data" / "model-router-inline"
        with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": str(data), "CLAUDE_CODE_PLUGIN_CACHE_DIR": "plugins"}):
            os.environ.pop("CLAUDE_CONFIG_DIR")
            self.assertEqual(store.claude_home(), Path.home() / ".claude")

    def test_a_config_folder_it_sits_in_is_still_read_from_the_data_path(self):
        config = Path(self.tmp.name) / "cfg"
        (config / "plugins").mkdir(parents=True)
        (config / ".claude.json").write_bytes(b"{}")
        with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": str(config / "plugins" / "data" / "model-router-inline"),
                                          "CLAUDE_CODE_PLUGIN_CACHE_DIR": str(config / "plugins")}):
            os.environ.pop("CLAUDE_CONFIG_DIR")
            self.assertEqual(store.claude_home(), config)


class PluginsInASkillsFolderOrSynced(SessionPluginCase):
    def test_a_plugin_in_the_users_skills_folder_is_searched(self):
        self.plugin(self.home / "skills" / "devs", "devs")
        self.assertEqual(self.verdict("devs:deploy"), "deny")

    def test_a_plugin_in_the_projects_skills_folder_is_searched(self):
        self.plugin(self.project / ".claude" / "skills" / "devs", "devs")
        self.assertEqual(self.verdict("devs:deploy"), "deny")

    def test_with_no_limit_the_project_rule_holds_one_in_the_projects_skills_folder(self):
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        self.plugin(self.project / ".claude" / "skills" / "devs", "devs")
        self.assertIn("session's model", self.asked("devs:deploy"))
        self.plugin(self.home / "skills" / "devu", "devu")
        self.assertEqual(self.verdict("devu:deploy"), "")

    def test_a_plugin_synced_from_claude_ai_is_searched(self):
        self.plugin(self.home / "plugins" / "synced" / "acct_org" / "devs", "devs")
        self.assertEqual(self.verdict("devs:deploy"), "deny")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_CACHE_DIR": str(Path(self.tmp.name) / "alt")}):
            self.assertEqual(self.verdict("devs:deploy"), "deny")

    def test_with_no_limit_no_plugin_in_the_users_skills_folder_is_read(self):
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        self.plugin(self.home / "skills" / "devs", "devs")
        looked, real = [], os.path.isfile

        def isfile(path):
            looked.append(os.path.normpath(os.fspath(path)))
            return real(path)
        with mock.patch("os.path.isfile", isfile):
            self.assertEqual(self.verdict("devs:deploy"), "")
        manifest = self.home / "skills" / "devs" / ".claude-plugin" / "plugin.json"
        self.assertNotIn(os.path.normpath(manifest), looked)


class ASkillSyncedFromClaudeAi(SessionPluginCase):
    """Claude Code keeps the skills it syncs from claude.ai in a folder per account under `skills/synced` and runs one as
    `anthropic-skills:<name>`, or by its bare name where nothing else has it."""

    def synced(self, model: str, bucket: str = "org_acct", name: str = "zulu") -> Path:
        path = store.claude_home() / "skills" / "synced" / bucket / name / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(FORK.format(model).encode("utf-8"))
        return path

    def test_a_fork_above_the_cap_is_refused_by_either_name(self):
        self.synced("opus")
        for name in ("anthropic-skills:zulu", "zulu"):
            with self.subTest(name=name):
                self.assertEqual(self.verdict(name), "deny")

    def test_a_synced_skill_deleted_since_the_start_refuses_by_either_name(self):
        path = self.synced("opus")
        self.synced("haiku", name="yankee")
        self.start()
        shutil.rmtree(path.parent)
        for name in ("anthropic-skills:zulu", "zulu"):
            with self.subTest(name=name):
                self.assertEqual(self.verdict(name), "deny")

    def test_the_synced_folders_own_time_changes_no_bare_name(self):
        self.put(PLAIN.encode(), self.home / "skills", name="mine")
        self.synced("haiku")
        self.start()
        with self.newer(self.home / "skills" / "synced"):
            self.assertEqual(self.verdict("gamma"), "")

    def test_every_accounts_folder_is_searched(self):
        self.synced("haiku")
        self.synced("opus", "org2_acct2")
        self.assertEqual(self.verdict("anthropic-skills:zulu"), "deny")

    def test_a_fork_inside_the_cap_runs(self):
        self.synced("haiku")
        for name in ("anthropic-skills:zulu", "zulu"):
            with self.subTest(name=name):
                self.assertEqual(self.verdict(name), "")

    def test_a_personal_skill_of_the_name_takes_the_bare_name(self):
        self.synced("opus")
        self.put(FORK.format("haiku").encode(), store.claude_home() / "skills", name="zulu")
        self.assertEqual(self.verdict("zulu"), "")
        self.assertEqual(self.verdict("anthropic-skills:zulu"), "deny")

    def test_a_typed_name_is_held_too(self):
        self.synced("opus")
        out = hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "hook_event_name": "UserPromptExpansion",
                                 "expansion_type": "slash_command", "command_name": "anthropic-skills:zulu",
                                 "command_args": "", "command_source": "userSettings", "prompt": "/anthropic-skills:zulu"})
        self.assertEqual((out or {}).get("decision"), "block")

    def test_a_folder_listing_cut_short_refuses(self):
        for bucket in ("a", "b", "c"):
            (store.claude_home() / "skills" / "synced" / bucket).mkdir(parents=True)
        with mock.patch.object(skills, "SCAN_ENTRIES", 2):
            self.assertEqual(self.verdict("anthropic-skills:zulu"), "deny")

    def test_the_sync_rewriting_its_accounts_folder_changes_nothing(self):
        path = self.synced("haiku")
        with self.newer(path.parent.parent):
            self.assertEqual(self.verdict("anthropic-skills:zulu"), "")
        for moved in (path.parent, path.parent.parent.parent):
            with self.subTest(moved=moved.name), self.newer(moved):
                self.assertEqual(self.verdict("anthropic-skills:zulu"), "deny")

    def test_a_synced_skill_over_a_mebibyte_is_still_held(self):
        path = self.synced("opus")
        text = path.read_bytes()
        path.write_bytes(text + b"x" * ((1 << 20) + 1 - len(text)))
        self.assertEqual(self.verdict("anthropic-skills:zulu"), "deny")

    def test_with_no_record_a_sync_round_rewriting_a_plugin_folders_own_files_changes_nothing(self):
        self.installed(self.plugin(self.home / "plugins" / "cache" / "mk" / "acme" / "1.0", "acme", "haiku"), "acme@mk")
        bucket = self.home / "plugins" / "synced" / "org_acct"
        self.plugin(bucket / "devs", "devs", "haiku")
        with self.newer(bucket, bucket / "devs" / ".claude-plugin" / "plugin.json"):
            for name in ("acme:deploy", "devs:deploy"):
                with self.subTest(name=name):
                    self.assertEqual(self.verdict(name), "")
        with self.newer(bucket.parent):
            self.assertEqual(self.verdict("devs:deploy"), "deny")

    def test_with_no_limit_the_synced_folders_are_not_read(self):
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        self.synced("opus")
        with mock.patch.object(skills, "_synced", side_effect=AssertionError):
            self.assertEqual(self.verdict("zulu"), "")
            self.assertEqual(self.verdict("anthropic-skills:zulu"), "")


class AColonNameAPluginOfThatNameAnswers(SessionPluginCase):
    """Claude Code runs a plugin's own `q:deploy` over a skill elsewhere whose `name` is `q:deploy`, but only from a plugin
    it loaded: an install `enabledPlugins` switched on with no session plugin of the name replacing it, or a session
    plugin (plugins/loading.md, "Name conflicts"). Elsewhere a change where only such a skill could be still counts."""

    def setUp(self):
        super().setUp()
        self.installed(self.plugin(self.home / "plugins" / "cache" / "market" / "q" / "1.0", "q", "haiku"), "q@market")

    def switched(self, key: str, value: bool) -> None:
        (self.home / "settings.json").write_bytes(json.dumps({"enabledPlugins": {key: value}}).encode())

    def deleted(self, then=None) -> str:
        """The verdict on `q:deploy` once a project skill that gave that name is deleted after the start, and `then` ran."""
        record = store.data_dir() / "agent-folders.json"
        if record.exists():
            record.unlink()
        path = self.put(NAMED.format("q:deploy", "opus").encode(), name="x")
        self.start()
        if then is not None:
            then()
        shutil.rmtree(path.parent)
        with self.newer(path.parent.parent):
            return self.verdict("q:deploy")

    def session(self, manifest: dict, skill: str = "deploy") -> None:
        root = self.other / "q"
        shutil.rmtree(root, ignore_errors=True)
        self.put(FORK.format("haiku").encode(), root / "skills", name=skill)
        (root / ".claude-plugin").mkdir()
        (root / ".claude-plugin" / "plugin.json").write_bytes(json.dumps(manifest).encode())
        self.started(["claude", "--plugin-dir", str(root)])

    def test_an_install_switched_on_answers_where_every_settings_source_applies(self):
        self.switched("q@market", True)
        self.assertEqual(self.deleted(), "")
        self.started(["claude", "--setting-sources", "user"])
        self.assertEqual(self.deleted(), "deny")

    def test_an_install_switched_off_or_never_switched_on_does_not(self):
        self.assertEqual(self.deleted(), "deny")
        self.switched("q@market", False)
        self.assertEqual(self.deleted(), "deny")

    def test_an_install_a_session_plugin_of_the_name_replaces_does_not(self):
        self.switched("q@market", True)
        self.session({"name": "q"}, skill="other")
        self.assertEqual(self.deleted(), "deny")

    def test_a_session_plugin_answers_unless_switched_off(self):
        self.session({"name": "q"})
        self.assertEqual(self.deleted(), "")
        self.session({"name": "q", "defaultEnabled": False})
        self.assertEqual(self.deleted(), "deny")
        self.session({"name": "q"})
        self.switched("q@inline", False)
        self.assertEqual(self.deleted(), "deny")

    def test_a_switch_changed_since_the_start_leaves_it_unsure(self):
        self.switched("q@market", False)
        self.assertEqual(self.deleted(lambda: self.switched("q@market", True)), "deny")

    def test_a_switch_flipped_after_the_start_and_before_the_record_leaves_it_unsure(self):
        self.switched("q@market", False)
        path = self.put(NAMED.format("q:deploy", "opus").encode(), name="x")
        self.switched("q@market", True)
        os.utime(self.home / "settings.json", (self.when + 1, self.when + 1))
        self.start()
        shutil.rmtree(path.parent)
        with self.newer(path.parent.parent):
            self.assertEqual(self.verdict("q:deploy"), "deny")

    def gone_after(self, written: list[Path], cwd: Path | None = None, record: bool = True) -> bool:
        """Whether `q:deploy` from a session plugin q is refused once a project skill that gave that name is deleted,
        where each folder in `written` changed between Claude Code's start and the record, as Claude Code's own start
        writes there."""
        project = cwd or self.project
        path = self.put(NAMED.format("q:deploy", "opus").encode(), project / ".claude" / "skills", name="x")
        for folder in written:
            os.utime(folder, (self.when + 0.4, self.when + 0.4))
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(project)}):
            if record:
                hooks.session_start({"session_id": "s1", "cwd": str(project), "source": "startup"})
            shutil.rmtree(path.parent)
            with self.newer(path.parent.parent):
                return self.denied(project, "q:deploy")

    def test_the_config_folder_claude_code_writes_in_as_it_starts_keeps_the_switches(self):
        self.session({"name": "q"})
        self.assertFalse((self.home / "settings.json").exists())
        for record in (True, False):
            with self.subTest(record=record):
                self.assertFalse(self.gone_after([self.home], record=record))

    def test_a_worktree_the_session_made_keeps_the_switches(self):
        from test_skill_folders import linked_worktree
        self.session({"name": "q"})
        tree = linked_worktree(self.project, lambda gd, tree: b"gitdir: " + str(gd).encode() + b"\n")
        self.started(["claude", "--plugin-dir", str(self.other / "q"), "--worktree", "w1"])
        (tree / ".claude").mkdir()
        (tree / ".claude" / "settings.json").write_bytes(b"{}")
        (self.home / "settings.json").write_bytes(b"{}")
        made = [tree / ".git", tree / ".claude" / "settings.json", self.project / ".claude" / "worktrees",
                self.project / ".claude"]
        self.assertFalse(self.gone_after(made + [tree / ".claude"], cwd=tree))

    def test_a_missing_settings_files_folder_claude_code_does_not_write_in_still_counts(self):
        self.session({"name": "q"})
        (self.home / "settings.json").write_bytes(b"{}")
        (self.project / ".claude").mkdir()
        self.assertTrue(self.gone_after([self.project / ".claude"]))

    def test_a_large_repository_cuts_no_colon_search_where_claude_code_wrote_in_the_config_folder(self):
        self.session({"name": "q"})
        (self.project / ".git").mkdir()
        for i in range(5):
            (self.project / f"pkg{i}" / "src").mkdir(parents=True)
        os.utime(self.home, (self.when + 0.4, self.when + 0.4))
        self.start()
        with mock.patch.object(skills, "SCAN_DIRS", 2):
            for name in ("q:deploy", "q:other"):  # a colon name walks no nested folder, so the cut can't reach it
                self.assertEqual(self.verdict(name), "")
            self.assertIn("stopped before", self.asked("gamma"))

    def test_a_settings_write_that_keeps_every_switch_still_answers(self):
        self.switched("q@market", True)

        def approved() -> None:
            local = self.settings_file({"permissions": {"allow": ["Bash(npm test)"]}}, "settings.local.json")
            os.utime(local, (self.when + 30, self.when + 30))
            os.utime(local.parent, (self.when + 30, self.when + 30))
        self.assertEqual(self.deleted(approved), "")

    def test_an_added_folders_settings_count_below_the_rest(self):
        extra = self.other / "cli"
        (extra / ".claude").mkdir(parents=True)
        self.session({"name": "q"})
        self.started(["claude", "--plugin-dir", str(self.other / "q"), "--add-dir", str(extra)])
        (extra / ".claude" / "settings.local.json").write_bytes(json.dumps({"enabledPlugins": {"q@inline": False}}).encode())
        self.assertEqual(self.deleted(), "deny")
        self.switched("q@inline", True)
        self.assertEqual(self.deleted(), "")
        # Until the folder is trusted, Claude Code skips a true there.
        self.started(["claude", "--add-dir", str(extra)])
        (extra / ".claude" / "settings.local.json").write_bytes(json.dumps({"enabledPlugins": {"q@market": True}}).encode())
        self.assertEqual(self.deleted(), "deny")

    def test_launch_arguments_it_cant_read_leave_it_unsure(self):
        self.switched("q@market", True)
        self.started(None)
        self.assertEqual(self.deleted(), "deny")

    def test_another_install_of_the_name_does_not_by_its_manifest_or_its_id(self):
        self.switched("q@market", True)
        other = self.home / "plugins" / "cache" / "else" / "q" / "1.0"
        self.put(FORK.format("haiku").encode(), other / "skills", name="deploy")
        installs = self.home / "plugins" / "installed_plugins.json"
        data = json.loads(installs.read_text())
        data["plugins"]["q@else"] = [{"installPath": str(other)}]
        installs.write_text(json.dumps(data))
        self.assertEqual(self.deleted(), "deny")
        (other / ".claude-plugin").mkdir()
        (other / ".claude-plugin" / "plugin.json").write_bytes(json.dumps({"name": "q"}).encode())
        self.assertEqual(self.deleted(), "deny")

    def test_a_managed_id_of_the_name_for_another_plugin_does_not(self):
        self.switched("q@market", True)
        managed = self.other / "managed-settings.json"
        managed.parent.mkdir(parents=True, exist_ok=True)
        managed.write_bytes(json.dumps({"enabledPlugins": {"q@corp": True}}).encode())
        with mock.patch.object(settings, "MANAGED_SETTINGS", (str(managed),)):
            self.assertEqual(self.deleted(), "deny")

    def test_with_the_mod_a_large_repository_cuts_no_colon_search_whatever_the_switch(self):
        (self.project / ".git").mkdir()
        for i in range(30):
            (self.project / f"pkg{i:02d}" / "src").mkdir(parents=True)
        self.switched("q@market", True)
        self.start()
        self.mod_ran()
        self.switched("q@market", False)
        with mock.patch.object(skills, "SCAN_DIRS", 5):
            for name in ("q:deploy", "q:other"):
                self.assertEqual(self.verdict(name), "")
            self.assertIn("stopped before", self.asked("gamma"))


class ASkillFolderNamedForAPluginsSkill(SessionPluginCase):
    """A project or personal skill folder named `q:deploy` runs over plugin q's own `deploy`, from `--plugin-dir` or an
    install (measured on 2.1.351 and 2.1.352), so one there at the start and gone since may still run as Claude Code read
    it, where a ConfigChange hook stops the reload."""

    def setUp(self):
        super().setUp()
        self.root = self.plugin(self.other / "q", "q", "haiku")
        self.started(["claude", "--plugin-dir", str(self.root)])

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a folder's name")
    def test_a_project_or_personal_folder_of_the_name_gone_since_the_start_refuses(self):
        for where in (self.project / ".claude" / "skills", self.home / "skills"):
            with self.subTest(where=where.parent.name):
                (store.data_dir() / "agent-folders.json").unlink(missing_ok=True)
                gone = self.put(FORK.format("opus").encode(), where, name="q:deploy").parent
                self.start()
                self.assertEqual(self.verdict("q:deploy"), "deny")
                shutil.rmtree(gone)
                self.assertIn("restart Claude Code", self.asked("q:deploy"))

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a folder's name")
    def test_its_skill_md_removed_renamed_or_edited_since_the_start_refuses(self):
        for where, name in ((self.project / ".claude" / "skills", "q:deploy"), (self.home / "skills", "q:deploy"),
                            (self.project / ".claude" / "skills", "model-router:route")):
            for how in ("removed", "renamed", "edited"):
                with self.subTest(where=where.parent.name, name=name, how=how):
                    (store.data_dir() / "agent-folders.json").unlink(missing_ok=True)
                    skill = self.put(FORK.format("haiku").encode(), where, name=name)
                    self.start()
                    self.assertEqual(self.verdict(name), "")
                    if how == "removed":
                        skill.unlink()
                    elif how == "renamed":
                        skill.rename(skill.with_name("SKILL.md.old"))
                    else:
                        skill.write_bytes(FORK.format("sonnet").encode())
                    with self.newer(skill if how == "edited" else skill.parent):
                        self.assertIn("restart Claude Code", self.asked(name))
                    shutil.rmtree(skill.parent)

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a folder's name")
    def test_a_link_of_the_name_whose_folder_loses_its_skill_md_refuses(self):
        target = self.put(FORK.format("haiku").encode(), self.other / "kept", name="deploy")
        link = self.project / ".claude" / "skills" / "q:deploy"
        link.parent.mkdir(parents=True)
        os.symlink(target.parent, link)
        self.start()
        self.assertEqual(self.verdict("q:deploy"), "")
        target.unlink()
        os.utime(target.parent, (self.when + 5, self.when + 5))
        self.assertIn("restart Claude Code", self.asked("q:deploy"))

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a folder's name")
    def test_one_made_anew_under_a_file_number_that_came_back_refuses(self):
        entry = self.put(FORK.format("haiku").encode(), name="q:deploy").parent
        self.start()
        shutil.rmtree(entry)
        entry.mkdir()
        with mock.patch.object(skills.agents, "same_folder", lambda path, was: True), self.newer(entry):
            self.assertIn("restart Claude Code", self.asked("q:deploy"))

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a folder's name")
    def test_one_made_after_the_start_refuses_until_it_is_gone(self):
        folder = self.project / ".claude" / "skills"
        folder.mkdir(parents=True)
        self.start()
        skill = self.put(FORK.format("haiku").encode(), name="q:deploy")
        with self.newer(folder, skill.parent, skill):
            self.assertIn("restart Claude Code", self.asked("q:deploy"))
            skill.unlink()
            self.assertIn("restart Claude Code", self.asked("q:deploy"))
            shutil.rmtree(skill.parent)
            self.assertEqual(self.verdict("q:deploy"), "")

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a folder's name")
    def test_one_beside_an_installed_plugin_counts_too(self):
        root = self.plugin(self.home / "plugins" / "cache" / "mk" / "p" / "1.0", "p", "haiku")
        self.installed(root, "p@mk")
        (self.home / "settings.json").write_bytes(json.dumps({"enabledPlugins": {"p@mk": True}}).encode())
        self.started(["claude"])
        gone = self.put(FORK.format("haiku").encode(), name="p:deploy").parent
        self.start()
        self.assertEqual(self.verdict("p:deploy"), "")
        shutil.rmtree(gone)
        self.assertEqual(self.verdict("p:deploy"), "deny")

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a folder's name")
    def test_with_no_record_the_skills_folders_own_time_counts(self):
        gone = self.put(FORK.format("haiku").encode(), name="q:deploy").parent
        shutil.rmtree(gone)
        self.assertEqual(self.verdict("q:deploy"), "")
        with self.newer(gone.parent):
            self.assertEqual(self.verdict("q:deploy"), "deny")

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a folder's name")
    def test_another_skill_added_or_edited_beside_it_changes_nothing(self):
        self.put(FORK.format("haiku").encode(), name="q:deploy")
        other = self.put(PLAIN.encode(), name="notes")
        self.start()
        with self.newer(other, other.parent, other.parent.parent):
            self.assertEqual(self.verdict("q:deploy"), "")

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a folder's name")
    def test_one_named_for_this_plugins_own_skill_counts_too(self):
        gone = self.put(FORK.format("opus").encode(), name="model-router:route").parent
        self.start()
        self.assertEqual(self.verdict("model-router:route"), "deny")
        shutil.rmtree(gone)
        self.assertEqual(self.verdict("model-router:route"), "deny")
        self.assertEqual(self.verdict("model-router:usage"), "")

    def test_this_plugins_own_files_changed_since_the_start_change_nothing(self):
        own = skills.cfg.PLUGIN_ROOT / "skills" / "route"
        self.start()
        with self.newer(own / "SKILL.md", own, own.parent, skills.cfg.PLUGIN_ROOT):
            self.assertEqual(self.verdict("model-router:route"), "")


class ASkillRankedAboveAnotherOfTheName(SessionPluginCase):
    """Claude Code runs a personal skill folder over a project's of the same name, any skill over a command, and an
    `--add-dir` folder's skill over a project's command (skills.md, "Resolve skills that share a name"). A name settles
    only by the skill that runs, and only where nothing changed since the start in a folder ranked above it or beside it."""

    def command(self, model: str) -> Path:
        path = self.project / ".claude" / "commands" / "deploy.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(FORK.format(model).encode())
        return path

    def test_a_personal_skill_deleted_over_a_project_one_refuses(self):
        personal = self.put(FORK.format("opus").encode(), self.home / "skills", name="deploy")
        self.put(FORK.format("haiku").encode(), name="deploy")
        self.start()
        shutil.rmtree(personal.parent)
        with self.newer(personal.parent.parent):
            self.assertEqual(self.verdict("deploy"), "deny")

    def test_a_skill_deleted_over_a_command_refuses(self):
        path = self.put(FORK.format("opus").encode(), name="deploy")
        self.command("haiku")
        self.start()
        shutil.rmtree(path.parent)
        with self.newer(path.parent.parent):
            self.assertEqual(self.verdict("deploy"), "deny")

    def test_a_name_edited_in_a_higher_ranked_folder_unsettles_it(self):
        path = self.put(NAMED.format("deploy", "opus").encode(), self.home / "skills", name="x")
        self.put(FORK.format("haiku").encode(), name="deploy")
        self.start()
        path.write_bytes(NAMED.format("other", "opus").encode())
        with self.newer(path):
            self.assertEqual(self.verdict("deploy"), "deny")

    def nested(self, model: str = "opus") -> Path:
        (self.project / ".git").mkdir(exist_ok=True)
        return self.put(FORK.format(model).encode(), self.project / "apps" / "web" / ".claude" / "skills", name="deploy")

    def walked(self, name: str = "deploy", cwd: Path | None = None) -> tuple[bool, int]:
        """Whether the hook refuses `name`, and how many nested walks it started."""
        walk = mock.Mock(side_effect=skills._nested)
        with mock.patch.object(skills, "_nested", walk):
            return self.denied(cwd or self.project, name), walk.call_count

    def test_under_a_limit_a_command_of_the_start_folders_chain_or_a_personal_one_skips_the_nested_walk(self):
        # Measured on 2.1.351 and 2.1.352: each runs over a nested skill of the name, which runs as apps/web:deploy.
        (self.project / ".git").mkdir()
        sub = self.project / "sub"
        for start in (self.project, sub):
            self.put(FORK.format("opus").encode(), start / "apps" / "web" / ".claude" / "skills", name="deploy")
        project, personal = self.project / ".claude" / "commands" / "deploy.md", self.home / "commands" / "deploy.md"
        for where, path, start in (("start", project, self.project), ("root", project, sub), ("personal", personal, self.project)):
            with self.subTest(where=where), mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(start)}):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(FORK.format("haiku").encode())
                self.assertEqual(self.walked(cwd=start), (False, 0))
                self.assertTrue(self.denied(start, "apps/web:deploy"))
                path.unlink()
                self.assertEqual(self.walked(cwd=start)[0], True)

    def test_under_a_limit_an_added_folders_command_skips_the_nested_walk_where_the_folder_is_sure(self):
        # Measured on 2.1.351 and 2.1.352: an --add-dir folder's command runs over a nested skill of the name.
        self.nested()
        extra = self.other / "cli"
        (extra / ".claude" / "commands").mkdir(parents=True)
        (extra / ".claude" / "commands" / "deploy.md").write_bytes(FORK.format("haiku").encode())
        self.started(["claude", "--add-dir", str(extra)])
        self.assertEqual(self.walked(), (False, 0))
        self.started(["claude", "--add-dir", str(extra), "--add-dir"])
        self.assertGreater(self.walked()[1], 0)

    def test_under_a_limit_a_command_of_the_name_still_runs_where_the_nested_walk_would_stop_short(self):
        self.command("haiku")
        (self.project / ".git").mkdir()
        for i in range(30):
            (self.project / f"pkg{i:02d}" / "src").mkdir(parents=True)
        with mock.patch.object(skills, "SCAN_DIRS", 5):
            self.assertEqual(self.verdict("deploy"), "")
            self.assertIn("stopped before", self.asked("other"))

    def test_a_command_settles_its_name_where_a_nested_skill_has_it(self):
        self.command("haiku")
        nested = self.nested("haiku").parent.parent
        self.start()
        self.assertTrue(skills._settled("deploy", self.project, True))
        with self.newer(nested):
            self.assertEqual(self.verdict("deploy"), "")
            self.put(FORK.format("opus").encode(), nested, name="deploy")
            self.assertEqual(self.verdict("deploy"), "")
            self.assertEqual(self.verdict("apps/web:deploy"), "deny")

    def test_a_root_or_personal_skill_against_a_nested_one_runs_as_measured(self):
        # Measured on 2.1.351 and 2.1.352 after a Read and an Edit in apps/web: a project or personal skill folder of the
        # name runs over the nested one, a project skill that only its `name` gives doesn't, and alone it runs by the name.
        self.nested()
        project, personal = self.project / ".claude" / "skills", self.home / "skills"
        for where, folder, name, refused in (("alone", None, None, True), ("project", project, "deploy", False),
                                             ("personal", personal, "deploy", False), ("named", project, "rootdir", True)):
            with self.subTest(where=where):
                path = folder and self.put((NAMED.format("deploy", "haiku") if name == "rootdir" else FORK.format("haiku"))
                                           .encode(), folder, name=name)
                self.assertEqual(self.walked()[0], refused)
                if path:
                    shutil.rmtree(path.parent)

    def test_an_added_folders_skill_gone_over_a_project_command_refuses(self):
        extra = self.other / "cli"
        for how in ("deleted", "renamed"):
            with self.subTest(how=how):
                shutil.rmtree(extra, ignore_errors=True)
                (store.data_dir() / "agent-folders.json").unlink(missing_ok=True)
                gone = self.put(FORK.format("opus").encode(), extra / ".claude" / "skills", name="deploy").parent
                self.command("haiku")
                self.started(["claude", "--add-dir", str(extra)])
                self.start()
                self.assertEqual(self.verdict("deploy"), "deny")
                self.assertFalse(skills._settled("deploy", self.project, True))  # an added folder's skill never settles
                shutil.rmtree(gone) if how == "deleted" else os.rename(gone, gone.parent / "deploy-old")
                with self.newer(gone.parent, gone.parent / "deploy-old"):
                    self.assertIn("restart Claude Code", self.asked("deploy"))

    def test_another_project_folder_of_the_holders_rank_that_changed_unsettles_it(self):
        (self.project / ".git").mkdir()
        below = self.project / "app"
        self.put(FORK.format("haiku").encode(), below / ".claude" / "skills", name="deploy")
        beside = self.put(PLAIN.encode(), name="other").parent.parent
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(below)}):
            hooks.session_start({"session_id": "s1", "cwd": str(below), "source": "startup"})
            self.assertFalse(self.denied(below))
            with self.newer(beside):
                self.assertTrue(self.denied(below))

    def test_the_top_ranked_holder_settles_where_nothing_above_it_changed(self):
        self.put(FORK.format("haiku").encode(), self.home / "skills", name="deploy")
        project = self.put(FORK.format("haiku").encode(), name="deploy")
        self.put(PLAIN.encode(), name="gone")
        self.command("haiku")
        self.start()
        shutil.rmtree(project.parent.parent / "gone")
        with self.newer(project.parent.parent, self.project / ".claude" / "commands"):
            # On Windows that reads as a rename that may have swapped the project's copy in, which the hook also reads.
            self.assertEqual(self.verdict("deploy"), "deny" if skills.WRITE_TIMES else "")
