"""A skill with `context: fork` starts a subagent on its own `model`, or its agent's, which no Agent call carries."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

from support import PLUGIN, SLOWDOWN, TOO_DEEP, Sandbox, run_hook
from modelrouter import agents, hooks, router, session, settings, skills, spawn, store
from modelrouter import config as cfg
from modelrouter import mod as modpath


def skill(front: str) -> bytes:
    return f"---\nname: forky\ndescription: does a job\n{front}---\nDo the task.\n".encode("utf-8")


class SkillCase(Sandbox):
    def setUp(self):
        super().setUp()
        # The walk up from the project stops at the home folder, so no skills folder above the temp folder is read.
        patch = mock.patch.dict(os.environ, {"HOME": self.tmp.name, "USERPROFILE": self.tmp.name,
                                             "CLAUDE_PROJECT_DIR": str(self.project)})
        patch.start()
        self.home_patch = patch
        # A session whose launch arguments read, as on macOS and Linux; a test that needs others patches them.
        launch_patch = mock.patch.object(skills.launch, "argv", lambda pid: ["claude"])
        launch_patch.start()
        self.addCleanup(launch_patch.stop)
        # Managed settings the hook can read, as off Windows; a test of the registry sets it.
        registry_patch = mock.patch.object(settings, "REGISTRY", False)
        registry_patch.start()
        self.addCleanup(registry_patch.stop)
        self.session_on("claude-sonnet-5-5")

    def tearDown(self):
        self.home_patch.stop()
        super().tearDown()

    def held(self) -> None:
        """The mod runs, so the lookup walks the nested folders under a limit as well."""
        patch = mock.patch.object(session, "mod_runs", lambda *args: True)
        patch.start()
        self.addCleanup(patch.stop)

    def unguarded(self) -> None:
        """A workflow pin over the cap, which the mod's step guard leaves alone, so a cut search still refuses."""
        self.options(CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="opus")

    def lenient(self) -> None:
        """No name is refused only because a nested copy may take it, so each other check shows on its own."""
        patch = mock.patch.object(skills, "_strict", lambda *args: "")
        patch.start()
        self.addCleanup(patch.stop)

    def put(self, front: str | bytes, folder: Path | None = None, name: str = "forky") -> Path:
        path = (folder or self.project / ".claude" / "skills") / name / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(front if isinstance(front, bytes) else skill(front))
        return path

    def asked(self, name: str = "forky", session: str = "s1") -> str:
        """The refusal's text for a Skill call, '' when it goes ahead."""
        out = hooks.pre_skill({"session_id": session, "cwd": str(self.project), "tool_name": "Skill",
                               "tool_input": {"skill": name}})
        spec = (out or {}).get("hookSpecificOutput") or {}
        return spec.get("permissionDecisionReason", "") if spec.get("permissionDecision") == "deny" else ""

    def verdict(self, name: str = "forky") -> str:
        """The decision the hook gives a Skill call: 'deny', or '' when it goes ahead."""
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill",
                               "tool_input": {"skill": name}})
        return ((out or {}).get("hookSpecificOutput") or {}).get("permissionDecision", "")

    def denied(self, cwd: Path, name: str = "deploy") -> bool:
        """Whether the Skill hook refuses `name` called from `cwd`."""
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(cwd), "tool_name": "Skill", "tool_input": {"skill": name}})
        return bool(out) and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    def walks(self, typed: str, cwd: Path | None = None) -> tuple:
        """How many nested skill walks typing `/typed` starts, and the turn's effort after it."""
        walked = mock.Mock(return_value=[])
        base = {"session_id": "s1", "cwd": str(cwd or self.project), "prompt_id": "w1", "prompt": f"/{typed}"}
        with mock.patch.object(skills, "_nested", walked):
            hooks.user_prompt({**base, "hook_event_name": "UserPromptSubmit"})
            hooks.user_prompt({**base, "hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
                               "command_name": typed, "command_args": "", "command_source": "projectSettings"})
        return walked.call_count, session.turn_effort({"session_id": "s1", "prompt_id": "w1"})

    def settings_file(self, value: dict | bytes, name: str = "settings.json") -> Path:
        path = self.project / ".claude" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode("utf-8"))
        return path

    def installed(self, root: Path, plugin: str = "acme@market") -> None:
        """Records `plugin` as installed at `root` in the home folder's installed_plugins.json."""
        (self.home / "plugins").mkdir(parents=True, exist_ok=True)
        (self.home / "plugins" / "installed_plugins.json").write_bytes(
            json.dumps({"version": 2, "plugins": {plugin: [{"installPath": str(root)}]}}).encode("utf-8"))


class ForkedSkills(SkillCase):
    def test_a_fork_skill_whose_model_runs_above_the_cap_is_refused_and_named(self):
        self.options(max_tier="sonnet")
        path = self.put("context: fork\nmodel: opus\n")
        text = self.asked()
        self.assertTrue(text.startswith("Model Router: "), text)
        self.assertEqual(len(text.splitlines()), 1)
        for word in ("forky", "opus", "max_tier", "SKILL.md"):
            self.assertIn(word, text)
        self.assertTrue(path.exists())

    def test_a_fork_skill_whose_agent_is_missing_says_to_add_it_or_change_the_limit(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nagent: nosuch\n")
        text = self.asked()
        for word in ("the agent nosuch", "add the agent nosuch", "/config"):
            self.assertIn(word, text)

    def test_a_fork_skill_on_a_model_the_registry_cannot_place_says_to_change_it_or_the_limit(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: claude-weird-9\n")
        text = self.asked()
        for word in ("can't place", "change the model", "/config"):
            self.assertIn(word, text)

    def test_a_fork_skill_inside_the_limits_runs(self):
        self.options(max_tier="sonnet", min_tier="sonnet")
        for front in ("context: fork\nmodel: sonnet\n", "context: fork\nmodel: claude-sonnet-5-5\n",
                      "context: fork\n", "context: fork\nmodel: inherit\n", "context: fork\nagent: general-purpose\n"):
            with self.subTest(front=front):
                self.put(front)
                self.assertEqual(self.asked(), "")

    def test_a_skill_that_is_no_fork_runs_whatever_its_model(self):
        self.options(max_tier="sonnet")
        for front in ("model: opus\n", "context: other\nmodel: opus\n", "model: opus\ncontext: null\n"):
            with self.subTest(front=front):
                self.put(front)
                self.assertEqual(self.asked(), "")

    def test_a_fork_skill_below_the_floor_is_refused(self):
        self.options(min_tier="sonnet")
        self.put("context: fork\nmodel: haiku\n")
        self.assertIn("min_tier", self.asked())

    def test_the_agent_the_skill_forks_to_decides_the_model_when_the_skill_names_none(self):
        self.options(max_tier="sonnet")
        self.agent("opusy", "opus")
        self.put("context: fork\nagent: opusy\n")
        self.assertIn("opus", self.asked())
        self.put("context: fork\nagent: opusy\nmodel: sonnet\n")  # the skill's own model comes first
        self.assertEqual(self.asked(), "")
        self.agent("sonnety", "sonnet")
        self.put("context: fork\nagent: sonnety\n")
        self.assertEqual(self.asked(), "")

    def test_a_model_an_alias_variable_runs_above_the_cap_counts_as_what_it_runs(self):
        self.options(max_tier="sonnet")
        os.environ["ANTHROPIC_DEFAULT_HAIKU_MODEL"] = "claude-fable-5-2"
        self.put("context: fork\nmodel: haiku\n")
        text = self.asked()
        self.assertIn("fable", text)
        self.assertIn("ANTHROPIC_DEFAULT_HAIKU_MODEL", text)

    def test_the_variable_that_sets_every_subagents_model_decides_a_fork_that_names_none(self):
        self.options(max_tier="sonnet", CLAUDE_CODE_SUBAGENT_MODEL="opus")
        self.put("context: fork\n")
        self.assertIn("opus", self.asked())
        self.options(CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.put("context: fork\nmodel: haiku\n")
        self.assertIn("opus", self.asked())

    def test_a_skill_that_inherits_runs_on_the_sessions_model_whatever_the_variables_say(self):
        self.session_on("claude-opus-5-5")
        self.options(max_tier="sonnet", CLAUDE_CODE_SUBAGENT_MODEL="sonnet", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.put("context: fork\nmodel: inherit\n")
        text = self.asked()
        for word in ("forky", "session's model", "opus", "max_tier"):
            self.assertIn(word, text)
        self.session_on("claude-sonnet-5-5")
        self.assertEqual(self.asked(), "")
        self.options(max_tier="opus", min_tier="opus")
        self.assertIn("min_tier", self.asked())

    def test_a_skill_that_inherits_runs_on_the_sessions_model_not_its_agents_or_the_unforced_variable(self):
        self.session_on("claude-opus-5-5")
        self.options(max_tier="sonnet", CLAUDE_CODE_SUBAGENT_MODEL="haiku")
        self.agent("sonnety", "sonnet")
        for front in ("context: fork\nmodel: inherit\n", "context: fork\nmodel: inherit\nagent: sonnety\n"):
            with self.subTest(front=front):
                self.put(front)
                self.assertIn("session's model", self.asked())
        self.session_on("claude-sonnet-5-5")
        self.agent("opusy", "opus")
        self.put("context: fork\nmodel: inherit\nagent: opusy\n")
        self.assertEqual(self.asked(), "")

    def test_a_user_skill_is_held_to_the_cap_too(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n", self.home / "skills")
        self.assertIn("opus", self.asked())

    @unittest.skipIf(os.name == "nt", "Windows keeps control characters out of file names")
    def test_a_user_skill_folder_name_with_control_characters_is_not_echoed(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n", self.home / "skills", name="x\x1b]0;pwned\x07y")
        text = self.asked("forky")
        self.assertIn("opus", text)
        self.assertNotRegex(text, "[\x00-\x1f\x7f-\x9f]")
        self.assertNotIn("pwned", text)

    def test_a_skill_the_router_cannot_read_with_confidence_is_refused_under_a_cap_and_names_the_file(self):
        self.options(max_tier="sonnet")
        forms = {
            "a block scalar model": "context: fork\nmodel: >-\n  opus\n",
            "a quoted model key": 'context: fork\n"model": opus\n',
            "a second model key": "context: fork\nmodel: haiku\nmodel: opus\n",
            "a context over two lines": "context:\n  fork\nmodel: opus\n",
            "a second context key": "context: other\ncontext: fork\nmodel: opus\n",
            "a quoted context key": '"context": fork\nmodel: opus\n',
            "a complex key": "? context\n: fork\nmodel: opus\n",
            "a flow map": "{context: fork, model: opus}\n",
            "a block scalar agent": "context: fork\nagent: >-\n  opusy\n",
        }
        for form, front in forms.items():
            with self.subTest(form=form):
                path = self.put(front)
                text = self.asked()
                self.assertIn("SKILL.md", text)
                self.assertIn("can't be read", text)
                self.assertTrue(path.exists())

    def test_a_file_with_no_closer_longer_than_the_head_is_unread(self):
        self.options(max_tier="sonnet")
        self.put(b"---\nname: forky\ncontext: fork\nmodel: opus\n" + b"x" * 30000)
        self.assertIn("can't be read", self.asked())

    def test_a_skill_with_no_frontmatter_or_a_short_unclosed_one_is_no_fork(self):
        self.options(max_tier="sonnet")
        for raw in (b"Do the task.\n", b"---\ncontext: fork\nmodel: opus\n"):
            with self.subTest(raw=raw):
                self.put(raw)
                self.assertEqual(self.asked(), "")

    def test_a_skill_found_nowhere_runs(self):
        self.options(max_tier="sonnet")
        self.assertEqual(self.asked("simplify"), "")
        self.assertEqual(self.asked(""), "")

    def test_a_skill_is_found_by_the_name_its_frontmatter_gives_and_with_a_slash(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n", name="other-folder")
        self.assertIn("opus", self.asked("forky"))
        self.assertIn("opus", self.asked("/forky"))

    def test_a_plugin_skill_is_found_by_its_plugin_and_name(self):
        self.options(max_tier="sonnet")
        self.held()
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        self.put("context: fork\nmodel: opus\n", root / "skills")
        self.installed(root)
        self.assertIn("opus", self.asked("acme:forky"))
        self.assertEqual(self.asked("other:forky"), "")

    def test_with_no_cap_or_floor_a_project_skill_above_the_sessions_model_is_refused_and_a_users_runs(self):
        self.put("context: fork\nmodel: opus\n")
        text = self.asked()
        self.assertIn("session", text)
        self.assertIn("SKILL.md", text)
        self.put("context: fork\nmodel: sonnet\n")
        self.assertEqual(self.asked(), "")
        (self.project / ".claude" / "skills" / "forky").joinpath("SKILL.md").unlink()
        self.put("context: fork\nmodel: opus\n", self.home / "skills")
        self.assertEqual(self.asked(), "")

    def test_with_no_cap_or_floor_a_line_read_unsure_still_holds_a_project_skill_to_the_session(self):
        (self.project / ".claude" / "agents").mkdir(parents=True)
        (self.project / ".claude" / "agents" / "reviewer.md").write_bytes(b"---\nname: reviewer\ndescription: d\nmodel: opus\n---\nx\n")
        for body in ("context: fork\nmodel: opus\n", "context: fork\nagent: reviewer\n"):
            self.put(body)
            for line in (["claude bg-spare", "--bg-spare", "/tmp/x.sock"], ["claude", "-w", "wt", "--add-dir", "rel"]):
                with self.subTest(body=body, line=line), mock.patch.object(skills.launch, "argv", lambda pid: line):
                    self.assertIn("session", self.asked())

    def test_with_no_cap_or_floor_an_unreadable_project_skill_runs(self):
        self.put("context: fork\nmodel: >-\n  opus\n")
        self.assertEqual(self.asked(), "")

    def test_routing_off_leaves_skills_alone(self):
        self.options(max_tier="sonnet", routing_mode="off")
        self.put("context: fork\nmodel: opus\n")
        self.assertEqual(self.asked(), "")

    def test_a_call_with_no_skill_name_runs(self):
        self.options(max_tier="sonnet")
        for tool_input in ({}, {"skill": 5}, {"skill": None}, "text"):
            with self.subTest(tool_input=tool_input):
                self.assertIsNone(hooks.pre_skill({"session_id": "s1", "cwd": str(self.project), "tool_input": tool_input}))

    def test_the_hook_is_registered_for_the_skill_tool_and_answers_through_the_launcher(self):
        config = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        entry = next(e for e in config["hooks"]["PreToolUse"] if e["matcher"] == "Skill")
        self.assertEqual(entry["hooks"][0]["args"][-1], "pre-skill")
        self.assertIn("pre-skill", (PLUGIN / "scripts" / "model-router.sh").read_text(encoding="utf-8"))
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n")
        out = json.loads(run_hook("pre-skill", {"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill",
                                                "tool_input": {"skill": "forky"}}))
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")


class AForkSkillWhenASettingsFileCannotBeRead(SkillCase):
    def test_a_fork_skill_is_refused_under_a_limit_when_a_project_or_local_settings_file_is_unread(self):
        for limit in ({"max_tier": "sonnet"}, {"min_tier": "sonnet"}):
            for name in ("settings.json", "settings.local.json"):
                with self.subTest(limit=limit, file=name):
                    self.save_options(**limit)
                    self.put("context: fork\nmodel: sonnet\n")
                    path = self.settings_file(b"[" * TOO_DEEP + b"]" * TOO_DEEP, name)
                    self.assertEqual(self.verdict(), "deny")
                    self.assertIn(name, self.asked())
                    self.assertIn("nested too deeply", self.asked())
                    self.assertTrue(self.asked().endswith("Ask the user to fix the file."), self.asked())
                    path.unlink()
                    self.assertEqual(self.verdict(), "")

    def test_a_fork_skill_is_refused_under_a_limit_naming_the_whole_path_of_another_repositorys_local_file_that_sets_a_key(self):
        (self.project / ".git").mkdir()
        other = self.project.parent / "other"
        (other / ".git").mkdir(parents=True)
        (other / "pkg").mkdir()
        foreign = other / "pkg" / ".claude" / "settings.local.json"
        foreign.parent.mkdir()
        foreign.write_bytes(json.dumps({"effortLevel": "high"}).encode("utf-8"))
        self.put("context: fork\nmodel: sonnet\n")
        call = {"session_id": "s1", "cwd": str(other / "pkg"), "tool_name": "Skill", "tool_input": {"skill": "forky"}}
        self.save_options(max_tier="sonnet")
        spec = (hooks.pre_skill(call) or {}).get("hookSpecificOutput") or {}
        self.assertEqual(spec.get("permissionDecision"), "deny")
        self.assertIn(f"{foreign.as_posix()} (sets effortLevel)", spec["permissionDecisionReason"])
        self.assertIn("cd back", spec["permissionDecisionReason"])
        self.save_options(max_tier="none")
        self.assertEqual((hooks.pre_skill(call) or {}).get("hookSpecificOutput", {}).get("permissionDecision", ""), "")

    def test_a_skill_that_is_no_fork_runs_and_the_mods_layers_let_a_fork_run_with_or_without_a_limit(self):
        self.save_options(max_tier="sonnet")
        self.settings_file(b"[" * TOO_DEEP + b"]" * TOO_DEEP)
        self.put("model: sonnet\n")
        self.assertEqual(self.verdict(), "")
        self.put("context: fork\nmodel: sonnet\n")
        modpath.start({"session_id": "s1", "settings": {"policy": {}, "user": {}, "project": {}, "local": {}}})
        self.assertEqual(self.verdict(), "")
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        (self.home / "settings.json").unlink()
        self.assertEqual(self.verdict(), "")


class AForkSkillModelIsPlacedLikeAnAgentCallsModel(SkillCase):
    def test_an_exact_model_id_a_model_override_moves_above_the_cap_is_refused(self):
        self.options(max_tier="sonnet")
        self.settings_file({"modelOverrides": {"claude-haiku-4-5-20251001": "claude-fable-5-2"}})
        self.put("context: fork\nmodel: claude-haiku-4-5-20251001\n")
        self.assertEqual(self.verdict(), "deny")
        self.assertIn("modelOverrides", self.asked())
        self.put("context: fork\nmodel: claude-haiku-4-5\n")  # another ID the entry does not name
        self.assertEqual(self.verdict(), "")

    def test_a_project_agent_whose_description_is_a_map_or_a_list_is_none_so_its_fork_runs_on_the_session(self):
        """Measured on Claude Code 2.1.351 and 2.1.352: it skips the file, and a fork to a name no agent has runs
        general-purpose on the session's model."""
        self.options(max_tier="sonnet")
        self.session_on("claude-opus-5-5")
        (self.project / ".claude" / "agents").mkdir(parents=True)
        for value, decision in (("{d: e}", "deny"), ("[d]", "deny"), ("\n  d: e", "deny"), ("\n  - d", "deny"), ("d", "")):
            with self.subTest(value=value):
                (self.project / ".claude" / "agents" / "probe2.md").write_bytes(
                    f"---\nname: probe2\ndescription: {value}\nmodel: haiku\n---\nbody\n".encode())
                self.put("context: fork\nagent: probe2\n")
                self.assertEqual(self.verdict(), decision)

    def test_the_default_alias_counts_as_the_strongest_model(self):
        self.put("context: fork\nmodel: default\n")
        self.options(max_tier="sonnet")
        self.assertEqual(self.verdict(), "deny")
        self.options(max_tier="fable")
        self.assertEqual(self.verdict(), "")
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        self.options(min_tier="opus")
        self.assertEqual(self.verdict(), "")

    def test_a_model_the_registry_cannot_place_is_refused_under_a_limit_naming_the_file(self):
        self.put("context: fork\nmodel: my-gateway-model\n")
        for limit in ({"max_tier": "sonnet"}, {"min_tier": "sonnet"}):
            with self.subTest(limit=limit):
                self.options(**limit)
                self.assertEqual(self.verdict(), "deny")
                self.assertIn("SKILL.md", self.asked())
                self.assertIn("my-gateway-model", self.asked())
        for key in ("CLAUDE_PLUGIN_OPTION_MAX_TIER", "CLAUDE_PLUGIN_OPTION_MIN_TIER"):
            os.environ.pop(key)
        self.assertEqual(self.verdict(), "")

    def test_the_skills_model_comes_before_an_unforced_variable_and_its_agents_too(self):
        self.options(max_tier="sonnet", CLAUDE_CODE_SUBAGENT_MODEL="opus")
        self.put("context: fork\nmodel: haiku\n")
        self.assertEqual(self.verdict(), "")
        self.agent("sonnety", "sonnet")
        self.put("context: fork\nagent: sonnety\n")
        self.assertEqual(self.verdict(), "")
        self.put("context: fork\n")  # no model anywhere: the variable decides
        self.assertEqual(self.verdict(), "deny")

    def test_a_fork_below_the_floor_is_refused_since_a_skill_call_has_no_model_to_raise(self):
        self.options(min_tier="opus")
        self.put("context: fork\nmodel: haiku\n")
        self.assertEqual(self.verdict(), "deny")
        self.assertIn("min_tier", self.asked())
        self.assertIn("no model to raise", self.asked())

    def test_an_agent_the_reader_cannot_find_runs_on_a_model_it_cannot_tell(self):
        self.put("context: fork\nagent: nobody-knows\n")
        self.options(max_tier="sonnet")
        self.assertEqual(self.verdict(), "deny")
        self.assertIn("nobody-knows", self.asked())
        self.put("context: fork\nagent: Explore\n")
        self.assertEqual(self.verdict(), "")
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        self.put("context: fork\nagent: nobody-knows\n")
        self.assertEqual(self.verdict(), "")


class ExploreUnderAFableSession(SkillCase):
    def setUp(self):
        super().setUp()
        self.session_on("claude-fable-5")
        self.put("context: fork\nagent: Explore\n")

    def test_on_the_anthropic_api_path_explore_runs_on_opus_so_a_cap_of_opus_lets_it_go(self):
        self.options(max_tier="opus")
        self.assertEqual(self.asked(), "")

    def test_on_the_anthropic_api_path_a_cap_of_sonnet_refuses_and_names_opus(self):
        self.options(max_tier="sonnet")
        text = self.asked()
        self.assertIn("opus", text)
        self.assertNotIn("fable", text)

    def test_the_opus_alias_is_read_as_the_environment_moves_it(self):
        self.options(max_tier="sonnet")
        os.environ["ANTHROPIC_DEFAULT_OPUS_MODEL"] = "claude-sonnet-5-5"
        self.assertEqual(self.asked(), "")

    def test_on_a_third_party_provider_explore_stays_on_fable(self):
        self.options(max_tier="opus", CLAUDE_CODE_USE_FOUNDRY="1")
        text = self.asked()
        self.assertIn("fable", text)
        self.assertIn("session's model", text)

    def test_a_provider_the_router_cannot_read_is_refused_under_a_limit_without_naming_fable(self):
        self.options(max_tier="opus", CLAUDE_CODE_USE_BEDROCK="1", CLAUDE_CODE_USE_VERTEX="1")
        text = self.asked()
        self.assertIn("can't tell", text)
        self.assertNotIn("fable", text)

    def test_a_provider_the_router_cannot_read_is_let_through_with_no_limit(self):
        self.options(CLAUDE_CODE_USE_BEDROCK="1", CLAUDE_CODE_USE_VERTEX="1")
        self.assertEqual(self.asked(), "")

    def test_plan_keeps_the_sessions_model_on_every_path(self):
        self.put("context: fork\nagent: Plan\n")
        self.options(max_tier="opus")
        self.assertIn("fable", self.asked())


class TheDefaultUsersRefusalSaysHowToRunTheSkill(SkillCase):
    def test_the_refusal_names_the_typed_command_and_the_skills_model(self):
        self.put("context: fork\nmodel: opus\n")
        text = self.asked()
        self.assertEqual(self.verdict(), "deny")
        self.assertIn("type /forky", text)
        self.assertIn("model", text)
        self.assertEqual(len(text.splitlines()), 1)

    def test_a_refusal_under_a_limit_offers_no_typed_command(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n")
        self.assertNotIn("type /forky", self.asked())


class TheSearchForASkillLooksWhereClaudeCodeDoes(SkillCase):
    def setUp(self):
        super().setUp()
        self.options(max_tier="sonnet")
        self.held()

    def named(self, folder: str, name: str, front: str = "") -> None:
        self.put(f"---\nname: {name}\ndescription: x\n{front}---\nbody\n".encode(), name=folder)

    def test_a_folder_name_hit_does_not_hide_another_skill_that_has_the_name(self):
        self.named("review", "review-lite")
        self.named("zz", "review", "context: fork\nmodel: opus\n")
        self.assertEqual(self.verdict("review"), "deny")

    def test_a_name_match_past_the_hundredth_folder_is_found(self):
        for i in range(150):
            self.named(f"plain{i:03d}", f"plain{i:03d}")
        self.named("zzz-last", "forky", "context: fork\nmodel: opus\n")
        self.assertEqual(self.verdict(), "deny")

    def test_a_skill_in_a_nested_skills_folder_is_found_by_its_name_and_by_its_path(self):
        self.put("context: fork\nmodel: opus\n", self.project / "apps" / "web" / ".claude" / "skills")
        for name in ("forky", "apps/web:forky"):
            with self.subTest(name=name):
                self.assertEqual(self.verdict(name), "deny")
                self.assertIn("apps/web/.claude/skills/forky/SKILL.md", self.asked(name).replace("\\", "/"))

    def test_a_command_file_is_found_at_the_top_and_in_a_folder(self):
        for rel, name in (("topcmd.md", "topcmd"), ("frontend/component.md", "frontend:component")):
            with self.subTest(name=name):
                path = self.project / ".claude" / "commands" / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"---\ndescription: x\ncontext: fork\nmodel: opus\n---\nbody\n")
                self.assertEqual(self.verdict(name), "deny")

    def test_a_name_with_characters_beyond_plain_ones_is_still_found(self):
        self.put("context: fork\nmodel: opus\n", name="d\u00e9ploy")
        self.assertEqual(self.verdict("d\u00e9ploy"), "deny")

    def test_a_skill_whose_name_cannot_be_read_may_be_any_skill_under_a_limit(self):
        self.put(b"---\nname: >-\n  forky\ndescription: x\n---\nbody\n", name="odd")
        for name in ("forky", "simplify", "odd"):
            with self.subTest(name=name):
                text = self.asked(name)
                self.assertIn("can't be read" if name == "odd" else f"can't read, may be the skill {name}", text)
                self.assertIn("odd/SKILL.md", text)
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        for name in ("forky", "simplify", "odd"):
            with self.subTest(no_limit=name):
                self.assertEqual(self.verdict(name), "")

    def test_a_skill_that_cannot_be_read_refuses_the_other_skills_only_under_a_limit(self):
        self.put(b"---\nname: [a, b\ndescription: x\n---\nbody\n", name="broken")
        self.put("context: fork\nmodel: sonnet\n")
        self.assertIn("broken/SKILL.md", self.asked("forky"))
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        self.assertEqual(self.verdict("forky"), "")
        self.assertEqual(self.verdict("other"), "")

    def test_a_fork_whose_name_cannot_be_read_is_held_for_the_name_it_may_give(self):
        self.put(b"---\nname: >-\n  deploy\ndescription: x\ncontext: fork\nmodel: opus\n---\nbody\n", name="innocuous")
        self.assertIn("innocuous/SKILL.md", self.asked("deploy"))
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        self.assertEqual(self.verdict("deploy"), "")

    def test_a_readable_file_whose_name_is_unsure_is_held_by_its_fork_alone(self):
        twice = b"---\nname: deploy\nname: deploy\ndescription: x\n%s---\nbody\n"
        self.put(twice % b"", name="plain")
        self.put(twice % b"context: fork\nmodel: sonnet\n", name="inside")
        self.assertEqual(self.verdict("deploy"), "")
        self.put(twice % b"context: fork\nmodel: opus\n", name="innocuous")
        for name in ("deploy", "anything"):
            with self.subTest(name=name):
                text = self.asked(name)
                self.assertIn("opus", text)
                self.assertIn("innocuous/SKILL.md", text)
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        self.assertEqual(self.verdict("deploy"), "")  # a project's fork above the session's model, by a name it may not have

    def test_a_plugin_skill_folder_whose_name_cannot_be_read_counts_too(self):
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        (root / ".claude-plugin").mkdir(parents=True)
        (root / ".claude-plugin" / "plugin.json").write_bytes(json.dumps({"name": "acme", "skills": ["./one"]}).encode())
        self.installed(root)
        (root / "one").mkdir()
        (root / "one" / "SKILL.md").write_bytes(b"---\nname: >-\n  deploy\ncontext: fork\nmodel: opus\n---\nbody\n")
        for name in ("deploy", "acme:deploy"):
            with self.subTest(name=name):
                self.assertIn("one/SKILL.md", self.asked(name))

    def test_a_name_over_400_characters_is_refused_under_a_limit_and_passes_with_none(self):
        name = ":".join(["a" * 140, "b" * 140, "c" * 140])
        self.assertIn("400", self.asked(name))
        self.assertNotIn("a" * 100, self.asked(name))
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
        self.assertEqual(self.verdict(name), "")

    def test_a_refusal_never_echoes_control_characters_in_the_name(self):
        self.unguarded()
        name = "x\x1b]0;pwned\x07y"
        with mock.patch.object(skills, "SCAN_DIRS", 0):
            text = self.asked(name)
        self.assertIn("search", text)
        self.put(b"---\nname: >-\n  deploy\ncontext: fork\nmodel: opus\n---\nbody\n", name="innocuous")
        out = hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "hook_event_name": "UserPromptExpansion",
                                 "expansion_type": "slash_command", "command_name": name, "prompt": "/" + name})
        for text in (text, self.asked(name), (out or {}).get("reason", "")):
            with self.subTest(text=text):
                self.assertIn("can't", text)
                self.assertNotRegex(text, "[\x00-\x1f\x7f-\x9f]")
                self.assertNotIn("pwned", text)

    def test_a_refusal_never_echoes_control_characters_in_the_agent_a_skill_names(self):
        # With a bracket in it, the agent is a value the retry may take whole, so the file is the unread one.
        for agent, said in ((b"x\x1b[2J\x1b]0;pwned\x07y", "can't be read"), (b"x\x1bP0;pwned\x07y", "its agent")):
            self.put(b"---\nname: forky\ndescription: x\ncontext: fork\nagent: " + agent + b"\n---\nbody\n")
            out = hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "hook_event_name": "UserPromptExpansion",
                                     "expansion_type": "slash_command", "command_name": "forky", "prompt": "/forky"})
            for text in (self.asked(), (out or {}).get("reason", "")):
                with self.subTest(text=text):
                    self.assertIn(said, text)
                    self.assertNotRegex(text, "[\x00-\x1f\x7f-\x9f]")
                    self.assertNotIn("pwned", text)

    def test_frontmatter_that_closes_mid_line_is_read_as_claude_code_reads_it(self):
        self.options(max_tier="sonnet")
        self.put(b"---\nname: forky\ndescription: x\nmodel: opus\ncontext: fork---\n---\nbody\n")
        self.assertEqual(self.verdict("forky"), "deny")
        self.put(b"---\ncontext: fork\nmodel: opus\nname: deploy---\n---\nbody\n", name="zz")
        self.assertEqual(self.verdict("deploy"), "deny")
        self.put(b"---\nname: forky\ndescription: x---\ncontext: fork\nmodel: opus\n---\nbody\n")
        self.assertEqual(self.verdict("forky"), "")

    def test_a_value_the_quoting_retry_takes_whole_is_unread_under_a_limit(self):
        """Measured on Claude Code 2.1.351 and 2.1.352: where YAML can't read the frontmatter, a fork skill's `model: haiku
        # c` runs on the model `haiku # c`, and `"haiku" # c` on haiku."""
        self.options(max_tier="sonnet")
        for front, want in (("description: [WIP] x\ncontext: fork\nmodel: haiku # c\n", "deny"),
                            ("description: d\ncontext: fork\nmodel: haiku # c\nnotes: a: b\n", "deny"),
                            ("description: [WIP] x\ncontext: fork\nagent: Explore # c\n", "deny"),
                            ('description: [WIP] x\ncontext: fork\nmodel: "haiku" # c\n', ""),
                            ("description: d\ncontext: fork\nmodel: haiku # c\n", ""),
                            ("description: [WIP] x\ncontext: fork\nmodel: haiku\n", "")):
            with self.subTest(front=front):
                path = self.put(f"---\nname: forky\n{front}---\nbody\n".encode())
                self.assertEqual(self.verdict(), want)
        path.write_bytes(b"---\nname: forky # c\ndescription: [WIP] x\n---\nbody\n")
        self.assertFalse(skills._read(path)["name_sure"])

    def test_a_line_yaml_cant_read_lets_the_retry_take_the_agent_whole(self):
        """Measured on 2.1.351 and 2.1.352: beside a line YAML can't read, `agent: probe2 # c` names the agent `probe2 #
        c`, which no file defines, so the fork runs general-purpose on the session's opus. With no such line, or a
        `name` the retry takes whole, the fork runs probe2 on haiku."""
        self.session_on("claude-opus-5-5")
        self.options(max_tier="sonnet")
        self.agent("probe2", "haiku")
        agent, name = "context: fork\nagent: probe2 # c\n", "name: forky # c\ncontext: fork\nmodel: haiku\n"
        for lines, tails, want in (("x: 'a'#c\n", (agent, name), "deny"), ('x: "a"#c\n', (agent, name), "deny"),
                                   ("x:\n    deep\n\tmore\n", (agent, name), "deny"), ("x:\n  |\n# c\n", (agent, name), ""),
                                   ("", (agent, name), ""), ("tools: [[Read,\n]\n]\n", (agent,), ""),
                                   ("description: {a: b}\ntools: [[Read,\n]\n]\n", (agent,), ""),
                                   ("description: [d]\xa0\n", (agent,), "deny"), ('description: "d"\xa0\n', (agent,), "deny"),
                                   ("description: d\n\xa0\n", (agent,), "deny"),
                                   ("description: {a: b}\xa0\n", (agent,), "deny"),
                                   ("description: [d]\xa0\n", ("context: fork\nmodel: haiku # c\n",), "deny")):
            for tail in tails:
                head = lines if lines.startswith("description:") else "description: d\n" + lines
                with self.subTest(head=head, tail=tail):
                    self.put(f"---\n{head}{tail}---\nbody\n".encode())
                    self.assertEqual(self.verdict(), want if tail != name else "")

    def test_a_frontmatter_this_reader_cant_split_into_keys_leaves_its_agent_unread(self):
        self.options(max_tier="sonnet")
        self.agent("probe2", "haiku")
        self.put(b"---\n- x\ncontext: fork\nagent: probe2 # c\n---\nbody\n")
        self.assertEqual(self.verdict(), "deny")

    def test_a_project_agent_claude_code_reads_otherwise_is_held_to_the_limit(self):
        """Measured on 2.1.351 and 2.1.352, a fork skill's agent probe2 in the project and the user's folder: for each
        frontmatter, Claude Code ran the user's file where the reader had the project's, or the other way round."""
        self.session_on("claude-sonnet-5-5")
        self.options(max_tier="sonnet")
        self.put("context: fork\nagent: probe2\n")
        nbsp, ideo = "\xa0", "\u3000"
        project_haiku = (f"name: probe2\ndescription: d\n{nbsp}\n", f"name: probe2{nbsp}\ndescription: d\n",
                         f"name: {ideo}probe2\ndescription: d\n", f"name: probe2\ndescription: 'd'{nbsp}\n",
                         'name: probe2\ndescription: d\nnotes: "a\\qb"\n', 'name: probe2\ndescription: "a\\u12b"\n',
                         'name: "probe2 "\ndescription: d\n', "name: ' probe2'\ndescription: d\n",
                         "description:\n  |\n# c\nname: probe2\n", "name: probe2\ndescription: d\n\x0b\n")
        project_opus = (f"name: probe2\ndescription: [d]{nbsp}\n", "name: probe2\ndescription: {d: e}\nx: 'a'#c\n",
                        'name: probe2\ndescription: {d: e}\nx: "a"#c\n', "name: probe2\ndescription: {d: e}\nx:\n    deep\n\tmore\n",
                        f"name: probe2\ndescription: {{a: b}}{ideo}\n", "name: probe2\ndescription: [d]\u2009\n")
        for twin, mine, fronts in (("opus", "haiku", project_haiku), ("haiku", "opus", project_opus)):
            self.agent("probe2", twin, self.home / "agents")
            path = self.project / ".claude" / "agents" / "probe2.md"
            path.parent.mkdir(parents=True, exist_ok=True)
            for front in fronts:
                with self.subTest(front=front, model=mine):
                    path.write_bytes(f"---\n{front}model: {mine}\n---\nbody\n".encode())
                    self.assertEqual(self.verdict(), "deny")

    def test_a_skill_file_whose_frontmatter_holds_no_keys_refuses_no_other_skill(self):
        self.put("context: fork\nmodel: sonnet\n")
        for raw in (b"---\n---\nNotes.\n", b"---\r\n---\r\nNotes.\r\n", b"\xef\xbb\xbf---\n---\nNotes.\n",
                    b"\xef\xbb\xbf---\r\n---\r\nNotes.\r\n", b"---\n---"):
            path = self.put(raw, name="notes")
            with self.subTest(raw=raw):
                self.assertEqual({k: skills._read(path)[k] for k in ("sure", "name_sure", "name", "fork")},
                                 {"sure": True, "name_sure": True, "name": None, "fork": False})
                for name in ("anything", "forky", "notes"):
                    self.assertEqual(self.verdict(name), "")

    def test_skill_and_agent_frontmatter_share_one_reader_that_doubts_an_indented_first_line(self):
        reader = skills.agents._scalar
        for key in ("context", "model", "agent", "name", "effort"):
            with self.subTest(key=key):
                self.assertEqual(reader("  x: 1\nother: a", key), (None, False))
                self.assertEqual(reader(f"other: a\n{key}: sonnet", key), ("sonnet", True))
        self.assertNotIn("_scalar", vars(skills))

    def test_a_user_skill_file_whose_name_cannot_be_read_is_named_in_full_with_a_way_out(self):
        path = self.put(b"---\nname: >-\n  weirdname\ndescription: x\n---\nbody\n", self.home / "skills", name="weird")
        full = skills.cfg.plain(path.as_posix(), None) or "weird/SKILL.md"
        way_out = f"fix the frontmatter of {full}, or to set max_tier and min_tier to none in /config."
        text = self.asked("review")
        self.assertIn(f"{full}, whose name", text)
        self.assertIn("can't read, may be the skill review", text)
        self.assertTrue(text.endswith(way_out), text)
        text = self.asked("weird")
        self.assertNotIn("may be", text)
        self.assertTrue(text.endswith(way_out), text)
        out = hooks.user_prompt({"session_id": "s1", "cwd": str(self.project), "hook_event_name": "UserPromptExpansion",
                                 "expansion_type": "slash_command", "command_name": "review", "prompt": "/review"})
        self.assertTrue((out or {})["reason"].endswith(f"F{way_out[1:]}".replace("or to", "or")), out)

    def test_a_search_that_stops_short_refuses_a_name_unless_a_project_skill_folder_holds_it_and_only_under_a_limit(self):
        self.unguarded()
        for i in range(10):
            (self.project / f"dir{i}" / "sub").mkdir(parents=True)
        self.put("context: fork\nmodel: sonnet\n")
        with mock.patch.object(skills, "SCAN_DIRS", 3):
            self.assertEqual(self.verdict("simplify"), "deny")
            self.assertIn("simplify", self.asked("simplify"))
            self.assertEqual(self.verdict("forky"), "")  # found, and inside the limits
            self.put("context: fork\nmodel: opus\n", name="loud")
            self.assertEqual(self.verdict("loud"), "deny")
            os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
            self.assertEqual(self.verdict("simplify"), "")

    def test_the_search_stops_on_counts_and_not_on_the_clock(self):
        self.unguarded()
        self.put("context: fork\nmodel: opus\n", self.project / "apps" / "web" / ".claude" / "skills")
        late = iter(range(0, 10 ** 9, 10 ** 4))
        with mock.patch("time.monotonic", lambda: next(late)), mock.patch("time.time", lambda: next(late)):
            self.assertEqual(self.verdict("forky"), "deny")
            self.assertEqual(self.verdict("simplify"), "")

    def test_with_no_limit_set_the_search_also_stops_on_a_clock_well_before_claude_code_drops_the_hook(self):
        self.repository()
        for i in range(300):
            (self.project / f"d{i:03}").mkdir()
        self.fork_at("zz", "deep")
        self.put("context: fork\nmodel: opus\n", name="rooty")
        real = skills._Ignore.skips

        def slow(ignore, *args):
            time.sleep(0.01)
            return real(ignore, *args)
        for tier in ("none", "sonnet"):
            self.options(max_tier=tier)
            with self.subTest(max_tier=tier), mock.patch.object(skills._Ignore, "skips", slow), \
                    mock.patch.object(skills, "OPEN_SECONDS", 0.5):
                started = time.monotonic()
                text = self.asked("deep")
                took = time.monotonic() - started
                if tier == "none":  # stopped on the clock: the nested fork goes unread, as when the hook is dropped
                    self.assertEqual(text, "")
                    self.assertLess(took, 2 * SLOWDOWN)
                    self.assertIn("session", self.asked("rooty"))  # what was read before the clock still counts
                else:  # under a limit only the counts stop it
                    self.assertIn("opus", text)
                    self.assertGreater(took, 2)

    def test_files_do_not_count_toward_the_folder_limit(self):
        self.unguarded()
        for i in range(skills.SCAN_ENTRIES + 200):
            (self.project / f"file{i:05d}.txt").write_bytes(b"")
        self.assertEqual(self.verdict("simplify"), "")

    def test_files_in_a_commands_folder_do_not_count_toward_the_folder_limit(self):
        self.unguarded()
        commands = self.project / ".claude" / "commands"
        commands.mkdir(parents=True)
        with mock.patch.object(skills, "SCAN_ENTRIES", 20):
            for i in range(40):
                (commands / f"c{i:03d}.md").write_bytes(b"x")
            self.assertEqual(self.verdict("simplify"), "")
            for i in range(21):
                (commands / f"d{i:03d}").mkdir()
            self.assertEqual(self.verdict("simplify"), "deny")

    def test_a_commands_folder_is_cut_only_past_the_folder_limit(self):
        commands = self.project / ".claude" / "commands"
        with mock.patch.object(skills, "SCAN_ENTRIES", 20):
            for count in (20, 21):
                with self.subTest(folders=count):
                    for i in range(count):
                        (commands / f"d{i:03d}").mkdir(parents=True, exist_ok=True)
                    search = skills._Search()
                    self.assertEqual(skills._in_commands(commands, [], "absent", "project", search), [])
                    self.assertEqual(search.cut, count > 20)

    def test_more_folders_than_the_limit_in_one_folder_stop_the_search_for_a_name_no_project_skill_folder_holds(self):
        self.unguarded()
        with mock.patch.object(skills, "SCAN_ENTRIES", 20):
            for i in range(40):
                (self.project / f"dir{i:03d}").mkdir()
            self.assertEqual(self.verdict("simplify"), "deny")
            self.put("context: fork\nmodel: sonnet\n")
            self.assertEqual(self.verdict("forky"), "")

    def test_a_cut_search_refuses_nothing_where_the_mods_step_guard_holds_every_fork(self):
        self.held()
        for i in range(40):
            (self.project / f"dir{i:03d}").mkdir()
        with mock.patch.object(skills, "SCAN_ENTRIES", 20):
            for limits, env, refused in (({"max_tier": "opus"}, {}, False), ({"max_tier": "opus", "min_tier": "sonnet"}, {}, False),
                                         ({"min_tier": "sonnet"}, {}, True),  # the guard passes a model that names no tier
                                         ({"max_tier": "opus"}, {"CLAUDE_CODE_SUBAGENT_MODEL": "opus"}, False),
                                         ({"max_tier": "opus"}, {"CLAUDE_CODE_SUBAGENT_MODEL": "fable"}, True),
                                         ({"max_tier": "opus"}, {"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL": "gw-1"}, True),
                                         ({"max_tier": "opus"}, {"CLAUDE_CODE_SUBAGENT_MODEL": "opus",
                                                                 "ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-fable-5-2"}, True)):
                self.options(max_tier="none", min_tier="none")
                self.options(**limits)
                with self.subTest(limits=limits, env=env), mock.patch.dict(os.environ, env):
                    self.assertEqual(self.verdict("simplify"), "deny" if refused else "")

    def test_a_folder_name_hit_is_found_however_many_folders_the_skills_folder_holds(self):
        with mock.patch.object(skills, "SCAN_ENTRIES", 20):
            for i in range(60):
                self.named(f"plain{i:03d}", f"plain{i:03d}")
            self.named("zzz-last", "zzz-last", "context: fork\nmodel: opus\n")
            self.assertEqual(self.verdict("zzz-last"), "deny")

    def test_a_name_that_cannot_be_a_path_is_no_skill_and_no_error(self):
        for name in ("\ud800", "a\ud800b", "x:\udfff", "apps/\ud800:forky", "\x00", "a\x00b:c"):
            with self.subTest(name=name):
                self.assertEqual(self.verdict(name), "")

    def test_a_dependency_folder_is_searched_unless_git_ignores_it(self):
        self.put("context: fork\nmodel: opus\n", self.project / "node_modules" / "pkg" / ".claude" / "skills")
        (self.project / ".git").mkdir()
        self.assertEqual(self.verdict(), "deny")
        (self.project / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
        self.assertEqual(self.verdict(), "")

    def test_the_folders_git_ignores_are_the_ones_the_search_leaves_out(self):
        (self.project / ".git" / "info").mkdir(parents=True)
        (self.project / ".git" / "info" / "exclude").write_text("# mine\n/target\n", encoding="utf-8")
        rules = ["node_modules", "/.venv", "dist/", "build/*", "**/out", "*.egg-info", "!keep", "cache?"]
        (self.project / ".gitignore").write_text("\n".join(rules) + "\n", encoding="utf-8")
        kept = ("pkg", "src/keep", "vendor", "docs/dist-docs")
        left = ("node_modules/a", ".venv/lib", "dist/x", "build/x", "sub/out", "a/b/out", "my.egg-info/x", "target/debug",
                "pkg/node_modules/b", "cache1/x")
        for rel in (*kept, *left):
            folder = self.project / rel
            self.put("context: fork\nmodel: opus\n", folder / ".claude" / "skills", name=rel.replace("/", "-") + "-forky")
        for rel in kept:
            with self.subTest(searched=rel):
                self.assertEqual(self.verdict(rel.replace("/", "-") + "-forky"), "deny")
        for rel in left:
            with self.subTest(ignored=rel):
                self.assertEqual(self.verdict(rel.replace("/", "-") + "-forky"), "")

    def test_a_later_line_that_takes_a_folder_back_keeps_it_searched(self):
        (self.project / ".git").mkdir()
        (self.project / ".gitignore").write_text("vendor/*\n!vendor/mine\n", encoding="utf-8")
        self.put("context: fork\nmodel: opus\n", self.project / "vendor" / "mine" / ".claude" / "skills")
        self.put("context: fork\nmodel: opus\n", self.project / "vendor" / "theirs" / ".claude" / "skills", name="other")
        self.assertEqual(self.verdict("forky"), "deny")
        self.assertEqual(self.verdict("other"), "")

    def test_a_trailing_double_star_keeps_the_pattern_anchored_and_a_bracket_rule_hides_nothing(self):
        (self.project / ".git").mkdir()
        for rules, kept, left in ((b"docs/**\n", ("apps/docs",), ("docs",)),
                                  (b"**/docs/**\n", (), ("docs", "apps/docs")),
                                  (b"cache[^0-9]\n", ("cache1", "cachex"), ())):
            for rel in (*kept, *left):
                self.put("context: fork\nmodel: opus\n", self.project / rel / ".claude" / "skills", name=rel.replace("/", "-"))
            (self.project / ".gitignore").write_bytes(rules)
            for rel in kept:
                with self.subTest(rules=rules, searched=rel):
                    self.assertEqual(self.verdict(rel.replace("/", "-")), "deny")
            for rel in left:
                with self.subTest(rules=rules, ignored=rel):
                    self.assertEqual(self.verdict(rel.replace("/", "-")), "")
            for rel in (*kept, *left):
                shutil.rmtree(self.project / rel)

    def repository(self) -> bool:
        """A real repository where git is on PATH, so `git check-ignore` can say what git leaves out; else a .git folder."""
        if not shutil.which("git"):
            (self.project / ".git").mkdir()
            return False
        subprocess.run(["git", "init", "-q", str(self.project)], check=True, env=self.git_env(), capture_output=True)
        return True

    def git_env(self) -> dict:
        """Git with no config or ignore file of the user's and no repository from the environment."""
        home = Path(self.tmp.name) / "git-home"
        home.mkdir(exist_ok=True)
        empty = home / "gitconfig"
        empty.write_bytes(b"")
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        return {**env, "HOME": str(home), "USERPROFILE": str(home), "XDG_CONFIG_HOME": str(home),
                "GIT_CONFIG_GLOBAL": str(empty), "GIT_CONFIG_NOSYSTEM": "1"}

    def git_ignores(self, rel: str) -> bool:
        return subprocess.run(["git", "-C", str(self.project), "check-ignore", "-q", "--no-index", rel],
                              env=self.git_env(), capture_output=True).returncode == 0

    def fork_at(self, rel: str, name: str) -> str:
        path = self.project.joinpath(*rel.split("/"), ".claude", "skills", name, "SKILL.md")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"---\nname: %s\ndescription: x\ncontext: fork\nmodel: opus\n---\nbody\n" % name.encode())
        return f"{rel}/.claude/skills/{name}/SKILL.md"

    def test_a_folder_a_later_line_takes_back_from_a_trailing_double_star_is_searched(self):
        real = self.repository()
        for rules, kept, left in ((b"docs/**\n!docs/keep/\n!docs/keep/**\n", ("docs/keep",), ("docs/other", "docs")),
                                  (b"docs/**\n!docs/keep/\n", (), ("docs/keep", "docs/keep/a", "docs/other")),
                                  (b"docs/**\n!docs/keep/**\n", (), ("docs/keep", "docs/other")),
                                  (b"docs/*\n!docs/**/keep\n", ("docs/keep",), ())):
            (self.project / ".gitignore").write_bytes(rules)
            for rel in (*kept, *left):
                file = self.fork_at(rel, rel.replace("/", "-"))
                with self.subTest(rules=rules, path=rel):
                    self.assertEqual(self.verdict(rel.replace("/", "-")), "" if rel in left else "deny")
                    if real:
                        self.assertEqual(self.git_ignores(file), rel in left)
            shutil.rmtree(self.project / "docs")

    def test_a_folder_a_nested_ignore_file_may_take_back_is_searched(self):
        real = self.repository()
        (self.project / ".gitignore").write_bytes(b"vendor/*\n**/out\n")
        (self.project / "vendor").mkdir()
        (self.project / "vendor" / ".gitignore").write_bytes(b"!keep/\n")
        (self.project / "pkg").mkdir()
        (self.project / "pkg" / ".gitignore").write_bytes(b"!sub/out/\n")
        # A folder beside one a `!` line takes back stays searched too, though git leaves it out.
        for rel, searched, ignored in (("vendor/keep", True, False), ("vendor/theirs", True, True),
                                       ("pkg/sub/out", True, False), ("lib/out", False, True)):
            file = self.fork_at(rel, rel.replace("/", "-"))
            with self.subTest(path=rel):
                self.assertEqual(self.verdict(rel.replace("/", "-")), "deny" if searched else "")
                if real:
                    self.assertEqual(self.git_ignores(file), ignored)

    def test_a_folder_a_deep_take_back_keeps_at_any_depth_is_searched(self):
        real = self.repository()
        for rules, rel, check in ((b"out\n!docs/**\n", "docs/a/out", True), (b"tmp/\n!fixtures/**\n", "fixtures/case1/tmp", True),
                                  (b"**/out\n!**/pkg/**\n", "apps/pkg/x/out", True), (b"out\n!Docs/**\n", "docs/a/out", False),
                                  (b"docs/*\n!Docs/keep/\n", "docs/keep", False)):
            (self.project / ".gitignore").write_bytes(rules)
            file = self.fork_at(rel, "deep")
            with self.subTest(rules=rules):
                self.assertEqual(self.verdict("deep"), "deny")
                if real and check:
                    self.assertFalse(self.git_ignores(file))
            shutil.rmtree(self.project / rel.split("/")[0])

    def test_a_rule_this_reader_cannot_match_as_git_does_never_hides_a_folder(self):
        real = self.repository()
        for rules, rel, ignored in ((b"out\n![[:lower:]]ut/\n", "out", False), (b"[out\n", "[out", False),
                                    (b"a[]b\n", "a[]b", False), (b"# notes\rout\n", "out", False),
                                    (b"out\n!out\x00junk\n", "out", False), (b"caf\xc3\xa9\n", "caf\xc3\xa9", True),
                                    (b"[z-a]\nout\r\n", "out", True), (b"out\vx\n", "out\vx", True),
                                    (b"out\x00junk\n", "out", True)):
            name = rel.encode("latin-1").decode("utf-8") if "\xc3" in rel else rel
            try:
                file = self.fork_at(name, "odd")
            except OSError:
                continue  # a name this system can't hold
            (self.project / ".gitignore").write_bytes(rules)
            with self.subTest(rules=rules):
                searched = self.verdict("odd") == "deny"
                if real:
                    self.assertEqual(self.git_ignores(file), ignored)
                self.assertTrue(searched or ignored, "a folder git keeps was skipped")
                if rules.startswith((b"[z-a]", b"out\x00")):
                    self.assertFalse(searched)  # a bad range is dropped and a NUL ends a rule, so `out` still holds
            shutil.rmtree(self.project / name.split("/")[0])

    def test_a_rule_git_reads_as_matching_nothing_hides_nothing(self):
        real = self.repository()
        for rules, rel in ((b"out//\n", "out"), (b"/out//\n", "out"), (b"a/**//\n", "a/x"), (b"//out\n", "out"),
                           (b"**//a\n", "x/a"), (b"**//a/**\n", "x/a/y"), (b"**//a/b\n", "x/a/b")):
            file = self.fork_at(rel, "odd")
            (self.project / ".gitignore").write_bytes(rules)
            with self.subTest(rules=rules):
                self.assertEqual(self.verdict("odd"), "deny")
                if real:
                    self.assertFalse(self.git_ignores(file))
            shutil.rmtree(self.project / rel.split("/")[0])

    def test_a_folder_whose_path_is_not_ascii_is_searched(self):
        self.repository()
        nfd = unicodedata.normalize("NFD", "caf\u00e9")
        for rules, rel in ((b"caf?\n", "caf\u00e9"), (b"cafe*\n", nfd), (b"*\n!*/\nx?\n", "x\u00e9"),
                           (b"out\n", "caf\u00e9/out"), (b"out\n", "/".join(["d"] * skills.DEPTH + ["out"]))):
            try:
                self.fork_at(rel, "odd")
            except OSError:
                continue
            (self.project / ".gitignore").write_bytes(rules)
            with self.subTest(rules=rules):
                self.assertEqual(self.verdict("odd"), "deny")
            for entry in os.listdir(self.project):
                if entry not in (".git", ".gitignore", ".claude"):
                    shutil.rmtree(self.project / entry)

    def test_a_rule_for_folders_only_does_not_hide_a_linked_claude_folder(self):
        self.repository()
        self.fork_at("real", "odd")
        (self.project / "sub").mkdir()
        try:
            os.symlink(self.project / "real" / ".claude", self.project / "sub" / ".claude", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("this system can't make a link")
        (self.project / ".gitignore").write_bytes(b"real/\n.claude/\n")
        self.assertEqual(self.verdict("odd"), "deny")

    def test_rules_past_what_the_reader_tests_hide_nothing_and_a_late_take_back_keeps_all_searched(self):
        self.repository()
        self.fork_at("out", "odd")
        wild = b"".join(b"zz%d*q?\n" % i for i in range(skills.WILD_RULES))
        for tail, searched in ((b"o?t\n", True), (b"!zz*q?\nout\n", True), (b"out\n", False)):
            (self.project / ".gitignore").write_bytes(wild + tail)
            with self.subTest(tail=tail):
                self.assertEqual(self.verdict("odd") == "deny", searched)

    def test_one_long_rule_neither_slows_the_search_nor_hides_a_folder(self):
        self.unguarded()
        self.repository()
        far = "o" + "u" * skills.LITERAL
        self.fork_at("out", "odd")
        self.fork_at(far, "far")
        star = b"".join(b"*" + b"a*" * 16000 + b"%d\n" % i for i in range(skills.WILD_RULES))
        for rules, skill, searched in ((b"*" + b"a*" * 500000 + b"\n", "odd", True), (b"!" + b"o*" * 500000 + b"\nout\n", "odd", True),
                                       (b"o" + b"?" * skills.LITERAL + b"\n", "far", True), (far.encode() + b"\n", "far", True),
                                       (star + b"out\n", "odd", False), (b"o*" + b"u" * (skills.LITERAL - 2) + b"\n", "far", False)):
            (self.project / ".gitignore").write_bytes(rules)
            with self.subTest(rules=rules[:12], skill=skill):
                start = time.monotonic()
                self.assertEqual(self.verdict(skill) == "deny", searched)
                self.assertLess(time.monotonic() - start, 3 * SLOWDOWN)

    def test_a_large_ignore_file_of_names_paths_and_ends_is_read_fast(self):
        self.unguarded()
        self.repository()
        rules = [b"*.ext%d" % i for i in range(3000)] + [b"build%d/" % i for i in range(3000)] + \
            [b"/tmp%d" % i for i in range(3000)] + [b"**/gen%d/**" % i for i in range(3000)] + [b"out"]
        (self.project / ".gitignore").write_bytes(b"\n".join(rules) + b"\n")
        for i in range(300):
            (self.project / f"d{i}" / "e" / "f").mkdir(parents=True)
        self.fork_at("out", "odd")
        start = time.monotonic()
        self.assertEqual(self.verdict("odd"), "")
        self.assertLess(time.monotonic() - start, 3 * SLOWDOWN)

    def test_a_search_cut_short_refuses_a_name_found_below_unless_a_project_skill_of_that_name_wins(self):
        self.unguarded()
        self.repository()
        low = b"---\nname: deep\ndescription: x\ncontext: fork\nmodel: haiku\n---\nbody\n"
        for rel in ("a", *(f"p{i:03}" for i in range(80))):
            (self.project / rel).mkdir()
        (self.project / "a" / ".claude" / "skills" / "deep").mkdir(parents=True)
        (self.project / "a" / ".claude" / "skills" / "deep" / "SKILL.md").write_bytes(low)
        self.fork_at("z/c/y", "deep")
        with mock.patch.object(skills, "SCAN_DIRS", 50):
            self.assertIn("stopped before", self.asked("deep"))
            # Claude Code ranks a project skill above a nested one only by a folder named exactly that.
            extra = Path(self.tmp.name) / "extra"
            os.environ["CLAUDE_PID"] = "499994242"
            with mock.patch.object(skills.launch, "argv", lambda pid: ["claude", "-p", "--add-dir", str(extra)]):
                for base in (self.project / ".claude" / "skills", self.home / "skills", extra / ".claude" / "skills"):
                    for folder in ("zzz", "Deep", "deep"):
                        with self.subTest(base=base.parent.name, folder=folder):
                            other = self.put(low, base, name=folder)
                            if folder == "deep":
                                self.assertEqual(self.verdict("deep"), "")
                            else:
                                self.assertIn("stopped before", self.asked("deep"))
                            shutil.rmtree(other.parent)

    def test_a_search_that_runs_out_of_work_stops_short(self):
        self.unguarded()
        self.repository()
        for i in range(40):
            (self.project / f"p{i:02}").mkdir()
        self.fork_at("p39/q", "deep")
        with mock.patch.object(skills, "SCAN_WORK", 20000):
            self.assertIn("have git ignore", self.asked("deep"))
        self.assertEqual(self.verdict("deep"), "deny")

    def test_a_plugin_skill_called_by_its_plugin_name_runs_after_a_cut_search(self):
        self.unguarded()
        self.repository()
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        self.put("context: fork\nmodel: haiku\n", root / "skills", name="tool")
        self.installed(root)
        (self.home / "settings.json").write_bytes(json.dumps({"enabledPlugins": {"acme@market": True}}).encode())
        for i in range(80):
            (self.project / f"p{i:03}").mkdir()
        # Launch arguments it can't read, as on Windows, may load another plugin of the name.
        with mock.patch.object(skills, "SCAN_DIRS", 10), mock.patch.object(skills.launch, "argv", lambda pid: ["claude"]):
            for name in ("acme:tool", "acme:other"):  # a colon name walks no nested folder, so the cut can't reach it
                with self.subTest(name=name):
                    self.assertEqual(self.verdict(name), "")
            self.assertIn("stopped before", self.asked("tool"))
        # Where the plugin isn't loaded a root project skill of that `name` runs, and it is read before the walk can stop.
        self.put("name: acme:tool\ncontext: fork\nmodel: opus\n", name="x")
        with mock.patch.object(skills, "SCAN_WORK", 50_000):
            self.assertIn("opus", self.asked("acme:tool"))

    def test_a_skills_folder_below_a_claude_folder_is_searched(self):
        self.repository()
        self.fork_at("b/.claude/foo", "odd")
        self.assertEqual(self.verdict("odd"), "deny")

    def test_large_ignore_and_skill_files_end_the_search_in_time(self):
        self.repository()
        self.options(max_tier="sonnet")
        for shape in ("nested", "skills"):
            with self.subTest(shape=shape):
                if shape == "nested":
                    (self.project / ".gitignore").write_bytes(b"skipme\n")
                    for i in range(40):
                        (self.project / f"d{i:02}" / "skipme").mkdir(parents=True, exist_ok=True)
                        (self.project / f"d{i:02}" / ".gitignore").write_bytes(b"\n" * (1 << 20))
                else:
                    (self.project / ".gitignore").write_bytes(b"")
                    for i in range(400):
                        self.put(b"---\nname: n%d\ndescription: d\n" % i + b"\n" * 23900 + b"---\nbody\n", name=f"s{i:04}")
                start = time.monotonic()
                self.asked("deep")
                self.assertLess(time.monotonic() - start, 3 * SLOWDOWN)

    def test_skill_files_the_retry_may_rewrite_end_the_search_in_time(self):
        self.unguarded()
        self.repository()
        self.options(max_tier="sonnet")
        shapes = {"blanks": b"description: a" + b" " * 23000 + b"b&\n",
                  "keys": b"".join(b"k%d: a & b\n" % i for i in range(1900))}
        for shape, body in shapes.items():
            with self.subTest(shape=shape):
                for i in range(300):
                    self.put(b"---\nname: n%d\n" % i + body + b"model: haiku # c\n---\nbody\n", name=f"s{i:04}")
                start = time.monotonic()
                self.assertIn("stopped before", self.asked("deep"))
                self.assertLess(time.monotonic() - start, 3 * SLOWDOWN)

    def test_a_file_the_retry_may_rewrite_costs_the_search_more(self):
        costs = []
        for line in (b"model: haiku # c\n", b"model: haiku ...\n"):
            path = self.put(b"---\nname: n\n" + b"k: v\n" * 2000 + line + b"---\nbody\n")
            search = skills._Search()
            skills._read(path, search)
            costs.append(skills.SCAN_WORK - search.work)
        self.assertGreater(costs[0], costs[1])

    def test_an_ignore_file_of_more_lines_than_the_reader_reads_hides_nothing(self):
        self.repository()
        self.fork_at("out", "odd")
        (self.project / ".gitignore").write_bytes(b"a\n" * skills.IGNORE_LINES + b"out\n")
        self.assertEqual(self.verdict("odd"), "deny")
        (self.project / ".gitignore").write_bytes(b"a\n" * (skills.IGNORE_LINES - 1) + b"out\n")
        self.assertEqual(self.verdict("odd"), "")

    def test_a_claude_folder_of_any_case_is_searched(self):
        self.repository()
        path = self.project / "b" / ".CLAUDE" / "skills" / "odd" / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"---\nname: odd\ndescription: x\ncontext: fork\nmodel: opus\n---\nbody\n")
        self.assertEqual(self.verdict("odd"), "deny")

    def test_a_linked_folder_is_walked_once(self):
        self.unguarded()
        self.repository()
        outside = self.project.parent / "elsewhere"
        path = outside / "pkg" / ".claude" / "skills" / "odd" / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"---\nname: odd\ndescription: x\ncontext: fork\nmodel: opus\n---\nbody\n")
        try:
            os.symlink(outside, self.project / "lnk", target_is_directory=True)
            os.symlink(self.project, outside / "back", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("this system can't make a link")
        (self.project / ".gitignore").write_bytes(b"pkg/\n")
        self.assertEqual(self.verdict("odd"), "deny")
        with mock.patch.object(skills, "SCAN_DIRS", 10):
            self.assertEqual(self.verdict("no-such-skill"), "")

    def test_many_links_to_one_skills_folder_or_down_a_chain_end_the_search_in_time(self):
        self.unguarded()
        self.repository()
        shared = self.project.parent / "shared"
        for i in range(500):
            (shared / ".claude" / "skills" / f"s{i:03}").mkdir(parents=True)
        chain = self.project.parent / "hop00"
        chain.mkdir()
        try:
            for i in range(1, 30):
                os.symlink(self.project.parent / f"hop{i - 1:02}", self.project.parent / f"hop{i:02}", target_is_directory=True)
            for i in range(400):
                (self.project / "x" / f"x{i:03}").mkdir(parents=True)
                os.symlink(shared / ".claude", self.project / "x" / f"x{i:03}" / ".claude", target_is_directory=True)
                os.symlink(self.project.parent / "hop29", self.project / "x" / f"x{i:03}" / "hop", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("this system can't make a link")
        self.assertEqual(len(skills._nested([self.project], skills._Search(), [])), 1)
        self.fork_at("zz", "odd")
        start = time.monotonic()
        self.assertEqual(self.verdict("odd"), "deny")
        self.asked("no-such-skill")
        self.assertLess(time.monotonic() - start, 3 * SLOWDOWN)
        with mock.patch.object(skills, "SCAN_WORK", 200 * skills.LINK_WORK):
            self.assertIn("stopped before", self.asked("no-such-skill"))

    def test_reading_the_root_ignore_file_counts_as_work(self):
        self.unguarded()
        self.repository()
        (self.project / ".gitignore").write_bytes(b"a\n" * 20000)
        with mock.patch.object(skills, "SCAN_WORK", 10_000_000):
            self.assertIn("stopped before", self.asked("no-such-skill"))
        self.assertEqual(self.asked("no-such-skill"), "")

    def test_reading_nested_ignore_files_counts_as_work(self):
        self.unguarded()
        self.repository()
        (self.project / ".gitignore").write_bytes(b"skipme\n")
        for i in range(10):
            (self.project / f"d{i}" / "skipme").mkdir(parents=True)
            (self.project / f"d{i}" / ".gitignore").write_bytes(b"#\n" * 100_000)
        with mock.patch.object(skills, "SCAN_WORK", 500_000):
            self.assertIn("stopped before", self.asked("no-such-skill"))
        self.assertEqual(self.asked("no-such-skill"), "")

    def test_links_to_files_count_toward_the_search_work(self):
        self.unguarded()
        self.repository()
        target = self.project.parent / "target.txt"
        target.write_bytes(b"x\n")
        try:
            for i in range(300):
                os.symlink(target, self.project / f"f{i:03}")
        except (OSError, NotImplementedError):
            self.skipTest("this system can't make a link")
        self.assertEqual(self.verdict("no-such-skill"), "")
        with mock.patch.object(skills, "SCAN_WORK", 200 * skills.LINK_WORK):
            self.assertIn("stopped before", self.asked("no-such-skill"))

    def test_folders_the_file_system_gives_no_file_number_are_each_searched(self):
        self.repository()
        self.put("description: x\n", self.project / "a" / ".claude" / "skills", name="other")
        self.fork_at("b", "deep")
        real = os.stat

        def numberless(path, *args, **kwargs):
            info = real(path, *args, **kwargs)
            return os.stat_result((info.st_mode, 0) + tuple(info)[2:10])
        self.assertEqual(self.verdict("deep"), "deny")
        with mock.patch.object(os, "stat", numberless):
            self.assertEqual(self.verdict("deep"), "deny")

    def test_listing_a_skills_folder_counts_each_entry_as_work(self):
        for i in range(10):
            (self.project / "s" / f"x{i}").mkdir(parents=True)
        search = skills._Search()
        search.work = 5_500
        skills._in_skills(self.project / "s", "no-such-skill", "project", search)
        self.assertTrue(search.cut)

    def test_keeping_each_nested_skills_folder_once_counts_as_work(self):
        paths = []
        for i in range(3):
            paths.append(self.project / f"d{i}" / ".claude" / "skills")
            paths[-1].mkdir(parents=True)
        search = skills._Search()
        search.work = 2_500
        self.assertEqual(len(skills._distinct(paths, search)), 2)
        self.assertTrue(search.cut)

    def test_a_folder_listing_stops_at_the_first_link_past_the_work(self):
        target = self.project.parent / "target.txt"
        target.write_bytes(b"x\n")
        try:
            for i in range(50):
                os.symlink(target, self.project / f"f{i:03}")
        except (OSError, NotImplementedError):
            self.skipTest("this system can't make a link")
        search = skills._Search()
        search.work = 10 * skills.LINK_WORK
        with mock.patch.object(skills, "_isdir", wraps=skills._isdir) as told:
            skills._subdirs(self.project, search)
        self.assertTrue(search.cut)
        self.assertLessEqual(told.call_count, 10)

    def test_a_cut_before_the_colon_name_reads_end_keeps_the_plugin_from_settling_it(self):
        self.unguarded()
        self.repository()
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        self.put("context: fork\nmodel: haiku\n", root / "skills", name="tool")
        self.installed(root)
        for i in range(5):
            self.put(f"name: n{i}\n", name=f"a{i}")
        self.put("name: acme:tool\ncontext: fork\nmodel: opus\n", name="zz")
        self.assertIn("opus", self.asked("acme:tool"))
        with mock.patch.object(skills, "SCAN_FILES", 3):
            self.assertIn("stopped before", self.asked("acme:tool"))

    def test_a_colon_name_walks_no_nested_folder_so_a_large_repository_cuts_no_search_for_it(self):
        self.unguarded()
        self.repository()
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        self.put(b'---\nname: "a\ndescription: x\n---\nbody\n', root / "skills", name="other")
        self.installed(root)
        if os.name != "nt":  # Windows allows no colon in a folder's name
            self.put("context: fork\nmodel: haiku\n", name="tool:run")
        for i in range(80):
            (self.project / f"p{i:03}").mkdir()
        with mock.patch.object(skills, "SCAN_DIRS", 10):
            for name in ("acme:tool", "tool:run"):
                with self.subTest(name=name):
                    self.assertEqual(self.asked(name), "")
            self.assertIn("stopped before", self.asked("tool"))

    @unittest.skipIf(os.name == "nt", "Windows reads `..` in a link's target its own way")
    def test_a_chain_of_links_is_told_in_one_call(self):
        self.repository()
        chain = self.project.parent / "chain"
        (chain / "x").mkdir(parents=True)
        (chain / "h00").mkdir()
        try:
            for i in range(1, 26):
                os.symlink("x/../" * 150 + f"h{i - 1:02}", chain / f"h{i:02}", target_is_directory=True)
            for i in range(1000):
                os.symlink(chain / "h25", self.project / f"l{i:04}", target_is_directory=True)
            os.stat(self.project / "l0000")
        except (OSError, NotImplementedError):
            self.skipTest("this system can't make or follow the links")
        start = time.monotonic()
        self.asked("no-such-skill")
        self.assertLess(time.monotonic() - start, 3 * SLOWDOWN)

    def test_a_folder_whose_final_path_cannot_be_told_is_still_searched(self):
        self.repository()
        self.put("description: x\n", self.project / "a" / ".claude" / "skills", name="other")
        self.fork_at("b", "deep")

        real = os.path.realpath

        def unreadable(path, *args, **kwargs):
            if os.path.basename(path) == "skills":
                raise OSError(1005, "the volume holds no file system it knows")
            return real(path, *args, **kwargs)
        with mock.patch.object(skills.agents, "NUMBERS_REPEAT", True), mock.patch.object(skills.os.path, "realpath", unreadable):
            self.assertEqual(self.verdict("deep"), "deny")

    def test_where_file_numbers_repeat_each_folder_is_kept_by_its_final_path(self):
        self.repository()
        self.put("description: x\n", self.project / "a" / ".claude" / "skills", name="other")
        self.fork_at("b", "deep")
        real = os.stat

        def repeated(path, *args, **kwargs):
            info = real(path, *args, **kwargs)
            return os.stat_result((info.st_mode, 7) + tuple(info)[2:10])
        with mock.patch.object(skills.agents, "NUMBERS_REPEAT", True), mock.patch.object(skills.os, "stat", repeated):
            self.assertIn("opus", self.asked("deep"))

    def test_a_junction_is_walked_as_a_link(self):
        self.repository()
        self.fork_at("lnk/pkg", "odd")
        (self.project / ".gitignore").write_bytes(b"pkg/\n")
        self.assertEqual(self.verdict("odd"), "")
        with mock.patch.object(skills, "_linked", lambda entry: entry.is_symlink() or entry.name == "lnk"):
            self.assertEqual(self.verdict("odd"), "deny")

    def test_a_junction_counts_toward_the_search_work_as_a_link_does(self):
        self.unguarded()
        self.repository()
        for i in range(20):
            (self.project / f"j{i:02}").mkdir()
        with mock.patch.object(skills, "SCAN_WORK", 10 * skills.LINK_WORK):
            self.assertEqual(self.asked("no-such-skill"), "")
            with mock.patch.object(skills, "_linked", lambda entry: entry.is_symlink() or entry.name.startswith("j")):
                self.assertIn("stopped before", self.asked("no-such-skill"))

    @unittest.skipUnless(os.name == "nt", "only Windows has junctions")
    def test_a_real_junction_to_the_project_is_walked_once(self):
        self.repository()
        made = subprocess.run(["cmd", "/c", "mklink", "/J", str(self.project / "loop"), str(self.project)],
                              capture_output=True, encoding="utf-8", errors="replace")
        self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
        with os.scandir(self.project) as entries:
            self.assertTrue(any(skills._linked(entry) for entry in entries if entry.name == "loop"))
        with mock.patch.object(skills, "SCAN_DIRS", 10):
            self.assertEqual(self.verdict("no-such-skill"), "")

    def test_rules_that_match_many_segments_of_a_deep_tree_finish_in_time(self):
        self.unguarded()
        self.repository()
        chain = self.project.joinpath(*[f"c{i:02}" + "a" * 27 for i in range(27)])
        try:
            for i in range(3000):
                (chain / (f"w{i:04}" + "a" * 25)).mkdir(parents=True)
        except OSError:
            self.skipTest("this system can't make a path this long")
        (self.project / ".gitignore").write_bytes(b"".join(b"**/" + b"*a/" * 19 + b"*q%02d\n" % i for i in range(32)))
        self.fork_at("zz", "odd")
        start = time.monotonic()
        self.assertEqual(self.verdict("odd"), "deny")
        # Rules this costly run the search out of work, so a name not found is refused rather than looked for at length.
        self.assertIn("stopped before", self.asked("no-such-skill"))
        self.assertLess(time.monotonic() - start, 6 * SLOWDOWN)

    def test_a_linked_ignore_file_in_the_tree_is_no_rules_as_for_git(self):
        real = self.repository()
        (self.project / "rules.txt").write_bytes(b"out\n")
        try:
            os.symlink("rules.txt", self.project / ".gitignore")
        except (OSError, NotImplementedError):
            self.skipTest("this system can't make a link")
        file = self.fork_at("out", "odd")
        self.assertEqual(self.verdict("odd"), "deny")
        if real:
            self.assertFalse(self.git_ignores(file))

    def test_an_ignore_file_longer_than_the_reader_reads_may_take_back_anything(self):
        real = self.repository()
        pad = b"#" * (1 << 20) + b"\n"
        (self.project / ".gitignore").write_bytes(b"out\n" + pad + b"!keep/out/\n")
        file = self.fork_at("keep/out", "far")
        self.assertEqual(self.verdict("far"), "deny")
        if real:
            self.assertFalse(self.git_ignores(file))
        (self.project / ".gitignore").write_bytes(b"out\n")
        (self.project / "keep" / ".gitignore").write_bytes(pad + b"!out/\n")
        self.assertEqual(self.verdict("far"), "deny")
        if real:
            self.assertFalse(self.git_ignores(file))

    def test_an_ignore_file_applies_only_inside_a_repository(self):
        if any((folder / ".git").exists() for folder in self.project.parents):
            self.skipTest("the temporary folder is inside a git repository")
        self.put("context: fork\nmodel: opus\n", self.project / "node_modules" / "pkg" / ".claude" / "skills")
        (self.project / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
        self.assertEqual(self.verdict(), "deny")

    def test_a_linked_claude_folder_is_searched(self):
        real = self.project / "real"
        self.put("context: fork\nmodel: opus\n", real / "skills")
        (self.project / "pkg").mkdir()
        try:
            os.symlink(real, self.project / "pkg" / ".claude", target_is_directory=True)
        except (OSError, NotImplementedError, AttributeError):
            self.skipTest("this system makes no symbolic links")
        self.assertEqual(self.verdict(), "deny")

    def test_a_folder_added_with_the_launch_flag_is_searched(self):
        (self.project / ".git").mkdir()
        extra = Path(self.tmp.name) / "extra"
        self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills")
        os.environ["CLAUDE_PID"] = "499994242"
        self.assertEqual(self.verdict(), "")
        for argv in (["claude", "--add-dir", str(extra)], ["claude", "--add-dir", "/nowhere", str(extra), "--model", "opus"],
                     ["claude", f"--add-dir={extra}"]):
            with self.subTest(argv=argv), mock.patch.object(skills.launch, "argv", lambda pid, argv=argv: argv):
                self.assertEqual(self.verdict(), "deny")
        with mock.patch.object(skills.launch, "argv", lambda pid: ["claude", "--model", "opus", "--", "--add-dir", str(extra)]):
            self.assertEqual(self.verdict(), "")

    def listing(self, *names: object, name: str = "settings.local.json") -> Path:
        """A settings file of the project that lists `names` in `permissions.additionalDirectories`."""
        return self.settings_file({"permissions": {"additionalDirectories": list(names)}}, name)

    def test_a_folder_the_local_settings_file_lists_is_searched_for_skills_and_commands(self):
        (self.project / ".git").mkdir()
        extra = Path(self.tmp.name) / "extra"
        self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills")
        (extra / ".claude" / "commands").mkdir()
        (extra / ".claude" / "commands" / "ship.md").write_bytes(skill("context: fork\nmodel: opus\n"))
        self.assertEqual(self.verdict(), "")
        for names in ((str(extra),), ("../extra",), ("~/extra",), (5, None, "", "a\0b", "~a\0b/x", "\ud800", "/nowhere", str(extra)),
                      (" ../extra",), (f"{extra} ",), (f"\u00a0{extra}\ufeff",)):  # Claude Code trims a name
            with self.subTest(names=names):
                self.listing(*names)
                self.assertEqual((self.verdict(), self.verdict("ship")), ("deny", "deny"))

    def test_a_folder_only_a_shared_or_user_settings_file_lists_is_not_searched(self):
        """Measured on Claude Code 2.1.349: only a list in settings.local.json loads skills."""
        (self.project / ".git").mkdir()
        extra = Path(self.tmp.name) / "extra"
        self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills")
        self.listing(str(extra), name="settings.json")
        (self.home / "settings.json").write_text(json.dumps({"permissions": {"additionalDirectories": [str(extra)]}}))
        self.assertEqual(self.verdict(), "")

    def test_a_list_this_reader_cannot_follow_changes_nothing(self):
        (self.project / ".git").mkdir()
        self.put("context: fork\nmodel: haiku\n")
        for value in ({"permissions": []}, {"permissions": {"additionalDirectories": "../extra"}},
                      {"permissions": {"additionalDirectories": {"a": 1}}}, {"permissions": None}, [], b"{"):
            with self.subTest(value=value):
                self.settings_file(value, "settings.local.json")
                self.assertEqual(self.verdict(), "")

    def test_the_folders_below_a_listed_one_are_not_walked(self):
        """Measured on Claude Code 2.1.351 and 2.1.352: a skill nested below a listed folder doesn't load."""
        self.unguarded()
        (self.project / ".git").mkdir()
        extra = Path(self.tmp.name) / "extra"
        self.put("context: fork\nmodel: opus\n", extra / "pkg" / ".claude" / "skills")
        self.put("context: fork\nmodel: haiku\n", extra / ".claude" / "skills", name="other")
        for i in range(30):
            (extra / f"p{i}").mkdir()
        self.listing(str(extra))
        with mock.patch.object(skills, "SCAN_DIRS", 20):
            self.assertEqual((self.verdict(), self.verdict("other")), ("", ""))

    def test_a_listed_folders_skill_does_not_hide_a_nested_one(self):
        (self.project / ".git").mkdir()
        extra = Path(self.tmp.name) / "extra"
        self.put("context: fork\nmodel: haiku\n", extra / ".claude" / "skills")
        self.put("context: fork\nmodel: opus\n", self.project / "pkg" / ".claude" / "skills")
        self.listing(str(extra))
        self.assertEqual(self.verdict(), "deny")

    def test_many_listed_folders_are_searched_and_stop_the_search_only_past_a_high_count(self):
        self.unguarded()
        (self.project / ".git").mkdir()
        extra = [Path(self.tmp.name) / f"listed{i:02d}" for i in range(skills.ADD_DIRS + 5)]
        for folder in extra:
            (folder / ".claude").mkdir(parents=True)
        self.put("context: fork\nmodel: opus\n", extra[-1] / ".claude" / "skills")
        self.put(skill("context: fork\nmodel: haiku\n").replace(b"forky", b"mine"), name="mine")
        self.listing(*map(str, extra))
        self.assertIn("SKILL.md", self.asked())
        self.assertEqual((self.verdict("nosuch"), self.verdict("mine")), ("", ""))
        with mock.patch.object(skills, "LISTED_DIRS", 10), mock.patch.object(skills.launch, "started", lambda pid: time.time() + 60):
            asked = self.asked("nosuch")
            self.assertIn("stopped before", asked)
            self.assertIn("when Claude Code started", asked)
            self.assertIn("restart Claude Code", asked)  # Claude Code keeps the folders it listed at its start
            self.assertNotIn("--add-dir", asked)
            self.assertIn("additionalDirectories", self.asked("x:nosuch"))
            self.assertEqual(self.verdict("mine"), "")

    def test_a_skill_of_the_project_or_the_user_runs_over_a_listed_folders_of_its_name(self):
        """Measured on Claude Code 2.1.349. An `--add-dir` folder's skill runs over a project's command, so there both count."""
        (self.project / ".git").mkdir()
        extra, low = Path(self.tmp.name) / "extra", "context: fork\nmodel: haiku\n"
        self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills")
        self.listing(str(extra))
        self.assertEqual(self.verdict(), "deny")
        command = self.project / ".claude" / "commands" / "forky.md"
        os.environ["CLAUDE_PID"] = "499994242"
        with mock.patch.object(skills.launch, "started", lambda pid: time.time() + 60):
            for own in (self.project / ".claude" / "skills", self.home / "skills"):
                with self.subTest(own=own.parent.name):
                    path = self.put(low, own)
                    self.assertEqual(self.verdict(), "")
                    shutil.rmtree(path.parent)
            command.parent.mkdir()
            command.write_bytes(skill(low))
            self.assertEqual(self.verdict(), "")
            with mock.patch.object(skills.launch, "argv", lambda pid: ["claude", "--add-dir", str(extra)]):
                self.assertEqual(self.verdict(), "deny")

    def test_a_listed_folders_skill_is_held_beside_one_of_its_name_that_names_itself_otherwise_or_came_later(self):
        """The project's or the user's own runs over it for sure only where that one gives its name and was there at the start."""
        (self.project / ".git").mkdir()
        extra, low = Path(self.tmp.name) / "extra", "context: fork\nmodel: haiku\n"
        self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills")
        self.listing(str(extra))
        other = skill(low).replace(b"name: forky", b"name: other")
        os.environ["CLAUDE_PID"] = "499994242"
        for label, body, start in (("named other", other, 60), ("made later", skill(low), -60),
                                   ("start unknown", skill(low), None)):
            began = None if start is None else time.time() + start
            with mock.patch.object(skills.launch, "started", lambda pid: began):
                for own in (self.project / ".claude" / "skills", self.home / "skills"):
                    with self.subTest(label, own=own.parent.name):
                        path = self.put(body, own)
                        self.assertEqual(self.verdict(), "deny")
                        shutil.rmtree(path.parent)
                command = self.project / ".claude" / "commands" / "forky.md"
                command.parent.mkdir(exist_ok=True)
                command.write_bytes(body)
                with self.subTest(label, own="command"):
                    self.assertEqual(self.verdict(), "deny")
                command.unlink()

    def test_a_listed_home_folder_leaves_the_users_own_skill_to_settle_the_name(self):
        self.unguarded()
        (self.project / ".git").mkdir()
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(Path(self.tmp.name) / ".claude")}):
            self.put("context: fork\nmodel: haiku\n", Path(self.tmp.name) / ".claude" / "skills")
            for i in range(30):
                (self.project / f"p{i}").mkdir()
            self.listing("~")
            with mock.patch.object(skills, "SCAN_DIRS", 10):
                self.assertEqual(self.verdict(), "")

    def test_a_skill_called_by_its_added_folders_name_is_held_to_the_limits(self):
        """Measured on Claude Code 2.1.350 and 2.1.351: where a project's skill has the plain name, an added folder's is `folder:skill`."""
        (self.project / ".git").mkdir()
        extra = Path(self.tmp.name) / "tools" / "My Cli"
        self.put("context: fork\nmodel: haiku\n")
        self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills")
        (extra / ".claude" / "commands" / "db").mkdir(parents=True)
        (extra / ".claude" / "commands" / "db" / "move.md").write_bytes(skill("context: fork\nmodel: opus\n"))
        os.environ["CLAUDE_PID"] = "499994242"
        names = ("My Cli:forky", "my cli:forky", "tools/My Cli:forky", "My Cli:db:move")
        self.assertEqual([self.verdict(name) for name in names], [""] * 4)
        for argv, listed in ((["claude", "--add-dir", str(extra)], []), (["claude"], [str(extra)])):
            self.listing(*listed)
            with self.subTest(listed=bool(listed)), mock.patch.object(skills.launch, "argv", lambda pid, argv=argv: argv):
                self.assertEqual([self.verdict(name) for name in names], ["deny"] * 4)
                self.assertEqual([self.verdict(name) for name in ("cli:forky", "other/My Cli:forky")], [""] * 2)
                self.assertEqual(self.verdict("db:move"), "deny")  # its plain name

    def test_an_added_folders_skill_leaves_its_plain_name_to_a_project_or_user_skill_of_that_name(self):
        """Measured on Claude Code 2.1.351: the added folder's is then `folder:skill`, and a project's command leaves it the name."""
        (self.project / ".git").mkdir()
        extra, low = Path(self.tmp.name) / "extra", "context: fork\nmodel: haiku\n"
        for name in ("forky", "other"):
            self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills", name=name)
        os.environ["CLAUDE_PID"] = "499994242"
        with mock.patch.object(skills.launch, "argv", lambda pid: ["claude", "--add-dir", str(extra)]), \
                mock.patch.object(skills.launch, "started", lambda pid: time.time() + 60):
            for own in (self.project / ".claude" / "skills", self.home / "skills"):
                with self.subTest(own=own.parent.name):
                    path = self.put(low, own)
                    self.assertEqual([self.verdict(name) for name in ("forky", "extra:forky", "other")], ["", "deny", "deny"])
                    shutil.rmtree(path.parent)
            path = self.put(skill(low).replace(b"name: forky\n", b""))
            self.assertEqual(self.verdict(), "")
            shutil.rmtree(path.parent)
            command = self.project / ".claude" / "commands" / "forky.md"
            command.parent.mkdir()
            command.write_bytes(skill(low))
            self.assertEqual(self.verdict(), "deny")

    def test_an_added_folders_skill_is_held_beside_a_skill_folder_of_its_name_that_names_itself_otherwise_or_came_later(self):
        """Its plain name is left to the other only where that one's folder gives its name and was there at the start."""
        (self.project / ".git").mkdir()
        extra, low = Path(self.tmp.name) / "extra", "context: fork\nmodel: haiku\n"
        self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills")
        other = skill(low).replace(b"name: forky", b"name: other")
        os.environ["CLAUDE_PID"] = "499994242"
        with mock.patch.object(skills.launch, "argv", lambda pid: ["claude", "--add-dir", str(extra)]):
            for label, body, start in (("named other", other, 60), ("made later", skill(low), -60),
                                       ("start unknown", skill(low), None)):
                began = None if start is None else time.time() + start
                for own in (self.project / ".claude" / "skills", self.home / "skills"):
                    with self.subTest(label, own=own.parent.name), \
                            mock.patch.object(skills.launch, "started", lambda pid: began):
                        path = self.put(body, own)
                        self.assertEqual(self.verdict(), "deny")
                        shutil.rmtree(path.parent)

    def test_a_skill_called_by_the_name_of_a_link_to_its_added_folder_is_held_to_the_limits(self):
        (self.project / ".git").mkdir()
        extra, link = Path(self.tmp.name) / "extra", Path(self.tmp.name) / "lnk"
        self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills")
        try:
            os.symlink(extra, link, target_is_directory=True)
        except (OSError, NotImplementedError, AttributeError):
            self.skipTest("this system makes no symbolic links")
        self.listing(str(link))
        self.assertEqual((self.verdict("lnk:forky"), self.verdict("extra:forky")), ("deny", "deny"))

    @unittest.skipIf(os.name == "nt", "Windows allows no colon in a file name")
    def test_a_skill_or_command_whose_own_file_name_holds_a_colon_is_found(self):
        """Measured on Claude Code 2.1.349: a folder `p:q` is `/p:q`, and a file `sub/t:u.md` is `/sub:t:u`."""
        (self.project / ".git").mkdir()
        extra, fork = Path(self.tmp.name) / "extra", "context: fork\nmodel: opus\n"
        plugin = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        self.installed(plugin)
        self.listing(str(extra))
        for base, names in ((self.project / ".claude", ("p:q", "r:s", "sub:t:u")), (extra / ".claude", ("p:q", "r:s", "sub:t:u", "extra:p:q")),
                            (plugin, ("acme:r:s", "acme:sub:t:u"))):
            (base / "skills" / "p:q").mkdir(parents=True)
            (base / "skills" / "p:q" / "SKILL.md").write_bytes(f"---\ndescription: d\n{fork}---\nx\n".encode())
            (base / "commands" / "sub").mkdir(parents=True)
            for file in ("r:s.md", "sub/t:u.md"):
                (base / "commands" / file).write_bytes(f"---\ndescription: d\n{fork}---\nx\n".encode())
            for name in names:
                with self.subTest(base=base.parent.name, name=name):
                    self.assertEqual(self.verdict(name), "deny")
            shutil.rmtree(base / "skills")
            shutil.rmtree(base / "commands")

    def test_a_plugins_skill_folder_is_called_with_dashes_for_its_odd_characters(self):
        """Measured on Claude Code 2.1.349: a plugin's folder `a b` is `/acme:a-b`, and a project's keeps its name."""
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        self.installed(root)
        for folder in ("a b", "caf\u00e9", "(x)") + (() if os.name == "nt" else ("v:w",)):
            for base in (root / "skills", self.project / ".claude" / "skills"):
                (base / folder).mkdir(parents=True)
                (base / folder / "SKILL.md").write_bytes(b"---\ndescription: d\ncontext: fork\nmodel: opus\n---\nx\n")
        for name in ("acme:a-b", "acme:caf-", "acme:-x-") + (() if os.name == "nt" else ("acme:v-w",)):
            with self.subTest(name=name):
                self.assertEqual(self.verdict(name), "deny")
        self.installed(self.home / "nowhere")
        self.assertEqual(self.verdict("a-b"), "")

    def market_plugin(self, manifest: dict | None, files: dict[str, str], entry: dict | None = None) -> None:
        """The plugin `mani` installed from the marketplace `mk`, with its plugin.json, its files and its marketplace entry."""
        plugins = self.home / "plugins"
        shutil.rmtree(plugins, ignore_errors=True)
        root, market = plugins / "cache" / "mk" / "mani" / "1.0.0", plugins / "marketplaces" / "mk"
        for path, text in files.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_bytes(text.encode("utf-8"))
        if manifest is not None:
            (root / ".claude-plugin").mkdir(parents=True)
            (root / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "mani", **manifest}))
        (market / ".claude-plugin").mkdir(parents=True)
        (market / ".claude-plugin" / "marketplace.json").write_text(json.dumps(
            {"name": "mk", "plugins": [{"name": "other", "skills": ["./more/nope"]}, {"name": "mani", "source": "./x", **(entry or {})}]}))
        self.installed(root, "mani@mk")
        (plugins / "known_marketplaces.json").write_text(json.dumps({"mk": {"installLocation": str(market)}}))

    def test_a_plugins_fork_is_found_wherever_its_manifest_or_marketplace_entry_declares_it(self):
        """Measured on Claude Code 2.1.351: each of these ran on the model it names, called by the name given here."""
        fork = "---\ndescription: d\ncontext: fork\nmodel: opus\n---\nx\n"
        bare, plain = fork.replace("model: opus\n", ""), "---\ndescription: d\n---\nx\n"
        for label, name, manifest, files, entry in (
                ("a listed skill folder", "mani:next-js", {"skills": ["./more/next.js"]}, {"more/next.js/SKILL.md": fork}, None),
                ("a root skill with no name", "mani:mani", {}, {"SKILL.md": fork}, None),
                ("a root skill with a name", "mani:My-Tool", {}, {"SKILL.md": fork.replace("---\n", "---\nname: My Tool\n", 1)}, None),
                ("a commands folder", "mani:dep", {"commands": ["./cmds"]}, {"cmds/dep.md": fork}, None),
                ("a folder in it", "mani:sub:dep", {"commands": "./cmds"}, {"cmds/sub/dep.md": fork}, None),
                ("a command file", "mani:one", {"commands": ["./one.md"]}, {"one.md": fork}, None),
                ("a map to a file", "mani:about", {"commands": {"about": {"source": "./x/y.md"}}}, {"x/y.md": fork}, None),
                ("a map with the model", "mani:about", {"commands": {"about": {"source": "./x/y.md", "model": "opus"}}}, {"x/y.md": bare}, None),
                ("a map with the text", "mani:about", {"commands": {"about": {"content": fork}}}, {}, None),
                ("an entry's skill", "mani:one", None, {"more/one/SKILL.md": fork}, {"skills": ["./more/one"], "strict": False}),
                ("an entry's skill beside a manifest", "mani:one", {}, {"more/one/SKILL.md": fork, "skills/z/SKILL.md": plain}, {"skills": ["./more/one"]}),
                ("an entry's command", "mani:dep", None, {"cmds/dep.md": fork}, {"commands": ["./cmds/dep.md"], "strict": False})):
            with self.subTest(label):
                self.market_plugin(manifest, files, entry)
                self.assertEqual(self.verdict(name), "deny")
                self.assertEqual(self.verdict("mani:nosuch"), "")
                self.market_plugin(manifest and json.loads(json.dumps(manifest).replace("opus", "haiku")),
                                   {path: text.replace("opus", "haiku") for path, text in files.items()}, entry)
                self.assertEqual(self.verdict(name), "")

    def test_a_plugins_command_map_that_names_no_fork_goes_ahead(self):
        for value in ({"about": {"content": "Explain this.", "model": "opus"}}, {"about": {"source": "./y.md", "model": "opus"}},
                      {"about": 5, "x": {"content": 5}, "y": {"source": ["a"]}}, {"about": {"source": "../../out.md"}}, [5, "", "a\0b"], 7):
            with self.subTest(value=value):
                self.market_plugin({"commands": value}, {"y.md": "---\ndescription: d\n---\nx\n"}, {"commands": value})
                self.assertEqual((self.verdict("mani:about"), self.verdict("about")), ("", ""))

    def test_the_model_a_command_map_names_replaces_the_files(self):
        """Measured on Claude Code 2.1.351. An empty one leaves the file's."""
        text = "---\ndescription: d\ncontext: fork\nmodel: {}\n---\nx\n"
        for model, file, decision in (("haiku", "opus", ""), ("opus", "haiku", "deny"), ("", "opus", "deny"), ("", "haiku", "")):
            for entry in ({"source": "./y.md"}, {"content": text.format(file)}):
                with self.subTest(model=model, file=file, entry=list(entry)):
                    self.market_plugin({"commands": {"about": {**entry, "model": model}}}, {"y.md": text.format(file)})
                    self.assertEqual(self.verdict("mani:about"), decision)
        self.session_on("claude-opus-5-5")
        self.market_plugin({"commands": {"about": {"source": "./y.md", "model": "haiku"}}}, {"y.md": "---\ncontext: fork\n---\nx\n"})
        self.assertEqual(self.verdict("mani:about"), "")
        self.market_plugin({"commands": {"about": {"source": "./y.md", "model": "inherit"}}}, {"y.md": text.format("haiku")})
        self.assertEqual(self.verdict("mani:about"), "deny")

    def test_a_blank_model_in_a_command_map_names_none_and_a_padded_one_is_trimmed(self):
        """Measured on Claude Code 2.1.351: blanks take the place of the file's model and the fork runs on
        CLAUDE_CODE_SUBAGENT_MODEL, else the session's model. The trim is JavaScript's, which takes a byte order mark and
        leaves NEL."""
        text = "---\ndescription: d\ncontext: fork\nmodel: {}\n---\nx\n"
        self.options(max_tier="sonnet")
        for model, file, session, variable, decision in (
                ("  ", "opus", "claude-sonnet-5-5", None, ""), ("\t", "haiku", "claude-opus-5-5", None, "deny"),
                ("  ", "haiku", "claude-sonnet-5-5", "opus", "deny"), (" haiku ", "opus", "claude-sonnet-5-5", None, ""),
                (" inherit ", "haiku", "claude-opus-5-5", None, "deny"), (" inherit ", "opus", "claude-sonnet-5-5", None, ""),
                ("\ufeffinherit", "opus", "claude-sonnet-5-5", None, ""), ("\ufeff", "opus", "claude-sonnet-5-5", None, ""),
                ("inherit\x85", "haiku", "claude-sonnet-5-5", None, "deny")):
            with self.subTest(model=model, file=file, session=session, variable=variable):
                self.session_on(session)
                with mock.patch.dict(os.environ, {"CLAUDE_CODE_SUBAGENT_MODEL": variable} if variable else {}):
                    self.market_plugin({"commands": {"about": {"source": "./y.md", "model": model}}}, {"y.md": text.format(file)})
                    self.assertEqual(self.verdict("mani:about"), decision)

    def test_a_skill_file_in_a_commands_folder_is_found_by_its_folders_name(self):
        """Measured on Claude Code 2.1.351: `commands/a/foo/SKILL.md` is `/a:foo`, and one in the folder itself is `/commands`."""
        fork = "---\ndescription: d\ncontext: fork\nmodel: opus\n---\nx\n"
        for path, name in (("commands/foo/SKILL.md", "foo"), ("commands/a/foo/skill.md", "a:foo"), ("commands/SKILL.md", "commands")):
            for base, prefix in ((self.project / ".claude", ""), (self.home, "")):
                with self.subTest(path=path, base=base.name):
                    (base / path).parent.mkdir(parents=True, exist_ok=True)
                    (base / path).write_bytes(fork.encode())
                    self.assertEqual((self.verdict(prefix + name), self.verdict("nosuch")), ("deny", ""))
                    shutil.rmtree(base / "commands")
            with self.subTest(path=path, base="plugin"):
                self.market_plugin({}, {path: fork})
                self.assertEqual(self.verdict("mani:" + name), "deny")
        self.market_plugin({"commands": ["./c/foo"]}, {"c/foo/SKILL.md": fork})
        self.assertEqual(self.verdict("mani:foo"), "deny")

    def test_a_plugin_is_found_by_the_name_its_manifest_gives(self):
        fork = "---\ndescription: d\ncontext: fork\nmodel: opus\n---\nx\n"
        self.market_plugin({"name": "other"}, {"skills/n0/SKILL.md": fork, "commands/dep.md": fork})
        self.assertEqual([self.verdict(name) for name in ("other:n0", "other:dep", "another:n0")], ["deny", "deny", ""])

    def test_an_install_the_settings_switch_off_is_still_held_to_the_limits(self):
        """Of two installs whose manifests give one name, the switched-off one's fork still counts, as the hook can't tell
        for sure which settings the session read."""
        plugins, record = self.home / "plugins", {}
        for key, model in (("foo@m1", "haiku"), ("bar@m2", "opus")):
            root = plugins / "cache" / key.replace("@", "-")
            (root / ".claude-plugin").mkdir(parents=True)
            (root / ".claude-plugin" / "plugin.json").write_bytes(b'{"name": "foo"}')
            # A bare name reaches a plugin's skill only by its `name`.
            self.put(f"name: deploy\ncontext: fork\nmodel: {model}\n", root / "skills", name="deploy")
            record[key] = [{"installPath": str(root)}]
        (plugins / "installed_plugins.json").write_bytes(json.dumps({"version": 2, "plugins": record}).encode("utf-8"))
        self.save_options(max_tier="sonnet")
        user = self.home / "settings.json"
        saved = json.loads(user.read_bytes())
        off = {"enabledPlugins": {"foo@m1": True, "bar@m2": False}}
        with mock.patch.dict(os.environ, {"CLAUDE_PID": "499994242"}), \
                mock.patch.object(skills.launch, "argv", lambda pid: ["claude"]), \
                mock.patch.object(skills.launch, "started", lambda pid: time.time() + 60):
            for where in ("user", "settings.json", "settings.local.json"):
                with self.subTest(where=where):
                    if where == "user":
                        user.write_bytes(json.dumps({**saved, **off}).encode("utf-8"))
                    else:
                        user.write_bytes(json.dumps(saved).encode("utf-8"))
                        self.settings_file(off, where)
                    self.assertEqual((self.verdict("foo:deploy"), self.verdict("deploy")), ("deny", "deny"))
                    for name in ("settings.json", "settings.local.json"):
                        (self.project / ".claude" / name).unlink(missing_ok=True)

    def test_a_fork_to_a_plugin_agent_goes_by_the_name_and_model_claude_code_reads_from_its_file(self):
        """Measured on Claude Code 2.1.351: a frontmatter YAML can't read, or a name over 256 characters, leaves the agent
        its file's stem, and a fork to a name that is no agent runs general-purpose on the session's model."""
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        self.installed(root)
        (root / "agents").mkdir(parents=True)
        (root / "agents" / "file.md").write_bytes(b'---\nname: bad\ndescription: "left open\nmodel: haiku\n---\nx\n')
        (root / "agents" / "long.md").write_bytes(f"---\nname: {'x' * 300}\ndescription: d\nmodel: haiku\n---\nx\n".encode())
        # Measured on 2.1.351 and 2.1.352: this one runs on the session's model, not opus.
        (root / "agents" / "dash.md").write_bytes(b"---\nname: dash\ndescription: - reviews code\nmodel: opus\n---\nx\n")
        self.options(max_tier="sonnet")
        for agent, session, decision in (("acme:bad", "claude-opus-5-5", "deny"), ("acme:file", "claude-opus-5-5", "deny"),
                                         ("acme:file", "claude-sonnet-5-5", ""), ("acme:" + "x" * 300, "claude-opus-5-5", "deny"),
                                         ("acme:long", "claude-opus-5-5", ""), ("acme:dash", "claude-sonnet-5-5", ""),
                                         ("acme:dash", "claude-opus-5-5", "deny")):
            with self.subTest(agent=agent[:20], session=session):
                self.session_on(session)
                self.put(f"context: fork\nagent: {agent}\n")
                self.assertEqual(self.verdict(), decision)

    def test_odd_plugin_records_do_not_stop_the_check(self):
        self.put("context: fork\nmodel: opus\n")
        self.market_plugin({"commands": ["./" + "c" * 5000]}, {"README.md": "x"})
        self.assertEqual((self.verdict(), self.verdict("mani:x")), ("deny", ""))
        # Python 3.13 on Windows resolves a path that holds a NUL, so it gets as far as the folder reads.
        self.market_plugin({"commands": ["./a\0b"], "skills": ["./c\0d"]}, {"README.md": "x"})
        with mock.patch.object(agents, "_inside", lambda path, root: True):
            self.assertEqual((self.verdict(), self.verdict("mani:x"), self.verdict("mani:a:x")), ("deny", "", ""))
        self.installed(Path("/no\0where"), "bad@mk")
        self.assertEqual((self.verdict(), self.verdict("bad:x")), ("deny", ""))

    def test_a_skill_a_marketplace_entry_lists_from_the_skills_folder_is_read_once(self):
        self.unguarded()
        many = {f"skills/s{i}/SKILL.md": f"---\nname: s{i}\ndescription: d\n---\nx\n" for i in range(30)}
        self.market_plugin({}, many, {"skills": [f"./skills/s{i}" for i in range(30)]})
        with mock.patch.object(skills, "SCAN_FILES", 40):
            self.assertEqual(self.verdict("mani:nosuch"), "")

    def test_a_skills_folder_both_the_manifest_and_the_marketplace_entry_list_is_read_once(self):
        self.unguarded()
        many = {f"more/s{i}/SKILL.md": f"---\nname: s{i}\ndescription: d\n---\nx\n" for i in range(30)}
        self.options(max_tier="sonnet")
        for manifest, entry in (({"skills": ["./more"]}, {"skills": "./more/"}), ({"skills": ["./more", "more"]}, None),
                                ({"skills": ["./skills"]}, {"skills": ["skills"]})):
            with self.subTest(manifest=manifest, entry=entry):
                files = {path.replace("more/", "skills/") if "skills" in manifest["skills"][0] else path: text
                         for path, text in many.items()}
                self.market_plugin(manifest, files, entry)
                with mock.patch.object(skills, "SCAN_FILES", 40):
                    self.assertEqual(self.verdict("mani:nosuch"), "")
                with mock.patch.object(skills, "SCAN_FILES", 20):
                    self.assertEqual(self.verdict("mani:nosuch"), "deny")

    def test_a_plugin_skill_whose_name_holds_a_colon_is_found_by_it(self):
        self.market_plugin({}, {"skills/n0/SKILL.md": "---\nname: a:b\ndescription: d\ncontext: fork\nmodel: opus\n---\nx\n"})
        self.assertEqual((self.verdict("mani:a:b"), self.verdict("mani:a:c")), ("deny", ""))

    def test_an_added_folders_skill_never_counts_as_the_projects_own(self):
        """With one name in an `--add-dir` and a listed folder, either may run, so the listed one still counts."""
        (self.project / ".git").mkdir()
        added, listed = Path(self.tmp.name) / "added", Path(self.tmp.name) / "listed"
        self.put("context: fork\nmodel: haiku\n", added / ".claude" / "skills")
        self.put("context: fork\nmodel: opus\n", listed / ".claude" / "skills")
        self.listing(str(listed))
        os.environ["CLAUDE_PID"] = "499994242"
        with mock.patch.object(skills.launch, "argv", lambda pid: ["claude", "--add-dir", str(added)]):
            self.assertEqual(self.verdict(), "deny")

    def test_a_folder_both_added_and_listed_is_searched_once(self):
        (self.project / ".git").mkdir()
        extra = Path(self.tmp.name) / "extra"
        self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills")
        self.listing(str(extra), "../extra")
        os.environ["CLAUDE_PID"] = "499994242"
        with mock.patch.object(skills.launch, "argv", lambda pid: ["claude", "--add-dir", str(extra)]):
            self.assertEqual(skills._beside(self.project, True), [])
            self.assertEqual([path for path, _ in skills._files("forky", self.project, True, limited=True)[0]],
                             [extra / ".claude" / "skills" / "forky" / "SKILL.md"])

    def test_a_name_with_no_plain_letter_matches_no_plugin_skill_but_its_own(self):
        self.put("context: fork\nmodel: haiku\n", name="\u6d4b\u8bd5")
        self.market_plugin({}, {"skills/\u5ba1\u67e5/SKILL.md": "---\ndescription: d\ncontext: fork\nmodel: opus\n---\nx\n"})
        self.assertEqual((self.verdict("\u6d4b\u8bd5"), self.verdict("mani:-")), ("", "deny"))

    def test_a_linked_worktrees_main_checkout_counts_as_the_projects_own(self):
        (self.project / ".git").mkdir()
        tree, extra = Path(self.tmp.name) / "tree", Path(self.tmp.name) / "extra"
        tree.mkdir()
        self.put("context: fork\nmodel: haiku\n")
        self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills")
        (tree / ".claude").mkdir()
        (tree / ".claude" / "settings.local.json").write_text(json.dumps({"permissions": {"additionalDirectories": [str(extra)]}}))
        call = {"session_id": "s1", "cwd": str(tree), "tool_name": "Skill", "tool_input": {"skill": "forky"}}
        with mock.patch.object(cfg, "main_checkout", lambda folder, held=False: self.project if folder == tree else None), \
                mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}), \
                mock.patch.object(skills.launch, "started", lambda pid: time.time() + 60):
            self.assertIsNone(hooks.pre_skill(call))
            # A worktree that had skills of its own at the start never loaded its main checkout's.
            had = [(self.project, tree, True, True)]
            with mock.patch.object(agents, "recorded_through", lambda: had):
                self.assertEqual(hooks.pre_skill(call)["hookSpecificOutput"]["permissionDecision"], "deny")
            shutil.rmtree(self.project / ".claude" / "skills")
            self.assertEqual(hooks.pre_skill(call)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_a_skill_not_found_is_refused_where_the_file_that_lists_folders_is_nested_too_deeply(self):
        (self.project / ".git").mkdir()
        self.save_options(max_tier="sonnet")
        self.settings_file(b"[" * TOO_DEEP + b"]" * TOO_DEEP, "settings.local.json")
        self.assertIn("additionalDirectories", self.asked("nosuch"))
        self.settings_file(b"[" * TOO_DEEP + b"]" * TOO_DEEP, "settings.json")
        (self.project / ".claude" / "settings.local.json").unlink()
        self.assertEqual(self.verdict("nosuch"), "")

    @unittest.skipUnless(os.name == "nt", "a share's path has a drive only on Windows")
    def test_a_listed_network_share_is_never_looked_at(self):
        self.listing("\\\\server\\share\\x", "//server/share/y")
        looked = []
        with mock.patch.object(skills.os.path, "isdir", lambda path: looked.append(str(path)) or False):
            self.assertEqual(skills.listed_folders(self.project), [])
        self.assertEqual(looked, [])

    def test_more_added_folders_than_are_searched_stop_the_search(self):
        self.unguarded()
        (self.project / ".git").mkdir()
        extra = [Path(self.tmp.name) / f"added{i:02d}" for i in range(skills.ADD_DIRS + 1)]
        self.put("context: fork\nmodel: opus\n", extra[-1] / ".claude" / "skills")
        os.environ["CLAUDE_PID"] = "499994242"
        argv = ["claude", *(arg for folder in extra for arg in ("--add-dir", str(folder)))]
        with mock.patch.object(skills.launch, "argv", lambda pid: argv):
            asked = self.asked()
            self.assertIn("stopped before", asked)
            self.assertIn(f"start Claude Code with {skills.ADD_DIRS} ", asked)
            self.assertIn("--add-dir folders or fewer", asked)
            self.assertNotIn("git ignore", asked)
        with mock.patch.object(skills.launch, "argv", lambda pid: argv[:-2]):
            self.assertEqual(self.verdict(), "")

    def test_a_skills_folder_in_the_managed_settings_folder_is_searched(self):
        (self.project / ".git").mkdir()
        managed = Path(self.tmp.name) / "managed"
        self.put("context: fork\nmodel: opus\n", managed / ".claude" / "skills")
        with mock.patch.object(settings, "MANAGED_SETTINGS", (str(managed / "managed-settings.json"),)):
            self.assertEqual(self.verdict(), "deny")
        self.assertEqual(self.verdict(), "")

    def test_a_plugins_own_skills_are_found_wherever_its_manifest_puts_them(self):
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        (root / ".claude-plugin").mkdir(parents=True)
        (root / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "acme", "skills": ["./custom", "./one"]}))
        self.installed(root)
        self.put("context: fork\nmodel: opus\n", root / "custom", name="listed")
        self.put("context: fork\nmodel: opus\n", root / "skills", name="usual")
        (root / "one").mkdir()
        (root / "one" / "SKILL.md").write_bytes(skill("context: fork\nmodel: opus\n").replace(b"name: forky", b"name: single"))
        # A bare name reaches a plugin's skill only by its `name` (measured on 2.1.351 and 2.1.352).
        for name, verdict in (("listed", ""), ("acme:listed", "deny"), ("usual", ""), ("acme:usual", "deny"),
                              ("single", "deny"), ("acme:single", "deny")):
            with self.subTest(name=name):
                self.assertEqual(self.verdict(name), verdict)

    def test_a_skill_at_a_plugins_root_is_found_when_the_plugin_has_no_skills_folder(self):
        root = self.home / "plugins" / "cache" / "market" / "solo" / "1.0"
        root.mkdir(parents=True)
        (root / "SKILL.md").write_bytes(skill("context: fork\nmodel: opus\n").replace(b"name: forky", b"name: solo"))
        self.installed(root, "solo@market")
        self.assertEqual(self.verdict("solo"), "deny")
        self.assertEqual(self.verdict("solo:solo"), "deny")

    def test_a_plugin_skill_is_found_by_the_part_of_its_name_after_the_colon(self):
        self.put(b"---\nname: acme:fancy\ndescription: x\ncontext: fork\nmodel: opus\n---\nbody\n", name="f")
        self.assertEqual(self.verdict("fancy"), "deny")
        self.assertEqual(self.verdict("acme:fancy"), "deny")

    def test_a_normal_project_is_searched_in_a_fraction_of_a_second(self):
        self.unguarded()
        for i in range(300):
            (self.project / f"pkg{i:03d}" / "src" / "lib").mkdir(parents=True)
        began = time.monotonic()
        self.assertEqual(self.verdict("simplify"), "")
        self.assertLess(time.monotonic() - began, 3.0 * SLOWDOWN)


class AForkSkillThatNamesNoModelRunsOnTheSessionsModel(SkillCase):
    """With no model on the skill or its agent, the subagent runs on the session's model, which a cap or a floor holds
    only as far as the session's own model is inside it."""

    def test_a_session_above_the_cap_cannot_run_one(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-opus-5-5")
        for front in ("context: fork\n", "context: fork\nmodel: inherit\n", "context: fork\nagent: general-purpose\n"):
            with self.subTest(front=front):
                path = self.put(front)
                text = self.asked()
                self.assertTrue(text.startswith("Model Router: "), text)
                self.assertEqual(len(text.splitlines()), 1)
                for word in ("forky", "session's model", "opus", "max_tier", "SKILL.md", "name a model"):
                    self.assertIn(word, text)
                self.assertTrue(path.exists())

    def test_a_session_below_the_floor_cannot_run_one(self):
        self.options(min_tier="sonnet")
        self.session_on("claude-haiku-5-5")
        self.put("context: fork\n")
        text = self.asked()
        self.assertIn("min_tier", text)
        self.assertIn("haiku", text)

    def test_a_session_inside_both_limits_runs_one(self):
        self.options(max_tier="opus", min_tier="sonnet")
        self.put("context: fork\n")
        for model in ("claude-sonnet-5-5", "claude-opus-5-5"):
            with self.subTest(model=model):
                self.session_on(model)
                self.assertEqual(self.asked(), "")

    def test_a_session_whose_model_is_unknown_cannot_run_one_under_a_limit(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\n")
        text = self.asked(session="s9")
        self.assertIn("can't tell", text)
        self.assertIn("SKILL.md", text)

    def test_the_model_an_alias_variable_runs_decides_it(self):
        self.options(max_tier="sonnet")
        os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL"] = "claude-fable-5-2"
        self.put("context: fork\n")
        self.assertIn("ANTHROPIC_DEFAULT_SONNET_MODEL", self.asked())

    def test_with_no_cap_and_no_floor_it_runs_as_before(self):
        self.session_on("claude-opus-5-5")
        self.put("context: fork\n")
        self.assertEqual(self.asked(), "")
        self.assertEqual(self.asked(session="s9"), "")

    def test_a_skill_or_an_agent_that_names_a_model_is_held_by_that_model_alone(self):
        self.options(max_tier="sonnet")
        self.session_on("claude-opus-5-5")
        self.put("context: fork\nmodel: sonnet\n")
        self.assertEqual(self.asked(), "")
        self.agent("sonnety", "sonnet")
        self.put("context: fork\nagent: sonnety\n")
        self.assertEqual(self.asked(), "")

    def test_routing_off_leaves_it_alone(self):
        self.options(max_tier="sonnet", routing_mode="off")
        self.session_on("claude-opus-5-5")
        self.put("context: fork\n")
        self.assertEqual(self.asked(), "")


class AForkThatNamesItsOwnModelNeedsNoAgentFile(SkillCase):
    """Measured on Claude Code 2.1.351, 2.1.352 and 2.1.354: a fork runs on the model its skill names, whatever agent it
    names and whatever changed in the agents folder."""

    def setUp(self):
        super().setUp()
        self.options(max_tier="sonnet")

    def test_an_agent_the_hook_cannot_find_or_read_does_not_matter(self):
        self.agent("other", "opus")
        for front in ("model: haiku\n", "model: inherit\n", "model: haiku\nagent: ghost\n", "model: inherit\nagent: ghost\n"):
            with self.subTest(front=front):
                self.put("context: fork\n" + front)
                with mock.patch.object(agents.launch, "started", return_value=time.time() - 60), \
                        mock.patch.object(skills, "_unheld", lambda *args: ""):
                    self.assertEqual(self.asked(), "")
        self.put("context: fork\nmodel: opus\nagent: ghost\n")
        self.assertIn("on opus, above the max_tier", self.asked())

    def test_with_the_mod_a_changed_agents_folder_holds_no_fork_that_names_no_agent(self):
        self.held()
        self.agent("other", "opus")
        self.put("context: fork\n")
        with mock.patch.object(agents.launch, "started", return_value=time.time() - 60):
            self.assertEqual(self.asked(), "")
            self.agent("general-purpose", "opus")
            self.assertIn("on opus, above the max_tier", self.asked())
            self.options(CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="opus")
            (self.project / ".claude" / "agents" / "general-purpose.md").unlink()
            self.assertIn("the agent general-purpose", self.asked())

    def test_a_forced_variable_keeps_the_refusal(self):
        self.options(CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
        self.put("context: fork\nmodel: haiku\nagent: ghost\n")
        self.assertIn("the agent ghost", self.asked())

    def test_with_no_limit_an_unknown_agent_hides_no_model_above_the_sessions(self):
        self.options(max_tier="none")
        self.put("context: fork\nmodel: opus\nagent: ghost\n")
        self.assertIn("above the session's model", self.asked())
        self.put("context: fork\nagent: ghost\n")
        self.assertEqual(self.asked(), "")


class AForkASubagentCallsIsJudgedByThatAgentsModel(SkillCase):
    def setUp(self):
        super().setUp()
        self.session_on("claude-fable-5-2")
        self.options(max_tier="sonnet")
        self.put("context: fork\n")

    def called(self, model: str | None, name: str = "forky") -> str:
        """The refusal's text for a Skill call from a subagent whose model the hook input gives as `model`."""
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill", "agent_id": "a1",
                               "agent_type": "general-purpose", "tool_input": {"skill": name}, **({"model": model} if model else {})})
        return ((out or {}).get("hookSpecificOutput") or {}).get("permissionDecisionReason", "")

    def test_it_runs_inside_the_limits_and_is_refused_outside_them(self):
        for front in ("context: fork\n", "context: fork\nmodel: inherit\n"):
            with self.subTest(front=front):
                self.put(front)
                self.assertEqual(self.called("claude-sonnet-5-6"), "")
                self.assertEqual(self.called("claude-haiku-5-5"), "")
                text = self.called("claude-opus-5-6")
                self.assertIn("agent that called it, opus, above the", text)
                self.assertNotIn("change the session's model", text)
        self.options(min_tier="sonnet")
        self.assertIn("haiku, below the min_tier", self.called("claude-haiku-5-5"))

    def test_the_id_counts_as_it_is_whatever_the_alias_runs(self):
        self.options(ANTHROPIC_DEFAULT_SONNET_MODEL="claude-fable-5-2")
        self.assertEqual(self.called("claude-sonnet-5-6"), "")
        self.assertIn("fable, above", self.called("claude-fable-5-2"))

    def test_a_model_the_hook_cannot_place_or_does_not_get_refuses(self):
        for model in (None, "my-odd-arn"):
            with self.subTest(model=model):
                self.assertIn("it, which the router can't tell", self.called(model))

    def test_the_variable_and_the_agents_file_still_come_first(self):
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="opus")
        self.assertIn("on opus, above", self.called("claude-sonnet-5-6"))
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="inherit")
        self.agent("general-purpose", "opus")
        self.assertIn("on opus, above", self.called("claude-sonnet-5-6"))

    def test_explore_called_by_a_fable_agent_is_judged_as_opus(self):
        self.put("context: fork\nagent: Explore\n")
        self.assertIn("on opus, above", self.called("claude-fable-5-2"))
        self.options(max_tier="opus")
        self.assertEqual(self.called("claude-fable-5-2"), "")

    def test_the_mods_guard_holds_it_on_any_model(self):
        self.held()
        self.assertEqual(self.called("claude-opus-5-6"), "")
        self.assertEqual(self.called(None), "")
        self.options(CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="opus")
        self.assertIn("opus, above the max_tier", self.called("claude-opus-5-6"))

    def test_with_a_floor_alone_the_guard_leaves_an_unknown_model_so_the_hook_refuses_it(self):
        self.held()
        self.options(max_tier="none", min_tier="sonnet")
        self.assertEqual(self.called("claude-opus-5-6"), "")
        self.assertIn("which the router can't tell", self.called("my-odd-arn"))


class AForkInASessionOnAModelTheHookCannotPlace(SkillCase):
    # Such as an inference profile ARN that only the shell's ANTHROPIC_DEFAULT_SONNET_MODEL names.
    def setUp(self):
        super().setUp()
        self.session_on("arn:aws:bedrock:us-east-1:111122223333:application-inference-profile/bbb")
        self.options(max_tier="sonnet")

    def test_under_a_cap_the_mods_guard_holds_it(self):
        for front in ("context: fork\n", "context: fork\nmodel: inherit\n"):
            with self.subTest(front=front):
                self.put(front)
                self.assertIn("which the router can't tell", self.asked())
                with mock.patch.object(session, "mod_runs", lambda *args: True):
                    self.assertEqual(self.asked(), "")
                    self.options(CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="opus")
                    self.assertIn("which the router can't tell", self.asked())
                    self.options(CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL="")

    def test_a_refusal_names_the_option_that_says_what_the_model_is(self):
        self.put("context: fork\n")
        self.assertIn("set session_family there", self.asked())
        self.held()
        self.options(max_tier="none", min_tier="sonnet")
        self.assertIn("set session_family there", self.asked())
        self.options(session_family="sonnet")
        self.assertEqual(self.asked(), "")

    def test_a_session_the_router_places_outside_the_cap_is_still_refused(self):
        self.held()
        self.put("context: fork\n")
        self.session_on("claude-opus-5-6")
        self.assertIn("opus, above the max_tier", self.asked())


class AForkToAnAgentMoreThanOneFileNames(SkillCase):
    def setUp(self):
        super().setUp()
        self.session_on("claude-opus-5-6")
        self.options(max_tier="opus")
        self.put("context: fork\nagent: worker\n")
        self.agents = self.project / ".claude" / "agents"

    def twin(self, model: str, file: str = "second") -> None:
        self.agent(file, model)
        path = self.agents / f"{file}.md"
        path.write_bytes(path.read_bytes().replace(f"name: {file}".encode(), b"name: worker"))

    def test_runs_where_every_one_fits_the_limits(self):
        self.agent("worker", "haiku")
        self.twin("sonnet")
        self.assertEqual(self.asked(), "")
        self.twin("fable")
        self.assertIn("on fable, above", self.asked())
        self.twin("inherit")
        self.assertEqual(self.asked(), "")
        self.session_on("claude-fable-5-2")
        self.assertIn("the session's model, fable, above", self.asked())

    def test_a_file_the_reader_cannot_place_beside_them_refuses(self):
        self.agent("worker", "haiku")
        self.twin("sonnet")
        (self.agents / "odd.md").write_bytes(b"---\nname: worker\ndescription: d\nmodel: [a\n---\nx\n")
        self.assertIn("can't be found or read", self.asked())

    def outer(self, model: str) -> Path:
        """A start folder inside the project, whose own `.claude` holds only the skill, under a parent agent file."""
        self.agent("worker", model)
        start = self.project / "web"
        self.put("context: fork\nagent: worker\n", start / ".claude" / "skills")
        return start

    def at(self, cwd: Path) -> str:
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(cwd), "tool_name": "Skill", "tool_input": {"skill": "forky"}})
        return ((out or {}).get("hookSpecificOutput") or {}).get("permissionDecisionReason", "")

    def test_the_users_own_counts_too_where_the_project_file_is_not_in_the_start_folder(self):
        start = self.outer("haiku")
        self.options(CLAUDE_PROJECT_DIR=str(start))
        self.assertEqual(self.at(start), "")
        self.agent("worker", "fable", self.home / "agents")
        self.assertRegex(self.at(start), "on fable, above.*in the user's own agent file of the name worker")
        self.agent("worker", "sonnet", self.home / "agents")
        self.assertEqual(self.at(start), "")

    def test_the_start_folders_own_file_runs_over_the_users(self):
        start = self.outer("haiku")
        self.agent("worker", "fable", self.home / "agents")
        self.agent("worker", "sonnet", start / ".claude" / "agents")
        self.options(CLAUDE_PROJECT_DIR=str(start))
        self.assertEqual(self.at(start), "")

    def test_the_mods_guard_needs_no_look_at_the_users_file(self):
        start = self.outer("haiku")
        self.agent("worker", "fable", self.home / "agents")
        self.options(CLAUDE_PROJECT_DIR=str(start))
        self.held()
        self.assertEqual(self.at(start), "")


class AForkOnOpusplan(SkillCase):
    def setUp(self):
        super().setUp()
        self.session_on("claude-opus-5-6")
        self.put("context: fork\nmodel: opusplan\n")

    def mode(self, mode: str | None) -> str:
        """The refusal's text for a Skill call whose hook input gives `mode` as the permission mode."""
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill",
                               "tool_input": {"skill": "forky"}, **({"permission_mode": mode} if mode else {})})
        return ((out or {}).get("hookSpecificOutput") or {}).get("permissionDecisionReason", "")

    def test_runs_under_a_sonnet_cap_outside_plan_mode_where_the_mod_holds_it(self):
        self.options(max_tier="sonnet")
        self.assertIn("above the max_tier", self.mode("default"))
        self.held()
        for mode in ("default", "acceptEdits", "bypassPermissions"):
            with self.subTest(mode=mode):
                self.assertEqual(self.mode(mode), "")
        for mode in ("plan", None):
            with self.subTest(mode=mode):
                self.assertIn("above the max_tier", self.mode(mode))
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="opus")
        self.assertIn("above the max_tier", self.mode("default"))

    def test_counts_as_sonnet_too_where_the_mod_does_not_run(self):
        self.options(min_tier="opus")
        self.assertIn("on sonnet, below the min_tier", self.mode("default"))
        self.held()
        self.assertEqual(self.mode("default"), "")


class AForkOnAModelTheListsClose(SkillCase):
    """Measured on Claude Code 2.1.351, 2.1.352 and 2.1.354: a fork whose skill or agent names a model availableModels
    leaves out runs on CLAUDE_CODE_SUBAGENT_MODEL, else on the session's model."""

    def setUp(self):
        super().setUp()
        self.session_on("claude-opus-5-5")
        self.options(max_tier="sonnet")
        self.settings_file({"availableModels": ["opus", "sonnet"]})
        self.agent("haikuy", "haiku")

    def test_is_judged_by_the_sessions_model(self):
        for front in ("model: haiku\n", "agent: haikuy\n"):
            with self.subTest(front=front):
                self.put("context: fork\n" + front)
                self.assertIn("session's model, opus, above the", self.asked())
                self.assertIn("the model lists in settings close haiku", self.asked())
        self.put("context: fork\nmodel: sonnet\n")
        self.assertEqual(self.asked(), "")
        self.session_on("claude-sonnet-5-5")
        self.put("context: fork\nmodel: haiku\n")
        self.assertEqual(self.asked(), "")

    def test_the_model_it_names_must_fit_too_since_a_session_may_not_load_the_list(self):
        self.options(max_tier="opus")
        self.put("context: fork\nmodel: fable\n")
        self.assertIn("on fable, above the max_tier", self.asked())

    def test_a_list_the_settings_flag_gives_counts(self):
        (self.project / ".claude" / "settings.json").unlink()
        self.put("context: fork\nmodel: haiku\n")
        self.assertEqual(self.asked(), "")
        with mock.patch.object(settings.launch, "argv", lambda pid: ["claude", "--settings", '{"availableModels": ["opus"]}']):
            self.assertIn("the session's model, opus", self.asked())

    def test_an_exact_id_the_list_names_still_runs(self):
        self.settings_file({"availableModels": ["opus", "claude-haiku-4-5-20251001"]})
        self.put("context: fork\nmodel: claude-haiku-4-5-20251001\n")
        self.assertEqual(self.asked(), "")

    def test_the_mod_holds_it_unless_a_variable_may_pin_it_past_the_limit(self):
        self.held()
        self.put("context: fork\nmodel: haiku\n")
        self.assertEqual(self.asked(), "")
        self.options(CLAUDE_CODE_SUBAGENT_MODEL="opus")
        self.assertIn("opus", self.asked())


class ATypedSkillIsHeldToTheUsersLimits(SkillCase):
    """A typed /name runs a skill with no tool call, so the Skill hook never sees it; the hook on the expansion of a typed
    command (UserPromptExpansion, which Claude Code 2.1.337 and later fire with the command's name) blocks a fork skill that
    would run outside max_tier or min_tier. Typing a skill is the user's choice, so with no limit set nothing is blocked."""

    def test_a_typed_built_in_command_is_not_held_after_a_cut_search(self):
        self.unguarded()
        self.options(max_tier="sonnet")
        self.held()
        with mock.patch.object(skills, "SCAN_DIRS", 0):
            self.assertIn("stopped before", self.typed("compact").get("reason", ""))
            for source in ("builtin", "bundled"):
                with self.subTest(source=source):
                    self.assertEqual(self.typed("compact", source=source), {})

    def typed(self, name: str, session: str = "s1", args: str = "", source: str = "projectSettings",
              kind: str = "slash_command") -> dict:
        out = hooks.user_prompt({"session_id": session, "cwd": str(self.project), "hook_event_name": "UserPromptExpansion",
                                 "expansion_type": kind, "command_name": name, "command_args": args,
                                 "command_source": source, "prompt": f"/{name} {args}".rstrip()})
        return out or {}

    def submitted(self, prompt: str, session: str = "s1") -> dict:
        out = hooks.user_prompt({"session_id": session, "cwd": str(self.project), "hook_event_name": "UserPromptSubmit",
                                 "prompt": prompt})
        return out or {}

    def test_a_fork_skill_outside_the_cap_is_blocked_and_named(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n")
        for args in ("", "some arguments", "fix the build"):
            with self.subTest(args=args):
                out = self.typed("forky", args=args)
                self.assertEqual(out.get("decision"), "block")
                reason = out["reason"]
                self.assertTrue(reason.startswith("Model Router: "), reason)
                self.assertEqual(len(reason.splitlines()), 1)
                for word in ("forky", "opus", "max_tier", "SKILL.md"):
                    self.assertIn(word, reason)
                self.assertNotIn("type /forky", reason)

    def test_the_block_reason_speaks_to_the_user(self):
        self.save_options(max_tier="sonnet", min_tier="sonnet")
        self.put("context: fork\nmodel: opus\n")
        self.put("context: fork\nmodel: haiku\n", name="low")
        self.put("context: fork\nmodel: >-\n  opus\n", name="odd")
        self.put("context: fork\nmodel: my-gateway-model\n", name="gateway")
        self.put("context: fork\nagent: nobody-knows\n", name="lost")
        self.put("context: fork\n", name="session")
        self.session_on("claude-opus-5-5")
        for name in ("forky", "low", "odd", "gateway", "lost", "session"):
            with self.subTest(name=name):
                reason = self.typed(name)["reason"]
                self.assertNotRegex(reason, r"(?i)\bthe user\b|\bask\b")
                self.assertRegex(reason, r"\b(you|your)\b|(?i:\b(change|name|fix|simplify)\b)")
        self.assertIn("you set", self.typed("forky")["reason"])
        self.assertIn("you set", self.typed("low")["reason"])
        self.settings_file(b"[" * TOO_DEEP + b"]" * TOO_DEEP)
        reason = self.typed("forky")["reason"]
        self.assertIn("settings.json", reason)
        self.assertNotRegex(reason, r"(?i)\bthe user\b|\bask\b")

    def test_a_skill_call_keeps_its_wording_for_the_model(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n")
        self.assertIn("Ask the user to", self.asked())

    def test_a_fork_skill_below_the_floor_is_blocked(self):
        self.options(min_tier="sonnet")
        self.put("context: fork\nmodel: haiku\n")
        self.assertIn("min_tier", self.typed("forky").get("reason", ""))

    def test_a_fork_skill_that_names_no_model_is_held_to_the_sessions_model(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\n")
        self.session_on("claude-opus-5-5")
        reason = self.typed("forky").get("reason", "")
        self.assertIn("session's model", reason)
        self.assertIn("opus", reason)
        self.assertIn("can't tell", self.typed("forky", session="s9").get("reason", ""))
        self.session_on("claude-sonnet-5-5")
        self.assertEqual(self.typed("forky"), {})

    def test_a_skill_the_router_cannot_read_and_a_settings_file_it_cannot_read_block_it_under_a_limit(self):
        self.save_options(max_tier="sonnet")
        self.put("context: fork\nmodel: >-\n  opus\n")
        self.assertIn("can't be read", self.typed("forky").get("reason", ""))
        self.put("context: fork\nmodel: sonnet\n")
        self.assertEqual(self.typed("forky"), {})
        self.settings_file(b"[" * TOO_DEEP + b"]" * TOO_DEEP)
        self.assertIn("settings.json", self.typed("forky").get("reason", ""))

    def test_a_fork_skill_inside_the_limits_a_plain_skill_and_a_command_that_is_no_skill_pass(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: sonnet\n")
        self.put("model: opus\n", name="plain")
        for name in ("forky", "plain", "", " "):
            with self.subTest(name=name):
                self.assertNotEqual(self.typed(name).get("decision"), "block")
        for name in ("not-a-skill", "forky/", "FORKY"):  # without the mod, a nested skill may hold a name no root does
            with self.subTest(name=name):
                self.assertEqual(self.typed(name).get("decision"), "block")
        self.held()
        for name in ("not-a-skill", "forky/", "FORKY"):
            with self.subTest(name=name):
                self.assertNotEqual(self.typed(name).get("decision"), "block")

    def test_an_mcp_prompt_is_not_a_skill(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n")
        self.assertEqual(self.typed("forky", kind="mcp_prompt"), {})

    def test_with_no_cap_and_no_floor_a_typed_skill_is_never_blocked(self):
        self.session_on("claude-sonnet-5-5")
        self.put("context: fork\nmodel: opus\n")
        self.assertEqual(self.typed("forky"), {})
        self.put("context: fork\nmodel: opus\n", self.home / "skills")
        self.assertEqual(self.typed("forky"), {})

    def test_routing_off_leaves_a_typed_skill_alone(self):
        self.options(max_tier="sonnet", routing_mode="off")
        self.put("context: fork\nmodel: opus\n")
        self.assertEqual(self.typed("forky"), {})

    def test_a_plugin_skill_typed_with_its_plugin_name_is_found(self):
        self.options(max_tier="sonnet")
        self.held()
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        self.put("context: fork\nmodel: opus\n", root / "skills", name="pfork")
        self.installed(root)
        self.assertEqual(self.typed("acme:pfork", source="plugin").get("decision"), "block")
        self.assertEqual(self.typed("other:pfork", source="plugin"), {})

    def test_the_submitted_prompt_never_blocks_a_skill(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n")
        for prompt in ("/forky", "/forky some arguments", "  /forky\n"):
            with self.subTest(prompt=prompt):
                self.assertNotEqual(self.submitted(prompt).get("decision"), "block")

    def test_an_expansion_does_nothing_but_the_check(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: sonnet\n")
        self.assertEqual(self.typed("forky", args="use opus for this"), {})

    def test_the_expansion_hook_is_registered_and_answers_through_the_launcher(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n")
        manifest = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        groups = manifest["hooks"]["UserPromptExpansion"]
        self.assertEqual([h["args"][-1] for group in groups for h in group["hooks"]], ["user-prompt"])
        self.assertTrue(all("matcher" not in group for group in groups))  # every typed command, not one name
        self.assertLessEqual(max(h["timeout"] for group in groups for h in group["hooks"]), 8)
        out = json.loads(run_hook("user-prompt", {"session_id": "s1", "cwd": str(self.project), "command_name": "forky",
                                                  "expansion_type": "slash_command", "prompt": "/forky",
                                                  "hook_event_name": "UserPromptExpansion"}))
        self.assertEqual(out["decision"], "block")


class ASkillsEffortRunsTheRestOfItsTurn(SkillCase):
    """A skill with its own `effort` runs the main conversation's turn at it, and a subagent started then runs at it on
    any model, ahead of CLAUDE_CODE_SUBAGENT_EFFORT (measured on 2.1.345 and 2.1.346 against a local endpoint)."""

    def prompt(self, prompt_id: str, typed: str | None = None) -> None:
        base = {"session_id": "s1", "cwd": str(self.project), "prompt_id": prompt_id, "prompt": f"/{typed}" if typed else "go"}
        hooks.user_prompt({**base, "hook_event_name": "UserPromptSubmit"})
        if typed:
            hooks.user_prompt({**base, "hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
                               "command_name": typed, "command_args": "", "command_source": "projectSettings"})

    def runs_at(self, prompt_id: str | None, level: str = "high", **extra) -> str | None:
        hook_input = {"session_id": "s1", "cwd": str(self.project), "effort": {"level": level}, **extra,
                      "tool_input": {"subagent_type": "general-purpose", "prompt": "Find the config", "model": "haiku"}}
        if prompt_id:
            hook_input["prompt_id"] = prompt_id
        snap = settings.Snapshot(hook_input)
        facts = spawn.facts(hook_input, snap)
        return spawn.effort_at(None, "haiku", facts, snap)

    def test_a_typed_skills_effort_counts_for_its_turn_on_any_model_ahead_of_the_subagent_variable(self):
        self.put("effort: high\n", name="eff")
        self.options(CLAUDE_CODE_SUBAGENT_EFFORT="low")
        self.prompt("p1", typed="eff")
        self.assertEqual(self.runs_at("p1"), "high")
        self.assertEqual(self.runs_at(None), "high")  # the mod sends no prompt_id
        self.assertEqual(self.runs_at("p1", level="medium"), "medium")  # a cap holds the turn's level below the skill's
        self.assertIsNone(session.turn_effort({"session_id": "s1", "prompt_id": "p1", "agent_id": "a1"}))
        self.assertEqual(self.runs_at("p2"), "low")  # another turn
        self.prompt("p2")
        self.assertEqual(self.runs_at(None), "low")

    def test_a_skill_the_model_calls_counts_too_and_only_where_its_level_is_sure(self):
        self.put("effort: xhigh\n", name="eff")
        self.prompt("p1")
        self.asked("eff")
        self.assertEqual(self.runs_at(None, level="xhigh"), "xhigh")
        for front, name in (("context: fork\neffort: high\n", "forked"), ("description: d\n", "plain"),
                            ("effort: fast\n", "odd"), ("model: [opus]\neffort: high\n", "unsure"),
                            ("context: [fork]\neffort: high\n", "maybe-forked")):
            with self.subTest(name=name):
                self.put(front, name=name)
                self.prompt("p1")
                self.asked(name)
                self.assertIsNone(self.runs_at(None))
        # A nested file of the name runs below one in a folder of that name in the project's skills folder.
        self.put("effort: high\n", self.project / "sub" / ".claude" / "skills", name="eff")
        (self.project / ".git").mkdir()
        self.prompt("p1")
        self.asked("eff")
        self.assertEqual(self.runs_at(None, level="xhigh"), "xhigh")
        # Two files the name may be, at two levels, neither in a folder of that name: which one runs isn't known here.
        other = self.project / ".claude" / "skills" / "two-root"
        other.mkdir(parents=True)
        (other / "SKILL.md").write_bytes(b"---\nname: two\neffort: xhigh\n---\nBody\n")
        self.put("effort: high\n", self.project / "sub" / ".claude" / "skills", name="two")
        self.prompt("p1")
        self.asked("two")
        self.assertIsNone(self.runs_at(None))
        # A search cut before the nested folders may have missed another file of that name.
        folder = self.project / ".claude" / "skills" / "named-late"
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_bytes(b"---\nname: late\neffort: high\n---\nBody\n")
        cut = lambda folders, search, added: (setattr(search, "cut", True), [])[1]  # noqa: E731
        with mock.patch.object(skills, "_nested", cut):
            self.prompt("p1")
            self.asked("late")
        self.assertIsNone(self.runs_at(None))
        self.prompt("p1")
        self.asked("late")
        self.assertEqual(self.runs_at(None), "high")  # the same search, not cut
        # A Skill call inside a subagent is that subagent's.
        self.put("effort: high\n", name="solo")
        self.prompt("p1")
        hooks.pre_skill({"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill", "agent_id": "a1",
                         "tool_input": {"skill": "solo"}})
        self.assertIsNone(self.runs_at(None))

    def test_a_typed_lookup_walks_the_nested_folders_unless_an_exact_folder_or_the_named_folder_settles_it(self):
        # A root skill in a folder of its own name runs over a nested twin (skills.md), and so does a command file of that
        # name. Measured on 2.1.351 and 2.1.352: a nested twin takes the name from a root skill that only its `name` gives
        # once the session works in the nested folder.
        (self.project / ".git").mkdir()
        self.put("effort: high\n", name="eff")
        commands = self.project / ".claude" / "commands"
        (commands / "front").mkdir(parents=True)
        (commands / "cmd.md").write_bytes(b"---\neffort: xhigh\n---\nBody\n")
        (commands / "front" / "part.md").write_bytes(b"---\neffort: low\n---\nBody\n")
        for folder, name, level in (("folder-x", "named", "high"), ("x", "proj:eff", "high")):
            (self.project / ".claude" / "skills" / folder).mkdir(parents=True)
            (self.project / ".claude" / "skills" / folder / "SKILL.md").write_bytes(
                f"---\nname: {name}\neffort: {level}\n---\nBody\n".encode("utf-8"))
        self.put("effort: low\n", self.project / "apps" / "web" / ".claude" / "skills", name="deploy")
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        self.put("effort: high\n", root / "skills", name="plug")
        self.installed(root)
        walked = mock.Mock(return_value=[])
        with mock.patch.object(skills, "_nested", walked):
            settled = (("eff", "high"), ("cmd", "xhigh"), ("apps/web:deploy", "low"), ("acme:plug", "high"))
            for n, (typed, level) in enumerate(settled):
                self.prompt(f"s{n}", typed=typed)
                self.assertEqual(session.turn_effort({"session_id": "s1", "prompt_id": f"s{n}"}), level, typed)
            self.prompt("s9")
            self.asked("eff")  # a Skill call, which a folder of that name in a base skills folder settles too
        walked.assert_not_called()
        bare = (("unknown-command", None), ("plug", None), ("named", "high"))
        for n, (typed, level) in enumerate(bare, 1):
            with mock.patch.object(skills, "_nested", walked):
                self.prompt(f"w{n}", typed=typed)
            self.assertEqual(walked.call_count, n, typed)
            self.assertEqual(session.turn_effort({"session_id": "s1", "prompt_id": f"w{n}"}), level, typed)
        for n, (typed, level) in enumerate((("front:part", "low"), ("proj:eff", "high"))):
            with mock.patch.object(skills, "_nested", walked):
                self.prompt(f"c{n}", typed=typed)  # a colon name walks none
            self.assertEqual(walked.call_count, len(bare), typed)
            self.assertEqual(session.turn_effort({"session_id": "s1", "prompt_id": f"c{n}"}), level, typed)
        # Walked for real, a nested twin with another level leaves the turn's level unknown; one of a colon name isn't
        # offered, so it leaves the root's.
        self.put("effort: low\n", self.project / "sub" / ".claude" / "skills", name="named")
        nested = self.project / "sub" / ".claude" / "skills" / "y"
        nested.mkdir(parents=True)
        (nested / "SKILL.md").write_bytes(b"---\nname: proj:eff\neffort: low\n---\nBody\n")
        for n, (typed, level) in enumerate((("named", None), ("proj:eff", "high"))):
            self.prompt(f"t{n}", typed=typed)
            self.assertEqual(session.turn_effort({"session_id": "s1", "prompt_id": f"t{n}"}), level, typed)
        self.options(max_tier="opus")
        with mock.patch.object(skills, "_nested", walked):
            self.prompt("p8", typed="deploy")
        self.assertEqual(walked.call_count, len(bare))  # under a limit without the mod a name no root holds is refused
        self.held()
        with mock.patch.object(skills, "_nested", walked):
            self.prompt("p9", typed="deploy")
        self.assertEqual(walked.call_count, len(bare) + 1)  # with the mod, a typed command's fork is checked

    def test_a_cut_while_reading_the_base_folders_stands_with_a_folder_of_the_exact_name(self):
        self.put("effort: high\n", name="eff")
        self.put("effort: high\n", self.home / "skills", name="z")  # a file the search may not read
        with mock.patch.object(skills, "SCAN_FILES", 0):
            self.prompt("p1", typed="eff")
        self.assertIsNone(session.turn_effort({"session_id": "s1", "prompt_id": "p1"}))
        self.prompt("p2", typed="eff")
        self.assertEqual(session.turn_effort({"session_id": "s1", "prompt_id": "p2"}), "high")

    def test_a_colon_name_only_a_nested_folder_holds_is_no_skill(self):
        (self.project / ".git").mkdir()
        for folder, text in (("y", b"name: proj:eff\n"), ("proj:eff", b"")):
            if ":" in folder and os.name == "nt":
                continue  # Windows allows no colon in a folder's name
            nested = self.project / "sub" / ".claude" / "skills" / folder
            nested.mkdir(parents=True)
            (nested / "SKILL.md").write_bytes(b"---\n" + text + b"effort: low\n---\nBody\n")
        self.prompt("p1", typed="proj:eff")
        self.assertIsNone(session.turn_effort({"session_id": "s1", "prompt_id": "p1"}))

    def test_a_typed_lookup_cut_short_notes_no_effort_for_a_bare_or_a_colon_name(self):
        (self.project / ".git").mkdir()
        (self.project / ".claude" / "commands").mkdir(parents=True)
        (self.project / ".claude" / "commands" / "eff.md").write_bytes(b"---\neffort: low\n---\nBody\n")
        (self.project / ".claude" / "skills" / "x").mkdir(parents=True)
        (self.project / ".claude" / "skills" / "x" / "SKILL.md").write_bytes(b"---\nname: proj:eff\neffort: low\n---\nBody\n")
        (self.project / ".claude" / "skills" / "x2").mkdir()
        (self.project / ".claude" / "skills" / "x2" / "SKILL.md").write_bytes(b"---\nname: eff2\neffort: low\n---\nBody\n")
        self.put("effort: high\n", self.home / "skills", name="z")  # one more file to read than the search may
        for n, typed in enumerate(("eff", "proj:eff", "eff2")):
            self.prompt(f"q{n}", typed=typed)
            self.assertEqual(session.turn_effort({"session_id": "s1", "prompt_id": f"q{n}"}), "low", typed)
        for n, typed, files in ((0, "eff", 0), (1, "proj:eff", 2), (2, "eff2", 2)):
            with mock.patch.object(skills, "SCAN_FILES", files):
                self.prompt(f"p{n}", typed=typed)
                self.assertIsNone(session.turn_effort({"session_id": "s1", "prompt_id": f"p{n}"}), typed)

    def test_a_projects_subagent_variable_lowers_no_call_a_skills_turn_runs(self):
        self.put("effort: high\n", name="eff")
        (self.project / ".claude" / "settings.json").write_bytes(b'{"env": {"CLAUDE_CODE_SUBAGENT_EFFORT": "low"}}')
        self.options(CLAUDE_CODE_SUBAGENT_EFFORT="low")

        def decided(prompt_id: str) -> dict:
            hook_input = {"session_id": "s1", "cwd": str(self.project), "effort": {"level": "high"}, "prompt_id": prompt_id,
                          "tool_input": {"subagent_type": "general-purpose", "prompt": "Rewrite the parser and its tests"}}
            snap = settings.Snapshot(hook_input)
            return router.decide(spawn.facts(hook_input, snap), snap.registry, snap.options)
        store.drop_entry("sessions", "s1")  # with the session's model known, its bound holds the call and no project value counts
        self.prompt("p0")
        reason = decided("p0")["reason"]
        self.assertIn("CLAUDE_CODE_SUBAGENT_EFFORT", reason)
        self.assertIn("effort to low", reason)
        self.prompt("p1", typed="eff")
        out = decided("p1")
        self.assertNotIn("CLAUDE_CODE_SUBAGENT_EFFORT", out["reason"])  # Claude Code runs the turn's level over it
        self.assertNotEqual(out["effort"], "low")


class ATypedLookupSettlesOnlyWhereClaudeCodeWould(SkillCase):
    prompt = ASkillsEffortRunsTheRestOfItsTurn.prompt

    def plugin(self) -> None:
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        self.put("effort: high\n", root / "skills", name="plug")
        (root / "commands").mkdir(parents=True, exist_ok=True)
        (root / "commands" / "pcmd.md").write_bytes(b"---\neffort: low\n---\nBody\n")
        self.installed(root)

    def walks(self, typed: str) -> tuple:
        walked = mock.Mock(return_value=[])
        with mock.patch.object(skills, "_nested", walked):
            self.prompt("w1", typed=typed)
        return walked.call_count, session.turn_effort({"session_id": "s1", "prompt_id": "w1"})

    def test_an_empty_folder_of_the_name_does_not_settle_a_skill_that_only_its_name_gives(self):
        (self.project / ".git").mkdir()
        (self.project / ".claude" / "skills" / "named").mkdir(parents=True)
        folder = self.project / ".claude" / "skills" / "folder-x"
        folder.mkdir()
        (folder / "SKILL.md").write_bytes(b"---\nname: named\neffort: high\n---\nBody\n")
        self.assertEqual(self.walks("named"), (1, "high"))

    def test_a_folder_of_a_name_with_capitals_settles_it(self):
        (self.project / ".git").mkdir()
        self.put("effort: high\n", name="Eff")
        self.assertEqual(self.walks("Eff"), (0, "high"))

    def test_a_command_file_of_another_case_does_not_settle(self):
        (self.project / ".git").mkdir()
        commands = self.project / ".claude" / "commands"
        commands.mkdir(parents=True)
        (commands / "Cmd.md").write_bytes(b"---\neffort: xhigh\n---\nBody\n")
        self.assertEqual(self.walks("cmd")[0], 1)

    def test_a_cut_search_leaves_a_plugin_colon_name_unsettled(self):
        self.plugin()
        self.put("effort: high\n", self.home / "skills", name="z")
        with mock.patch.object(skills, "SCAN_FILES", 0):
            self.assertEqual(self.walks("acme:plug")[1], None)

    def test_a_bare_name_walks_past_a_plugin_command_of_its_file_name(self):
        self.plugin()
        self.assertEqual(self.walks("pcmd"), (1, None))

    def test_a_colon_plugin_skill_or_command_settles_the_search_with_no_limit(self):
        self.plugin()
        self.assertEqual(self.walks("acme:plug"), (0, "high"))
        self.assertEqual(self.walks("acme:pcmd"), (0, "low"))

    def test_a_skills_folder_below_a_folder_settles_a_colon_name(self):
        (self.project / ".git").mkdir()
        self.put("effort: low\n", self.project / "apps" / "web" / ".claude" / "skills", name="deploy")
        self.assertEqual(self.walks("apps/web:deploy"), (0, "low"))

    def test_a_colon_name_walks_no_nested_folder_under_a_limit(self):
        # Measured on 2.1.351 and 2.1.352: Claude Code offers no nested skill whose folder name holds a colon, or whose
        # `name` has a character other than a space right after one.
        self.options(max_tier="opus")
        (self.project / ".git").mkdir()
        (self.project / ".claude" / "skills" / "x").mkdir(parents=True)
        (self.project / ".claude" / "skills" / "x" / "SKILL.md").write_bytes(b"---\nname: proj:eff\neffort: low\n---\nBody\n")
        self.put("effort: low\n", self.project / "apps" / "web" / ".claude" / "skills", name="deploy")
        for typed in ("proj:eff", "apps/web:deploy"):
            self.assertEqual(self.walks(typed), (0, None), typed)  # without the mod a nested copy may take either
        self.held()
        for typed in ("proj:eff", "apps/web:deploy"):
            self.assertEqual(self.walks(typed), (0, "low"), typed)

    def test_a_skill_or_command_below_the_launch_folder_settles_nothing_with_the_hooks_cwd_in_it(self):
        (self.project / ".git").mkdir()
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n", self.project / "apps" / "api" / ".claude" / "skills", name="deploy")
        web = self.project / "apps" / "web"
        for kind in ("command", "skill"):
            with self.subTest(kind=kind):
                if kind == "command":
                    (web / ".claude" / "commands").mkdir(parents=True)
                    (web / ".claude" / "commands" / "deploy.md").write_bytes(b"---\ndescription: d\n---\nok\n")
                else:
                    shutil.rmtree(web / ".claude" / "commands")
                    self.put("", web / ".claude" / "skills", name="deploy")
                for cwd in (self.project, web):
                    self.assertTrue(self.denied(cwd), cwd)


class TheFoldersClaudeCodeLoadsSkillsFrom(SkillCase):
    """Every folder Claude Code loads a project skill or command from is read, so a fork there is held to the limits."""

    def command(self, folder: Path, name: str = "deploy") -> None:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{name}.md").write_bytes(b"---\ncontext: fork\nmodel: opus\n---\nBody\n")

    def test_a_folder_above_the_start_folder_with_no_repository(self):
        self.options(max_tier="sonnet")
        web = self.project / "apps" / "web"
        web.mkdir(parents=True)
        for kind in ("skill", "command"):
            with self.subTest(kind=kind):
                if kind == "skill":
                    self.put("context: fork\nmodel: opus\n", name="deploy")
                else:
                    shutil.rmtree(self.project / ".claude")
                    self.command(self.project / ".claude" / "commands")
                with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(web)}):
                    self.assertTrue(self.denied(web))

    def test_a_repository_root_another_user_owns(self):
        (self.project / ".git").mkdir()
        self.options(max_tier="sonnet")
        self.held()
        self.put("context: fork\nmodel: opus\n", name="deploy")
        web = self.project / "apps" / "web"
        web.mkdir(parents=True)
        self.put("context: fork\nmodel: opus\n", self.project.parent / ".claude" / "skills", name="above")
        with mock.patch.object(skills.cfg, "_mine", lambda path: False), \
                mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(web)}):
            self.assertTrue(self.denied(web))
            self.assertFalse(self.denied(web, "above"))  # above the repository root, which Claude Code doesn't load

    def worktree(self) -> Path:
        main = self.project
        (main / ".git" / "worktrees" / "w1").mkdir(parents=True)
        (main / ".git" / "worktrees" / "w1" / "commondir").write_bytes(b"../..\n")
        tree = main / ".claude" / "worktrees" / "w1"
        tree.mkdir(parents=True)
        (tree / ".git").write_bytes(b"gitdir: " + str(main / ".git" / "worktrees" / "w1").encode("utf-8") + b"\n")
        return tree

    def test_a_linked_worktree_with_no_folder_of_its_own_reads_its_main_checkouts(self):
        self.options(max_tier="sonnet")
        self.held()
        tree = self.worktree()
        self.put("context: fork\nmodel: opus\n", name="deploy")
        self.command(self.project / ".claude" / "commands", "ship")
        self.assertEqual(skills.cfg.main_checkout(tree), self.project)
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.assertTrue(self.denied(tree))
            self.assertTrue(self.denied(tree, "ship"))
            (tree / ".claude" / "skills").mkdir(parents=True)  # only the worktree's own skills load
            self.assertFalse(self.denied(tree))
            self.assertTrue(self.denied(tree, "ship"))
            (tree / ".claude" / "commands").mkdir()
            self.assertFalse(self.denied(tree, "ship"))

    def test_a_git_file_that_is_no_linked_worktree_names_no_main_checkout(self):
        folder = self.project / "sub"
        folder.mkdir()
        bare = self.project / "bare.git"
        (bare / "worktrees" / "w2").mkdir(parents=True)
        (bare / "worktrees" / "w2" / "commondir").write_bytes(b"../..\n")
        real = str(bare / "worktrees" / "w2").encode("utf-8")
        for text in (b"", b"gitdir: nowhere\n", b"gitdir: ../.git/modules/sub\n", b"pointer" + real, b"gitdir: " + real + b"\0"):
            with self.subTest(text=text):
                (folder / ".git").write_bytes(text)
                self.assertIsNone(skills.cfg.main_checkout(folder))
        self.assertIsNone(skills.cfg.main_checkout(self.project))
        (folder / ".git").write_bytes(b"gitdir: " + real)
        self.assertEqual(skills.cfg.main_checkout(folder), bare)  # a common directory not named .git is read itself
        for line in (b"", b"../../x\0y/.git\n"):
            with self.subTest(line=line):
                (bare / "worktrees" / "w2" / "commondir").write_bytes(line)
                self.assertIsNone(skills.cfg.main_checkout(folder))
        (bare / "worktrees" / "w2" / "commondir").write_bytes(b"../../../.git\n")
        (self.project / ".git").mkdir()
        (folder / ".git").write_bytes(b"pointer" + real)
        self.assertIsNone(skills.cfg.main_checkout(folder))
        (folder / ".git").write_bytes(b"gitdir: " + real)
        self.assertEqual(skills.cfg.main_checkout(folder), self.project)
        if hasattr(os, "mkfifo"):
            (bare / "worktrees" / "w2" / "commondir").unlink()
            os.mkfifo(bare / "worktrees" / "w2" / "commondir")
            self.assertIsNone(skills.cfg.main_checkout(folder))  # a FIFO can't hang the hook

    def test_with_no_project_folder_given_no_exact_folder_settles_the_lookup(self):
        (self.project / ".git").mkdir()
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n", self.project / "apps" / "api" / ".claude" / "skills", name="deploy")
        web = self.project / "apps" / "web"
        self.put("", web / ".claude" / "skills", name="deploy")
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(skills.cfg.launch_folders(), [])
            self.assertTrue(self.denied(web))

    def test_a_folder_a_cd_moved_the_session_to_is_read(self):
        (self.project / ".git").mkdir()
        self.options(max_tier="sonnet")
        web = self.project / "apps" / "web"
        self.put("context: fork\nmodel: opus\n", web / ".claude" / "skills", name="deploy")
        self.assertTrue(self.denied(web))  # CLAUDE_PROJECT_DIR stays at the start folder, the hook's cwd moves

    def test_a_launch_folder_below_the_repository_root_loads_the_roots_skills(self):
        (self.project / ".git").mkdir()
        web = self.project / "apps" / "web"
        web.mkdir(parents=True)
        self.put("effort: high\n", name="eff")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(web)}):
            self.assertEqual(self.walks("eff", cwd=web), (0, "high"))

    def test_with_no_project_variable_no_folder_counts_as_loaded_at_start(self):
        (self.project / ".git").mkdir()
        self.put("effort: high\n", name="eff")
        for value in (None, ""):
            with self.subTest(value=value), mock.patch.dict(os.environ):
                os.environ.pop("CLAUDE_PROJECT_DIR", None)
                if value is not None:
                    os.environ["CLAUDE_PROJECT_DIR"] = value
                self.assertEqual(self.walks("eff"), (1, "high"))

    def test_a_skill_folder_of_the_name_in_a_home_or_added_folder_settles_the_lookup_and_an_unprobed_managed_one_doesnt(self):
        (self.project / ".git").mkdir()
        extra, managed = Path(self.tmp.name) / "extra", Path(self.tmp.name) / "managed"
        self.put("effort: high\n", self.home / "skills", name="homeskill")
        self.put("effort: high\n", extra / ".claude" / "skills", name="addedskill")
        self.put("effort: high\n", managed / ".claude" / "skills", name="mgskill")
        with mock.patch.dict(os.environ, {"CLAUDE_PID": "499994242"}), \
                mock.patch.object(skills.launch, "argv", lambda pid: ["claude", "--add-dir", str(extra)]), \
                mock.patch.object(settings, "MANAGED_SETTINGS", (str(managed / "managed-settings.json"),)):
            for name, walks in (("homeskill", 0), ("addedskill", 0), ("mgskill", 1)):
                with self.subTest(name=name):
                    self.assertEqual(self.walks(name), (walks, "high"))

    def test_a_launch_in_the_home_folder_settles_nothing_from_it(self):
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(Path.home())}):
            self.assertEqual(skills.cfg.launch_folders(), [])



class EnvironmentAfterASkillTest(unittest.TestCase):
    def test_the_environment_is_what_it_was_before_a_skill_test_ran(self):
        class Probe(SkillCase):
            def test_it(self):
                pass

        before = dict(os.environ)
        result = unittest.TestResult()
        Probe("test_it").run(result)
        self.assertTrue(result.wasSuccessful())
        self.assertEqual(sorted(os.environ), sorted(before))
        self.assertTrue(dict(os.environ) == before, "a value changed")
