"""A skill with `context: fork` starts a subagent on its own `model`, or its agent's, which no Agent call carries."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from unittest import mock

from support import PLUGIN, SLOWDOWN, Sandbox, run_hook
from modelrouter import hooks, skills
from modelrouter import mod as modpath


def skill(front: str) -> bytes:
    return f"---\nname: forky\ndescription: does a job\n{front}---\nDo the task.\n".encode("utf-8")


class SkillCase(Sandbox):
    def setUp(self):
        super().setUp()
        self.session_on("claude-sonnet-5-5")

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

    def save(self, **options: str) -> None:
        """Options the user saved in /config, which a project's unreadable settings file can't replace."""
        configs = {"model-router@market": {"options": options}}
        (self.home / "settings.json").write_bytes(json.dumps({"pluginConfigs": configs}).encode("utf-8"))
        self.options(**options)

    def settings_file(self, value: dict | bytes, name: str = "settings.json") -> Path:
        path = self.project / ".claude" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode("utf-8"))
        return path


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

    def test_a_user_skill_is_held_to_the_cap_too(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: opus\n", self.home / "skills")
        self.assertIn("opus", self.asked())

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
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        self.put("context: fork\nmodel: opus\n", root / "skills")
        (self.home / "plugins").mkdir(exist_ok=True)
        (self.home / "plugins" / "installed_plugins.json").write_bytes(
            json.dumps({"version": 2, "plugins": {"acme@market": [{"installPath": str(root)}]}}).encode("utf-8"))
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
                    self.save(**limit)
                    self.put("context: fork\nmodel: sonnet\n")
                    path = self.settings_file(b"{not json", name)
                    self.assertEqual(self.verdict(), "deny")
                    self.assertIn(name, self.asked())
                    self.assertIn("not valid JSON", self.asked())
                    path.unlink()
                    self.assertEqual(self.verdict(), "")

    def test_a_skill_that_is_no_fork_or_a_setup_with_no_limit_or_the_mods_layers_runs(self):
        self.save(max_tier="sonnet")
        self.settings_file(b"{not json")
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

    def test_a_name_the_reader_cannot_tell_could_be_the_skill_so_it_is_refused_under_a_limit(self):
        self.put(b"---\nname: >-\n  forky\ndescription: x\n---\nbody\n", name="odd")
        self.assertEqual(self.verdict(), "deny")
        self.assertIn("can't be read", self.asked())

    def test_a_search_that_stops_short_refuses_under_a_limit_and_runs_with_none(self):
        for i in range(10):
            (self.project / f"dir{i}" / "sub").mkdir(parents=True)
        with mock.patch.object(skills, "SCAN_DIRS", 3):
            self.assertEqual(self.verdict("simplify"), "deny")
            self.assertIn("simplify", self.asked("simplify"))
            os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER")
            self.assertEqual(self.verdict("simplify"), "")

    def test_a_skill_of_a_dependency_or_version_control_folder_is_not_searched(self):
        self.put("context: fork\nmodel: opus\n", self.project / "node_modules" / "pkg" / ".claude" / "skills")
        self.assertEqual(self.verdict(), "")

    def test_a_normal_project_is_searched_in_a_fraction_of_a_second(self):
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


class ATypedSkillIsHeldToTheUsersLimits(SkillCase):
    """A typed /name runs a skill with no tool call, so the Skill hook never sees it; the hook on the expansion of a typed
    command (UserPromptExpansion, which Claude Code 2.1.337 and later fire with the command's name) blocks a fork skill that
    would run outside max_tier or min_tier. Typing a skill is the user's choice, so with no limit set nothing is blocked."""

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
        self.save(max_tier="sonnet", min_tier="sonnet")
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
        self.settings_file(b"{not json")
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
        self.save(max_tier="sonnet")
        self.put("context: fork\nmodel: >-\n  opus\n")
        self.assertIn("can't be read", self.typed("forky").get("reason", ""))
        self.put("context: fork\nmodel: sonnet\n")
        self.assertEqual(self.typed("forky"), {})
        self.settings_file(b"{not json")
        self.assertIn("settings.json", self.typed("forky").get("reason", ""))

    def test_a_fork_skill_inside_the_limits_a_plain_skill_and_a_command_that_is_no_skill_pass(self):
        self.options(max_tier="sonnet")
        self.put("context: fork\nmodel: sonnet\n")
        self.put("model: opus\n", name="plain")
        for name in ("forky", "plain", "not-a-skill", "", " ", "forky/", "FORKY"):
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
        root = self.home / "plugins" / "cache" / "market" / "acme" / "1.0"
        self.put("context: fork\nmodel: opus\n", root / "skills", name="pfork")
        (self.home / "plugins").mkdir(exist_ok=True)
        (self.home / "plugins" / "installed_plugins.json").write_bytes(
            json.dumps({"version": 2, "plugins": {"acme@market": [{"installPath": str(root)}]}}).encode("utf-8"))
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
