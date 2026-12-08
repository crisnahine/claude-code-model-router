"""A skill with `context: fork` starts a subagent on its own `model`, or its agent's, which no Agent call carries."""
from __future__ import annotations

import json
import os
from pathlib import Path

from support import PLUGIN, Sandbox, run_hook
from modelrouter import hooks


def skill(front: str) -> bytes:
    return f"---\nname: forky\ndescription: does a job\n{front}---\nDo the task.\n".encode("utf-8")


class ForkedSkills(Sandbox):
    def setUp(self):
        super().setUp()
        self.session_on("claude-sonnet-5-5")

    def put(self, front: str | bytes, folder: Path | None = None, name: str = "forky") -> Path:
        path = (folder or self.project / ".claude" / "skills") / name / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(front if isinstance(front, bytes) else skill(front))
        return path

    def asked(self, name: str = "forky") -> str:
        """The refusal's text for a Skill call, '' when it goes ahead."""
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill",
                               "tool_input": {"skill": name}})
        spec = (out or {}).get("hookSpecificOutput") or {}
        return spec.get("permissionDecisionReason", "") if spec.get("permissionDecision") == "deny" else ""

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
