"""A plugin loaded for one session (`--plugin-dir`, `--plugin-dir-no-mcp`, `--plugin-url`, `CLAUDE_CODE_PLUGIN_DIRS`), from
a skills folder or synced from claude.ai has no install record, so the Skill hook finds its fork skills where Claude Code
loads them. Measured on Claude Code 2.1.351 against a local endpoint, but for the synced and project skills folder ones."""
from __future__ import annotations

import json
import os
from pathlib import Path
from unittest import mock

from test_skill_forks import SkillCase
from modelrouter import hooks, skills, store

FORK = "---\ndescription: d\ncontext: fork\nmodel: {}\n---\nx\n"


class SessionPluginCase(SkillCase):
    def setUp(self):
        super().setUp()
        self.options(max_tier="sonnet")
        os.environ["CLAUDE_PID"] = "4242"
        self.started(["claude"])
        self.other = Path(self.tmp.name) / "other"

    def started(self, argv: list[str] | None) -> None:
        """Claude Code's launch arguments for the rest of the test."""
        patch = mock.patch.object(skills.launch, "argv", lambda pid: argv)
        patch.start()
        self.addCleanup(patch.stop)

    def plugin(self, folder: Path, name: str | None, model: str = "opus", text: str = FORK) -> Path:
        """A plugin at `folder`, with a manifest naming it `name` (none for None), whose skill `deploy` forks on `model`."""
        (folder / "skills" / "deploy").mkdir(parents=True, exist_ok=True)
        (folder / "skills" / "deploy" / "SKILL.md").write_bytes(text.format(model).encode("utf-8"))
        if name is not None:
            (folder / ".claude-plugin").mkdir(exist_ok=True)
            (folder / ".claude-plugin" / "plugin.json").write_bytes(json.dumps({"name": name}).encode("utf-8"))
        return folder


class APluginDirFolderIsSearched(SessionPluginCase):
    def test_a_fork_above_the_cap_is_refused_by_each_flag_form(self):
        root = self.plugin(self.other / "devp", "devp")
        for argv in (["claude", "--plugin-dir", str(root)], ["claude", f"--plugin-dir={root}"],
                     ["claude", "--plugin-dir-no-mcp", str(root)], ["claude", "--model", "opus", "--plugin-dir", str(root)]):
            with self.subTest(argv=argv):
                self.started(argv)
                text = self.asked("devp:deploy")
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

    def test_a_relative_folder_in_a_session_that_moved_refuses_plugin_skills(self):
        self.plugin(self.other / "devp", "devp", "haiku")
        self.started(["claude", "-w", "wt", "--plugin-dir", os.path.join("..", "other", "devp")])
        self.assertIn("--plugin-dir", self.asked("devp:deploy"))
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
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": os.path.join("..", "other", "devq")}):
            self.assertEqual(self.verdict("devq:deploy"), "")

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
                self.assertIn("--plugin-url", text)
                self.assertIn("max_tier", text)
                self.assertEqual(self.verdict("devz:deploy"), "deny")
                self.assertEqual(self.verdict("forky"), "")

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
        many = os.pathsep.join(str(self.other / f"p{n}") for n in range(skills.PLUGIN_DIRS + 1))
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_DIRS": many}):
            self.assertIn("fewer folders", self.asked("acme:deploy"))
            self.assertEqual(self.verdict("forky"), "")

    def test_arguments_read_unsure_refuse_a_plugin_skill_found_nowhere(self):
        root = self.plugin(self.other / "devp", "devp", text="---\ndescription: d\n---\nx\n")
        self.started(["claude bg-spare", "--bg-spare", "/tmp/x.sock"])
        text = self.asked("devp:deploy")
        self.assertIn("--bg", text)
        self.assertIn("max_tier", text)
        self.started(["claude", "--bg-spare", "--plugin-dir", str(root)])
        self.assertEqual(self.verdict("devp:deploy"), "")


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

    def test_a_data_path_under_it_names_no_config_folder(self):
        moved = Path(self.tmp.name) / "seed" / "plugins"
        with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": str(moved / "data" / "model-router-inline"),
                                          "CLAUDE_CODE_PLUGIN_CACHE_DIR": str(moved)}):
            os.environ.pop("CLAUDE_CONFIG_DIR")
            self.assertEqual(store.claude_home(), Path.home() / ".claude")


class PluginsInASkillsFolderOrSynced(SessionPluginCase):
    def test_a_plugin_in_the_users_skills_folder_is_searched(self):
        self.plugin(self.home / "skills" / "devs", "devs")
        self.assertEqual(self.verdict("devs:deploy"), "deny")

    def test_a_plugin_in_the_projects_skills_folder_is_searched(self):
        self.plugin(self.project / ".claude" / "skills" / "devs", "devs")
        self.assertEqual(self.verdict("devs:deploy"), "deny")

    def test_a_plugin_synced_from_claude_ai_is_searched(self):
        self.plugin(self.home / "plugins" / "synced" / "acct_org" / "devs", "devs")
        self.assertEqual(self.verdict("devs:deploy"), "deny")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_PLUGIN_CACHE_DIR": str(Path(self.tmp.name) / "alt")}):
            self.assertEqual(self.verdict("devs:deploy"), "deny")

    def test_with_no_limit_such_a_plugin_is_not_searched(self):
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        self.plugin(self.home / "skills" / "devs", "devs")
        with mock.patch.object(skills, "_unrecorded") as unrecorded:
            self.assertEqual(self.verdict("devs:deploy"), "")
        unrecorded.assert_not_called()
