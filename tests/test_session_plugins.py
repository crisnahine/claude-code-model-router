"""A plugin loaded for one session (`--plugin-dir`, `--plugin-dir-no-mcp`, `--plugin-url`, `CLAUDE_CODE_PLUGIN_DIRS`, or
over a stream-json input), from a skills folder or synced from claude.ai has no install record, so the Skill hook finds its
fork skills where Claude Code loads them, and refuses where it can't while the mod isn't there to hold the fork. Measured on
Claude Code 2.1.351 and 2.1.352 against a local endpoint, except the synced and project skills folder ones."""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from test_skill_forks import SkillCase
from modelrouter import agents, hooks, session, settings, skills, store
from modelrouter import mod as modpath

FORK = "---\ndescription: d\ncontext: fork\nmodel: {}\n---\nx\n"
PLAIN = "---\ndescription: d\n---\nx\n"
STREAM = ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose"]
UNSURE = ["claude bg-spare", "--bg-spare", "/tmp/x.sock"]
NAMED = FORK.replace("---\n", "---\nname: {}\n", 1)
FAR = 10**19
# The wait line, which has Claude call the skill again itself once Claude Code has read the change.
AGAIN = "about 10 seconds (for example, run `sleep 10`), then call"


def waits(text: str) -> bool:
    return AGAIN in text or "try again in a few seconds" in text


class SessionPluginCase(SkillCase):
    def setUp(self):
        super().setUp()
        self.options(max_tier="sonnet")
        os.environ["CLAUDE_PID"] = "499994242"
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

    def set_times_count(self) -> None:
        """For the rest of the test, a modified time the test sets ahead of the clock counts as a change made then."""
        patch = mock.patch.object(skills.launch, "AHEAD_NS", FAR)
        patch.start()
        self.addCleanup(patch.stop)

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
    def setUp(self):
        super().setUp()
        self.lenient()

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
    def setUp(self):
        super().setUp()
        self.lenient()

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
        self.lenient()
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

    def test_a_bare_name_a_start_copy_or_a_bundled_skill_holds_and_the_routers_own_skills_still_run(self):
        # Measured on 2.1.351 and 2.1.352: a plugin's skill named simplify or security-review didn't run over the bundled one.
        self.started(STREAM)
        self.assertEqual(self.verdict("forky"), "")
        self.assertEqual(self.verdict("model-router:route"), "")
        self.assertEqual(self.verdict("simplify"), "")
        self.assertEqual(self.verdict("deploy"), "deny")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_DISABLE_BUNDLED_SKILLS": "1"}):
            self.assertEqual(self.verdict("simplify"), "deny")

    def test_an_add_dir_folders_skill_holds_its_name_against_a_plugin_sent_over_the_input(self):
        # Measured on 2.1.351, 2.1.352 and 2.1.354, with and without -p and in an untrusted folder: it ran every time over a
        # stream plugin's skill or command of the name, by folder or by `name`.
        extra = self.home.parent / "extra"
        skill, command = extra / ".claude" / "skills" / "ship" / "SKILL.md", extra / ".claude" / "commands" / "ship.md"
        skill.parent.mkdir(parents=True)
        sdk = [arg for arg in STREAM if arg != "-p"]
        for argv in (STREAM, sdk):
            self.started([*argv, "--add-dir", str(extra)])
            for text, want in ((PLAIN, ""), (FORK.format("haiku"), ""), (FORK.format("opus"), "deny")):
                with self.subTest(argv=argv, text=text):
                    skill.write_text(text, encoding="utf-8")
                    self.assertEqual(self.verdict("ship"), want)
            self.assertEqual(self.verdict("shipp"), "deny")
        skill.write_text(PLAIN, encoding="utf-8")
        with self.newer(skill):
            self.assertEqual(self.verdict("ship"), "deny")
        self.started([*STREAM, "--initialize-fields", "additionalDirectories", "--add-dir", str(extra)])
        self.assertEqual(self.verdict("ship"), "deny")
        skill.unlink()
        command.parent.mkdir()
        command.write_text(PLAIN, encoding="utf-8")  # any skill runs over a command, a plugin's by its `name` too
        self.started([*STREAM, "--add-dir", str(extra)])
        self.assertEqual(self.verdict("ship"), "deny")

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
        with mock.patch.dict(os.environ, {"CLAUDE_PID": "499994343"}):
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


class AStreamJsonSessionsPluginDirPlugin(SessionPluginCase):
    """With stream-json input, a `plugin:skill` name of a plugin a `--plugin-dir` flag loads counts as that plugin's, as
    it does without that input. Measured on 2.1.351 and 2.1.352: a plugin sent over the input, before the prompt or
    mid-turn, never replaced such a plugin of its name, and did replace an installed one."""

    def setUp(self):
        super().setUp()
        self.root = self.plugin(self.other / "devp", "devp", "haiku")

    def test_its_skill_runs_and_is_judged_by_its_model(self):
        self.started([*STREAM, "--plugin-dir", str(self.root)])
        self.assertEqual(self.asked("devp:deploy"), "")
        self.started([*STREAM, f"--plugin-dir={self.root}"])
        self.assertEqual(self.asked("devp:deploy"), "")
        self.plugin(self.root, "devp", "opus")
        self.assertIn("opus", self.asked("devp:deploy"))

    def test_a_typed_command_of_the_plugin_runs(self):
        self.started([*STREAM, "--plugin-dir", str(self.root)])
        out = hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "hook_event_name": "UserPromptExpansion",
                                 "expansion_type": "slash_command", "command_name": "devp:deploy", "command_args": "",
                                 "command_source": "plugin", "prompt": "/devp:deploy"})
        self.assertIsNone(out)

    def test_an_installed_plugin_of_the_name_is_still_refused(self):
        shutil.rmtree(self.root)
        installed = self.plugin(self.home / "plugins" / "cache" / "mk" / "devp" / "1.0", "devp", "haiku")
        self.installed(installed, "devp@mk")
        (self.home / "settings.json").write_bytes(json.dumps({"enabledPlugins": {"devp@mk": True}}).encode())
        self.started(["claude", "-p"])
        self.assertEqual(self.asked("devp:deploy"), "")
        self.started(STREAM)
        self.assertIn("stream-json", self.asked("devp:deploy"))

    def test_plugin_dir_no_mcp_and_the_plugin_dirs_variable_are_still_refused(self):
        self.started([*STREAM, "--plugin-dir-no-mcp", str(self.root)])
        self.assertIn("stream-json", self.asked("devp:deploy"))
        self.started(STREAM)
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": str(self.root)}):
            self.assertIn("stream-json", self.asked("devp:deploy"))
        self.started(["claude", "--plugin-dir-no-mcp", str(self.root)])
        self.assertEqual(self.asked("devp:deploy"), "")

    def test_without_stream_json_the_plugin_runs_as_before(self):
        self.started(["claude", "--plugin-dir", str(self.root)])
        self.assertEqual(self.asked("devp:deploy"), "")
        self.plugin(self.root, "devp", "opus")
        self.assertIn("opus", self.asked("devp:deploy"))

    def test_a_fork_to_an_installed_plugins_agent_is_refused(self):
        self.lenient()
        installed = self.plugin(self.home / "plugins" / "cache" / "mk" / "acme" / "1.0", "acme", "haiku", PLAIN)
        self.agent(installed, "fast", "haiku")
        self.installed(installed, "acme@mk")
        self.put("context: fork\nagent: acme:fast\n")
        self.started(["claude", "-p"])
        self.assertEqual(self.asked("forky"), "")
        self.started(STREAM)
        self.assertIn("agent acme:fast", self.asked("forky"))
        self.assertIn("stream-json", self.asked("forky"))
        out = hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "hook_event_name": "UserPromptExpansion",
                                 "expansion_type": "slash_command", "command_name": "forky", "command_args": "",
                                 "command_source": "project", "prompt": "/forky"})
        self.assertIn("stream-json", (out or {}).get("reason", ""))
        self.mod_ran()
        self.assertEqual(self.asked("forky"), "")

    def test_a_fork_to_a_plugin_dir_agent_is_refused_and_model_routers_own_runs(self):
        # Measured on 2.1.351 and 2.1.352: a stream plugin's agent replaced a --plugin-dir plugin's, unlike its skills.
        self.lenient()
        self.put("context: fork\nagent: devp:fast\n")
        self.started(["claude", "--plugin-dir", str(self.root)])
        self.agent(self.root, "fast", "haiku")
        self.assertEqual(self.asked("forky"), "")
        self.agent(self.root, "fast", "opus")
        self.assertIn("opus", self.asked("forky"))
        self.agent(self.root, "fast", "haiku")
        for flag in ("--plugin-dir", "--plugin-dir-no-mcp"):
            with self.subTest(flag=flag):
                self.started([*STREAM, flag, str(self.root)])
                self.assertIn("agent devp:fast", self.asked("forky"))
        self.put("context: fork\nagent: model-router:scout\n")
        self.assertEqual(self.asked("forky"), "")
        self.put("context: fork\nmodel: haiku\n")
        self.assertEqual(self.asked("forky"), "")

    def test_a_fork_that_names_its_own_model_runs_whatever_agent_it_names(self):
        self.lenient()
        self.agent(self.root, "fast", "opus")
        self.started([*STREAM, "--plugin-dir", str(self.root)])
        for model in ("haiku", "inherit"):
            with self.subTest(model=model):
                self.put(f"context: fork\nagent: devp:fast\nmodel: {model}\n")
                self.assertEqual(self.asked("forky"), "")
        self.put("context: fork\nagent: devp:fast\nmodel: haiku\n")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_SUBAGENT_MODEL": "haiku"}):
            self.assertEqual(self.asked("forky"), "")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_SUBAGENT_MODEL": "haiku", "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}):
            self.assertIn("stream-json", self.asked("forky"))

    def test_a_bare_name_or_a_name_with_two_colons_keeps_the_stream_rule(self):
        (self.root / "commands" / "q").mkdir(parents=True)
        (self.root / "commands" / "q" / "ship.md").write_bytes(FORK.format("haiku").encode())
        self.started(["claude", "--plugin-dir", str(self.root)])
        self.assertEqual(self.asked("devp:q:ship"), "")
        self.started([*STREAM, "--plugin-dir", str(self.root)])
        self.assertIn("stream-json", self.asked("devp:q:ship"))
        self.assertIn("stream-json", self.asked("deploy"))


class TheModsRecord(SessionPluginCase):
    """The mod's start vouches for one Claude Code process, by its id and start time, holding the limits this hook holds."""

    def setUp(self):
        super().setUp()
        self.installed(self.plugin(self.home / "plugins" / "cache" / "mk" / "acme" / "1.0", "acme", "haiku", PLAIN), "acme@mk")
        self.started(STREAM)

    def mod_under(self, pid: str = "499994242", **options: str) -> None:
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
        self.mod_under("499994343")
        self.mod_ran()
        self.mod_under("499994343")
        self.assertEqual(self.verdict("acme:deploy"), "")

    def test_the_record_outlives_many_ended_sessions(self):
        self.mod_ran()
        # Each short session's process is alive at its own start and gone by the next one's.
        live = {"499994242"}
        with mock.patch.object(skills.launch, "started", lambda pid: self.when if pid in live else None):
            for n in range(store.KEEP_ENTRIES + 5):
                live = {"499994242", str(499995000 + n)}
                with mock.patch.dict(os.environ, {"CLAUDE_PID": str(499995000 + n)}):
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
            {"s1": {"499994242": {"began": self.when, "max": "sonnet", "min": None, "at": 0}, "_at": 0}}).encode())
        self.assertEqual(self.verdict("acme:deploy"), "")

    def blocked(self) -> Path:
        """The data folder's record can't be written, and the system's temp folder is the test's own."""
        (store.data_dir() / "mods.json").mkdir(parents=True)
        temp = self.home / "temp"
        temp.mkdir()
        os.environ["TMPDIR"] = str(temp)
        return temp

    def test_a_record_the_data_folder_cant_take_is_kept_in_the_temp_folder(self):
        temp = self.blocked()
        self.assertEqual(self.verdict("acme:deploy"), "deny")
        self.mod_ran()
        self.assertEqual(self.verdict("acme:deploy"), "")
        self.assertEqual([path.name for path in store.spare_dir().iterdir() if path.suffix == ".json"], ["mods.json"])
        self.assertEqual(store.spare_dir().parent, temp)
        self.began(self.when + 60)
        self.assertEqual(self.verdict("acme:deploy"), "deny")

    @unittest.skipIf(os.name == "nt", "Windows gives each user a temp folder of their own")
    def test_a_temp_folder_another_user_could_write_vouches_for_nothing(self):
        self.blocked()
        self.mod_ran()
        spare = store.spare_dir()
        spare.chmod(0o770)
        self.assertEqual(self.verdict("acme:deploy"), "deny")
        spare.chmod(0o700)
        self.assertEqual(self.verdict("acme:deploy"), "")
        moved = spare.rename(spare.with_name("moved"))
        spare.symlink_to(moved)
        self.assertEqual(self.verdict("acme:deploy"), "deny")
        spare.unlink()
        moved.rename(spare)
        with mock.patch.object(os, "getuid", return_value=os.getuid() + 1):
            self.assertEqual(self.verdict("acme:deploy"), "deny")

    def test_a_record_of_a_process_that_ended_goes(self):
        self.mod_ran()
        with mock.patch.object(skills.launch, "started", lambda pid: None if pid == "499994242" else 5.0):
            self.mod_under("499994343")
        self.assertEqual(list(store.load_entry("mods", "s1")), ["499994343", "_at"])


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

    @unittest.skipIf(os.name == "nt" or not hasattr(os, "geteuid") or os.geteuid() == 0, "root writes any folder")
    def test_the_refusal_names_a_data_folder_that_cant_be_written(self):
        self.put("context: fork\nmodel: haiku\n")
        self.began(time.time() - 3600)
        self.assertNotIn("can't be written", self.asked("forky"))
        data = store.data_dir()
        data.chmod(0o500)
        try:
            said = self.asked("forky")
        finally:
            data.chmod(0o700)
        self.assertIn(f"{data} can't be written", said)
        self.assertIn("make it writable", said)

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
        self.assertIn("start a new Claude Code session", text)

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
        self.lenient()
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

    def test_a_sync_round_moving_an_old_synced_skill_into_the_trash_folder(self):
        # Claude Code 2.1.351 and 2.1.352 move a replaced synced skill to <config>/skills/.trash/<id>/<skill>.
        trash = self.home / "skills" / ".trash"
        moved = trash / "1797771297473-90763-0a73-k9bi48" / "manual-qa-test-angles"
        moved.mkdir(parents=True)
        (moved / "SKILL.md").write_bytes(PLAIN.encode())
        with self.newer(trash, moved.parent, moved, moved / "SKILL.md"):
            for name in (*self.NAMES, "simplify", "gamma"):
                with self.subTest(name=name):
                    self.assertEqual(self.verdict(name), "")

    def test_new_top_folders_in_a_fresh_config_folder(self):
        for name in ("projects", "sessions", "shell-snapshots"):
            (self.home / name).mkdir()
        (self.home / ".last-cleanup").write_bytes(b"")
        self.runs(self.home)

    def test_a_record_key_with_a_nul_refuses_and_does_not_fail(self):
        path = store.data_dir() / "agent-folders-499994242.json"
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
    def setUp(self):
        super().setUp()
        self.lenient()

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
            self.assertIn("start a new Claude Code session", self.asked("evil"))

    def test_where_folders_come_over_the_input_a_change_says_to_start_anew(self):
        self.put(FORK.format("haiku").encode(), name="deploy")
        self.put(PLAIN.encode(), self.home / "skills", name="other")
        self.started([*STREAM, "--initialize-fields", "additionalDirectories"])
        self.start()
        with self.newer(self.home / "skills"):
            self.assertIn("start a new Claude Code session", self.asked("deploy"))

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

    def test_a_nested_folder_changed_after_the_start_refuses_no_colon_name_a_nested_skill_cant_take(self):
        # Measured on 2.1.351 and 2.1.352: Claude Code offers no nested skill whose folder name holds a colon, or whose
        # `name` has a character other than a space right after one.
        (self.project / ".git").mkdir()
        nested = self.put(PLAIN.encode(), self.project / "apps" / "web" / ".claude" / "skills", name="z")
        root = self.plugin(self.other / "q", "q", "haiku")
        self.started(["claude", "--plugin-dir", str(root)])
        self.start()
        with self.newer(nested, nested.parent, nested.parent.parent):
            for name, verdict in (("q:deploy", ""), ("q:other", "")):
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

    def test_a_skill_gone_beside_a_settled_one_unsettles_it(self):
        # The gone entry may have led to the same file, and Claude Code loads a file once, under the name it meets first.
        self.put(FORK.format("haiku").encode(), self.home / "skills", name="mine")
        self.put(PLAIN.encode(), self.home / "skills", name="gone")
        self.start()
        self.assertEqual(self.verdict("mine"), "")
        shutil.rmtree(self.home / "skills" / "gone")
        with self.newer(self.home / "skills"):
            self.assertEqual(self.verdict("mine"), "deny")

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
            for times in (False, True):  # the folder's own time counts either way, as a link may have gone
                with mock.patch.object(skills, "WRITE_TIMES", times):
                    self.assertEqual(self.verdict("evil"), "deny")

    def test_a_skills_folder_made_after_the_start_says_so(self):
        (self.project / ".claude").mkdir(exist_ok=True)
        self.start()
        self.put(FORK.format("haiku").encode(), name="deploy")
        text = self.asked("deploy")
        self.assertIn("was made after this session started", text)
        self.assertIn(skills.RESTART, text)

    def test_each_refusal_for_a_change_says_to_start_a_new_session(self):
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
                os.environ["CLAUDE_PID"] = "499994343"  # no record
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

    def test_a_nested_skills_folder_made_since_the_start_leaves_a_name_no_root_holds_refused(self):
        (self.project / ".git").mkdir()
        web = self.project / "apps" / "web"
        web.mkdir(parents=True)
        self.started_at_root()
        self.put(PLAIN.encode(), web / ".claude" / "skills", name="z")
        for changed in ((web, web.parent), (web / ".claude" / "skills",)):
            with self.newer(*changed):  # without the mod a name no root holds is refused unread, whatever changed
                self.assertIn("in a nested folder", self.call(web, "gamma"))


class ANameANestedCopyMayTake(SessionPluginCase):
    """Without the mod, under a limit, a name runs only where a source that runs over every nested or /cd-loaded copy
    holds it: Claude Code keeps running a copy it loaded after its folder changes or goes (measured on 2.1.351 and
    2.1.352), and nothing the hook reads lists every copy it loaded."""

    def setUp(self):
        super().setUp()
        (self.project / ".git").mkdir()
        self.web = self.project / "apps" / "web"

    def nested(self, name: str = "deploy", model: str = "haiku", folder: Path | None = None) -> Path:
        return self.put(FORK.format(model).encode(), (folder or self.web) / ".claude" / "skills", name=name)

    def at(self, name: str, cwd: Path | None = None, **extra) -> str:
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(cwd or self.project), "tool_name": "Skill",
                               "tool_input": {"skill": name}, **extra})
        spec = (out or {}).get("hookSpecificOutput") or {}
        return spec.get("permissionDecisionReason", "") if spec.get("permissionDecision") == "deny" else ""

    def walks(self, name: str, cwd: Path | None = None) -> tuple[str, int]:
        """The refusal for `name`, '' when it runs, and how many nested walks the lookup started."""
        walk = mock.Mock(side_effect=skills._nested)
        with mock.patch.object(skills, "_nested", walk):
            return self.at(name, cwd), walk.call_count

    def test_a_nested_skill_is_refused_by_its_bare_and_qualified_name_unread(self):
        self.nested()
        for name in ("deploy", "apps/web:deploy"):
            with self.subTest(name=name):
                text, walked = self.walks(name)
                self.assertIn("in a nested folder", text)
                self.assertIn(skills.LET_MOD, text)
                self.assertIn("max_tier", text)
                self.assertEqual(walked, 0)

    def test_with_the_mod_or_no_limit_a_nested_skill_is_judged_by_its_model(self):
        self.nested()
        self.options(max_tier="none")
        self.assertEqual(self.at("deploy"), "")
        self.options(max_tier="sonnet")
        self.held()
        for name in ("deploy", "apps/web:deploy"):
            self.assertEqual(self.at(name), "")
        self.nested(model="opus")
        for name in ("deploy", "apps/web:deploy"):
            self.assertIn("opus", self.at(name))

    def test_a_start_personal_or_added_skill_or_command_settles_the_name_with_no_walk(self):
        # Measured on 2.1.351 and 2.1.352: each ran over a nested skill of the name, and over a /cd folder's.
        self.nested(model="opus")
        extra = self.other / "cli"
        self.started(["claude", "-p", "--add-dir", str(extra)])
        places = {"start skill": self.project / ".claude" / "skills" / "deploy" / "SKILL.md",
                  "personal skill": self.home / "skills" / "deploy" / "SKILL.md",
                  "added skill": extra / ".claude" / "skills" / "deploy" / "SKILL.md",
                  "start command": self.project / ".claude" / "commands" / "deploy.md",
                  "personal command": self.home / "commands" / "deploy.md",
                  "added command": extra / ".claude" / "commands" / "deploy.md"}
        for where, path in places.items():
            with self.subTest(where=where):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(FORK.format("haiku").encode())
                self.assertEqual(self.walks("deploy"), ("", 0))
                path.unlink()
                self.assertIn("in a nested folder", self.at("deploy"))

    def test_a_folder_made_after_the_start_refuses_no_settled_name(self):
        self.put(FORK.format("haiku").encode(), name="deploy")
        self.start()
        (self.web / "new").mkdir(parents=True)
        with self.newer(self.web, self.web.parent):
            self.assertEqual(self.at("deploy"), "")

    def test_a_skill_only_its_name_line_names_or_a_plugins_skill_by_its_name_is_refused(self):
        # Measured on 2.1.351 and 2.1.352: a nested copy ran over a project skill that only its `name` gave.
        folder = self.put(NAMED.format("deploy", "haiku").encode(), name="x").parent
        self.assertIn("in a nested folder", self.at("deploy"))
        shutil.rmtree(folder)
        root = self.plugin(self.other / "devp", "devp", "haiku")
        self.started(["claude", "--plugin-dir", str(root)])
        self.assertIn("in a nested folder", self.at("deploy"))
        self.assertEqual(self.at("devp:deploy"), "")

    def test_a_name_found_nowhere_is_refused(self):
        self.assertIn("surely runs for gamma", self.at("gamma"))

    def test_a_bundled_skill_runs_over_a_nested_copy_while_bundled_skills_are_on(self):
        # Measured on 2.1.351 and 2.1.352: the bundled skill ran over a nested one of its name, and with
        # disableBundledSkills in user or project settings the nested one ran.
        self.nested("simplify", "fable")
        self.assertEqual(self.walks("simplify"), ("", 0))
        for value in ("1", "true", "yes"):
            with self.subTest(value=value), mock.patch.dict(os.environ, {"CLAUDE_CODE_DISABLE_BUNDLED_SKILLS": value}):
                self.assertIn("in a nested folder", self.at("simplify"))
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_DISABLE_BUNDLED_SKILLS": "0"}):
            self.assertEqual(self.at("simplify"), "")
        files = {"user": self.home / "settings.json", "project": self.project / ".claude" / "settings.json",
                 "local": self.project / ".claude" / "settings.local.json"}
        for source, path in files.items():
            for data, verdict in (({"disableBundledSkills": True}, False), ({"disableBundledSkills": False}, True),
                                  ({"env": {"CLAUDE_CODE_DISABLE_BUNDLED_SKILLS": "1"}}, False)):
                with self.subTest(source=source, data=data):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(json.dumps(data).encode())
                    self.assertEqual(self.at("simplify") == "", verdict)
                    path.unlink()
        self.started(["claude", "--settings", '{"disableBundledSkills": true}'])
        self.assertIn("in a nested folder", self.at("simplify"))
        self.started(["claude"])
        files["user"].mkdir()  # a settings file that can't be read
        self.assertIn("in a nested folder", self.at("simplify"))

    def test_a_bundled_skill_another_switch_turns_off_or_none_lists_is_refused(self):
        for name, variable in (("loop", "CLAUDE_CODE_DISABLE_CRON"), ("claude-api", "CLAUDE_CODE_DISABLE_CLAUDE_API_SKILL")):
            with self.subTest(name=name):
                self.assertEqual(self.at(name), "")
                with mock.patch.dict(os.environ, {variable: "1"}):
                    self.assertIn("in a nested folder", self.at(name))
        for name in ("workflow-authoring", "plugin-authoring"):
            with self.subTest(name=name):
                self.assertIn("in a nested folder", self.at(name))

    def test_only_the_sources_setting_sources_names_turn_bundled_skills_off(self):
        # Measured on 2.1.351 and 2.1.352: disableBundledSkills in a source `--setting-sources` left out, "" included,
        # kept the bundled simplify over a nested one, and in `--settings` it still turned it off.
        self.nested("simplify", "fable")
        files = {"user": self.home / "settings.json", "project": self.project / ".claude" / "settings.json",
                 "local": self.project / ".claude" / "settings.local.json"}
        for source, path in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(json.dumps({"disableBundledSkills": True}).encode())
            others = ",".join(name for name in files if name != source)
            for given, runs in (("user,project,local", False), (source, False), (others, True), ("", True)):
                with self.subTest(source=source, given=given):
                    self.started(["claude", "-p", "--setting-sources", given])
                    self.assertEqual(self.at("simplify") == "", runs)
            path.unlink()
        self.started(["claude", "-p", "--setting-sources", "", "--settings", '{"disableBundledSkills": true}'])
        self.assertIn("in a nested folder", self.at("simplify"))
        self.started(["claude", "-p", "--setting-sources", "user,nonsense"])
        self.assertIn("in a nested folder", self.at("simplify"))

    def test_a_bundled_skill_that_forks_is_held_as_a_fork_that_names_no_model(self):
        # Measured on 2.1.351 and 2.1.352: the bundled code-review forked on the session's model, or on the one
        # CLAUDE_CODE_SUBAGENT_MODEL or a personal general-purpose agent file named; simplify ran inline.
        self.options(max_tier="opus")
        self.session_on("claude-fable-5-2")
        text = self.at("code-review")
        self.assertIn("Claude Code's bundled code-review forks", text)
        self.assertIn("on the session's model, fable", text)
        self.assertIn(skills.LET_MOD, text)
        self.assertEqual(self.at("simplify"), "")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_SUBAGENT_MODEL": "claude-haiku-5-5"}):
            self.assertEqual(self.at("code-review"), "")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_SUBAGENT_MODEL": "claude-fable-5-2"}):
            self.assertIn("CLAUDE_CODE_SUBAGENT_MODEL names", self.at("code-review"))
        self.agent(self.home, "general-purpose", "claude-haiku-5-5")
        self.assertEqual(self.at("code-review"), "")
        (self.home / "agents" / "general-purpose.md").unlink()
        self.session_on("claude-opus-5-5")
        self.assertEqual(self.at("code-review"), "")
        self.options(max_tier="none", min_tier="sonnet")
        self.session_on("claude-haiku-5-5")
        self.assertIn("haiku, below the min_tier", self.at("code-review"))
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_DISABLE_BUNDLED_SKILLS": "1"}):
            self.assertNotIn("bundled code-review forks", self.at("code-review"))
        self.options(max_tier="opus", min_tier="none")
        self.session_on("claude-fable-5-2")
        # Measured on 2.1.351 and 2.1.352: a personal or project skill of a bundled skill's name ran over it.
        self.put(FORK.format("haiku").encode(), self.home / "skills", name="code-review")
        self.assertEqual(self.at("code-review"), "")
        (self.home / "skills" / "code-review" / "SKILL.md").unlink()
        self.mod_ran()
        self.assertEqual(self.at("code-review"), "")

    def test_a_typed_bundled_skill_that_forks_is_held_too(self):
        self.options(max_tier="opus")
        self.session_on("claude-fable-5-2")

        def typed(name: str) -> dict | None:
            return hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "prompt": f"/{name}",
                                      "hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
                                      "command_name": name, "command_args": "", "command_source": "bundled"})
        search = mock.Mock(side_effect=skills._files)
        with mock.patch.object(skills, "_files", search):
            out = typed("code-review") or {}
            self.assertEqual(out.get("decision"), "block")
            self.assertIn("Claude Code's bundled code-review forks", out["reason"])
            self.assertIn("Change the session's model, or max_tier", out["reason"])
            self.assertIn("or let Model Router's mod run", out["reason"])
            self.assertIsNone(typed("simplify"))
            # Claude Code says it runs its own copy, so no nested copy or unread launch argument counts.
            self.nested("code-review", "fable")
            self.started(None)
            self.session_on("claude-opus-5-5")
            self.assertIsNone(typed("code-review"))
            self.session_on("claude-fable-5-2")
            self.mod_ran()
            self.assertIsNone(typed("code-review"))
            (store.data_dir() / "mods.json").unlink()
            self.options(max_tier="none")
            self.assertIsNone(typed("code-review"))
        self.assertEqual(search.call_count, 0)

    def test_a_plugins_skill_of_the_bundled_forks_name_leaves_the_bundled_fork_held(self):
        # Measured on 2.1.351 and 2.1.352: with a plugin's skill named code-review loaded, or installed and off, and with a
        # personal one --setting-sources leaves out, Claude Code ran its bundled fork on fable; a project command ran over it.
        self.options(max_tier="opus")
        self.session_on("claude-fable-5-2")
        for text in ("---\nname: code-review\ndescription: d\n---\nx\n",
                     "---\nname: code-review\ndescription: d\ncontext: fork\nmodel: claude-haiku-5-5\n---\nx\n"):
            with self.subTest(text=text):
                root = self.other / "rabbit"
                self.put(text.encode(), root / "skills", name="code-review")
                (root / ".claude-plugin").mkdir(exist_ok=True)
                (root / ".claude-plugin" / "plugin.json").write_bytes(json.dumps({"name": "rabbit"}).encode())
                self.started(["claude", "-p", "--plugin-dir", str(root)])
                self.assertIn("bundled code-review forks", self.at("code-review"))
                shutil.rmtree(root)
        cache = self.home / "plugins" / "cache" / "official" / "coderabbit" / "1.3.0"
        self.put(b"---\nname: code-review\ndescription: d\n---\nx\n", cache / "skills", name="code-review")
        self.installed(cache, "coderabbit@official")
        (self.home / "settings.json").write_bytes(json.dumps({"enabledPlugins": {"coderabbit@official": False}}).encode())
        self.started(["claude", "-p"])
        self.assertIn("bundled code-review forks", self.at("code-review"))
        self.put(b"---\ndescription: d\n---\nx\n", self.home / "skills", name="code-review")
        self.started(["claude", "-p", "--setting-sources", "project,local"])
        self.assertIn("bundled code-review forks", self.at("code-review"))
        self.started(["claude", "-p"])
        self.assertEqual(self.at("code-review"), "")
        shutil.rmtree(self.home / "skills" / "code-review")
        (self.project / ".claude" / "commands").mkdir(parents=True, exist_ok=True)
        (self.project / ".claude" / "commands" / "code-review.md").write_bytes(b"Review it.\n")
        self.assertEqual(self.at("code-review"), "")

    def test_a_start_copy_that_sets_disable_model_invocation_leaves_the_bundled_fork_held(self):
        # Measured on 2.1.351 and 2.1.352: a Skill call passed over such a personal or project skill, or project command,
        # to the bundled fork on fable. Typed, Claude Code expanded the copy itself.
        self.options(max_tier="opus")
        self.session_on("claude-fable-5-2")
        manual, plain = b"---\ndescription: d\ndisable-model-invocation: true\n---\nx\n", b"---\ndescription: d\n---\nx\n"
        command = self.project / ".claude" / "commands" / "code-review.md"
        command.parent.mkdir(parents=True, exist_ok=True)
        for path in (self.home / "skills" / "code-review" / "SKILL.md",
                     self.project / ".claude" / "skills" / "code-review" / "SKILL.md", command):
            with self.subTest(path=path.parent.name):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(manual)
                self.assertIn("bundled code-review forks", self.at("code-review"))
                out = hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "prompt": "/code-review",
                                         "hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
                                         "command_name": "code-review", "command_args": "", "command_source": "userSettings"})
                self.assertIsNone(out)
                path.write_bytes(plain)
                self.assertEqual(self.at("code-review"), "")
                path.unlink()

    def test_a_start_folder_changed_since_the_start_says_a_new_session_runs_its_copy_over_the_bundled_fork(self):
        self.options(max_tier="opus")
        self.session_on("claude-fable-5-2")
        self.put(b"---\ndescription: d\n---\nx\n", self.home / "skills", name="code-review")
        self.put(b"---\ndescription: d\n---\nx\n", self.home / "skills", name="other")
        self.assertEqual(self.at("code-review"), "")
        with self.newer(self.home / "skills"):
            text = self.at("code-review")
            self.assertIn("bundled code-review forks", text)
            self.assertIn("not a resumed one to run", text)

    def test_the_bundled_fork_called_in_a_subagent_says_what_clears_it(self):
        for cap in ("opus", "fable"):
            with self.subTest(cap=cap):
                self.options(max_tier=cap)
                self.session_on("claude-fable-5-2")
                text = self.at("code-review", agent_id="a1", agent_type="general-purpose")
                self.assertIn("CLAUDE_CODE_SUBAGENT_MODEL", text)
                self.assertIn(skills.NO_LIMIT, text)
                self.assertNotIn("change the session's model", text)
                self.assertIn("agent that called it", text)
                with mock.patch.dict(os.environ, {"CLAUDE_CODE_SUBAGENT_MODEL": "claude-haiku-5-5"}):
                    self.assertEqual(self.at("code-review", agent_id="a1", agent_type="general-purpose"), "")
                self.agent(self.home, "general-purpose", "claude-haiku-5-5")
                self.assertEqual(self.at("code-review", agent_id="a1", agent_type="general-purpose"), "")
                (self.home / "agents" / "general-purpose.md").unlink()

    def test_a_sync_round_moving_an_old_copy_into_the_trash_folder_unsettles_no_start_copy(self):
        self.nested(model="fable")
        self.put(FORK.format("haiku").encode(), self.home / "skills", name="deploy")
        self.put(FORK.format("haiku").encode(), name="build")
        trash = self.home / "skills" / ".trash"
        moved = trash / "1797771297473-90763-0a73-k9bi48" / "manual-qa-test-angles"
        moved.mkdir(parents=True)
        self.start()
        with self.newer(trash, moved.parent, moved):
            for name in ("deploy", "build", "simplify"):
                with self.subTest(name=name):
                    self.assertEqual(self.at(name), "")

    def test_a_bundled_skill_a_setting_a_feature_or_the_account_turns_on_says_so(self):
        # Both binaries hold these; a signed-in session offered the last six, which a probe can't switch on offline.
        names = ("workflow-authoring", "plugin-authoring", "schedule", "claude-in-chrome", "claude-approvals",
                 "eval-builder", "steward", "ship-local")
        for name in names:
            with self.subTest(name=name):
                text = self.at(name)
                self.assertIn(f"offers its bundled {name} only where", text)
                self.assertIn("a feature or the account turns it on", text)
        self.assertEqual(skills.GATED, set(names))
        self.assertIn("or a bundled skill every session offers", self.at("gamma"))

    def test_a_refusal_only_no_limit_or_the_mod_ends_says_to_set_both_limits_to_none(self):
        # Measured on 2.1.351 and 2.1.352: a nested haiku skill was refused under max_tier fable and ran under none.
        self.nested()
        self.options(max_tier="fable")
        text = self.at("deploy")
        self.assertTrue(text.endswith(f"Ask the user to {skills.LET_MOD}, or to {skills.NO_LIMIT}."), text)
        self.assertEqual(skills.NO_LIMIT, "set max_tier and min_tier to none in /config")
        self.assertNotIn("change max_tier", text)
        self.assertTrue(skills.RESTART.endswith(f", or to {skills.NO_LIMIT}."))
        out = hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "prompt": "/deploy",
                                 "hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
                                 "command_name": "deploy", "command_args": "", "command_source": "projectSettings"}) or {}
        self.assertTrue(out.get("reason", "").endswith(f", or {skills.NO_LIMIT}."), out)
        # A fork outside the limits says a limit that lets its model in helps.
        self.options(max_tier="sonnet")
        self.put(FORK.format("opus").encode(), name="deploy")
        self.assertIn("or max_tier or min_tier in /config.", self.at("deploy"))

    def test_a_bundled_name_a_project_skill_holds_is_judged_by_that_skill(self):
        # Measured on 2.1.351 and 2.1.352: a project or personal skill or command of a bundled skill's name ran over it.
        self.put(FORK.format("opus").encode(), name="simplify")
        self.assertIn("opus", self.at("simplify"))
        self.put(FORK.format("haiku").encode(), name="simplify")
        self.assertEqual(self.at("simplify"), "")

    def test_a_qualified_name_runs_only_where_a_surely_loaded_plugin_or_a_start_command_holds_it(self):
        # Measured on 2.1.351 and 2.1.352: plugin q's skill and a project command q/deploy.md ran as q:deploy over a
        # nested q/.claude/skills/deploy.
        self.nested(folder=self.project / "q")
        self.assertIn("folder:skill", self.at("q:deploy"))
        root = self.plugin(self.other / "q", "q", "haiku")
        self.started(["claude", "--plugin-dir", str(root)])
        self.assertEqual(self.walks("q:deploy"), ("", 0))
        self.assertIn("folder:skill", self.at("q:other"))
        self.started(["claude"])
        for base, verdict in ((self.project / ".claude", ""), (self.home, "")):
            with self.subTest(base=base.name):
                path = base / "commands" / "q" / "deploy.md"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(FORK.format("haiku").encode())
                self.assertEqual("deny" if self.at("q:deploy") else "", verdict)
                path.unlink()
        installed = self.plugin(self.home / "plugins" / "cache" / "mk" / "q" / "1.0", "q", "haiku")
        self.installed(installed, "q@mk")  # installed, but not switched on in enabledPlugins
        self.assertIn("folder:skill", self.at("q:deploy"))

    def test_a_colon_name_a_nested_name_line_may_hold_is_refused(self):
        # Measured on 2.1.351 and 2.1.352: a nested skill's `name` with a space right after a colon is offered by it.
        for name in ("q: deploy", "deploy:"):
            with self.subTest(name=name):
                self.assertIn("can give", self.at(name))

    def test_after_a_cd_the_start_folders_skill_still_runs_and_a_name_only_the_new_folder_holds_is_refused(self):
        # Measured on 2.1.351 and 2.1.352: after /cd every start source ran over the new folder's copy.
        self.put(FORK.format("haiku").encode(), name="deploy")
        self.nested(model="fable")
        self.nested("only", "haiku")
        self.assertEqual(self.at("deploy", self.web), "")
        self.assertIn("in a nested folder", self.at("only", self.web))
        out = self.other / "out"
        self.nested("only", "haiku", folder=out)
        self.assertIn("in a nested folder", self.at("only", out))

    def test_no_transcript_is_read_and_no_record_of_loads_is_kept(self):
        self.put(FORK.format("haiku").encode(), name="deploy")
        self.nested("only")
        unread = self.tmp.name  # a folder, which can't be read as a transcript
        for path in ("", unread, str(Path(self.tmp.name) / "none.jsonl")):
            with self.subTest(path=path):
                self.assertEqual(self.at("deploy", transcript_path=path), "")
                self.assertIn("in a nested folder", self.at("only", transcript_path=path))
        self.assertFalse((store.data_dir() / "nested-loads.json").exists())

    def test_a_typed_name_a_nested_copy_may_take_is_blocked(self):
        self.nested()
        self.put(FORK.format("haiku").encode(), name="root")
        for name, blocked in (("deploy", True), ("apps/web:deploy", True), ("root", False)):
            with self.subTest(name=name):
                out = hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "prompt": f"/{name}",
                                         "hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
                                         "command_name": name, "command_args": "", "command_source": "projectSettings"})
                self.assertEqual((out or {}).get("decision") == "block", blocked)


class AStartSourceClaudeCodeMayNotOffer(SessionPluginCase):
    """Without the mod, under a limit, a start skill or command settles a name only where nothing the hook can't rule out
    keeps Claude Code from offering it by that name: a `paths` key, a link, a frontmatter it drops, settings sources that
    leave it out, or another entry that leads to the same file. Measured on 2.1.351 and 2.1.352."""

    def setUp(self):
        super().setUp()
        (self.project / ".git").mkdir()
        self.web = self.project / "apps" / "web"
        self.put(FORK.format("opus").encode(), self.web / ".claude" / "skills", name="deploy")
        self.extra = self.other / "cli"

    def at(self, name: str) -> str:
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill",
                               "tool_input": {"skill": name}})
        spec = (out or {}).get("hookSpecificOutput") or {}
        return spec.get("permissionDecisionReason", "") if spec.get("permissionDecision") == "deny" else ""

    def places(self) -> dict:
        return {"start skill": self.project / ".claude" / "skills" / "deploy" / "SKILL.md",
                "personal skill": self.home / "skills" / "deploy" / "SKILL.md",
                "added skill": self.extra / ".claude" / "skills" / "deploy" / "SKILL.md",
                "start command": self.project / ".claude" / "commands" / "deploy.md",
                "personal command": self.home / "commands" / "deploy.md",
                "start command folder": self.project / ".claude" / "commands" / "deploy" / "SKILL.md"}

    def write(self, path: Path, text: str) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        return path

    def link(self, target: Path, at: Path) -> None:
        at.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.symlink(target, at, target_is_directory=target.is_dir())
        except (OSError, NotImplementedError):
            self.skipTest("no links here")

    def test_a_skill_held_back_for_paths_settles_nothing_and_a_commands_paths_holds_nothing_back(self):
        self.started(["claude", "-p", "--add-dir", str(self.extra)])
        conditional = FORK.format("haiku").replace("context:", "paths: \"src/**\"\ncontext:")
        for where, path in self.places().items():
            with self.subTest(where=where):
                self.write(path, conditional)
                text = self.at("deploy")
                if "skill" in where.split()[-1] and "folder" not in where:
                    self.assertIn("`paths`", text)
                else:
                    self.assertEqual(text, "")
                shutil.rmtree(path.parent) if path.name == "SKILL.md" else path.unlink()
        for key in ("Paths", "'paths'", "paths"):  # a quoted key is a shape the reader doesn't read at all
            with self.subTest(key=key):
                path = self.write(self.places()["start skill"], FORK.format("haiku").replace("context:", f"{key}: x\ncontext:"))
                self.assertIn("can't be read" if "'" in key else "`paths`", self.at("deploy"))
                path.unlink()

    def test_a_frontmatter_claude_code_may_drop_settles_nothing(self):
        for front, dropped in (("x: &a v\nk: *a\n", True), ("k: [*a]\n", True), ("x: &a v\n", False),
                               ("note: says *this*\n", False), ("pad: " + "x" * 30000 + "\n", True)):
            for where in ("start skill", "start command"):
                with self.subTest(front=front[:20], where=where):
                    path = self.write(self.places()[where], FORK.format("haiku").replace("context:", front + "context:"))
                    self.assertEqual(bool(self.at("deploy")), dropped)
                    path.unlink()

    def test_another_entry_leading_to_the_same_file_settles_nothing_and_a_lone_link_does(self):
        start = self.write(self.places()["start skill"], FORK.format("haiku"))
        self.assertEqual(self.at("deploy"), "")
        for at in (self.project / ".claude" / "skills" / "aaa", self.home / "skills" / "aaa"):
            with self.subTest(at=at.parent.parent.name):
                self.link(start.parent, at)
                self.assertIn("leads to the same file", self.at("deploy"))
                at.unlink()
        moved = self.other / "shared" / "deploy"
        shutil.move(str(start.parent), str(moved))
        self.link(moved, start.parent)
        self.assertEqual(self.at("deploy") == "", skills.LINKS_FOLLOWED)
        start.parent.unlink()
        command = self.write(self.places()["start command"], FORK.format("haiku"))
        self.link(command, command.parent / "aaa.md")
        self.assertIn("leads to the same file", self.at("deploy"))

    def test_only_an_entry_a_link_or_a_hard_link_may_lead_to_is_read_for_its_file(self):
        root = Path(os.path.realpath(self.tmp.name)) / "real" / "skills"
        for name in ("deploy", "plain", "hard"):
            self.write(root / name / "SKILL.md", PLAIN)
        commands = self.write(root.parent / "commands" / "q" / "x.md", PLAIN).parent.parent
        self.link(root / "deploy", root / "aaa")
        self.link(commands / "q", commands / "r")
        self.assertEqual({name: via for name, _, via in skills._entries(root, "skills")[0]},
                         {"deploy": False, "plain": False, "hard": False, "aaa": True})
        self.assertEqual({name: via for name, _, via in skills._entries(commands, "commands")[0]},
                         {"q:x": False, "r:x": True})
        roots = [(root, "skills"), (commands, "commands")]
        self.assertEqual(skills._alone(root / "deploy" / "SKILL.md", "deploy", roots, None), "twin")
        self.assertEqual(skills._alone(commands / "q" / "x.md", "q:x", roots, None), "twin")
        self.assertEqual(skills._alone(root / "plain" / "SKILL.md", "plain", roots, None), "")
        try:
            os.link(root / "hard" / "SKILL.md", root.parent / "elsewhere.md")
        except (OSError, NotImplementedError):
            self.skipTest("no hard links here")
        self.assertEqual(skills._alone(root / "hard" / "SKILL.md", "hard", roots, None), "twin")

    def test_a_start_folder_read_before_the_copy_changed_since_settles_nothing(self):
        command = self.write(self.places()["start command"], FORK.format("haiku"))
        personal = self.write(self.places()["personal command"].with_name("other.md"), PLAIN).parent
        sub = self.write(command.parent / "q" / "x.md", PLAIN).parent
        self.assertEqual(self.at("deploy"), "")
        shown = "/".join((".claude", "commands", "q"))  # refusals show paths with forward slashes
        for folder, said in ((personal, "changed after this session started"),
                             (sub, f"{shown}, which Claude Code read at the start, changed since")):
            with self.subTest(folder=folder.name), self.newer(folder):
                text = self.at("deploy")
                self.assertIn(said, text)
                self.assertIn("start a new Claude Code session", text)

    def test_a_skills_folder_that_is_a_link_still_settles(self):
        shared = self.other / "shared"
        self.write(shared / "deploy" / "SKILL.md", FORK.format("haiku"))
        self.link(shared, self.project / ".claude" / "skills")
        self.assertEqual(self.at("deploy"), "")

    def test_setting_sources_decide_which_start_folders_settle(self):
        personal = self.write(self.places()["personal skill"], FORK.format("haiku"))
        start = self.write(self.places()["start skill"], FORK.format("haiku"))
        cases = (("user,project,local", "", ""), ("project", "deny", ""), ("project,local", "deny", ""),
                 ("user", "", "deny"), ("user,local", "", "deny"), ("", "deny", "deny"), ("local", "deny", "deny"),
                 ("user,nonsense", "deny", "deny"))
        for value, personal_verdict, start_verdict in cases:
            for path, verdict in ((personal, personal_verdict), (start, start_verdict)):
                with self.subTest(value=value, where=path.parent.parent.parent.name):
                    other = start if path == personal else personal
                    other.rename(other.with_name("x.md"))
                    try:
                        self.started(["claude", "--setting-sources", value])
                        self.assertEqual("deny" if self.at("deploy") else "", verdict)
                    finally:
                        other.with_name("x.md").rename(other)
        self.started(None)  # as on Windows
        self.assertIn("launch arguments can't be read for sure", self.at("deploy"))

    def test_a_managed_lock_to_plugins_settles_nothing(self):
        managed = Path(self.tmp.name) / "managed-settings.json"
        self.write(self.places()["start skill"], FORK.format("haiku"))
        with mock.patch.object(settings, "MANAGED_SETTINGS", (str(managed),)):
            for value, locked in ((True, True), (["skills"], True), (["hooks"], False), (False, False), ("x", True),
                                  ([1], True)):
                with self.subTest(value=value):
                    managed.write_bytes(json.dumps({"strictPluginOnlyCustomization": value}).encode())
                    self.assertEqual(bool(self.at("deploy")), locked)
            managed.write_bytes(json.dumps({"policyHelper": {"path": "/x"}}).encode())
            self.assertIn("managed setting", self.at("deploy"))
            managed.unlink()
            remote = store.claude_home() / "remote-settings.json"
            for text, locked in ((b"{}", False), (b'{"strictPluginOnlyCustomization": ["skills"]}', True), (b"{", False)):
                with self.subTest(remote=text):
                    remote.parent.mkdir(parents=True, exist_ok=True)
                    remote.write_bytes(text)
                    self.assertEqual(bool(self.at("deploy")), locked)
            # A registry the hook can't read may hold the lock.
            with mock.patch.object(settings, "REGISTRY", True), mock.patch.dict(sys.modules, {"winreg": None}):
                self.assertTrue(self.at("deploy"))

    def test_managed_settings_a_host_passes_at_launch_settle_nothing(self):
        # Measured on 2.1.351 and 2.1.352: a plugin lock passed this way drops personal and project skills.
        self.write(self.places()["start skill"], FORK.format("haiku"))
        self.started(["claude", "-p"])
        self.assertEqual(self.at("deploy"), "")
        for args in (["--managed-settings", "{}"], ["--managed-settings={}"],
                     ["--managed-settings-in-initialize", "--await-initialize"]):
            with self.subTest(args=args):
                self.started(["claude", "-p", *args])
                self.assertIn("or --managed-settings-in-initialize", self.at("deploy"))

    def test_with_the_mod_a_start_copy_claude_code_may_hold_back_shadows_as_without_the_strict_rule(self):
        with mock.patch.object(session, "mod_runs", lambda *a: True):
            for front in ('paths: "src/**"\n', "x: &a v\nk: *a\n"):
                with self.subTest(front=front):
                    self.write(self.places()["start skill"], FORK.format("haiku").replace("context:", front + "context:"))
                    self.assertEqual(self.at("deploy"), "")

    def test_an_added_folders_source_settles_only_in_a_print_session_outside_connector_downloads(self):
        self.write(self.places()["added skill"], FORK.format("haiku"))
        self.started(["claude", "-p", "--add-dir", str(self.extra)])
        self.assertEqual(self.at("deploy"), "")
        self.started(["claude", "--add-dir", str(self.extra)])
        self.assertIn("--add-dir folder", self.at("deploy"))
        downloads = self.other / "connector-downloads" / "cli"
        shutil.move(str(self.extra), str(downloads))
        self.started(["claude", "-p", "--add-dir", str(downloads)])
        self.assertIn("connector-downloads", self.at("deploy"))

    def test_a_worktrees_main_checkout_and_a_command_folders_skill_settle_a_bare_name(self):
        main = self.project
        (main / ".git" / "worktrees" / "w1").mkdir(parents=True)
        (main / ".git" / "worktrees" / "w1" / "commondir").write_bytes(b"../..\n")
        tree = self.other / "w1"
        tree.mkdir(parents=True)
        (tree / ".git").write_bytes(b"gitdir: " + str(main / ".git" / "worktrees" / "w1").encode("utf-8") + b"\n")
        self.put(FORK.format("opus").encode(), tree / "apps" / ".claude" / "skills", name="wt")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            for path in (main / ".claude" / "skills" / "wt" / "SKILL.md", main / ".claude" / "commands" / "wt.md"):
                with self.subTest(path=path.parent.name):
                    self.write(path, FORK.format("haiku"))
                    out = hooks.pre_skill({"session_id": "s1", "cwd": str(tree), "tool_name": "Skill",
                                           "tool_input": {"skill": "wt"}})
                    self.assertIsNone(out)
                    shutil.rmtree(path.parent) if path.name == "SKILL.md" else path.unlink()
        self.write(self.places()["start command folder"], FORK.format("haiku"))
        self.assertEqual(self.at("deploy"), "")

    def test_a_personal_or_added_command_below_its_folder_settles_a_colon_name(self):
        nested = self.put(FORK.format("haiku").encode(), self.project / "q" / ".claude" / "skills", name="deploy")
        self.put(FORK.format("opus").encode(), self.project / "r" / ".claude" / "skills", name="ship")
        self.started(["claude", "-p", "--add-dir", str(self.extra)])
        self.assertIn("folder:skill", self.at("q:deploy"))
        nested.write_bytes(FORK.format("opus").encode())  # the command runs over it, so it refuses nothing
        self.write(self.home / "commands" / "q" / "deploy.md", FORK.format("haiku"))
        self.write(self.extra / ".claude" / "commands" / "r" / "ship.md", FORK.format("haiku"))
        self.assertEqual(self.at("q:deploy"), "")
        self.assertEqual(self.at("r:ship"), "")
        self.write(self.extra / ".claude" / "skills" / "ship" / "SKILL.md", FORK.format("haiku"))
        self.assertIn("folder:skill", self.at("cli:ship"))  # a nested `cli:ship` ran over it

    def test_a_plugin_skill_claude_code_may_drop_holds_no_colon_name(self):
        self.put(FORK.format("opus").encode(), self.project / "q" / ".claude" / "skills", name="deploy")
        first = self.plugin(self.other / "r", "r", "haiku")
        second = self.other / "q"
        (second / ".claude-plugin").mkdir(parents=True)
        (second / ".claude-plugin" / "plugin.json").write_bytes(b'{"name": "q"}')
        self.write(second / "skills" / "deploy" / "SKILL.md", FORK.format("haiku"))
        self.started(["claude", "--plugin-dir", str(first), "--plugin-dir", str(second)])
        self.assertEqual(self.at("q:deploy"), "")
        path = second / "skills" / "deploy" / "SKILL.md"
        # Then the nested copy, which ran live, is the one judged.
        path.write_bytes(FORK.format("haiku").replace("context:", "x: &a v\nk: *a\ncontext:").encode())
        self.assertIn("q/.claude/skills/deploy", self.at("q:deploy"))
        shutil.rmtree(second / "skills" / "deploy")
        self.link(first / "skills" / "deploy", second / "skills" / "deploy")
        self.assertIn("q/.claude/skills/deploy", self.at("q:deploy"))
        shutil.rmtree(self.project / "q")
        self.assertIn("leads to the same file", self.at("q:deploy"))

    def test_a_colon_name_only_a_space_or_nothing_follows_is_refused_and_any_other_is_not_walked(self):
        for name in ("q: deploy", "deploy:"):
            with self.subTest(name=name):
                self.assertIn("can give", self.at(name))
        self.assertIn("the skill q: deploy", self.at("q: deploy"))
        for name in ("q:\u00e9x", "q:\tx", "q:\u00a0x"):
            with self.subTest(name=name):
                self.assertNotIn("can give", self.at(name))

    def test_a_bundled_skill_settles_only_where_every_switch_reads(self):
        self.put(FORK.format("opus").encode(), self.web / ".claude" / "skills", name="simplify")
        self.assertEqual(self.at("simplify"), "")
        self.started(None)  # as on Windows, where --settings and the registry can't be read
        self.assertIn("only while bundled skills are on", self.at("simplify"))
        self.started(["claude"])
        folder = Path(self.tmp.name) / "managed"
        folder.mkdir()
        drop = folder / "managed-settings.d"
        drop.mkdir()
        plist = folder / "com.anthropic.claudecode.plist"
        files = (str(folder / "managed-settings.json"), str(drop), str(plist))
        import plistlib
        with mock.patch.object(settings, "MANAGED_SETTINGS", files):
            self.assertEqual(self.at("simplify"), "")
            for path, data in ((folder / "managed-settings.json", {"disableBundledSkills": True}),
                               (drop / "10-x.json", {"env": {"CLAUDE_CODE_DISABLE_BUNDLED_SKILLS": "1"}}),
                               (folder / "managed-settings.json", {"policyHelper": {"path": "/bin/x"}})):
                with self.subTest(path=path.name, data=data):
                    path.write_bytes(json.dumps(data).encode())
                    self.assertTrue(self.at("simplify"))
                    path.unlink()
            plist.write_bytes(plistlib.dumps({"disableBundledSkills": True}))
            self.assertTrue(self.at("simplify"))
            plist.unlink()
            remote = store.claude_home() / "remote-settings.json"
            remote.parent.mkdir(parents=True, exist_ok=True)
            for text, off in ((b"{}", False), (b'{"settings": {"disableBundledSkills": true}}', True)):
                with self.subTest(remote=text):
                    remote.write_bytes(text)
                    self.assertEqual(bool(self.at("simplify")), off)

    def test_a_bundled_skill_under_a_managed_settings_launch_option_is_refused(self):
        # The managed settings a host passes this way may turn bundled skills off, and the router doesn't read them.
        self.put(FORK.format("opus").encode(), self.web / ".claude" / "skills", name="simplify")
        for args in (["--managed-settings", "{}"], ["--managed-settings={}"],
                     ["--managed-settings-in-initialize", "--await-initialize"]):
            with self.subTest(args=args):
                self.started(["claude", "-p", *args])
                self.assertIn("only while bundled skills are on", self.at("simplify"))
                self.assertFalse(settings.bundled_on(self.project, ("CLAUDE_CODE_DISABLE_BUNDLED_SKILLS",), {}))

    def test_the_bundled_check_reads_the_runs_settings_cache(self):
        self.put(FORK.format("opus").encode(), self.web / ".claude" / "skills", name="simplify")
        seen = []
        real = settings.bundled_on

        def spy(project, variables, read=None):
            seen.append(read)
            return real(project, variables, read)
        with mock.patch.object(settings, "bundled_on", spy):
            self.at("simplify")
        self.assertTrue(seen and all(isinstance(read, dict) for read in seen))

    def test_a_typed_mcp_prompt_is_not_held(self):
        out = hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "prompt": "/mcp__srv__review",
                                 "hook_event_name": "UserPromptExpansion", "expansion_type": "mcp_prompt",
                                 "command_name": "mcp__srv__review", "command_args": "", "command_source": "mcp"})
        self.assertIsNone(out)


@unittest.skipIf(os.name == "nt", "a symlink needs a privilege on Windows, and links there stay refused")
class AStartCopyReachedThroughALink(SessionPluginCase):
    """Off Windows, a start, personal or `--add-dir` skill or command reached through links holds its name where each
    link leads on to a regular file outside /dev, /proc and /sys, and nothing on either way changed since the start.
    Measured on 2.1.351 and 2.1.352: six link shapes ran the linked copy over a loaded nested one, and a dangling link
    or one to /dev/null fell through to the nested copy."""

    def setUp(self):
        super().setUp()
        (self.project / ".git").mkdir()
        self.put(FORK.format("fable").encode(), self.project / "apps" / "web" / ".claude" / "skills", name="deploy")
        self.dot = self.other / "dot"

    def write(self, path: Path, model: str = "haiku") -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(FORK.format(model).encode())
        return path

    def link(self, target: Path | str, at: Path) -> Path:
        at.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, at)
        return at

    def after_the_start(self) -> None:
        """The session started now: what changes from here on changed after it."""
        self.began(time.time() + 0.05)
        time.sleep(0.1)

    def test_a_skill_folder_link_in_your_folder_the_projects_or_an_added_one_runs_its_target(self):
        extra = self.other / "cli"
        self.started(["claude", "-p", "--add-dir", str(extra)])
        for at in (self.home / "skills" / "deploy", self.project / ".claude" / "skills" / "deploy",
                   extra / ".claude" / "skills" / "deploy"):
            with self.subTest(at=at.parent.parent.parent.name):
                target = self.write(self.dot / "deploy" / "SKILL.md").parent
                self.link(target, at)
                self.assertEqual(self.asked("deploy"), "")
                self.write(target / "SKILL.md", "opus")
                self.assertIn("opus", self.asked("deploy"))
                at.unlink()
                shutil.rmtree(target)

    def test_a_skill_file_link_runs_its_target(self):
        self.link(self.write(self.dot / "deploy.md"), self.home / "skills" / "deploy" / "SKILL.md")
        self.assertEqual(self.asked("deploy"), "")

    def test_a_link_for_the_whole_skills_folder_runs_its_target(self):
        self.write(self.dot / "skills" / "deploy" / "SKILL.md")
        self.link(self.dot / "skills", self.home / "skills")
        self.assertEqual(self.asked("deploy"), "")

    def test_a_relative_link_runs_its_target(self):
        self.write(self.project / "tools" / "skills" / "deploy" / "SKILL.md")
        self.link(os.path.join("..", "..", "tools", "skills", "deploy"), self.project / ".claude" / "skills" / "deploy")
        self.assertEqual(self.asked("deploy"), "")

    def test_a_chain_runs_its_target_and_one_longer_than_the_router_follows_holds_nothing(self):
        hop = self.link(self.write(self.dot / "real" / "deploy" / "SKILL.md").parent, self.dot / "hop")
        at = self.link(hop, self.home / "skills" / "deploy")
        self.assertEqual(self.asked("deploy"), "")
        at.unlink()
        for n in range(skills.LINK_HOPS):
            hop = self.link(hop, self.dot / f"hop{n}")
        self.link(hop, at)
        self.assertIn("more than", self.asked("deploy"))

    def test_the_refusal_names_only_the_reason_that_applied(self):
        real = self.write(self.dot / "real" / "deploy" / "SKILL.md").parent
        at = self.link(real, self.home / "skills" / "deploy")
        with mock.patch.object(skills, "DEVICES", (os.path.realpath(self.dot),)):
            text = self.asked("deploy")
        self.assertIn("leads into", text)
        self.assertNotIn("Windows", text)
        self.assertNotIn("more than", text)
        with mock.patch.object(skills, "LINKS_FOLLOWED", False):
            text = self.asked("deploy")
        self.assertIn("on Windows", text)
        self.assertNotIn("leads into", text)
        at.unlink()
        hop = real
        for n in range(skills.LINK_HOPS + 1):
            hop = self.link(hop, self.dot / f"hop{n}")
        self.link(hop, at)
        text = self.asked("deploy")
        self.assertIn("more than", text)
        self.assertNotIn("Windows", text)
        self.assertNotIn("leads into", text)

    def test_a_command_file_link_runs_its_target(self):
        self.link(self.write(self.dot / "deploy.md"), self.home / "commands" / "deploy.md")
        self.assertEqual(self.asked("deploy"), "")

    def test_a_dangling_link_a_device_or_a_fifo_holds_nothing(self):
        at = self.home / "skills" / "deploy" / "SKILL.md"
        targets = {"dangling": self.dot / "missing.md", "device": Path(os.devnull)}
        if hasattr(os, "mkfifo"):
            self.dot.mkdir(parents=True)
            os.mkfifo(self.dot / "fifo")
            targets["fifo"] = self.dot / "fifo"
        for kind, target in targets.items():
            with self.subTest(kind=kind):
                self.link(target, at)
                self.assertEqual(self.verdict("deploy"), "deny")
                at.unlink()
        at.parent.rmdir()
        self.link(self.dot / "gone", at.parent)
        self.assertEqual(self.verdict("deploy"), "deny")

    def test_a_loop_holds_nothing(self):
        self.dot.mkdir(parents=True)
        self.link(self.dot / "b", self.dot / "a")
        self.link(self.dot / "a", self.dot / "b")
        self.link(self.dot / "a", self.home / "skills" / "deploy")
        self.assertEqual(self.verdict("deploy"), "deny")

    @unittest.skipUnless(os.path.isfile("/proc/self/status"), "this system has no /proc")
    def test_a_link_into_proc_holds_nothing(self):
        self.link("/proc/self/status", self.home / "skills" / "deploy" / "SKILL.md")
        self.assertIn("/proc", self.asked("deploy"))

    def test_a_link_into_a_device_folder_holds_nothing(self):
        self.link(self.write(self.dot / "deploy.md"), self.home / "skills" / "deploy" / "SKILL.md")
        self.assertEqual(self.asked("deploy"), "")
        with mock.patch.object(skills, "DEVICES", (os.path.realpath(self.dot),)):
            self.assertIn("/proc", self.asked("deploy"))

    def test_another_name_leading_to_the_same_file_holds_nothing(self):
        target = self.write(self.dot / "deploy" / "SKILL.md").parent
        self.link(target, self.home / "skills" / "deploy")
        self.assertEqual(self.asked("deploy"), "")
        self.link(target, self.home / "skills" / "ship")
        self.assertIn("same file", self.asked("deploy"))

    def test_an_edit_to_the_target_after_the_start_refuses(self):
        target = self.write(self.dot / "deploy.md")
        self.link(target, self.home / "skills" / "deploy" / "SKILL.md")
        self.assertEqual(self.asked("deploy"), "")
        with self.newer(Path(os.path.realpath(target))):
            self.assertIn("changed since", self.asked("deploy"))
        self.after_the_start()
        self.assertEqual(self.asked("deploy"), "")
        self.write(target)
        self.assertEqual(self.verdict("deploy"), "deny")

    def test_a_folder_swapped_in_on_the_targets_way_refuses_and_a_file_beside_it_does_not(self):
        self.write(self.dot / "deploy" / "SKILL.md")
        spare = self.write(self.other / "spare" / "deploy" / "SKILL.md").parent.parent
        self.link(self.dot / "deploy", self.home / "skills" / "deploy")
        self.assertEqual(self.asked("deploy"), "")
        self.after_the_start()
        (self.other / "note.txt").write_bytes(b"x")
        self.assertEqual(self.asked("deploy"), "")
        os.rename(self.dot, self.other / "old")
        os.rename(spare, self.dot)
        self.assertIn("changed since", self.asked("deploy"))

    def test_a_link_on_the_way_pointed_elsewhere_after_the_start_refuses(self):
        first = self.write(self.dot / "a" / "deploy" / "SKILL.md").parent
        second = self.write(self.dot / "b" / "deploy" / "SKILL.md").parent
        hop = self.link(first, self.dot / "hop")
        self.link(hop, self.home / "skills" / "deploy")
        self.assertEqual(self.asked("deploy"), "")
        self.after_the_start()
        hop.unlink()
        self.link(second, hop)
        self.assertIn("changed since", self.asked("deploy"))

    def test_the_skill_folder_link_pointed_elsewhere_after_the_start_refuses(self):
        at = self.link(self.write(self.dot / "a" / "deploy" / "SKILL.md").parent, self.home / "skills" / "deploy")
        second = self.write(self.dot / "b" / "deploy" / "SKILL.md").parent
        self.assertEqual(self.asked("deploy"), "")
        self.after_the_start()
        at.unlink()
        self.link(second, at)
        self.assertIn("deploy changed", self.asked("deploy"))

    def test_with_the_start_record_a_link_still_runs_and_a_swap_still_refuses(self):
        self.link(self.write(self.dot / "deploy" / "SKILL.md").parent, self.home / "skills" / "deploy")
        spare = self.write(self.other / "spare" / "deploy" / "SKILL.md").parent.parent
        self.start()
        self.assertEqual(self.asked("deploy"), "")
        self.after_the_start()
        os.rename(self.dot, self.other / "old")
        os.rename(spare, self.dot)
        self.assertIn("changed since", self.asked("deploy"))

    def test_on_windows_a_link_still_holds_nothing(self):
        self.link(self.write(self.dot / "deploy" / "SKILL.md").parent, self.home / "skills" / "deploy")
        with mock.patch.object(skills, "LINKS_FOLLOWED", False):
            self.assertIn("Windows", self.asked("deploy"))
        self.assertEqual(self.asked("deploy"), "")


@unittest.skipIf(os.name == "nt", "a symlink needs a privilege on Windows, and links there stay refused")
class ChurnAboveALinkTarget(SessionPluginCase):
    """Ordinary changes in the folders above a linked skill's target, after a session start that recorded them, leave
    it running; a folder swapped in still refuses."""

    def setUp(self):
        super().setUp()
        self.options(max_tier="opus")
        self.session_on("claude-fable-5-2")
        (self.project / ".git").mkdir()

    def layout(self, target: Path) -> Path:
        """A haiku fork at target/deploy/SKILL.md, reached by a link from your skills folder, and a session start."""
        (target / "deploy").mkdir(parents=True)
        (target / "deploy" / "SKILL.md").write_bytes(FORK.format("haiku").encode())
        (self.home / "skills").mkdir(parents=True, exist_ok=True)
        os.symlink(target / "deploy", self.home / "skills" / "deploy")
        time.sleep(0.05)
        self.began(time.time())
        self.start()
        time.sleep(0.05)
        self.assertEqual(self.asked("deploy"), "")
        return target

    def test_a_swap_file_beside_the_dotfiles_and_a_new_entry_in_the_home_folder_run(self):
        dot = self.layout(self.other / "dotfiles" / "claude" / "skills").parent.parent
        (dot / ".zshrc.swp").write_text("x")
        (self.other / ".zsh_history.new").write_text("x")
        self.assertEqual(self.asked("deploy"), "")

    def test_a_new_clone_beside_a_skills_repository_runs(self):
        code = self.layout(self.other / "code" / "skills-repo").parent
        (code / "newrepo").mkdir()
        (self.other / ".zsh_history.new").write_text("x")
        self.assertEqual(self.asked("deploy"), "")

    def test_writes_in_the_repository_a_skill_links_into_run(self):
        repo = self.layout(self.other / "code" / "app" / ".claude" / "skills").parent.parent
        (repo / ".claude" / "settings.local.json").write_text("{}")
        (repo / "notes.md").write_text("x")
        self.assertEqual(self.asked("deploy"), "")

    def test_a_project_link_with_new_files_in_tools_and_at_the_top_runs(self):
        (self.project / "tools" / "skills" / "deploy").mkdir(parents=True)
        (self.project / "tools" / "skills" / "deploy" / "SKILL.md").write_bytes(FORK.format("haiku").encode())
        (self.project / ".claude" / "skills").mkdir(parents=True)
        os.symlink(os.path.join("..", "..", "tools", "skills", "deploy"), self.project / ".claude" / "skills" / "deploy")
        time.sleep(0.05)
        self.began(time.time())
        self.start()
        time.sleep(0.05)
        (self.project / "tools" / "lint.sh").write_text("x")
        (self.project / "TODO.md").write_text("x")
        (self.project.parent / "other-repo").mkdir()
        self.assertEqual(self.asked("deploy"), "")

    def test_a_target_in_a_config_folder_claude_code_writes_as_it_starts_runs(self):
        (self.home / "my-skills" / "deploy").mkdir(parents=True)
        (self.home / "my-skills" / "deploy" / "SKILL.md").write_bytes(FORK.format("haiku").encode())
        (self.home / "skills").mkdir(parents=True, exist_ok=True)
        os.symlink(self.home / "my-skills" / "deploy", self.home / "skills" / "deploy")
        time.sleep(0.05)
        self.began(time.time())
        time.sleep(0.05)
        (self.home / ".claude.json").write_text("{}")
        (self.home.parent / ".zsh_history.new").write_text("x")
        self.start()
        time.sleep(0.05)
        (self.home / "my-skills" / "new-skill").mkdir()
        self.assertEqual(self.asked("deploy"), "")

    def test_a_folder_swapped_in_above_the_target_still_refuses(self):
        dot = self.layout(self.other / "dotfiles" / "claude" / "skills").parent.parent
        spare = self.other / "spare"
        (spare / "claude" / "skills" / "deploy").mkdir(parents=True)
        (spare / "claude" / "skills" / "deploy" / "SKILL.md").write_bytes(FORK.format("haiku").encode())
        os.rename(dot, self.other / "old")
        os.rename(spare, dot)
        self.assertIn("changed", self.asked("deploy"))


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
    def setUp(self):
        super().setUp()
        self.lenient()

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
                with mock.patch.object(skills.launch, "AHEAD_NS", FAR):
                    self.assertAlmostEqual(skills.launch.changed_by(info), ns / 1e9 + early + slack, places=6)

    def test_a_time_ahead_of_the_status_time_counts_only_where_no_status_time_is_kept(self):
        second, slack = 1_797_000_001 * 10**9 + 1, skills.launch._START_SLACK
        ahead, ordinary = second + 13 * 3600 * 10**9, second + 2 * 10**9
        for written, changed, status, counts in (
                (ahead, second, True, second), (ahead, second, False, ahead), (ordinary, second, True, ordinary),
                (second, ordinary, True, ordinary), (ahead, 0, True, ahead)):
            with self.subTest(written=written, changed=changed, status=status):
                info = types.SimpleNamespace(st_mtime_ns=written, st_ctime_ns=changed)
                self.assertAlmostEqual(skills.launch.changed_by(info, status), counts / 1e9 + slack, places=5)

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
        self.set_times_count()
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
        self.set_times_count()
        for second, after, changed in ((odd, 0.4, True), (odd, 1.5, False), (odd + 1, 1.5, True), (odd + 1, 2.5, False)):
            with self.subTest(second=second, after=after):
                os.utime(path, ns=(second * 10**9, second * 10**9))
                self.assertEqual((skills.agents._changed(path, second + after), skills.agents._since(path, second + after)),
                                 (changed, changed))


@unittest.skipIf(os.name == "nt", "Windows has no status change time")
class AFileDatedAheadBeforeTheStart(SessionPluginCase):
    """A file whose modified time is ahead of the clock, as an unzip of a package made in a time zone ahead leaves it, and
    that nothing changed since Claude Code started is what Claude Code read, under a limit and with no mod too."""

    def dated(self, *paths: Path) -> None:
        ahead = time.time() + 13 * 3600
        for path in paths:
            os.utime(path, (ahead, ahead))

    def test_a_skill_or_command_runs_and_is_refused_once_it_changed(self):
        command = self.project / ".claude" / "commands" / "deploy.md"
        command.parent.mkdir(parents=True)
        root = self.plugin(self.other / "q", "q", "haiku")
        self.started(["claude", "--plugin-dir", str(root)])
        for name, path in (("deploy", self.project / ".claude" / "skills" / "deploy" / "SKILL.md"), ("deploy", command),
                           ("deploy", self.home / "skills" / "deploy" / "SKILL.md"),
                           ("q:deploy", root / "skills" / "deploy" / "SKILL.md")):
            path.parent.mkdir(parents=True, exist_ok=True)
            for text in (PLAIN, FORK.format("haiku")):
                with self.subTest(path=str(path)[-40:], text=text[:24]):
                    path.write_bytes(text.encode())
                    self.dated(path, path.parent)
                    self.began(time.time() + 60)
                    self.assertEqual(self.asked(name), "")
                    with mock.patch.object(store, "now", return_value=time.time() + 14 * 3600):
                        self.assertEqual(self.asked(name), "")
                    self.began(time.time() - 60)
                    self.assertIn("start a new Claude Code session", self.asked(name))
            path.unlink()
            if path.name == "SKILL.md":
                path.parent.rmdir()

    def test_an_agent_file_and_a_settings_file_read_as_unchanged(self):
        path = self.project / "fast.md"
        path.write_bytes(b"x")
        self.dated(path)
        for began, changed in ((time.time() + 60, False), (time.time() - 60, True)):
            with self.subTest(changed=changed):
                self.assertEqual((skills.agents._changed(path, began), skills.agents._since(path, began),
                                  settings._touched(path, began)), (changed,) * 3)


class AWorktreeTheSessionMade(SessionPluginCase):
    """Claude Code makes a `--worktree` session's worktree, and the main checkout's .claude/worktrees with it, under a
    second before the session start (2.1.352), so what that start finds there counts as read, and a change counts after
    the record is kept."""
    def setUp(self):
        super().setUp()
        self.lenient()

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
        at = json.loads((store.data_dir() / "agent-folders.json").read_text())["499994242"]["_at"]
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
        entry = json.loads((store.data_dir() / "agent-folders-499994242.json").read_text())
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
        self.lenient()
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
                # Arguments read unsure may hold --setting-sources, which can leave the project's skills unloaded.
                self.assertEqual(self.verdict("forky"), "deny" if argv is UNSURE else "")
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
    def setUp(self):
        super().setUp()
        self.lenient()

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
    def setUp(self):
        super().setUp()
        self.lenient()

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
    def setUp(self):
        super().setUp()
        self.lenient()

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

    def test_a_personal_skill_of_the_name_settles_nothing(self):
        # Claude Code may skip a skill of a name the account syncs, so the synced copy is judged.
        self.synced("opus")
        self.put(FORK.format("haiku").encode(), store.claude_home() / "skills", name="zulu")
        self.assertIn("opus", self.asked("zulu"))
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
        self.lenient()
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
        self.set_times_count()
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
        self.set_times_count()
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
        self.unguarded()
        self.held()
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
        self.unguarded()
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


class AnInstallClaudeCodeNeverLoadsHere(SessionPluginCase):
    """Claude Code loads a `project` or `local` install only in the repository its `projectPath` is in, any worktree of it
    included, and a plugin `enabledPlugins` switches off not at all (measured on 2.1.351, 2.1.352 and 2.1.354 with plugins
    from a git marketplace). Such a copy is not judged, and leaves the one that loads as sure as it is alone."""

    def setUp(self):
        super().setUp()
        (self.project / ".git").mkdir()
        self.cache = self.home / "plugins" / "cache" / "market" / "q"
        self.plugin(self.cache / "1.0", "q", "haiku")
        self.old = self.plugin(self.cache / "0.9", "q", "opus")
        self.elsewhere = self.other / "elsewhere"
        self.elsewhere.mkdir(parents=True)
        self.switch({"q@market": True})

    def switch(self, value: dict) -> None:
        (self.home / "settings.json").write_bytes(json.dumps({"enabledPlugins": value}).encode())

    def record(self, *installs: dict, more: dict | None = None) -> None:
        (self.home / "plugins" / "installed_plugins.json").write_bytes(
            json.dumps({"version": 2, "plugins": {"q@market": list(installs), **(more or {})}}).encode())

    def both(self, project: Path | None, scope: str | None = "project") -> None:
        """A user install on haiku, and an older one on opus of `scope` for `project`."""
        self.record({"scope": "user", "installPath": str(self.cache / "1.0")},
                    {"scope": scope, "installPath": str(self.old), **({"projectPath": str(project)} if project else {})})

    def verdicts(self, name: str = "q:deploy", cwd: Path | None = None) -> list[bool]:
        """Whether the hook refuses `name` under a cap, without the mod and with it."""
        found = []
        for held in (False, True):
            with mock.patch.object(session, "mod_runs", lambda *args, held=held: held):
                found.append(self.denied(cwd or self.project, name))
        return found

    def test_one_for_another_project_is_not_judged(self):
        for scope in ("project", "local"):
            for path in (self.elsewhere, self.other / "gone long ago"):
                with self.subTest(scope=scope, path=path.name):
                    self.both(path, scope)
                    self.start()
                    self.assertEqual(self.verdicts(), [False, False])

    def test_one_for_another_project_with_the_same_text_changes_nothing(self):
        self.plugin(self.old, "q", "haiku")
        self.both(self.elsewhere)
        self.start()
        self.assertEqual(self.verdicts(), [False, False])

    def test_a_bare_name_reaches_none_for_another_project(self):
        self.plugin(self.old, "q", "opus", text=NAMED.replace("{}", "ship", 1))
        self.both(self.elsewhere)
        with mock.patch.object(session, "mod_runs", lambda *args: True):
            self.assertFalse(self.denied(self.project, "ship"))
            self.both(self.project)
            self.assertTrue(self.denied(self.project, "ship"))

    def test_one_that_may_load_here_is_still_judged(self):
        main, tree, below = self.project, self.other / "w1", self.project / "app"
        below.mkdir()
        (main / ".git" / "worktrees" / "w1").mkdir(parents=True)
        (main / ".git" / "worktrees" / "w1" / "commondir").write_bytes(b"../..\n")
        tree.mkdir(parents=True)
        (tree / ".git").write_bytes(b"gitdir: " + str(main / ".git" / "worktrees" / "w1").encode("utf-8") + b"\n")
        places = {"here": main, "below": below, "beside": main / "api", "above": main.parent, "worktree": tree}
        for start in (main, below, tree):
            with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(start)}):
                for place, path in places.items():
                    if start != tree or place != "above":
                        with self.subTest(start=start.name, place=place):
                            self.both(path)
                            self.assertEqual(self.verdicts(cwd=start), [True, True])
        for scope, path in (("user", None), ("managed", None), ("project", None), (None, self.elsewhere), ("odd", self.elsewhere)):
            with self.subTest(scope=scope):
                self.both(path, scope)
                self.assertEqual(self.verdicts(), [True, True])

    @unittest.skipIf(os.name == "nt", "a symlink needs a privilege on Windows")
    def test_one_for_a_link_to_this_project_is_still_judged(self):
        os.symlink(self.project, self.other / "link", target_is_directory=True)
        self.both(self.other / "link")
        self.assertEqual(self.verdicts(), [True, True])

    def test_one_for_a_folder_gone_since_the_start_is_still_judged(self):
        self.both(self.other / "tree")
        with self.newer(self.other):
            self.assertEqual(self.verdicts(), [True, True])

    def test_one_folder_recorded_for_this_project_too_is_still_judged(self):
        self.record({"scope": "project", "projectPath": str(self.elsewhere), "installPath": str(self.old)},
                    {"scope": "user", "installPath": str(self.old)})
        self.assertEqual(self.verdicts(), [True, True])

    def off(self, value: object = False) -> None:
        """The same plugin from another marketplace, on opus, with its switch at `value`."""
        self.record({"scope": "user", "installPath": str(self.cache / "1.0")},
                    more={"q@else": [{"scope": "user", "installPath": str(self.old)}]})
        self.switch({"q@market": True, **({"q@else": value} if value is not None else {})})

    def test_one_switched_off_as_the_start_recorded_is_not_judged(self):
        self.off()
        self.start()
        self.assertEqual(self.verdicts(), [False, False])
        self.plugin(self.old, "q", "opus", text=NAMED.replace("{}", "ship", 1))
        with mock.patch.object(session, "mod_runs", lambda *args: True):
            self.assertFalse(self.denied(self.project, "ship"))

    def test_one_switched_on_unset_or_with_no_start_record_is_still_judged(self):
        for value in (True, None, "no"):
            with self.subTest(value=value):
                self.off(value)
                (store.data_dir() / "agent-folders.json").unlink(missing_ok=True)
                self.start()
                self.assertEqual(self.verdicts(), [True, True])
        self.off()
        (store.data_dir() / "agent-folders.json").unlink(missing_ok=True)
        self.assertEqual(self.verdicts(), [True, True])

    def test_one_switched_off_since_the_start_is_still_judged(self):
        self.off(True)
        self.start()
        self.off(False)
        self.assertEqual(self.verdicts(), [True, True])


class APluginsFirstLoad(SessionPluginCase):
    """Claude Code makes a `.in_use` folder in an installed plugin's folder the first time a session loads it, after the session
    started, and keeps a file for each of its processes there (measured on 2.1.351 to 2.1.355)."""

    def setUp(self):
        super().setUp()
        self.root = self.plugin(self.home / "plugins" / "cache" / "market" / "q" / "1.0", "q", "haiku")
        (self.root / "skills" / "plain").mkdir()
        (self.root / "skills" / "plain" / "SKILL.md").write_bytes(PLAIN.encode())
        self.own = self.home / "skills" / "mine"
        self.own.mkdir(parents=True)
        (self.own / "SKILL.md").write_bytes(FORK.format("haiku").encode())
        (self.home / "plugins" / "installed_plugins.json").write_bytes(json.dumps(
            {"version": 2, "plugins": {"q@market": [{"scope": "user", "installPath": str(self.root)}]}}).encode())
        (self.home / "settings.json").write_bytes(json.dumps({"enabledPlugins": {"q@market": True}}).encode())
        time.sleep(0.3)
        self.began(time.time())
        time.sleep(0.1)

    def loaded(self) -> None:
        (self.root / ".in_use").mkdir()
        (self.root / ".in_use" / "4242").write_bytes(b"")
        time.sleep(0.3)

    def test_its_skills_run_in_that_session(self):
        self.loaded()
        self.start()
        for name in ("q:deploy", "q:plain"):
            with self.subTest(name=name):
                self.assertFalse(self.denied(self.project, name))

    def test_a_second_process_of_the_plugin_changes_nothing(self):
        self.loaded()
        (self.root / ".in_use" / "4343").write_bytes(b"")
        self.assertFalse(self.denied(self.project, "q:deploy"))

    def test_a_change_after_the_load_still_refuses(self):
        def renamed():
            os.replace(self.root / "skills", self.root / "was")
            shutil.copytree(self.root / "was", self.root / "skills", copy_function=shutil.copy2)

        def another_folder():
            os.replace(self.root, self.root.with_name("0.9"))
            shutil.copytree(self.root.with_name("0.9"), self.root, copy_function=shutil.copy2)

        def edited():
            (self.root / "skills" / "deploy" / "SKILL.md").write_bytes(FORK.format("haiku").encode())
        for change in (renamed, another_folder, edited):
            with self.subTest(change=change.__name__):
                if not (self.root / ".in_use").exists():
                    self.loaded()
                change()
                self.assertTrue(self.denied(self.project, "q:deploy"))

    def test_the_folder_counts_nowhere_but_in_an_installed_plugin(self):
        self.assertFalse(self.denied(self.project, "mine"))
        (self.own / ".in_use").mkdir()
        self.assertTrue(self.denied(self.project, "mine"))


class AMarketplaceInALocalFolder(SessionPluginCase):
    """Claude Code loads a plugin with a relative source from the folder of a `directory` or `file` marketplace, never
    from the copy at its `installPath`, whichever settings switch it on and with no install record too, and one it can't
    find there not at all (measured on 2.1.352, 2.1.354 and 2.1.355)."""

    def setUp(self):
        super().setUp()
        (self.project / ".git").mkdir()
        self.market = self.other / "mk"
        self.cache = self.home / "plugins" / "cache" / "mk" / "pp" / "1.0.0"
        self.switch({"pp@mk": True})

    def switch(self, value: dict) -> None:
        (self.home / "settings.json").write_bytes(json.dumps({"enabledPlugins": value}).encode())

    def catalog(self, *entries: dict, **more: object) -> None:
        (self.market / ".claude-plugin").mkdir(parents=True, exist_ok=True)
        (self.market / ".claude-plugin" / "marketplace.json").write_bytes(
            json.dumps({"name": "mk", "plugins": list(entries), **more}).encode())

    def known(self, kind: str = "directory", updated: str = "2026-12-01T00:00:00.000Z", folder: Path | None = None) -> None:
        (self.home / "plugins").mkdir(parents=True, exist_ok=True)
        (self.home / "plugins" / "known_marketplaces.json").write_bytes(json.dumps({"mk": {
            "source": {"source": kind, "path": str(self.market)}, "installLocation": str(folder or self.market),
            "lastUpdated": updated}}).encode())

    def record(self, *installs: dict) -> None:
        (self.home / "plugins" / "installed_plugins.json").write_bytes(
            json.dumps({"version": 2, "plugins": {"pp@mk": list(installs)} if installs else {}}).encode())

    def place(self, cached: str, own: str, source: object = "./pp", at: str = "pp", kind: str = "directory",
              name: str | None = "pp", **more: object) -> Path:
        """The plugin installed from the marketplace, its cached copy forking on `cached` and the folder's on `own`."""
        self.plugin(self.cache, name, cached)
        folder = self.plugin(self.market / at, name, own)
        self.catalog({"name": "pp", "source": source}, **more)
        self.known(kind)
        (store.data_dir() / "agent-folders.json").unlink(missing_ok=True)
        self.record({"scope": "user", "installPath": str(self.cache), "entryDeclarations": {"relativeSource": "./pp"}})
        return folder

    def verdicts(self, name: str = "pp:deploy", cwd: Path | None = None) -> list[bool]:
        """Whether the hook refuses `name`, without the mod and with it."""
        found = []
        for held in (False, True):
            with mock.patch.object(session, "mod_runs", lambda *args, held=held: held):
                found.append(self.denied(cwd or self.project, name))
        return found

    def test_the_folders_copy_is_judged_and_the_cached_one_is_not(self):
        roots = {"metadata": {"pluginRoot": "./plugs"}}
        for label, source, at, kind, more in (
                ("a subfolder", "./pp", "pp", "directory", {}), ("the root", "./", "", "directory", {}),
                ("a dot", ".", "", "directory", {}), ("a file source", "./pp", "pp", "file", {}),
                ("a file source at the root", "./", "", "file", {}), ("a bare name", "pp", "plugs/pp", "directory", roots),
                ("a dotted source beside pluginRoot", "./pp", "pp", "directory", roots),
                ("a pluginRoot with no dot", "pp", "plugs/pp", "directory", {"metadata": {"pluginRoot": "plugs"}})):
            for cached, own, refused in (("haiku", "opus", True), ("opus", "haiku", False)):
                with self.subTest(label, own=own):
                    shutil.rmtree(self.market, ignore_errors=True)
                    self.place(cached, own, source, at, kind, **more)
                    self.start()
                    self.assertEqual(self.verdicts(), [refused, refused])

    @unittest.skipUnless(os.name == "nt", "a backslash is no separator off Windows")
    def test_a_windows_path_is_read_with_backslashes(self):
        self.place("haiku", "opus", ".\\plugs\\pp", "plugs/pp")
        self.assertEqual(self.verdicts(), [True, True])

    def test_commands_and_the_manifests_own_paths_come_from_the_folder(self):
        folder = self.place("haiku", "haiku")
        manifest = {"name": "pp", "skills": ["./extra"], "commands": {"mapped": {"source": "./maps/m.md"}}}
        for root, model in ((self.cache, "haiku"), (folder, "opus")):
            for path in ("commands/cm.md", "extra/ex/SKILL.md", "maps/m.md"):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_bytes(FORK.format(model).encode())
        (folder / ".claude-plugin" / "plugin.json").write_bytes(json.dumps(manifest).encode())
        for name in ("pp:cm", "pp:ex", "pp:mapped"):
            with self.subTest(name):
                self.assertEqual(self.verdicts(name), [True, True])

    def test_the_entrys_own_paths_are_read_for_a_plugin_with_no_manifest(self):
        self.place("haiku", "haiku", name=None)
        self.catalog({"name": "pp", "source": "./pp", "skills": ["./extra"]})
        path = self.market / "pp" / "extra" / "ex" / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_bytes(FORK.format("opus").encode())
        self.assertEqual(self.verdicts("pp:ex"), [True, True])

    def test_the_folders_manifest_names_the_plugin(self):
        folder = self.place("haiku", "opus")
        (folder / ".claude-plugin" / "plugin.json").write_bytes(b'{"name": "qq"}')
        self.assertEqual(self.verdicts("qq:deploy"), [True, True])

    def test_an_agent_a_fork_names_comes_from_the_folder(self):
        folder = self.place("haiku", "haiku")
        self.agent(self.cache, "ag", "haiku")
        self.put("context: fork\nagent: pp:ag\n")
        for model, refused in (("opus", True), ("haiku", False)):
            with self.subTest(model):
                self.agent(folder, "ag", model)
                with mock.patch.object(session, "mod_runs", lambda *args: True):
                    self.assertEqual(self.denied(self.project, "forky"), refused)

    def test_another_kind_of_source_runs_the_cached_copy(self):
        for label, kind, source in (("a cloned marketplace", "github", "./pp"), ("a git one", "git", "./pp"),
                                    ("a plugin from GitHub", "directory", {"source": "github", "repo": "a/b"})):
            for cached, own, refused in (("haiku", "opus", False), ("opus", "haiku", True)):
                with self.subTest(label, cached=cached):
                    self.place(cached, own, source, kind=kind)
                    self.start()
                    self.assertEqual(self.verdicts(), [refused, refused])

    def test_both_copies_are_judged_where_the_marketplace_does_not_say(self):
        def gone():
            (self.market / ".claude-plugin" / "marketplace.json").unlink()

        def bad():
            (self.market / ".claude-plugin" / "marketplace.json").write_bytes(b"{")
        for label, change in (("no file", gone), ("a file that can't be read", bad), ("no entry", self.catalog),
                              ("another entry", lambda: self.catalog({"name": "zz", "source": "./pp"})),
                              ("a source outside", lambda: self.catalog({"name": "pp", "source": "./../x"})),
                              ("changed since", lambda: self.known(updated="2999-01-01T00:00:00.000Z"))):
            for cached, own, refused in (("haiku", "opus", True), ("opus", "haiku", True), ("haiku", "haiku", False)):
                with self.subTest(label, cached=cached, own=own):
                    self.place(cached, own)
                    change()
                    with mock.patch.object(session, "mod_runs", lambda *args: True):
                        self.assertEqual(self.denied(self.project, "pp:deploy"), refused)

    def test_a_marketplace_file_changed_since_the_start_leaves_both_and_the_folder_first_recorded(self):
        self.place("haiku", "opus")
        self.plugin(self.market / "qq", "pp", "haiku")
        self.catalog({"name": "pp", "source": "./qq"})
        self.began(time.time() - 60)
        with mock.patch.object(session, "mod_runs", lambda *args: True):
            self.assertTrue(self.denied(self.project, "pp:deploy"))

    def test_a_folder_gone_since_the_start_is_refused_and_one_gone_before_is_not(self):
        self.place("haiku", "haiku")
        shutil.rmtree(self.market)
        with self.newer(self.other):
            self.assertEqual(self.verdicts(), [True, False])

    def test_one_with_no_install_record_is_judged_where_a_setting_switches_it_on(self):
        for model, refused in (("opus", True), ("haiku", False)):
            with self.subTest(model):
                self.place("haiku", model)
                self.record()
                self.start()
                self.assertEqual(self.verdicts(), [refused, refused])
        self.place("haiku", "opus")
        self.record()
        self.switch({})
        with mock.patch.object(session, "mod_runs", lambda *args: True):
            self.assertFalse(self.denied(self.project, "pp:deploy"))

    def test_one_installed_for_another_project_is_judged_where_it_is_switched_on(self):
        self.place("haiku", "opus")
        self.plugin(self.home / "plugins" / "cache" / "m2" / "pp" / "1", "pp", "haiku")
        data = {"pp@mk": [{"scope": "project", "projectPath": str(self.other / "elsewhere"), "installPath": str(self.cache)}],
                "pp@m2": [{"scope": "user", "installPath": str(self.home / "plugins" / "cache" / "m2" / "pp" / "1")}]}
        (self.home / "plugins" / "installed_plugins.json").write_bytes(json.dumps({"version": 2, "plugins": data}).encode())
        for on, refused in ({"pp@mk": True, "pp@m2": True}, True), ({"pp@m2": True}, False):
            with self.subTest(on=on):
                self.switch(on)
                (store.data_dir() / "agent-folders.json").unlink(missing_ok=True)
                self.start()
                self.assertEqual(self.verdicts(), [refused, refused])

    def test_a_marketplace_recorded_anew_since_the_start_is_refused_without_the_mod(self):
        # Claude Code runs the plugin from the folder it had on record, and records the one the project names now.
        for installed in (False, True):
            with self.subTest(installed=installed):
                self.place("haiku", "haiku")
                if not installed:
                    self.record()
                self.start()
                self.assertEqual(self.verdicts(), [False, False])
                self.known(updated="2999-01-01T00:00:00.000Z", folder=self.moved_copy())
                self.assertEqual(self.verdicts(), [True, False])
                told = self.asked("pp:deploy")
                self.assertIn("marketplace", told)
                self.assertIn("start a new Claude Code session", told)
                self.assertNotIn("nested", told)

    def moved_copy(self) -> Path:
        there = self.market.parent / "moved" / "mk"
        shutil.copytree(self.market, there, dirs_exist_ok=True)
        return there

    def test_one_recorded_anew_in_the_folder_it_had_runs_on(self):
        # A refresh, by the marketplace's own auto-update or by hand, writes the record and moves nothing.
        self.place("haiku", "haiku")
        self.start()
        self.known(updated="2999-01-01T00:00:00.000Z")
        self.assertEqual(self.verdicts(), [False, False])
        self.known(updated="2999-01-01T00:00:00.000Z", folder=self.moved_copy())
        self.assertEqual(self.verdicts(), [True, False])
        # Recorded before the session start hook ran, it may have moved: this process can still hold the old folder.
        (store.data_dir() / "agent-folders.json").unlink()
        self.start()
        self.assertEqual(self.verdicts(), [True, False])

    def test_a_local_one_with_no_date_in_its_record_runs_until_it_moves(self):
        self.place("haiku", "haiku")
        self.known(updated=None)
        for _ in range(2):
            self.start()
            self.assertEqual(self.verdicts(), [False, False])
        self.known("github", updated=None)
        self.start()
        self.assertEqual(self.verdicts(), [True, False])

    def test_a_git_one_with_no_date_in_its_record_runs(self):
        # Claude Code dates each record it writes, so nothing wrote this one since the start.
        for updated in (None, "", "soon"):
            with self.subTest(updated=updated):
                self.place("haiku", "haiku", kind="github")
                self.known("github", updated)
                for _ in range(2):
                    self.start()
                    self.assertEqual(self.verdicts(), [False, False])

    def test_one_that_moved_to_a_git_source_is_refused_without_the_mod_for_that_session(self):
        # A clone made anew says nothing: an update of a git marketplace makes one too.
        iso = lambda at: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(at))
        times, base = {}, self.when
        patch = mock.patch.object(skills.launch, "started", lambda pid: times.get(str(pid)))
        patch.start()
        self.addCleanup(patch.stop)

        def session_of(pid: str, began: float):
            times[pid] = began
            return mock.patch.dict(os.environ, {"CLAUDE_PID": pid})
        for first in ("the record", "the hook"):
            with self.subTest(first=first):
                times.clear()
                self.place("haiku", "haiku")
                with session_of("71", base):
                    self.start()
                    self.assertEqual(self.verdicts(), [False, False])
                moved = lambda: self.known("git", updated=iso(base + 101))
                with session_of("72", base + 100):
                    for step in (moved, self.start) if first == "the record" else (self.start, moved):
                        step()
                    self.assertEqual(self.verdicts(), [True, False])
                    self.assertIn("marketplace", self.asked("pp:deploy"))
                with session_of("73", base + 200):
                    self.start()
                    self.assertEqual(self.verdicts(), [False, False])
                    self.known("git", updated=iso(base + 300))  # an update while the session runs
                    self.assertEqual(self.verdicts(), [False, False])
                with session_of("72", base + 100):
                    self.assertEqual(self.verdicts(), [True, False])

    def test_a_git_one_is_refused_where_no_session_start_told_what_it_was(self):
        # The first session with the plugin: what Claude Code recorded as it started may have been local before.
        self.place("haiku", "haiku")
        for updated, refused in (("2999-01-01T00:00:00.000Z", True), ("2026-01-01T00:00:00.000Z", False)):
            with self.subTest(updated=updated):
                (store.data_dir() / "agent-folders.json").unlink(missing_ok=True)
                self.known("git", updated=updated)
                self.start()
                self.assertEqual(self.verdicts(), [refused, False])

    def test_the_refusal_offers_no_new_session_where_the_start_is_not_known(self):
        self.place("haiku", "haiku")
        self.began(None)
        told = self.asked("pp:deploy")
        self.assertIn("marketplace", told)
        self.assertNotIn("new Claude Code session", told)

    @unittest.skipIf(os.name == "nt", "Windows takes a lone surrogate in a folder's name")
    def test_a_source_no_file_system_takes_names_no_folder(self):
        self.place("haiku", "haiku")
        self.catalog({"name": "pp", "source": "./\ud800"})
        self.assertEqual([str(p) for p in agents.installed_roots("pp")], [str(self.market / "pp"), str(self.cache)])
        self.assertEqual(agents.plugin_ids(self.cache), ["pp@mk"])

    def test_a_hook_works_out_a_plugins_folder_once_as_installed_and_once_as_listed(self):
        self.place("haiku", "haiku")
        real, asked = agents._source_folder, []
        agents.begin_run()
        self.addCleanup(agents.end_run)
        with mock.patch.object(agents, "_source_folder", lambda top, source: asked.append(source) or real(top, source)):
            self.assertEqual(self.asked("pp:deploy"), "")
        self.assertIn(asked.count("./pp"), (1, 2))

    def test_the_folders_a_hook_kept_hold_after_a_session_start_records_the_marketplaces(self):
        for updated in ("2026-12-01T00:00:00.000Z", "2999-01-01T00:00:00.000Z"):
            with self.subTest(updated=updated):
                folder = self.place("haiku", "haiku")
                self.known(updated=updated)
                agents.begin_run()
                try:
                    kept = agents.installed_roots("pp")
                    self.start()
                    self.assertEqual(agents.installed_roots("pp"), kept)
                finally:
                    agents.end_run()
                self.assertEqual(agents.installed_roots("pp"), kept)
                self.assertEqual(kept, [folder] if updated < "2027" else [folder, self.cache])

    def test_with_no_limit_only_one_the_project_brings_is_held_under_the_session(self):
        self.options(max_tier="none")
        self.market = self.project / "mk"
        ours = {"extraKnownMarketplaces": {"mk": {"source": {"source": "directory", "path": "./mk"}}}}
        for label, own, recorded, refused in (
                ("the project's marketplace and switch", {**ours, "enabledPlugins": {"pp@mk": True}}, False, True),
                ("its marketplace, the user's switch", ours, True, True), ("the user's own", {}, True, False)):
            with self.subTest(label):
                self.place("haiku", "opus")
                self.settings_file(own)
                if not recorded:
                    self.record()
                self.switch({"pp@mk": True} if recorded else {})
                self.assertEqual(self.verdicts(), [refused, refused])
                self.plugin(self.market / "pp", "pp", "haiku")
                self.assertEqual(self.verdicts(), [False, False])

    def test_a_cloned_marketplace_reads_no_catalog_and_no_settings_for_it(self):
        self.place("haiku", "haiku", kind="github")
        real, read = agents._load, []
        with mock.patch.object(agents, "_load", lambda path: read.append(Path(path).name) or real(path)), \
                mock.patch.object(skills, "_placed_keys", side_effect=AssertionError):
            self.options(max_tier="none")
            self.assertEqual(self.verdicts(), [False, False])
        self.assertNotIn("marketplace.json", read)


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
                self.assertIn("start a new Claude Code session", self.asked("q:deploy"))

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
                        self.assertIn("start a new Claude Code session", self.asked(name))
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
        with self.newer(link):
            self.assertIn("start a new Claude Code session", self.asked("q:deploy"))

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a folder's name")
    def test_one_made_anew_under_a_file_number_that_came_back_refuses(self):
        entry = self.put(FORK.format("haiku").encode(), name="q:deploy").parent
        self.start()
        shutil.rmtree(entry)
        entry.mkdir()
        with mock.patch.object(skills.agents, "same_folder", lambda path, was: True), self.newer(entry):
            self.assertIn("start a new Claude Code session", self.asked("q:deploy"))

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a folder's name")
    def test_one_made_after_the_start_refuses_until_it_is_gone(self):
        folder = self.project / ".claude" / "skills"
        folder.mkdir(parents=True)
        self.start()
        skill = self.put(FORK.format("haiku").encode(), name="q:deploy")
        with self.newer(folder, skill.parent, skill):
            self.assertIn("start a new Claude Code session", self.asked("q:deploy"))
            skill.unlink()
            self.assertIn("start a new Claude Code session", self.asked("q:deploy"))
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
        self.started(["claude", "-p", "--add-dir", str(extra)])
        self.assertEqual(self.walked(), (False, 0))
        self.started(["claude", "--add-dir", str(extra)])  # outside -p an untrusted folder's command may be left out
        self.assertEqual(self.walked(), (True, 0))
        self.started(["claude", "-p", "--add-dir", str(extra), "--add-dir"])
        self.assertEqual(self.walked(), (True, 0))  # without the mod, refused unread

    def test_under_a_limit_a_command_of_the_name_still_runs_where_the_nested_walk_would_stop_short(self):
        self.command("haiku")
        (self.project / ".git").mkdir()
        for i in range(30):
            (self.project / f"pkg{i:02d}" / "src").mkdir(parents=True)
        with mock.patch.object(skills, "SCAN_DIRS", 5):
            self.assertEqual(self.verdict("deploy"), "")
            text = self.asked("other")  # without the mod no nested folder is walked, so none cuts the search short
            self.assertIn("a skill in a nested folder", text)
            self.assertNotIn("stopped before", text)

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
                    self.assertIn("start a new Claude Code session", self.asked("deploy"))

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
            self.assertEqual(self.verdict("deploy"), "")


class APersonalSkillOverAStartCopy(SessionPluginCase):
    """Claude Code runs a personal skill over a start, worktree or `--add-dir` skill of its name and over a project
    command (skills.md, "Resolve skills that share a name"; measured on 2.1.351 and 2.1.352), and loads no copy from a
    source `--setting-sources` leaves out. Such a copy is never judged. A personal copy that may not hold the name leaves
    the rest judged as before."""

    def setUp(self):
        super().setUp()
        self.personal = self.put(PLAIN.encode(), self.home / "skills", name="deploy")

    def command(self, model: str) -> Path:
        path = self.project / ".claude" / "commands" / "deploy.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(FORK.format(model).encode())
        return path

    def copies(self):
        """Each start copy forking above the session's model and the cap, and how to remove it."""
        yield "skill", self.put(FORK.format("opus").encode(), name="deploy").parent, shutil.rmtree
        yield "command", self.command("opus"), Path.unlink

    def test_with_no_limit_the_personal_copy_runs(self):
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
        for kind, path, remove in self.copies():
            with self.subTest(kind=kind):
                self.assertEqual(self.asked("deploy"), "")
                remove(path)

    def test_under_a_cap_the_personal_copy_runs(self):
        self.start()
        for kind, path, remove in self.copies():
            with self.subTest(kind=kind):
                self.assertEqual(self.asked("deploy"), "")
                remove(path)

    def test_with_no_limit_and_no_start_record_a_personal_copy_new_since_the_start_leaves_the_start_copy_judged(self):
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
        for kind, path, remove in self.copies():
            for made in (self.personal, self.personal.parent, self.home / "skills"):
                with self.subTest(kind=kind, made=made.name), self.newer(made):
                    text = self.asked("deploy")
                    self.assertIn("above the session's model", text)
                    self.assertIn("restart Claude Code so it loads", text)
            remove(path)

    def test_with_no_limit_and_no_start_record_a_personal_copy_new_since_the_start_leaves_a_nested_fork_judged(self):
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
        self.put(FORK.format("opus").encode(), self.project / "apps" / "web" / ".claude" / "skills", name="deploy")
        self.assertEqual(self.asked("deploy"), "")
        with self.newer(self.personal):
            self.assertIn("above the session's model", self.asked("deploy"))

    def test_with_user_left_out_the_start_copy_is_judged(self):
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
        self.put(FORK.format("opus").encode(), name="deploy")
        self.started(["claude", "-p", "--setting-sources", "project"])
        self.assertIn("above the session's model", self.asked("deploy"))

    def test_with_project_left_out_no_start_copy_is_judged(self):
        shutil.rmtree(self.personal.parent)
        self.put(FORK.format("opus").encode(), name="deploy")
        self.command("opus")
        self.started(["claude", "-p", "--setting-sources", "user"])
        self.options(max_tier="none")
        self.assertEqual(self.asked("deploy"), "")
        # Under a cap the name stays refused unread, as a nested copy may take it.
        self.options(max_tier="sonnet")
        text = self.asked("deploy")
        self.assertIn("in a nested folder", text)
        self.assertNotIn("above the max_tier", text)

    def test_a_personal_copy_above_the_cap_is_still_refused(self):
        self.personal.write_bytes(FORK.format("opus").encode())
        self.put(PLAIN.encode(), name="deploy")
        self.start()
        self.assertIn("above", self.asked("deploy"))

    def test_without_a_personal_copy_the_start_copy_is_judged(self):
        shutil.rmtree(self.personal.parent)
        for cap in ("none", "sonnet"):
            for kind, path, remove in self.copies():
                with self.subTest(cap=cap, kind=kind):
                    self.options(max_tier=cap)
                    self.assertIn("above", self.asked("deploy"))
                    remove(path)

    def test_a_personal_copy_that_may_not_hold_the_name_leaves_it_judged(self):
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
        self.put(FORK.format("opus").encode(), name="deploy")
        for why, text in (("paths", PLAIN.replace("---\n", '---\npaths: "src/**"\n', 1)),
                          ("manual", PLAIN.replace("---\n", "---\ndisable-model-invocation: true\n", 1)),
                          ("named", PLAIN.replace("---\n", "---\nname: other\n", 1)),
                          ("hidden", PLAIN.replace("---\n", "---\nuser-invocable: false\n", 1)),
                          ("alias", PLAIN.replace("description: d", "description: &d d\nwhen_to_use: *d", 1))):
            with self.subTest(why=why):
                self.personal.write_bytes(text.encode())
                self.assertIn("above the session's model", self.asked("deploy"))


class AStarInABlockText(unittest.TestCase):
    """A `*` in the text of a `|` or `>` value is text, so a bullet such as `- **bold**` is no YAML alias. Only a value
    whose first and last line are plain to see is left out, and any other `*` still counts as one."""

    def test_a_bullet_in_a_block_value_is_text(self):
        for text in ("description: |\n  Use it:\n  - **bold** x\n  * y\ncontext: fork\n", "name: a\ndescription: >-\n  - **b**\n",
                     'name: "a"\nmodel: haiku\ndescription: |\n\n    a\n\n      - *b*\n    c\n',
                     "description: |+\r\n  - **b**\r\nmodel: haiku\r\n"):
            with self.subTest(text=text):
                self.assertFalse(skills._aliased(text))

    def test_an_alias_outside_one_still_counts(self):
        for text in ("description: |\n  - **b**\nmodel: *m\n", "description: |\n  a\nwhen_to_use:\n  - *x\n",
                     "model: *m\ndescription: |\n  a\n", "description:\n  - **b**\n", "description: |\n  a\n*x : b\n",
                     "description: |\n    a\n  - *x\n", "metadata:\n  a: |\n    b\n  c: *x\n",
                     'name: "a\ndescription: |\n  b" \nmodel: *m\n', "x: [a,\ndescription: |\n  - *b\n",
                     'name: "a\ndescription: |\n  ", y: [\n  *b\n', "description: | x\n  - *b\n", "description: |\n\t- *b\n",
                     "description: |\n  a\r  b\rmodel: *m\n", "description: |2\n  - *b\n", "? a\n: b\ndescription: |\n  - *b\n",
                     "name: a\n  b\ndescription: |\n  - *b\n"):
            with self.subTest(text=text):
                self.assertTrue(skills._aliased(text))


class TheStartCopyThatRunsIsJudgedAlone(SessionPluginCase):
    """Of the start, worktree, `--add-dir` and personal copies of a name, Claude Code runs a skill over any command, the
    nearest folder's copy over one above it, a personal command over a project's and a project's over an `--add-dir`
    folder's (measured on 2.1.351, 2.1.352 and 2.1.354). Where the copy that runs surely holds the name, one ranked below
    it is never judged. Any doubt about it leaves them all judged."""

    def setUp(self):
        super().setUp()
        (self.project / ".git").mkdir()
        self.app, self.extra = self.project / "app", self.other / "cli"
        self.near, self.root = self.app / ".claude", self.project / ".claude"
        self.app.mkdir()
        patch = mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.app)})
        patch.start()
        self.addCleanup(patch.stop)
        self.started(["claude", "-p", "--add-dir", str(self.extra)])

    def copy(self, base: Path, kind: str, text: str) -> Path:
        path = base / "skills" / "deploy" / "SKILL.md" if kind == "skill" else base / "commands" / "deploy.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
        return path

    def call(self, name: str = "deploy", cwd: Path | None = None) -> str:
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(cwd or self.app), "tool_name": "Skill", "tool_input": {"skill": name}})
        return ((out or {}).get("hookSpecificOutput") or {}).get("permissionDecisionReason", "")

    def modes(self):
        """Under a cap without the mod, under a cap with it, and with no limit."""
        for mode in ("cap", "mod", "free"):
            with self.subTest(mode=mode), mock.patch.object(session, "mod_runs", lambda *args, mode=mode: mode == "mod"):
                self.options(max_tier="none" if mode == "free" else "sonnet")
                yield mode

    def pairs(self):
        """Each pair of copies, the one that runs first."""
        added = self.extra / ".claude"
        return ((self.near, "skill", self.root, "skill"), (self.near, "command", self.root, "command"),
                (self.near, "skill", self.root, "command"), (self.root, "skill", self.near, "command"),
                (self.near, "skill", self.home, "command"), (self.home, "command", self.near, "command"),
                (added, "skill", self.near, "command"), (added, "skill", self.home, "command"),
                (self.near, "command", added, "command"))

    def test_the_copy_that_runs_is_the_only_one_judged(self):
        for mode in self.modes():
            for over, kind, under, other in self.pairs():
                with self.subTest(over=str(over), kind=kind, under=str(under), other=other):
                    paths = [self.copy(over, kind, FORK.format("haiku")), self.copy(under, other, FORK.format("opus"))]
                    self.assertEqual(self.call(), "")
                    self.copy(over, kind, PLAIN)
                    self.assertEqual(self.call(), "")
                    if mode != "free" or over in (self.near, self.root):  # with no limit only a project's copy is held
                        self.copy(over, kind, FORK.format("opus"))
                        self.copy(under, other, FORK.format("haiku"))
                        self.assertIn("above", self.call())
                    for path in paths:
                        path.unlink()
                        if kind == "skill" and path.name == "SKILL.md":
                            path.parent.rmdir()

    def test_a_main_checkouts_skill_is_judged_over_a_personal_command(self):
        main, tree = self.project, self.other / "w1"
        (main / ".git" / "worktrees" / "w1").mkdir(parents=True)
        (main / ".git" / "worktrees" / "w1" / "commondir").write_bytes(b"../..\n")
        tree.mkdir(parents=True)
        (tree / ".git").write_bytes(b"gitdir: " + str(main / ".git" / "worktrees" / "w1").encode("utf-8") + b"\n")
        self.copy(self.root, "skill", FORK.format("haiku"))
        self.copy(self.home, "command", FORK.format("opus"))
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.assertEqual(self.call(cwd=tree), "")

    def test_a_copy_that_may_not_hold_the_name_leaves_each_one_judged(self):
        self.copy(self.root, "skill", FORK.format("opus"))
        for mode in self.modes():
            for why, line in (("paths", 'paths: "src/**"'), ("manual", "disable-model-invocation: true"), ("named", "name: other"),
                              ("hidden", "user-invocable: false"), ("alias", "when_to_use: *d")):
                with self.subTest(why=why):
                    self.copy(self.near, "skill", PLAIN.replace("---\n", f"---\n{line}\n", 1).replace("description: d", "description: &d d"))
                    self.assertIn("above", self.call())

    def test_a_copy_ranked_above_that_only_its_name_line_gives_is_still_judged(self):
        self.put(NAMED.format("deploy", "opus").encode(), self.near / "skills", name="x")
        self.copy(self.root, "skill", FORK.format("haiku"))
        for _ in self.modes():
            self.assertIn("above", self.call())

    @unittest.skipIf(os.name == "nt", "a symlink needs a privilege on Windows")
    def test_a_link_to_a_skill_claude_code_reads_first_leaves_the_copy_below_judged(self):
        # Claude Code loads one file once, under the name it meets first, so the near copy is dropped.
        real = self.put(FORK.format("haiku").encode(), self.home / "skills", name="other")
        (self.near / "skills").mkdir(parents=True)
        os.symlink(real.parent, self.near / "skills" / "deploy", target_is_directory=True)
        self.copy(self.root, "skill", FORK.format("opus"))
        for mode in self.modes():
            if mode != "mod":  # the mod holds whichever copy forks
                self.assertIn("above", self.call())

    def test_a_copy_changed_or_gone_since_the_start_leaves_the_one_below_judged(self):
        near = self.copy(self.near, "skill", FORK.format("haiku"))
        self.copy(self.root, "skill", FORK.format("opus"))
        hooks.session_start({"session_id": "s1", "cwd": str(self.app), "source": "startup"})
        for _ in self.modes():
            with self.newer(near):
                self.assertIn("deploy", self.call())

    def test_with_no_limit_a_near_fork_deleted_just_now_is_still_judged(self):
        self.options(max_tier="none")
        near = self.copy(self.near, "skill", FORK.format("opus"))
        self.copy(self.root, "skill", FORK.format("haiku"))
        hooks.session_start({"session_id": "s1", "cwd": str(self.app), "source": "startup"})
        shutil.rmtree(near.parent)
        self.assertNotEqual(self.call(), "")

    def test_a_copy_in_a_folder_a_cd_reached_is_still_judged(self):
        out = self.other / "out"
        self.copy(self.near, "skill", FORK.format("haiku"))
        self.copy(out / ".claude", "skill", FORK.format("opus"))
        for _ in self.modes():
            self.assertIn("above", self.call(cwd=out))


class ACopyClaudeCodeMayNotHaveReadYet(SessionPluginCase):
    """With no limit, a start, personal or command copy holds the bare name only once Claude Code has read it. Measured on
    2.1.351 and 2.1.352, it never reads a skills or commands folder missing at the start, and reads a change in one it
    watched from the start within seconds. A copy changed since the start counts once that window has passed."""

    def setUp(self):
        super().setUp()
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
        self.now = store.now()
        self.began(self.now - 600)
        self.old = self.now - 700  # every path not named reads as before the start
        self.personal = self.home / "skills" / "deploy" / "SKILL.md"

    def at(self, times: dict | None = None, rest: float | None = None):
        return super().at(times or {}, self.old if rest is None else rest)

    def recorded(self) -> None:
        with self.at():
            self.start()

    def nested(self) -> Path:
        return self.put(FORK.format("opus").encode(), self.project / "apps" / "web" / ".claude" / "skills", name="deploy")

    def forks(self):
        """A start copy and a nested copy, each forking above the session's model."""
        yield "start", lambda: self.put(FORK.format("opus").encode(), name="deploy")
        yield "nested", self.nested

    def test_a_personal_copy_there_at_start_and_touched_long_ago_holds(self):
        for fork, make in self.forks():
            for touch in ("edit", "swap", "finder"):
                with self.subTest(fork=fork, touch=touch):
                    shutil.rmtree(self.project / ".claude", ignore_errors=True)
                    shutil.rmtree(self.project / "apps", ignore_errors=True)
                    shutil.rmtree(self.home / "skills", ignore_errors=True)
                    for record in ("agent-folders.json", f"{skills.REFUSED_FILE}-{os.environ['CLAUDE_PID']}.json"):
                        (store.data_dir() / record).unlink(missing_ok=True)
                    make()
                    self.put(PLAIN.encode(), self.home / "skills", name="deploy")
                    self.recorded()
                    folder = self.personal.parent
                    if touch == "edit":
                        self.personal.write_bytes(PLAIN.replace("x\n", "y\n").encode())
                    else:
                        (folder / (".SKILL.md.swp" if touch == "swap" else ".DS_Store")).write_bytes(b"b0VIM")
                    changed = self.personal if touch == "edit" else folder
                    with self.at({changed: self.now - 60}):
                        self.assertEqual(self.asked("deploy"), "")

    def test_a_personal_copy_changed_just_now_holds_nothing_yet(self):
        for fork, make in self.forks():
            with self.subTest(fork=fork):
                make()
                self.put(PLAIN.encode(), self.home / "skills", name="deploy")
                self.recorded()
                with self.at({self.personal: self.now - 1}):
                    text = self.asked("deploy")
                self.assertIn("above the session's model", text)
                self.assertIn("SKILL.md, changed just now", text)
                self.assertNotIn("restart Claude Code so it loads", text)

    def test_a_personal_skills_folder_missing_at_start_holds_nothing(self):
        self.put(FORK.format("opus").encode(), name="deploy")
        self.recorded()
        self.put(PLAIN.encode(), self.home / "skills", name="deploy")
        with self.at({self.home / "skills": self.now - 60, self.personal.parent: self.now - 60, self.personal: self.now - 60}):
            text = self.asked("deploy")
        self.assertIn("above the session's model", text)
        self.assertIn("restart Claude Code so it loads", text)

    def test_a_start_skill_made_where_no_skills_folder_was_leaves_the_nested_fork_judged(self):
        self.settings_file({})
        self.nested()
        self.recorded()
        made = self.put(PLAIN.encode(), name="deploy")
        steps = {made: self.now - 60, made.parent: self.now - 60, made.parent.parent: self.now - 60}
        with self.at(steps):
            text = self.asked("deploy")
        self.assertIn("above the session's model", text)
        self.assertIn("restart Claude Code so it loads", text)

    def test_a_start_skill_made_just_now_in_a_watched_folder_holds_nothing_yet(self):
        self.put(PLAIN.encode(), name="other")
        self.nested()
        self.recorded()
        made = self.put(PLAIN.encode(), name="deploy")
        with self.at({made: self.now - 1, made.parent: self.now - 1}):
            self.assertIn(AGAIN, self.asked("deploy"))
        with self.at({made: self.now - 60, made.parent: self.now - 60}):
            self.assertEqual(self.asked("deploy"), "")

    def test_a_command_made_where_no_commands_folder_was_leaves_the_nested_fork_judged(self):
        self.settings_file({})
        for where in (self.home / "commands", self.project / ".claude" / "commands"):
            with self.subTest(where=where.parent.name):
                shutil.rmtree(self.project / "apps", ignore_errors=True)
                for record in ("agent-folders.json", f"{skills.REFUSED_FILE}-{os.environ['CLAUDE_PID']}.json"):
                    (store.data_dir() / record).unlink(missing_ok=True)
                self.nested()
                self.recorded()
                where.mkdir()
                (where / "deploy.md").write_bytes(PLAIN.encode())
                with self.at({where: self.now - 60, where / "deploy.md": self.now - 60}):
                    text = self.asked("deploy")
                self.assertIn("above the session's model", text)
                self.assertIn("restart Claude Code so it loads", text)
                shutil.rmtree(where)

    def test_an_added_folders_command_changed_since_the_start_holds_nothing(self):
        commands = self.other / ".claude" / "commands"
        commands.mkdir(parents=True)
        (commands / "other.md").write_bytes(PLAIN.encode())
        self.started(["claude", "--add-dir", str(self.other)])
        self.nested()
        self.recorded()
        (commands / "deploy.md").write_bytes(PLAIN.encode())
        with self.at({commands: self.now - 60, commands / "deploy.md": self.now - 60}):
            text = self.asked("deploy")
        self.assertIn("deploy.md, made or changed", text)

    def test_a_refused_nested_copy_yields_once_the_personal_copy_is_read(self):
        self.nested()
        self.put(PLAIN.encode(), self.home / "skills", name="deploy")
        self.recorded()
        with self.at({self.personal: self.now - 1}):
            self.assertIn(AGAIN, self.asked("deploy"))
        with self.at({self.personal: self.now - 60}):
            self.assertEqual(self.asked("deploy"), "")

    def test_a_config_change_hook_keeps_the_start_rule(self):
        self.put(FORK.format("opus").encode(), name="deploy")
        self.put(PLAIN.encode(), self.home / "skills", name="deploy")
        hook = [{"hooks": [{"type": "command", "command": "true"}]}]
        for where in (self.home / "settings.json", self.project / ".claude" / "settings.local.json"):
            with self.subTest(where=where.name):
                (store.data_dir() / "agent-folders.json").unlink(missing_ok=True)
                where.write_bytes(json.dumps({"hooks": {"ConfigChange": hook}}).encode())
                self.recorded()
                with self.at({self.personal: self.now - 60}):
                    text = self.asked("deploy")
                self.assertIn("above the session's model", text)
                self.assertIn("restart Claude Code so it loads", text)
                where.unlink()
                with self.at({self.personal: self.now - 60}):
                    self.assertEqual(self.asked("deploy"), "")

    def test_with_no_process_start_the_copies_hold_as_before(self):
        self.began(None)
        self.nested()
        self.put(PLAIN.encode(), self.home / "skills", name="deploy")
        with self.newer(self.personal):
            self.assertEqual(self.asked("deploy"), "")
        shutil.rmtree(self.home / "skills")
        (self.home / "commands").mkdir()
        (self.home / "commands" / "deploy.md").write_bytes(PLAIN.encode())
        self.assertEqual(self.asked("deploy"), "")

    def test_under_a_cap_nothing_changes(self):
        self.options(max_tier="sonnet")
        self.put(FORK.format("opus").encode(), name="deploy")
        self.put(PLAIN.encode(), self.home / "skills", name="deploy")
        self.recorded()
        with mock.patch.object(skills, "_unloaded", side_effect=AssertionError), self.at({self.personal: self.now - 60}):
            self.assertIn("above the max_tier", self.asked("deploy"))

    def test_on_windows_a_skill_added_beside_an_unchanged_copy_long_ago_leaves_it_held(self):
        self.put(FORK.format("opus").encode(), name="deploy")
        self.put(PLAIN.encode(), self.home / "skills", name="deploy")
        self.recorded()
        self.put(PLAIN.encode(), self.home / "skills", name="other")
        with mock.patch.object(skills, "WRITE_TIMES", True):
            with self.at({self.home / "skills": self.now - 60}):
                self.assertEqual(self.asked("deploy"), "")
            # A rename into the name shows only on the skills folder there, so a change just now waits.
            with self.at({self.home / "skills": self.now - 1}):
                self.assertIn(AGAIN, self.asked("deploy"))

    def asked_in(self, cwd: Path, name: str = "deploy") -> str:
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(cwd), "tool_name": "Skill", "tool_input": {"skill": name}})
        spec = (out or {}).get("hookSpecificOutput") or {}
        return spec.get("permissionDecisionReason", "") if spec.get("permissionDecision") == "deny" else ""

    def in_sub(self):
        """A session started in a subfolder of the repository, as in a monorepo's package folder."""
        (self.project / ".git").mkdir(exist_ok=True)
        (self.project / "sub").mkdir(exist_ok=True)
        return mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project / "sub")})

    def recorded_in(self, cwd: Path) -> None:
        with self.at():
            hooks.session_start({"session_id": "s1", "cwd": str(cwd), "source": "startup"})

    def made(self, *paths: Path, ago: float) -> dict:
        """Each of `paths` and the folders above it up to its .claude folder, changed `ago` seconds back."""
        steps = {step for path in paths for step in (path, *list(path.parents)[:3])}
        return {step: self.now - ago for step in steps if step.name != ".claude"}

    def test_a_copy_made_above_the_start_folder_leaves_the_nested_fork_judged(self):
        sub = self.project / "sub"
        root = self.project / ".claude"
        for kind in ("skill", "command"):
            with self.subTest(kind=kind), self.in_sub():
                shutil.rmtree(root, ignore_errors=True)
                shutil.rmtree(sub / "apps", ignore_errors=True)
                for record in ("agent-folders.json", f"{skills.REFUSED_FILE}-{os.environ['CLAUDE_PID']}.json"):
                    (store.data_dir() / record).unlink(missing_ok=True)
                self.put(FORK.format("opus").encode(), sub / "apps" / "web" / ".claude" / "skills", name="deploy")
                if kind == "skill":
                    self.put(PLAIN.encode(), name="other")
                else:
                    (root / "commands").mkdir(parents=True)
                    (root / "commands" / "other.md").write_bytes(PLAIN.encode())
                self.recorded_in(sub)
                if kind == "skill":
                    copy = self.put(PLAIN.encode(), name="deploy")
                else:
                    copy = root / "commands" / "deploy.md"
                    copy.write_bytes(PLAIN.encode())
                with self.at(self.made(copy, ago=60)):
                    text = self.asked_in(sub)
                self.assertIn("above the session's model", text)
                self.assertIn("restart Claude Code so it loads", text)

    def test_a_start_fork_refused_then_edited_waits_until_claude_code_reads_it(self):
        path = self.put(FORK.format("opus").encode(), name="deploy")
        self.recorded()
        with self.at():
            first = self.asked("deploy")
        self.assertIn("above the session's model", first)
        self.assertIn("and then try again in a few seconds", first)
        path.write_bytes(FORK.format("haiku").encode())
        with self.at({path: self.now - 2}):
            text = self.asked("deploy")
        self.assertIn(AGAIN, text)
        self.assertIn(".claude/skills/deploy/SKILL.md", text)
        self.assertNotIn("forks a subagent", text)
        with self.at({path: self.now - 12}):
            self.assertEqual(self.asked("deploy"), "")

    def test_a_start_fork_edited_within_the_model_runs_once_claude_code_has_read_it(self):
        path = self.put(FORK.format("haiku").encode(), name="deploy")
        self.recorded()
        with self.at():
            self.assertEqual(self.asked("deploy"), "")
        path.write_bytes(FORK.format("sonnet").encode())
        with self.at({path: self.now - 1}):
            self.assertIn(AGAIN, self.asked("deploy"))
        with self.at({path: self.now - 12}):
            self.assertEqual(self.asked("deploy"), "")
        path.write_bytes(FORK.format("haiku").encode())
        self.wrote(path, "Edit")
        with self.at({path: self.now - 1}):
            self.assertEqual(self.asked("deploy"), "")

    def test_a_start_fork_made_inline_or_removed_just_now_waits(self):
        for how in ("inline", "broken", "removed"):
            with self.subTest(how=how):
                for record in ("agent-folders.json", f"{skills.SEEN_FILE}-{os.environ['CLAUDE_PID']}.json"):
                    (store.data_dir() / record).unlink(missing_ok=True)
                path = self.put(FORK.format("opus").encode(), name="deploy")
                self.recorded()
                if how == "removed":
                    shutil.rmtree(path.parent)
                else:
                    path.write_bytes(PLAIN.encode() if how == "inline" else b"---\ncontext: [\n---\nx\n")
                with self.at(self.made(path, ago=2)):
                    text = self.asked("deploy")
                self.assertIn(AGAIN, text)
                self.assertNotIn("restart", text)
                with self.at(self.made(path, ago=12)):
                    self.assertEqual(self.asked("deploy"), "")

    def test_a_fork_above_the_start_folder_made_inline_or_removed_needs_a_restart(self):
        sub = self.project / "sub"
        for how in ("inline", "removed", "renamed"):
            with self.subTest(how=how), self.in_sub():
                for record in ("agent-folders.json", f"{skills.SEEN_FILE}-{os.environ['CLAUDE_PID']}.json"):
                    (store.data_dir() / record).unlink(missing_ok=True)
                shutil.rmtree(self.project / ".claude", ignore_errors=True)
                path = self.put(FORK.format("opus").encode(), name="deploy")
                self.put(PLAIN.encode(), name="other")
                self.recorded_in(sub)
                if how == "inline":
                    path.write_bytes(PLAIN.encode())
                elif how == "removed":
                    shutil.rmtree(path.parent)
                else:
                    path.parent.rename(path.parent.with_name("shipit"))
                for ago in (2, 60, 500):
                    with self.subTest(ago=ago), self.at(self.made(path, ago=ago)):
                        text = self.asked_in(sub)
                        self.assertIn("restart Claude Code", text)
                        self.assertFalse(waits(text))

    def test_a_watched_fork_the_hook_saw_then_changed_unseen_waits(self):
        path = self.put(PLAIN.encode(), name="deploy")
        self.recorded()
        path.write_bytes(FORK.format("opus").encode())
        with self.at({path: self.now - 60}):
            self.assertIn("above the session's model", self.asked("deploy"))
        path.write_bytes(PLAIN.encode())
        with self.at({path: self.now - 2}):
            text = self.asked("deploy")
        self.assertIn(AGAIN, text)
        self.assertNotIn("restart", text)
        with self.at({path: self.now - 12}):
            self.assertEqual(self.asked("deploy"), "")

    def test_claudes_own_write_in_a_start_command_or_main_checkout_skill_waits(self):
        command = self.project / ".claude" / "commands" / "deploy.md"
        command.parent.mkdir(parents=True)
        command.write_bytes(FORK.format("opus").encode())
        self.recorded()
        command.write_bytes(PLAIN.encode())
        self.wrote(command)
        with self.at({command: self.now - 1}):
            text = self.asked("deploy")
        self.assertIn("whose subagent runs on opus", text)
        self.assertIn(AGAIN, text)
        with self.at({command: self.now - 12}):
            self.assertEqual(self.asked("deploy"), "")
        tree = self.worktree()
        skill = self.put(FORK.format("opus").encode(), name="mainsk")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            (store.data_dir() / "agent-folders.json").unlink(missing_ok=True)
            self.recorded_in(tree)
            skill.write_bytes(PLAIN.encode())
            self.wrote(skill, cwd=tree)
            with self.at({skill: self.now - 1}):
                text = self.asked_in(tree, "mainsk")
            self.assertIn("whose subagent runs on opus", text)
            with self.at({skill: self.now - 12}):
                self.assertEqual(self.asked_in(tree, "mainsk"), "")

    def test_with_a_config_change_hook_a_change_the_hook_didnt_see_needs_a_restart(self):
        hook = [{"hooks": [{"type": "command", "command": "true"}]}]
        (self.home / "settings.json").write_bytes(json.dumps({"hooks": {"ConfigChange": hook}}).encode())
        path = self.put(PLAIN.encode(), name="deploy")
        self.recorded()
        for text in (FORK.format("opus"), FORK.format("haiku")):
            path.write_bytes(text.encode())
            for ago in (2, 600):
                with self.subTest(text=text, ago=ago), self.at({path: self.now - ago}):
                    said = self.asked("deploy")
                    self.assertIn("restart Claude Code", said)
                    self.assertFalse(waits(said))

    def test_a_refused_start_fork_says_to_wait_once(self):
        path = self.put(FORK.format("haiku").encode(), name="deploy")
        self.recorded()
        path.write_bytes(FORK.format("opus").encode())
        self.wrote(path)
        with self.at({path: self.now - 1}):
            text = self.asked("deploy")
        self.assertIn("above the session's model", text)
        self.assertEqual(text.count("try again in a few seconds"), 1)
        self.assertNotIn(AGAIN, text)

    def test_a_fork_in_a_skills_folder_missing_at_start_gets_only_restart_advice(self):
        self.settings_file({})
        self.recorded()
        path = self.put(FORK.format("opus").encode(), name="deploy")
        with self.at(self.made(path, ago=1)):
            text = self.asked("deploy")
        self.assertIn("and then restart Claude Code", text)
        self.assertFalse(waits(text))

    def test_with_no_start_record_an_edited_start_fork_keeps_the_safe_rule(self):
        path = self.put(FORK.format("haiku").encode(), name="deploy")
        path.write_bytes(FORK.format("sonnet").encode())
        with self.at({path: self.now - 60}):
            text = self.asked("deploy")
        self.assertIn("restart Claude Code", text)

    def test_under_a_cap_the_start_record_is_not_read(self):
        self.options(max_tier="sonnet")
        path = self.put(FORK.format("opus").encode(), name="deploy")
        self.recorded()
        with self.at(), mock.patch.object(skills, "_start_copies", side_effect=AssertionError), \
                mock.patch.object(skills, "_observed", side_effect=AssertionError):
            self.assertIn("above the max_tier", self.asked("deploy"))
            path.write_bytes(FORK.format("haiku").encode())
            hooks.post_edit({"session_id": "s1", "cwd": str(self.project), "tool_name": "Write",
                             "tool_input": {"file_path": str(path)}})
        with self.at({path: self.now - 2}), mock.patch.object(skills, "_start_copies", side_effect=AssertionError), \
                mock.patch.object(skills, "_observed", side_effect=AssertionError):
            self.assertIn("changed after this session started", self.asked("deploy"))

    def test_a_file_added_beside_an_unchanged_fork_changes_nothing(self):
        sub = self.project / "sub"
        for where in ("start", "root"):
            with self.subTest(where=where), self.in_sub() if where == "root" else mock.patch.dict(os.environ, {}):
                for record in ("agent-folders.json", f"{skills.SEEN_FILE}-{os.environ['CLAUDE_PID']}.json"):
                    (store.data_dir() / record).unlink(missing_ok=True)
                shutil.rmtree(self.project / ".claude", ignore_errors=True)
                cwd = sub if where == "root" else self.project
                cwd.mkdir(exist_ok=True)
                path = self.put(FORK.format("haiku").encode(), name="deploy")
                self.recorded_in(cwd)
                for extra in (".SKILL.md.swp", "__pycache__", ".DS_Store"):
                    made = path.parent / extra
                    made.mkdir() if extra == "__pycache__" else made.write_bytes(b"b0VIM")
                    for ago in (1, 60):
                        with self.subTest(extra=extra, ago=ago), self.at(self.made(made, ago=ago)):
                            self.assertEqual(self.asked_in(cwd), "")

    def test_on_windows_a_skill_added_beside_an_unchanged_root_fork_changes_nothing(self):
        sub = self.project / "sub"
        with self.in_sub(), mock.patch.object(skills, "WRITE_TIMES", True):
            self.put(FORK.format("haiku").encode(), name="deploy")
            self.recorded_in(sub)
            other = self.put(PLAIN.encode(), name="other")
            with self.at(self.made(other, ago=11)):
                self.assertEqual(self.asked_in(sub), "")

    def test_on_windows_a_fork_renamed_into_the_name_waits_by_its_folders_time(self):
        path = self.put(FORK.format("opus").encode(), name="deploy")
        spare = self.project / "spare.md"
        spare.write_bytes(PLAIN.encode())
        self.recorded()
        os.replace(spare, path)
        with mock.patch.object(skills, "WRITE_TIMES", True):
            with self.at({path.parent.parent: self.now - 1}):
                self.assertIn(AGAIN, self.asked("deploy"))
            with self.at({path.parent.parent: self.now - 60}):
                self.assertEqual(self.asked("deploy"), "")

    def worktree(self) -> Path:
        """A linked worktree of the project with no .claude of its own, which the session starts in."""
        main = self.project
        (main / ".git" / "worktrees" / "w1").mkdir(parents=True, exist_ok=True)
        (main / ".git" / "worktrees" / "w1" / "commondir").write_bytes(b"../..\n")
        tree = self.other / "w1"
        tree.mkdir(parents=True, exist_ok=True)
        (tree / ".git").write_bytes(b"gitdir: " + str(main / ".git" / "worktrees" / "w1").encode("utf-8") + b"\n")
        return tree

    def test_a_main_checkout_skill_is_watched_and_its_command_is_not(self):
        tree = self.worktree()
        skill = self.put(FORK.format("opus").encode(), name="deploy")
        command = self.project / ".claude" / "commands" / "ship.md"
        command.parent.mkdir(parents=True)
        command.write_bytes(FORK.format("opus").encode())
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.recorded_in(tree)
            with self.at():
                self.assertIn("and then try again in a few seconds", self.asked_in(tree))
                self.assertIn("and then restart Claude Code", self.asked_in(tree, "ship"))
            skill.write_bytes(FORK.format("haiku").encode())
            command.write_bytes(FORK.format("haiku").encode())
            with self.at({skill: self.now - 1}):
                self.assertIn(AGAIN, self.asked_in(tree))
            with self.at({skill: self.now - 60, command: self.now - 60}):
                self.assertEqual(self.asked_in(tree), "")
                self.assertIn("restart Claude Code", self.asked_in(tree, "ship"))

    def test_the_session_start_records_each_start_copy_it_can(self):
        self.put(FORK.format("opus").encode(), name="deploy")
        late = self.put(PLAIN.encode(), name="late")
        (self.project / ".claude" / "commands").mkdir(parents=True)
        (self.project / ".claude" / "commands" / "ship.md").write_bytes(FORK.format("haiku").encode())
        with self.at({late: self.now - 1}):
            self.start()
        copies = skills.agents.recorded_skills()["copies"]
        kept = copies[str(self.project / ".claude" / "skills")]
        self.assertEqual(kept["deploy/SKILL.md"][5]["model"], "opus")
        folder = os.stat(self.project / ".claude" / "skills" / "deploy")
        self.assertEqual(kept["deploy/SKILL.md"][6], [folder.st_dev, folder.st_ino])
        self.assertIsNone(kept["late/SKILL.md"])
        self.assertTrue(copies[str(self.project / ".claude" / "commands")]["ship.md"][5]["fork"])

    def test_a_start_folder_over_the_bound_is_left_to_the_safe_rule(self):
        with mock.patch.object(skills, "START_COPIES", 3):
            for i in range(3):
                self.put(PLAIN.encode(), name=f"s{i}")
            path = self.put(FORK.format("haiku").encode(), name="deploy")
            self.recorded()
        self.assertNotIn(str(self.project / ".claude" / "skills"), skills.agents.recorded_skills()["copies"])
        path.write_bytes(FORK.format("sonnet").encode())
        with self.at({path: self.now - 1}):
            self.assertIn("may not have read it yet", self.asked("deploy"))

    def test_a_start_fork_refused_then_made_inline_or_removed_waits(self):
        for how in ("inline", "removed"):
            with self.subTest(how=how):
                (store.data_dir() / f"{skills.REFUSED_FILE}-{os.environ['CLAUDE_PID']}.json").unlink(missing_ok=True)
                path = self.put(FORK.format("opus").encode(), name="deploy")
                self.recorded()
                with self.at():
                    self.assertIn("above the session's model", self.asked("deploy"))
                if how == "inline":
                    path.write_bytes(PLAIN.encode())
                else:
                    shutil.rmtree(path.parent)
                with self.at(self.made(path, ago=2)):
                    self.assertIn(AGAIN, self.asked("deploy"))
                with self.at(self.made(path, ago=12)):
                    self.assertEqual(self.asked("deploy"), "")

    def test_a_fork_above_the_start_folder_edited_since_the_start_needs_a_restart(self):
        sub = self.project / "sub"
        with self.in_sub():
            path = self.put(FORK.format("opus").encode(), name="deploy")
            self.recorded_in(sub)
            with self.at():
                first = self.asked_in(sub)
            self.assertIn("above the session's model", first)
            self.assertIn("and then restart Claude Code", first)
            path.write_bytes(FORK.format("haiku").encode())
            for ago in (2, 60, 500):
                with self.subTest(ago=ago), self.at({path: self.now - ago}):
                    text = self.asked_in(sub)
                    self.assertIn("restart Claude Code", text)
                    self.assertFalse(waits(text))
            shutil.rmtree(path.parent)
            with self.at(self.made(path, ago=60)):
                self.assertIn("restart Claude Code", self.asked_in(sub))

    def test_a_checkout_of_many_start_skills_runs_once_claude_code_has_read_them(self):
        self.put(PLAIN.encode(), name="other")
        self.nested()
        self.recorded()
        made = [self.put(PLAIN.encode(), name=f"s{i:03d}") for i in range(100)]
        made.append(self.put(FORK.format("haiku").encode(), name="deploy"))
        with self.at(self.made(*made, ago=2)):
            self.assertIn(AGAIN, self.asked("deploy"))
        with self.at(self.made(*made, ago=12)):
            self.assertEqual(self.asked("deploy"), "")

    def test_a_personal_added_or_inline_copy_edited_just_now_runs(self):
        self.put(FORK.format("opus").encode(), self.home / "skills", name="mine")
        self.put(FORK.format("opus").encode(), self.other / ".claude" / "skills", name="added")
        self.started(["claude", "--add-dir", str(self.other)])
        self.put(PLAIN.encode(), name="plain")
        self.recorded()
        for name, path in (("mine", self.home / "skills" / "mine" / "SKILL.md"),
                           ("added", self.other / ".claude" / "skills" / "added" / "SKILL.md"),
                           ("plain", self.project / ".claude" / "skills" / "plain" / "SKILL.md")):
            with self.subTest(name=name), self.at({path: self.now - 1}):
                self.assertEqual(self.asked(name), "")

    def test_a_personal_folder_whose_name_line_names_another_holds_the_bare_name(self):
        self.nested()
        self.put(PLAIN.replace("---\n", "---\nname: other\n", 1).encode(), self.home / "skills", name="deploy")
        self.recorded()
        with self.at():
            self.assertEqual(self.asked("deploy"), "")

    def wrote(self, path: Path, tool: str = "Write", cwd: Path | None = None, original: str | None = None) -> None:
        """Claude's Edit or Write of `path`, as the PostToolUse hook sees it, with the file's text before it."""
        response = {} if original is None else {"tool_response": {"filePath": str(path), "originalFile": original}}
        hooks.post_edit({"session_id": "s1", "cwd": str(cwd or self.project), "tool_name": tool,
                         "tool_input": {"file_path": str(path)}, **response})

    def replaced(self, path: Path, *texts: str) -> None:
        """`path` written anew with each of `texts` in turn, as a checkout does, with no hook told."""
        for text in texts:
            path.unlink(missing_ok=True)
            path.write_bytes(text.encode())

    def test_an_unwatched_fork_edited_and_reverted_needs_a_restart(self):
        sub = self.project / "sub"
        with self.in_sub():
            path = self.put(FORK.format("haiku").encode(), name="deploy")
            self.recorded_in(sub)
            self.replaced(path, FORK.format("opus"), FORK.format("haiku"))
            for ago in (12, 600):
                with self.subTest(ago=ago), self.at({path: self.now - ago}):
                    text = self.asked_in(sub)
                    self.assertIn("restart Claude Code", text)
                    self.assertFalse(waits(text))

    def test_an_unwatched_fork_changed_within_the_model_needs_a_restart(self):
        sub = self.project / "sub"
        root = self.project / ".claude"
        for kind in ("skill", "command", "inline"):
            with self.subTest(kind=kind), self.in_sub():
                for record in ("agent-folders.json", f"{skills.SEEN_FILE}-{os.environ['CLAUDE_PID']}.json"):
                    (store.data_dir() / record).unlink(missing_ok=True)
                shutil.rmtree(root, ignore_errors=True)
                if kind == "command":
                    path = root / "commands" / "deploy.md"
                    path.parent.mkdir(parents=True)
                    path.write_bytes(FORK.format("haiku").encode())
                else:
                    path = self.put((PLAIN if kind == "inline" else FORK.format("haiku")).encode(), name="deploy")
                self.recorded_in(sub)
                with self.at():
                    self.assertEqual(self.asked_in(sub), "")
                self.replaced(path, PLAIN.replace("x\n", "y\n") if kind == "inline" else FORK.format("sonnet"))
                with self.at({path: self.now - 60}):
                    text = self.asked_in(sub)
                if kind == "inline":
                    self.assertEqual(text, "")
                else:
                    self.assertIn("restart Claude Code", text)

    def test_a_main_checkout_command_changed_within_the_model_needs_a_restart(self):
        tree = self.worktree()
        command = self.project / ".claude" / "commands" / "deploy.md"
        command.parent.mkdir(parents=True)
        command.write_bytes(FORK.format("haiku").encode())
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.recorded_in(tree)
            with self.at():
                self.assertEqual(self.asked_in(tree), "")
            command.write_bytes(FORK.format("sonnet").encode())
            with self.at({command: self.now - 60}):
                self.assertIn("restart Claude Code", self.asked_in(tree))

    def test_a_start_fork_changed_twice_unseen_waits_whatever_its_model(self):
        path = self.put(FORK.format("haiku").encode(), name="deploy")
        self.recorded()
        with self.at():
            self.assertEqual(self.asked("deploy"), "")
        self.replaced(path, FORK.format("opus"), FORK.format("haiku"))
        with self.at({path: self.now - 1}):
            said = [self.asked("deploy"), self.asked("deploy")]
        for text in said:
            self.assertIn(AGAIN, text)
            self.assertNotIn("restart", text)
        with self.at({path: self.now - 12}):
            self.assertEqual(self.asked("deploy"), "")

    def test_an_inline_start_skill_changed_unseen_waits_in_the_window(self):
        path = self.put(PLAIN.encode(), name="deploy")
        self.recorded()
        self.replaced(path, FORK.format("opus"), PLAIN.replace("x\n", "y\n"))
        with self.at({path: self.now - 1}):
            text = self.asked("deploy")
        self.assertIn(AGAIN, text)
        self.assertNotIn("restart", text)
        with self.at({path: self.now - 12}):
            self.assertEqual(self.asked("deploy"), "")

    def test_a_format_hook_rewrite_of_claudes_write_keeps_the_own_rule(self):
        for later, model, runs in ((0.4, "haiku", True), (0.4, "sonnet", False), (8, "haiku", False)):
            with self.subTest(later=later, model=model):
                for record in ("agent-folders.json", f"{skills.SEEN_FILE}-{os.environ['CLAUDE_PID']}.json"):
                    (store.data_dir() / record).unlink(missing_ok=True)
                path = self.put(FORK.format("haiku").encode(), name="deploy")
                self.recorded()
                path.write_bytes(FORK.format("haiku").replace("x\n", "y\n").encode())
                wrote = store.now()
                self.wrote(path, "Edit", original=FORK.format("haiku"))
                path.write_bytes(FORK.format(model).replace("x\n", "y\n\n").encode())
                with self.at({path: wrote + later}), \
                        mock.patch.object(skills.store, "now", return_value=wrote + later + 3):
                    first = self.asked("deploy")
                    again = self.asked("deploy")
                for text in (first, again):
                    if runs:
                        self.assertEqual(text, "")
                    else:
                        self.assertIn(AGAIN, text)

    def test_a_file_written_beside_an_older_unseen_change_runs_off_windows(self):
        path = self.put(FORK.format("haiku").encode(), name="deploy")
        self.recorded()
        self.replaced(path, FORK.format("haiku").replace("x\n", "y\n"))
        (path.parent / "reference.md").write_bytes(b"notes\n")
        with mock.patch.object(skills, "WRITE_TIMES", True), \
                self.at({path: self.now - 11, path.parent: self.now - 0.5}):
            self.assertIn(AGAIN, self.asked("deploy"))
        with mock.patch.object(skills, "WRITE_TIMES", False), \
                self.at({path: self.now - 11, path.parent: self.now - 0.5}):
            self.assertEqual(self.asked("deploy"), "")

    @mock.patch.object(skills, "WRITE_TIMES", False)
    def test_a_skill_folder_renamed_into_place_waits_by_its_folder(self):
        path = self.put(FORK.format("opus").encode(), name="deploy")
        spare = self.put(FORK.format("haiku").encode(), self.other, name="deploy")
        self.recorded()
        shutil.rmtree(path.parent)
        os.rename(spare.parent, path.parent)
        moved = os.stat(path.parent)
        if moved.st_ctime_ns <= moved.st_mtime_ns:
            self.skipTest("a rename here moves no folder time")
        with self.at({path: self.now - 60, path.parent: self.now - 1}):
            self.assertIn(AGAIN, self.asked("deploy"))
        with self.at({path: self.now - 60, path.parent: self.now - 60}):
            self.assertEqual(self.asked("deploy"), "")

    def test_claudes_edit_after_an_unseen_change_waits(self):
        for tool in ("Edit", "Write"):
            with self.subTest(tool=tool):
                for record in ("agent-folders.json", f"{skills.SEEN_FILE}-{os.environ['CLAUDE_PID']}.json"):
                    (store.data_dir() / record).unlink(missing_ok=True)
                path = self.put(FORK.format("haiku").encode(), name="deploy")
                self.recorded()
                self.replaced(path, FORK.format("opus"))
                path.write_bytes(FORK.format("haiku").encode())
                wrote = store.now()
                self.wrote(path, tool, original=FORK.format("opus"))
                for later in (0.3, 3):
                    with self.subTest(later=later), self.at({path: wrote}), \
                            mock.patch.object(skills.store, "now", return_value=wrote + later):
                        text = self.asked("deploy")
                        self.assertIn(AGAIN, text)
                        self.assertNotIn("restart", text)
                with self.at({path: wrote}), mock.patch.object(skills.store, "now", return_value=wrote + 12):
                    self.assertEqual(self.asked("deploy"), "")

    def test_claudes_own_edit_with_its_original_settles_two_seconds_on(self):
        for start, unseen in (("opus", ()), ("haiku", (FORK.format("opus"),))):
            with self.subTest(start=start):
                for record in ("agent-folders.json", f"{skills.SEEN_FILE}-{os.environ['CLAUDE_PID']}.json"):
                    (store.data_dir() / record).unlink(missing_ok=True)
                path = self.put(FORK.format(start).encode(), name="deploy")
                self.recorded()
                if unseen:
                    self.replaced(path, *unseen)
                    with self.at({path: self.now - 1}):
                        self.assertIn(AGAIN, self.asked("deploy"))
                before = path.read_text()
                path.write_bytes(FORK.format("sonnet").encode())
                wrote = store.now()
                self.wrote(path, "Edit", original=before)
                with self.at({path: wrote}):
                    with mock.patch.object(skills.store, "now", return_value=wrote + 1):
                        self.assertIn(AGAIN, self.asked("deploy"))
                    with mock.patch.object(skills.store, "now", return_value=wrote + 3):
                        self.assertEqual(self.asked("deploy"), "")

    def test_a_write_of_a_new_start_skill_has_no_original(self):
        self.put(PLAIN.encode(), name="other")
        self.recorded()
        path = self.put(PLAIN.encode(), name="deploy")
        wrote = store.now()
        hooks.post_edit({"session_id": "s1", "cwd": str(self.project), "tool_name": "Write",
                         "tool_input": {"file_path": str(path)}, "tool_response": {"originalFile": None}})
        with self.at({path: wrote}), mock.patch.object(skills.store, "now", return_value=wrote + 3):
            self.assertEqual(self.asked("deploy"), "")

    def test_claudes_own_write_to_a_start_skill_runs_once_claude_code_has_read_it(self):
        for tool, steps in (("Write", (PLAIN,)), ("Edit", (PLAIN,)), ("Write", (FORK.format("opus"), PLAIN))):
            with self.subTest(tool=tool, steps=len(steps)):
                for record in ("agent-folders.json", f"{skills.SEEN_FILE}-{os.environ['CLAUDE_PID']}.json"):
                    (store.data_dir() / record).unlink(missing_ok=True)
                path = self.put(FORK.format("opus").encode(), name="deploy")
                self.recorded()
                for text in steps:
                    path.write_bytes(text.encode())
                    self.wrote(path, tool)
                with self.at({path: self.now - 1}):
                    self.assertIn(AGAIN, self.asked("deploy"))
                    with mock.patch.object(skills.store, "now", return_value=store.now() + 3):
                        self.assertEqual(self.asked("deploy"), "")
                    self.assertEqual(self.asked("deploy"), "")
        path.write_bytes(FORK.format("opus").encode())
        self.wrote(path)
        with self.at({path: self.now - 1}), mock.patch.object(skills.store, "now", return_value=store.now() + 3):
            self.assertIn("above the session's model", self.asked("deploy"))

    def test_claudes_own_write_changed_again_unseen_is_not_taken_as_read(self):
        path = self.put(FORK.format("opus").encode(), name="deploy")
        self.recorded()
        path.write_bytes(PLAIN.encode())
        self.wrote(path)
        self.replaced(path, FORK.format("opus"), PLAIN)
        with self.at({path: self.now - 1}), mock.patch.object(skills.store, "now", return_value=store.now() + 3):
            self.assertIn(AGAIN, self.asked("deploy"))

    def test_a_start_skill_whose_name_line_changed_counts_as_gone(self):
        path = self.put(NAMED.format("deploy", "opus").encode(), name="tool")
        self.recorded()
        path.write_bytes(NAMED.format("deploy2", "opus").encode())
        with self.at({path: self.now - 2}):
            text = self.asked("deploy")
        self.assertIn("no longer gives the name deploy", text)
        self.assertNotIn("removed or renamed", text)
        self.assertIn("by then Claude Code has read", text)
        self.assertIn(AGAIN, text)
        later = skills._unread_copy("restart", path, "the skill deploy", "deploy", self.project, True)
        self.assertIn("no longer gives the name deploy", later)
        self.assertIn("so it loads", later)
        held = skills._held_line({"held": "wait"}, path, "the skill deploy", "deploy", "opus", "x", self.project,
                                 True, False)
        self.assertIn("changed just now", held)
        with self.at({path: self.now - 12}):
            self.assertEqual(self.asked("deploy"), "")

    def test_a_malformed_start_record_entry_raises_nothing(self):
        for entry in ([1, 2, 3], [1, 2, 3, 4, 5, "x"], [1, 2, 3, 4, 5, None]):
            with self.subTest(entry=entry):
                self.assertFalse(skills._was_called("tool/SKILL.md", entry, "skills", "deploy"))
                self.assertTrue(skills._was_called("deploy/SKILL.md", entry, "skills", "deploy"))
        folder = self.project / ".claude" / "skills"
        self.put(PLAIN.encode(), name="other")
        record = {"copies": {str(folder): {"tool/SKILL.md": [1, 2, 3]}}}
        with mock.patch.object(skills.agents, "recorded_skills", return_value=record), self.at():
            self.assertEqual(self.asked("deploy"), "")

    def test_the_held_line_names_a_limit_only_where_the_mod_runs(self):
        hook = [{"hooks": [{"type": "command", "command": "true"}]}]
        (self.home / "settings.json").write_bytes(json.dumps({"hooks": {"ConfigChange": hook}}).encode())
        path = self.put(PLAIN.encode(), name="deploy")
        self.recorded()
        for text in (FORK.format("opus"), PLAIN.replace("x\n", "y\n")):
            path.write_bytes(text.encode())
            self.wrote(path)
        with self.at({path: self.now - 60}):
            alone = self.asked("deploy")
            with mock.patch.object(session, "mod_runs", lambda *args: True):
                modded = self.asked("deploy")
        for text in (alone, modded):
            self.assertIn("whose subagent runs on opus", text)
            self.assertIn("restart Claude Code", text)
        self.assertNotIn("change max_tier", alone)
        self.assertIn("or to change max_tier or min_tier", modded)

    def test_a_removed_file_is_told_as_gone(self):
        path = self.project / ".claude" / "skills" / "deploy" / "SKILL.md"
        args = ("the skill deploy", "deploy", "opus", "above the session's model (sonnet)", self.project, True, False)
        wait = skills._held_line({"held": "wait"}, path, *args)
        restart = skills._held_line({"held": "restart"}, path, *args)
        self.assertIn("Claude Code has seen it go", wait)
        self.assertIn("so it drops the copy it loaded", restart)
        for why, end in (("wait", "seen it go"), ("restart", "drops the copy it loaded")):
            with self.subTest(why=why):
                text = skills._unread_copy(why, path, "the skill deploy", "deploy", self.project, True)
                self.assertIn("was removed or renamed", text)
                self.assertIn(end, text)

    def test_the_restart_line_of_a_refused_file_shows_its_full_path(self):
        sub = self.project / "sub"
        with self.in_sub():
            path = self.put(FORK.format("opus").encode(), name="deploy")
            with self.at():
                self.assertIn("above the session's model", self.asked_in(sub))
            path.write_bytes(FORK.format("haiku").encode())
            with self.at({path: self.now - 60}):
                text = self.asked_in(sub)
        self.assertIn("refused the skill deploy at " + path.as_posix(), text)

    def test_under_a_cap_the_new_checks_read_nothing(self):
        self.options(max_tier="sonnet")
        path = self.put(FORK.format("haiku").encode(), name="deploy")
        self.recorded()
        blocked = [mock.patch.object(skills, name, side_effect=AssertionError)
                   for name in ("_hold", "note_written", "_observed", "_start_copies")]
        for patch in blocked:
            patch.start()
            self.addCleanup(patch.stop)
        self.replaced(path, FORK.format("opus"), FORK.format("haiku"))
        self.wrote(path, original=FORK.format("opus"))
        for ago in (1, 60):
            with self.subTest(ago=ago), self.at({path: self.now - ago}):
                self.assertIn("changed after this session started", self.asked("deploy"))

    def test_under_a_cap_an_edited_start_fork_keeps_the_strict_rule(self):
        self.options(max_tier="sonnet")
        path = self.put(FORK.format("opus").encode(), name="deploy")
        self.recorded()
        with self.at():
            first = self.asked("deploy")
        self.assertIn("above the max_tier", first)
        self.assertFalse(waits(first))
        path.write_bytes(FORK.format("haiku").encode())
        for ago in (2, 60):
            with self.subTest(ago=ago), self.at({path: self.now - ago}), \
                    mock.patch.object(skills, "_unloaded", side_effect=AssertionError):
                text = self.asked("deploy")
                self.assertIn("changed after this session started", text)
                self.assertFalse(waits(text))
        self.held()
        with self.at({path: self.now - 2}):
            self.assertEqual(self.asked("deploy"), "")


    def forget(self) -> None:
        for record in ("agent-folders.json", f"{skills.SEEN_FILE}-{os.environ['CLAUDE_PID']}.json"):
            (store.data_dir() / record).unlink(missing_ok=True)

    def relinked(self, link: Path, target: Path) -> None:
        """`link` pointed at `target`, as `ln -sfn` does."""
        if os.path.lexists(link):
            os.unlink(link)
        os.symlink(target, link, target_is_directory=True)

    @unittest.skipIf(os.name == "nt", "a symlink needs a privilege on Windows")
    @mock.patch.object(skills, "WRITE_TIMES", False)
    def test_a_skill_folder_link_pointed_elsewhere_waits(self):
        old = self.put(FORK.format("opus").encode(), self.other / "shared", name="a")
        new = self.put(PLAIN.encode(), self.other / "shared", name="b")
        link = self.project / ".claude" / "skills" / "deploy"
        link.parent.mkdir(parents=True)
        self.relinked(link, old.parent)
        self.recorded()
        self.relinked(link, new.parent)
        with self.at({link: self.now - 1}):
            text = self.asked("deploy")
        self.assertIn(AGAIN, text)
        with self.at({link: self.now - 12}):
            self.assertEqual(self.asked("deploy"), "")

    @unittest.skipIf(os.name == "nt", "a symlink needs a privilege on Windows")
    def test_a_skills_folder_link_pointed_elsewhere_refuses(self):
        self.put(FORK.format("opus").encode(), self.other / "a", name="deploy")
        self.put(PLAIN.encode(), self.other / "b", name="deploy")
        root = self.project / ".claude" / "skills"
        root.parent.mkdir(parents=True)
        self.relinked(root, self.other / "a")
        self.recorded()
        self.relinked(root, self.other / "b")
        for ago in (1, 60):
            with self.subTest(ago=ago), self.at(rest=self.now - ago):
                self.assertIn("restart Claude Code", self.asked("deploy"))

    def formatted(self, path: Path, before: str, after: str, cwd: Path | None = None) -> float:
        """Claude's Edit of `path` from `before` to `after`, then a formatter hook's rewrite that adds a line."""
        path.write_bytes(after.encode())
        wrote = store.now()
        self.wrote(path, "Edit", cwd=cwd, original=before)
        path.write_bytes((after + "\n").encode())
        return wrote

    def test_a_format_hook_rewrite_of_claudes_edit_runs_outside_the_start_skills_folder(self):
        command = self.project / ".claude" / "commands" / "deploy.md"
        command.parent.mkdir(parents=True)
        for before in (PLAIN, FORK.format("haiku")):
            after = before.replace("x\n", "y\n")
            with self.subTest(after=after):
                self.forget()
                command.write_bytes(before.encode())
                self.recorded()
                wrote = self.formatted(command, before, after)
                with self.at({command: wrote + 0.4}), \
                        mock.patch.object(skills.store, "now", return_value=wrote + 3):
                    self.assertEqual(self.asked("deploy"), "")
                    self.assertEqual(self.asked("deploy"), "")
        self.forget()
        command.write_bytes(PLAIN.encode())
        self.recorded()
        wrote = self.formatted(command, PLAIN, PLAIN.replace("x\n", "y\n"))
        command.write_bytes(FORK.format("opus").encode())
        with self.at({command: wrote + 0.4}), mock.patch.object(skills.store, "now", return_value=wrote + 3):
            self.assertIn(AGAIN, self.asked("deploy"))

    def test_a_format_hook_rewrite_of_a_main_checkout_skill_runs(self):
        tree = self.worktree()
        skill = self.put(PLAIN.encode(), name="mainsk")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.recorded_in(tree)
            wrote = self.formatted(skill, PLAIN, PLAIN.replace("x\n", "y\n"), cwd=tree)
            with self.at({skill: wrote + 0.4}), mock.patch.object(skills.store, "now", return_value=wrote + 3):
                self.assertEqual(self.asked_in(tree, "mainsk"), "")

    def test_a_format_hook_rewrite_of_an_added_folders_skill_runs(self):
        skill = self.put(PLAIN.encode(), self.other / ".claude" / "skills", name="added")
        self.started(["claude", "--add-dir", str(self.other)])
        self.recorded()
        wrote = self.formatted(skill, PLAIN, PLAIN.replace("x\n", "y\n"))
        with self.at({skill: wrote + 0.4}), mock.patch.object(skills.store, "now", return_value=wrote + 3):
            self.assertEqual(self.asked("added"), "")

    def test_a_formatter_rewrite_just_after_the_identity_read_counts(self):
        path = self.put(FORK.format("haiku").encode(), name="deploy")
        self.recorded()
        path.write_bytes(FORK.format("haiku").replace("x\n", "y\n").encode())
        clock, real, landed = [store.now()], skills._identity, []

        def read(step: Path) -> list | None:
            ident = real(step)
            if step == path and not landed:
                path.write_bytes(FORK.format("haiku").replace("x\n", "y\n\n").encode())
                landed.append(clock[0] + 0.0005)
                clock[0] += 0.001
            return ident
        with mock.patch.object(skills.store, "now", lambda: clock[0]), mock.patch.object(skills, "_identity", read):
            self.wrote(path, "Edit", original=FORK.format("haiku"))
        with self.at({path: landed[0]}), mock.patch.object(skills.store, "now", return_value=landed[0] + 3):
            self.assertEqual(self.asked("deploy"), "")

    @mock.patch.object(skills, "WRITE_TIMES", False)
    def test_a_skill_folder_renamed_into_place_then_written_in_waits(self):
        path = self.put(FORK.format("opus").encode(), name="deploy")
        spare = self.put(PLAIN.encode(), self.other, name="deploy")
        self.recorded()
        shutil.rmtree(path.parent)
        os.rename(spare.parent, path.parent)
        (path.parent / "notes.md").write_bytes(b"x\n")
        with self.at({path.parent: self.now - 1}):
            self.assertIn(AGAIN, self.asked("deploy"))
        with self.at({path.parent: self.now - 12}):
            self.assertEqual(self.asked("deploy"), "")

    @mock.patch.object(skills, "WRITE_TIMES", False)
    def test_a_skill_folder_made_since_the_start_renamed_into_place_then_written_in_waits(self):
        path = self.put(FORK.format("opus").encode(), name="deploy")
        self.recorded()
        spare = self.put(PLAIN.encode(), self.other, name="deploy")
        shutil.rmtree(path.parent)
        os.rename(spare.parent, path.parent)
        (path.parent / "notes.md").write_bytes(b"x\n")
        with self.at({path: self.now - 60, path.parent: self.now - 1}):
            self.assertIn(AGAIN, self.asked("deploy"))
        with self.at({path: self.now - 60, path.parent: self.now - 12}):
            self.assertEqual(self.asked("deploy"), "")

    @mock.patch.object(skills, "WRITE_TIMES", False)
    def test_a_file_written_beside_a_skill_made_since_the_start_runs_off_windows(self):
        self.put(PLAIN.encode(), name="other")
        self.recorded()
        made = self.put(FORK.format("haiku").encode(), name="deploy")
        (made.parent / ".SKILL.md.swp").write_bytes(b"b0VIM\n")
        with self.at({made: self.now - 1, made.parent: self.now - 0.5}):
            self.assertIn(AGAIN, self.asked("deploy"))
        (store.data_dir() / f"{skills.SEEN_FILE}-{os.environ['CLAUDE_PID']}.json").unlink()
        with self.at({made: self.now - 60, made.parent: self.now - 0.5}):
            self.assertEqual(self.asked("deploy"), "")

    def test_the_wait_line_has_claude_call_again_itself(self):
        path = self.put(FORK.format("opus").encode(), name="deploy")
        self.recorded()
        with self.at():
            self.assertIn("above the session's model", self.asked("deploy"))
        path.write_bytes(FORK.format("haiku").encode())
        with self.at({path: self.now - 1}):
            texts = [self.asked("deploy")]
        args = ("the skill deploy", "deploy", "opus", "above the session's model (sonnet)", self.project, False, True)
        texts += [skills._held_line({"held": "wait"}, path, *args),
                  skills._unread_copy("wait", path, "the skill deploy", "deploy", self.project),
                  skills._unread_copy("wait", path, "the skill deploy", "deploy", self.project, True)]
        shutil.rmtree(path.parent)
        texts.append(skills._unread_copy("wait", path, "the skill deploy", "deploy", self.project, True))
        self.forget()
        self.nested()
        self.recorded()
        made = self.put(PLAIN.encode(), name="deploy")
        with self.at({made: self.now - 1, made.parent: self.now - 1}):
            texts.append(self.asked("deploy"))
        for text in texts:
            with self.subTest(text=text[:60]):
                self.assertRegex(text, "[Ww]ait " + re.escape(AGAIN) + " the skill deploy again")
                self.assertNotIn("Ask the user to try again", text)
                self.assertNotIn("or to try again", text)
        self.assertIn("Or ask the user to change max_tier", texts[1])

    def test_a_retry_after_the_wait_runs_the_settled_copy(self):
        cases = ((FORK.format("opus"), PLAIN, ""), (PLAIN, FORK.format("opus"), "forks a subagent on opus"))
        for start, after, refused in cases:
            with self.subTest(after=after):
                self.forget()
                (store.data_dir() / f"{skills.REFUSED_FILE}-{os.environ['CLAUDE_PID']}.json").unlink(missing_ok=True)
                path = self.put(start.encode(), name="deploy")
                self.recorded()
                self.replaced(path, after)
                with self.at({path: self.now}):
                    self.assertIn(AGAIN, self.asked("deploy"))
                    with mock.patch.object(skills.store, "now", return_value=self.now + 10.1):
                        for _ in range(2):
                            text = self.asked("deploy")
                            self.assertFalse(AGAIN in text)
                            self.assertIn(refused, text) if refused else self.assertEqual(text, "")

    def test_under_a_cap_the_link_and_format_cases_read_nothing_new(self):
        self.options(max_tier="sonnet")
        command = self.project / ".claude" / "commands" / "deploy.md"
        command.parent.mkdir(parents=True)
        command.write_bytes(FORK.format("haiku").encode())
        self.recorded()
        for name in ("_hold", "note_written", "_unloaded", "_observed"):
            patch = mock.patch.object(skills, name, side_effect=AssertionError)
            patch.start()
            self.addCleanup(patch.stop)
        wrote = self.formatted(command, FORK.format("haiku"), FORK.format("haiku").replace("x\n", "y\n"))
        with self.at({command: wrote + 0.4}), mock.patch.object(skills.store, "now", return_value=wrote + 3):
            self.assertFalse(waits(self.asked("deploy")))

    def ahead(self, path: Path, text: str, seconds: float = 13 * 3600) -> None:
        """`path` rewritten with `text` and a modified time `seconds` ahead of the clock, as an unzip of a package made in
        a time zone ahead or `rsync -a` from a clock ahead leaves it. Its status time is now."""
        path.write_bytes(text.encode())
        later = time.time() + seconds
        os.utime(path, (later, later))

    def later(self, seconds: float):
        real = store.now
        return mock.patch.object(skills.store, "now", lambda: real() + seconds)

    @unittest.skipIf(os.name == "nt", "Windows has no status change time")
    def test_a_start_skill_with_a_time_ahead_waits_once_by_its_status_time(self):
        for kind in ("recorded", "new", "command"):
            with self.subTest(kind=kind):
                self.forget()
                (store.data_dir() / f"{skills.REFUSED_FILE}-{os.environ['CLAUDE_PID']}.json").unlink(missing_ok=True)
                shutil.rmtree(self.project / ".claude", ignore_errors=True)
                self.put(PLAIN.encode(), name="other")
                command = self.project / ".claude" / "commands" / "deploy.md"
                if kind == "command":
                    command.parent.mkdir(parents=True)
                    command.write_bytes(PLAIN.encode())
                path = command if kind == "command" else self.project / ".claude" / "skills" / "deploy" / "SKILL.md"
                if kind == "recorded":
                    self.put(PLAIN.encode(), name="deploy")
                self.recorded()
                path.parent.mkdir(parents=True, exist_ok=True)
                self.ahead(path, PLAIN.replace("x\n", "y\n"))
                self.assertIn(AGAIN, self.asked("deploy"))
                for seconds in (11, 3600):
                    with self.later(seconds):
                        self.assertEqual(self.asked("deploy"), "")

    @unittest.skipIf(os.name == "nt", "Windows has no status change time")
    def test_a_time_ahead_in_a_folder_claude_code_does_not_watch_needs_a_restart(self):
        sub = self.project / "sub"
        with self.in_sub():
            path = self.put(FORK.format("haiku").encode(), name="deploy")
            self.recorded_in(sub)
            self.ahead(path, FORK.format("sonnet"))
            for seconds in (0, 11, 3600):
                with self.subTest(seconds=seconds), self.later(seconds):
                    text = self.asked_in(sub)
                    self.assertIn("restart Claude Code", text)
                    self.assertFalse(waits(text))

    @unittest.skipIf(os.name == "nt", "Windows has no status change time")
    def test_a_status_time_ahead_too_needs_a_restart(self):
        path = self.put(PLAIN.encode(), name="deploy")
        self.recorded()
        self.ahead(path, PLAIN.replace("x\n", "y\n"))
        for seconds in (-3600, -3590):
            with self.subTest(seconds=seconds), self.later(seconds):
                text = self.asked("deploy")
                self.assertIn("restart Claude Code", text)
                self.assertFalse(waits(text))

    def test_on_windows_a_time_ahead_needs_a_restart(self):
        path = self.put(PLAIN.encode(), name="deploy")
        self.recorded()
        self.ahead(path, PLAIN.replace("x\n", "y\n"))
        with mock.patch.object(skills, "WRITE_TIMES", True):
            for seconds in (0, 11):
                with self.subTest(seconds=seconds), self.later(seconds):
                    text = self.asked("deploy")
                    self.assertIn("restart Claude Code", text)
                    self.assertFalse(waits(text))

    def test_on_windows_a_file_or_folder_with_a_time_ahead_at_the_start_reads_as_unchanged(self):
        ahead = store.now() + 13 * 3600
        for what in ("file", "skill folder", "every folder"):
            for text in (PLAIN, FORK.format("haiku")):
                with self.subTest(what=what, text=text[:20]):
                    self.forget()
                    path = self.put(text.encode(), name="deploy")
                    skill, kind = path.parent, path.parent.parent
                    late = {"file": [path], "skill folder": [path, skill], "every folder": [path, skill, kind, kind.parent]}[what]
                    with mock.patch.object(skills, "WRITE_TIMES", True), self.at(dict.fromkeys(late, ahead)):
                        self.start()
                        self.assertEqual(self.asked("deploy"), "")

    @unittest.skipIf(os.name == "nt", "Windows has no status change time")
    def test_a_file_or_folder_with_a_time_ahead_at_the_start_counts_by_its_status_time(self):
        for changed in (False, True):
            with self.subTest(changed=changed):
                self.forget()
                path = self.put(FORK.format("haiku").encode(), name="deploy")
                ahead = time.time() + 13 * 3600
                for step in (path, *list(path.parents)[:3]):
                    os.utime(step, (ahead, ahead))
                self.began(time.time() + (-60 if changed else 60))
                self.start()
                text = self.asked("deploy")
                self.assertEqual("restart Claude Code" in text, changed, text)
                self.assertEqual(text == "", not changed, text)

    @unittest.skipIf(os.name == "nt", "Windows has no status change time")
    @mock.patch.object(skills, "_start_copies", return_value=None)
    def test_a_refused_fork_with_no_start_record_rewritten_with_a_time_ahead_waits_once(self, _):
        path = self.put(FORK.format("opus").encode(), name="deploy")
        self.recorded()
        with self.at():
            self.assertIn("above the session's model", self.asked("deploy"))
        self.ahead(path, FORK.format("haiku"))
        text = self.asked("deploy")
        self.assertIn("refused the skill deploy", text)
        self.assertIn(AGAIN, text)
        with self.later(11):
            self.assertEqual(self.asked("deploy"), "")

    def touched(self, path: Path, at: float, call: float) -> str:
        """The answer to a call at `call` where `path` was last touched at `at`."""
        with self.at({path: at}), mock.patch.object(skills.store, "now", return_value=call):
            return self.asked("deploy")

    def test_a_file_touched_every_three_seconds_waits_then_needs_a_restart(self):
        path = self.put(PLAIN.encode(), name="deploy")
        self.recorded()
        os.utime(path, None)
        t = store.now()
        self.assertIn(AGAIN, self.touched(path, t, t + 0.5))
        for at, call in ((t + 9, t + 9.5), (t + 9, t + 10.6), (t + 18, t + 18.5)):
            self.assertIn(AGAIN, self.touched(path, at, call))
        for at, call in ((t + 21, t + 21.5), (t + 24, t + 24.5)):
            with self.subTest(call=call - t):
                text = self.touched(path, at, call)
                self.assertIn("keeps changing", text)
                self.assertIn("restart Claude Code", text)
                self.assertFalse(waits(text))

    def test_a_file_that_never_settles_waits_twice_at_most_however_slow_the_retries(self):
        for gap in (12, 31, 45, 120):
            with self.subTest(gap=gap):
                self.forget()
                (store.data_dir() / f"{skills.REFUSED_FILE}-{os.environ['CLAUDE_PID']}.json").unlink(missing_ok=True)
                path = self.put(PLAIN.encode(), name="deploy")
                self.recorded()
                os.utime(path, None)
                t = store.now()
                told = [waits(self.touched(path, t + n * gap, t + n * gap + 0.5)) for n in range(6)]
                self.assertLessEqual(sum(map(bool, told)), 2)
                self.assertFalse(told[-1])

    def test_a_second_save_during_the_first_wait_waits_again(self):
        path = self.put(PLAIN.encode(), name="deploy")
        self.recorded()
        os.utime(path, None)
        t = store.now()
        for at, call in ((t, t + 0.5), (t + 8, t + 11)):
            self.assertIn(AGAIN, self.touched(path, at, call))
        self.assertEqual(self.touched(path, t + 8, t + 19), "")

    def test_a_typed_skill_that_ran_counts_no_wait(self):
        path = self.put(FORK.format("opus").encode(), name="deploy")
        self.recorded()
        t = store.now()
        for n in range(2):
            path.write_bytes((FORK.format("opus") + "a\n" * (n + 1)).encode())
            with self.at({path: t + n * 60}), mock.patch.object(skills.store, "now", return_value=t + n * 60 + 1):
                self.assertIsNone(hooks.user_prompt({
                    "session_id": "s1", "cwd": str(self.project), "hook_event_name": "UserPromptExpansion",
                    "expansion_type": "slash_command", "command_name": "deploy"}))
        path.write_bytes(FORK.format("haiku").encode())
        self.assertIn(AGAIN, self.touched(path, t + 120, t + 121))

    def test_a_skill_refused_for_its_model_counts_no_wait(self):
        path = self.put(FORK.format("opus").encode(), name="deploy")
        self.recorded()
        t = store.now()
        path.write_bytes((FORK.format("opus") + "a\n").encode())
        with mock.patch.object(skills.store, "now", return_value=t):
            self.wrote(path, "Edit", original=FORK.format("opus"))
        self.assertIn("above the session's model", self.touched(path, t, t + 1))
        path.write_bytes(FORK.format("haiku").encode())
        for at, call in ((t + 15, t + 16), (t + 24, t + 27)):
            self.assertIn(AGAIN, self.touched(path, at, call))

    @mock.patch.object(skills, "_start_copies", return_value=None)
    def test_a_folder_that_never_settles_beside_a_settled_file_stops_asking_to_wait(self, _):
        path = self.put(FORK.format("opus").encode(), name="deploy")
        self.recorded()
        t = store.now()
        with self.at(), mock.patch.object(skills.store, "now", return_value=t - 300):
            self.assertIn("above the session's model", self.asked("deploy"))
        path.write_bytes(FORK.format("haiku").encode())
        os.utime(path, (t - 200, t - 200))
        told = []
        for n in range(6):
            with self.at({path: t - 200, path.parent: t + n * 12}), \
                    mock.patch.object(skills.store, "now", return_value=t + n * 12 + 0.5):
                told.append(waits(self.asked("deploy")))
        self.assertLessEqual(sum(map(bool, told)), 2)

    def test_two_unrelated_changes_a_minute_apart_each_wait(self):
        path = self.put(PLAIN.encode(), name="deploy")
        self.recorded()
        os.utime(path, None)
        t = store.now()
        for at in (t, t + 60):
            self.assertIn(AGAIN, self.touched(path, at, at + 0.5))
        self.assertEqual(self.touched(path, t + 60, t + 71), "")

    def test_a_time_kept_in_whole_seconds_still_settles(self):
        path = self.put(PLAIN.encode(), name="deploy")
        self.recorded()
        os.utime(path, None)
        t = store.now()
        self.assertIn(AGAIN, self.touched(path, t + 1.5, t + 0.5))
        self.assertIn(AGAIN, self.touched(path, t + 1.5, t + 11))
        self.assertEqual(self.touched(path, t + 1.5, t + 12), "")

    def test_the_wait_record_clears_after_a_run_or_claudes_own_write(self):
        for then in ("run", "write"):
            with self.subTest(then=then):
                self.forget()
                (store.data_dir() / f"{skills.REFUSED_FILE}-{os.environ['CLAUDE_PID']}.json").unlink(missing_ok=True)
                path = self.put(PLAIN.encode(), name="deploy")
                self.recorded()
                os.utime(path, None)
                t = store.now()
                self.assertIn(AGAIN, self.touched(path, t, t + 0.5))
                if then == "run":
                    self.assertIn(AGAIN, self.touched(path, t + 9, t + 10.6))
                    self.assertEqual(self.touched(path, t + 9, t + 19.5), "")
                    os.utime(path, (t - 5, t - 5))
                    at = t + 20.5
                else:
                    path.write_bytes(PLAIN.replace("x\n", "z\n").encode())
                    with mock.patch.object(skills.store, "now", return_value=t + 11):
                        self.wrote(path, "Edit", original=PLAIN)
                    at = t + 11
                text = self.touched(path, at, at + 1)
                self.assertIn(AGAIN, text)
                self.assertNotIn("restart", text)

    def test_under_a_cap_a_time_ahead_reads_nothing_new(self):
        self.options(max_tier="sonnet")
        path = self.put(FORK.format("opus").encode(), name="deploy")
        self.recorded()
        self.ahead(path, FORK.format("opus").replace("x\n", "y\n"))
        with mock.patch.object(skills, "_unloaded", side_effect=AssertionError), \
                mock.patch.object(skills, "_just_changed", side_effect=AssertionError):
            for seconds in (0, 11):
                with self.subTest(seconds=seconds), self.later(seconds):
                    self.assertIn("above the max_tier", self.asked("deploy"))
        self.assertNotIn("waits", store.load_part(skills.REFUSED_FILE, os.environ["CLAUDE_PID"]))


class AConfigChangeHook(SessionPluginCase):
    """`settings.change_hooked` finds a `ConfigChange` hook in any settings source, and counts one it can't read."""

    def test_each_source_and_an_unreadable_file(self):
        self.assertFalse(settings.change_hooked(self.project, {}))
        hooks_on = {"hooks": {"ConfigChange": [{"hooks": [{"type": "command", "command": "true"}]}]}}
        for path in (self.home / "settings.json", self.project / ".claude" / "settings.json",
                     self.project / ".claude" / "settings.local.json"):
            with self.subTest(path=path.name):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(json.dumps(hooks_on).encode())
                self.assertTrue(settings.change_hooked(self.project, {}))
                path.write_bytes(json.dumps({"hooks": {"PreToolUse": []}}).encode())
                self.assertFalse(settings.change_hooked(self.project, {}))
                path.unlink()
        self.started(["claude", "--settings", json.dumps(hooks_on)])
        self.assertTrue(settings.change_hooked(self.project, {}))
        self.started(["claude"])
        (self.home / "settings.json").write_bytes(b"\xff")
        with mock.patch.object(settings, "_read", lambda path, read: None):
            self.assertTrue(settings.change_hooked(self.project, {}))

    def test_only_a_matcher_that_can_match_skills_counts(self):
        path = self.home / "settings.json"
        for matcher, counts in ((None, True), ("", True), ("*", True), ("skills", True), ("user_settings|skills", True),
                                ("project_settings, skills", True), ("^sk", True), (".*", True), ("[", True), (7, True),
                                ("user_settings", False), ("user_settings|policy_settings", False), ("^user", False),
                                ("skill", False), ("Skills", False)):
            with self.subTest(matcher=matcher):
                group = {"hooks": [{"type": "command", "command": "true"}]}
                if matcher is not None:
                    group["matcher"] = matcher
                path.write_bytes(json.dumps({"hooks": {"ConfigChange": [group]}}).encode())
                self.assertEqual(settings.change_hooked(self.project, {}), counts)
