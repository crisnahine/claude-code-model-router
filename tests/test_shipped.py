"""What ships is consistent with itself: the agents, the skill, the manifest, the hooks file and what the mod's files may do. tests/mod/shipped.test.ts
checks the same files against what the router does. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import json
import re
import textwrap
import unittest

from support import PLUGIN, ROOT, frontmatter

MARKET = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
HOOKS = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
SCRIPTS = PLUGIN / "scripts"
VIEW = sorted((PLUGIN / "hooks" / "view").glob("*.ts"))
MOD = [PLUGIN / "hooks" / "router.ts", *sorted((PLUGIN / "hooks" / "mod").glob("*.ts")), *VIEW]
CORE = sorted((PLUGIN / "hooks" / "core").glob("*.ts"))
CLASSIC = sorted((PLUGIN / "classic").glob("*.ts"))


def body(agent: str) -> str:
    return (PLUGIN / "agents" / f"{agent}.md").read_text(encoding="utf-8").split("---", 2)[2]


class Shipped(unittest.TestCase):
    def test_each_agent_file_is_named_for_its_agent(self):
        for path in (PLUGIN / "agents").glob("*.md"):
            self.assertEqual(frontmatter(path).get("name"), path.stem)

    def test_the_costly_role_agents_say_when_not_to_use_them(self):
        # Claude delegates from descriptions, so these limits keep the costliest agents for the work they're for.
        # With no note on the request, this is all Claude reads before handing it a task that writes a file.
        for name, limit in (("architect", "Writes nothing, so not for a task that must make a file."),
                            ("reviewer", "A small, tested change doesn't need one.")):
            self.assertIn(limit, frontmatter(PLUGIN / "agents" / f"{name}.md")["description"], name)

    def test_the_reviewer_is_briefed_with_the_diff_file_it_needs(self):
        # It has Read, Grep and Glob only, so it can't run git, and its body stops when no diff file was given.
        reviewer = PLUGIN / "agents" / "reviewer.md"
        self.assertIn("diff file named in your brief", reviewer.read_text(encoding="utf-8"))
        self.assertIn("a diff file in the project that the brief names", frontmatter(reviewer)["description"])
        self.assertIn("a diff file the brief names, such as one `git diff HEAD > review.diff` wrote",
                      (PLUGIN / "skills" / "route" / "SKILL.md").read_text(encoding="utf-8"))

    def test_no_role_agent_sets_a_compact_window(self):
        # Measured on Claude Code 2.1.357: the smallest window, 100,000, compacts at 67,000 tokens, where a large prompt can thrash.
        self.assertEqual([path.name for path in (PLUGIN / "agents").glob("*.md") if "autoCompactWindow" in frontmatter(path)], [])

    def test_frontmatter_plain_scalars_are_valid_yaml(self):
        # Claude Code's loader tolerates others, but GitHub and other strict YAML readers reject the whole block.
        for path in sorted(PLUGIN.rglob("*.md")):
            block = re.match(r"^---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
            for line in block[1].splitlines() if block else []:
                value = line.split(": ", 1)[1]
                closed = re.fullmatch(r"""'(?:[^']|'')*'|"(?:[^"\\]|\\.)*"|\{.*\}|\[.*\]""", value)
                self.assertTrue(closed or value[0].isalnum() and not re.search(r": | #|:$", value), f"{path}: {line}")

    def test_each_role_agent_has_the_tools_its_text_speaks_of_and_none_starts_agents(self):
        # Claude picks an agent from its description; a task whose deliverable is a file must not go to one that writes none.
        files = {path.stem: frontmatter(path) for path in (PLUGIN / "agents").glob("*.md")}
        self.assertEqual({name: (front.get("tools"), front.get("disallowedTools")) for name, front in files.items()},
                         {"scout": ("Read, Grep, Glob", None), "reviewer": ("Read, Grep, Glob", None), "architect": ("Read, Grep, Glob, WebFetch", None),
                          "verifier": ("Read, Grep, Glob, Bash, PowerShell", None), "implementer": (None, "Agent")})
        for name, words in (("scout", "Writes nothing"), ("reviewer", "Writes nothing"), ("architect", "Writes nothing"), ("verifier", "Doesn't fix code")):
            self.assertIn(words, files[name]["description"], name)

    def test_the_verifier_reports_a_check_that_never_ran_as_not_run(self):
        for words in ("`NOT RUN`", "failed to start", "only parsed or compiled", "never as a pass"):
            self.assertIn(words, body("verifier"))

    def test_the_implementer_finishes_the_plan_and_reports_each_check_it_ran(self):
        for words in ("Finish the planned change. Stop early only when the plan is wrong or needs the user's decision",
                      "- When you change code that can be run or type-checked, run a real check that exercises the change before "
                      "reporting it done: the project's tests or type checker, or the changed command itself. A build or a syntax "
                      "check alone, or a check command that failed to start, does not count. ",
                      "2. Checks you ran, each with its command and result, and any you could not run, with why."):
            self.assertIn(words, body("implementer"))

    def test_who_runs_a_check_installs_no_package_unless_told_to(self):
        # A subagent can't ask, and an install fetches packages and runs their scripts as the person.
        rule = r"nstall (?:missing dependencies|packages) only where (?:the|your) brief or the project's instructions say to\."
        for path in ("agents/implementer.md", "agents/verifier.md", "hooks/core/notes.ts"):
            text = (PLUGIN / path).read_text(encoding="utf-8")
            self.assertRegex(text, rule, path)
            self.assertIn("with the command that installs what is missing", text, path)
        for path in (*(PLUGIN / "agents").glob("*.md"), PLUGIN / "skills/route/SKILL.md"):
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"npm (?:ci|install)|pip install|install them", path)

    def test_each_agent_and_the_route_skill_say_the_sentence_on_clear_instructions(self):
        principle = "For AI models, clear instructions are the exact key to unlocking their potential"
        for name in ("scout", "verifier", "implementer", "reviewer"):
            self.assertIn(principle + ". Where your brief leaves a choice open and no rule below says to stop, pick the likeliest reading and name it in your report.",
                          body(name), name)
        self.assertIn(principle + ", so you produce plans", body("architect"))
        self.assertIn(principle + ", and the agent starts without your context", (PLUGIN / "skills" / "route" / "SKILL.md").read_text(encoding="utf-8"))

    def test_the_refresh_brief_carries_todays_date(self):
        # Haiku 5.5 grounds its answers in recent search results when it is given the date with a search tool.
        refresh = (ROOT / ".claude" / "skills" / "refresh" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("starting the brief with today's date: !`date +%F`", refresh)
        self.assertIn("\n  - Bash(date +%F)\n", refresh)  # the `!` line runs under the skill's own allowed-tools

    def test_the_architect_hands_back_a_file_it_was_asked_to_write(self):
        # Misrouted to it, a write-the-file task still ends with the content the caller can write.
        self.assertIn("asks you to write a file", body("architect"))
        self.assertIn("for the caller to write", body("architect"))

    def test_the_route_skill_says_what_it_answers_in_its_description(self):
        for phrase in ("which model", "split", "redo"):
            self.assertIn(phrase, frontmatter(PLUGIN / "skills" / "route" / "SKILL.md")["description"])

    def test_manifest_and_marketplace(self):
        self.assertEqual((MARKET["name"], MANIFEST["name"], MARKET["plugins"][0]["name"]), ("claude-code-model-router", "model-router", "model-router"))
        self.assertIn("Model Router, a plugin for Claude Code", MARKET["description"])
        # An install copies this folder and succeeds with nothing in it that loads.
        self.assertTrue((ROOT / MARKET["plugins"][0]["source"]).samefile(PLUGIN))

    def test_the_directory_gets_the_shipped_icon(self):
        # Anthropic's directory reads the icon from this field alone (manifest-reference.md).
        icon = MANIFEST.get("icon", "")
        self.assertTrue(icon.startswith("./"), icon)
        self.assertEqual((PLUGIN / icon).read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_the_installed_plugin_carries_the_license(self):
        # An install copies only the plugin folder, and the license asks for its notice in every copy.
        copy = PLUGIN / "LICENSE"
        self.assertFalse(copy.is_symlink())
        self.assertEqual(copy.read_bytes(), (ROOT / "LICENSE").read_bytes())

    def test_an_options_text_leaves_its_choices_in_sight(self):
        # /config draws the text over the choices, and a terminal of 40 by 24 has 16 rows for both.
        for name, option in MANIFEST["userConfig"].items():
            rows = len(textwrap.wrap(f"{option['description']} · model-router", 36)) + len(option.get("options", "on"))
            self.assertLessEqual(rows, 16, name)

    def test_the_plugin_has_one_short_description(self):
        # /plugin shows the marketplace entry's description over plugin.json's, so the entry sets none.
        description = MANIFEST["description"]
        self.assertNotIn("description", MARKET["plugins"][0])
        self.assertLessEqual(description.count(". ") + 1, 2, description)
        self.assertLessEqual(len(description.split()), 50, description)

    def test_each_page_that_names_the_enabled_plugins_way_off_gives_its_way_back(self):
        # `disableAllHooks` false leaves a plugin that `enabledPlugins` turned off still off.
        back = """'{"enabledPlugins": {"model-router@claude-code-model-router": true}}'"""
        for page in ("docs/GUIDE.md", "docs/SECURITY.md"):
            text = (ROOT / page).read_text(encoding="utf-8")
            self.assertEqual(("`enabledPlugins` entry" in text, back in text), (True, True), page)

    def test_the_one_skill_describes_itself_and_runs_no_shell(self):
        skills = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
        self.assertEqual([path.parent.name for path in skills], ["route"])
        for path in skills:
            # Only the person starts it, so its description is for the / menu and not in Claude's context.
            self.assertEqual(frontmatter(path)["disable-model-invocation"], "true", path)
            self.assertRegex(frontmatter(path)["description"], r"^[A-Z][a-z]+s\b", path)
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?m)^!`|^```!|allowed-tools", path)

    def test_the_hooks_file_loads_the_mod_and_starts_each_event_the_settings_hooks_know(self):
        self.assertEqual(HOOKS["modules"], ["./router.ts"])
        started = []
        for groups in HOOKS["hooks"].values():
            for group in groups:
                for hook in group["hooks"]:
                    # The one before each tool call looks at the limits first, with nothing but the shell (test_guard.py runs it).
                    first = 2 if hook["args"][-1] == "step" else 0
                    self.assertEqual((hook["command"], hook["args"][first], len(hook["args"])), ("sh", "${CLAUDE_PLUGIN_ROOT}/scripts/hook.sh", first + 2))
                    self.assertEqual(10, hook["timeout"])
                    started.append(hook["args"][-1])
        events = (PLUGIN / "classic" / "events.ts").read_text(encoding="utf-8")
        table = re.search(r"const EVENTS: .*?= \{\n(.*?)\n\}", events, re.S).group(1)
        known = dict(re.findall(r"(\w+): \[\w+, '(\w+)'\]", table))
        self.assertEqual(sorted(started), sorted(known))
        # Each event comes from the hook whose name the answer carries.
        for name, groups in HOOKS["hooks"].items():
            self.assertEqual({known[h["args"][-1]] for g in groups for h in g["hooks"]}, {name})

    def test_the_settings_hooks_tell_the_persons_own_repository_by_their_user_id(self):
        """classic.test.ts checks what comes of it. A repository of another user can't be made there without root."""
        self.assertIn("uid: process.getuid?.() ?? null", (PLUGIN / "classic" / "main.ts").read_text(encoding="utf-8"))

    def test_the_agent_hooks_match_the_agent_tool(self):
        matchers = {h["args"][-1]: g.get("matcher") for groups in HOOKS["hooks"].values() for g in groups for h in g["hooks"]}
        self.assertEqual({name: matcher for name, matcher in matchers.items() if matcher},
                         {"opened": "startup|resume|clear|fork", "compacted": "compact", "agent": "Agent", "answered": "Agent", "failed": "Agent", "skill": "Skill", "workflow": "Workflow|Skill", "stages": "Workflow", "message": "SendMessage"})

    def test_the_docs_name_each_tool_that_a_hook_matches(self):
        row = next(line for line in (ROOT / "docs/CLAUDE_CODE_DOCS.md").read_text(encoding="utf-8").splitlines() if line.startswith("| A matcher is"))
        tools = {name for event, groups in HOOKS["hooks"].items() if "ToolUse" in event for g in groups for name in g.get("matcher", "").split("|") if name}
        self.assertEqual(set(re.findall(r"`([A-Z]\w+)`", row)) - {"SessionStart"}, tools)

    def test_the_shell_scripts_are_plain_sh_files_with_unix_line_ends(self):
        # Windows' sh reads a carriage return as part of the command.
        self.assertEqual(sorted(p.name for p in SCRIPTS.iterdir() if p.name != ".DS_Store"), ["guard.sh", "hook.sh", "router.mjs"])
        for name in ("guard.sh", "hook.sh"):
            text = (SCRIPTS / name).read_bytes()
            self.assertTrue(text.startswith(b"#!/bin/sh\n"), name)
            self.assertNotIn(b"\r", text, name)

    def test_nothing_shipped_opens_a_connection(self):
        for path in [*MOD, *CORE, *CLASSIC, SCRIPTS / "router.mjs"]:
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"""\b(?:curl|wget|ssh)\b|["'](?:\S*/)?nc["']""", path)
            self.assertNotRegex(text, r"\$\.http\b|\bfetch\(|\bWebSocket\b|[\"'](?:node:)?(?:https?|http2|net|tls|dgram|dns)(?:/promises)?[\"']", path)
        for name in ("guard.sh", "hook.sh"):
            self.assertNotRegex((SCRIPTS / name).read_text(encoding="utf-8"), r"\b(?:curl|wget|nc|ssh)\b", name)
        self.assertEqual(MANIFEST.get("network"), {"hosts": []})

    def test_no_call_is_approved_and_the_core_reads_nothing_itself(self):
        for path in [*MOD, *CORE, *CLASSIC, SCRIPTS / "router.mjs", SCRIPTS / "guard.sh"]:
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"permissionDecision\W+allow|['\"]allow['\"]", path)
        for path in CORE:
            text = path.read_text(encoding="utf-8")
            self.assertEqual([name for name in re.findall(r" from '([^']+)'", text) if not name.startswith("./")], [], path)
            self.assertNotRegex(text, r"\$\.|\bprocess\.|\bDate\.now\(", path)

    def test_the_files_that_draw_start_nothing_and_say_nothing_to_the_model(self):
        self.assertGreater(len(VIEW), 0)
        for path in VIEW:
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"\$\.(?:process|prompt|agent\.spawn)\b", path.name)

    def test_each_page_that_tells_a_round_names_the_models_and_the_month_and_no_version_of_the_plugin(self):
        """The page of the round, which each links, names the build that ran. That a later version may stand on its result only while it does what that build did
        is held by tools/won.py (tests/test_won.py), and not by a number on these pages."""
        rounds = json.loads((ROOT / "bench/headline.json").read_text(encoding="utf-8"))["hand"]
        facts = set()
        for told in (rounds["round"], rounds["fable"]):
            ran = re.search(r"^- \*\*What was measured:\*\* .*?`[0-9a-f]{7,40}`.*? \d+ ([A-Z][a-z]+ 20\d\d)\. ", (ROOT / told["page"]).read_text(encoding="utf-8"), re.M)
            self.assertIsNotNone(ran, told["page"])
            facts |= {told["page"].removeprefix("docs/"), ran[1], *(told[key] for key in ("opus", "sonnet", "model") if key in told)}
        own = rf'alt="version {MANIFEST["version"]}"|"softwareVersion": "{MANIFEST["version"]}"|Version {MANIFEST["version"]}, released '  # the badge, the site's facts and its footer
        for name in ("README.md", "plugins/model-router/README.md", "docs/FAQ.md", "site/index.html", "site/llms.txt"):
            page = (ROOT / name).read_text(encoding="utf-8")
            with self.subTest(name):
                self.assertEqual([fact for fact in sorted(facts) if fact not in page], [])
                shown = re.sub(rf'<!--.*?-->|\]\([^)]*\)|^\[[^\]]+\]: .*$|\b(?:href|src|srcset)="[^"]*"|https?://[^\s"]+|{own}', " ", page, flags=re.M | re.S)
                self.assertEqual(re.findall(r"(?<![\d.])0\.\d+\.\d+", shown), [])
        first = re.search(r"\]\((BENCHMARK_[\w.-]+\.md)", (ROOT / "docs/BENCHMARKS.md").read_text(encoding="utf-8"))[1]
        self.assertEqual(f"docs/{first}", rounds["round"]["page"])

    def test_the_bug_form_names_this_version(self):
        form = (ROOT / ".github/ISSUE_TEMPLATE/bug.yml").read_text(encoding="utf-8")
        self.assertIn(f"placeholder: {MANIFEST['version']}\n", form)


if __name__ == "__main__":
    unittest.main()
