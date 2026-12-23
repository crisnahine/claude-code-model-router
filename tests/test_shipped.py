"""What ships is consistent with itself: the agents, the skill, the manifest, the hooks file and what the mod's files may do. tests/mod/shipped.test.ts
checks the same files against what the router does. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import json
import re
import unittest

from support import PLUGIN, ROOT, frontmatter

MANIFEST = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
HOOKS = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
SCRIPTS = PLUGIN / "scripts"
VIEW = sorted((PLUGIN / "hooks" / "view").glob("*.ts"))
MOD = [PLUGIN / "hooks" / "router.ts", *sorted((PLUGIN / "hooks" / "mod").glob("*.ts")), *VIEW]
CORE = sorted((PLUGIN / "hooks" / "core").glob("*.ts"))
CLASSIC = sorted((PLUGIN / "hooks" / "classic").glob("*.ts"))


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
        self.assertNotIn("Bash", frontmatter(reviewer)["tools"])
        self.assertIn("a diff file in the project that the brief names", frontmatter(reviewer)["description"])
        self.assertIn("a diff file the brief names, such as one `git diff > review.diff` wrote",
                      (PLUGIN / "skills" / "route" / "SKILL.md").read_text(encoding="utf-8"))

    def test_no_role_agent_sets_a_compact_window(self):
        # Claude Code 2.1.334 binary, observed too: a 100,000 window compacts near 67,000 tokens and a large prompt can thrash.
        self.assertEqual([path.name for path in (PLUGIN / "agents").glob("*.md") if "autoCompactWindow" in frontmatter(path)], [])

    @staticmethod
    def plain_scalar_problems(block: str) -> list[str]:
        indicators = tuple("-?:,[]{}#&*!|>'\"%@`")
        bad, under_empty = [], False
        for line in block.splitlines():
            item = re.match(r"^\s+- (.*)$", line)
            field = re.match(r"^[A-Za-z_][\w-]*:(?: (.*))?$", line)
            nested = re.match(r"^\s+[A-Za-z_][\w-]*:(?: (.*))?$", line) if under_empty else None
            if field:
                under_empty = not (field.group(1) or "").strip()
            elif line.strip() and not line[0].isspace():
                under_empty = False
            if nested:
                value = (nested.group(1) or "").strip()
            else:
                value = (item.group(1) if item else (field.group(1) or "") if field else line).strip()
            if not value or value[0] in "\"'" and value[-1] == value[0] and len(value) > 1:
                continue
            if value[0] in "[{" and value[-1] == {"[": "]", "{": "}"}[value[0]] and (value[0] == "{" or ": " not in value):
                continue
            if re.fullmatch(r"[|>][-+]?", value):
                continue
            if ": " in value or " #" in value or value.endswith(":") or value.startswith(indicators):
                bad.append(line)
        return bad

    def test_frontmatter_plain_scalars_are_valid_yaml(self):
        # Claude Code's loader tolerates these, but GitHub and other strict YAML readers reject the whole block.
        bad = []
        for path in sorted(PLUGIN.rglob("*.md")):
            match = re.match(r"^---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
            bad += [f"{path.relative_to(PLUGIN)}: {line}" for line in self.plain_scalar_problems(match.group(1) if match else "")]
        self.assertEqual(bad, [])

    def test_a_bad_plain_scalar_is_still_caught_and_a_nested_key_is_not(self):
        self.assertEqual(self.plain_scalar_problems("env:\n  EVAL_ANY: strict"), [])
        self.assertEqual(self.plain_scalar_problems("env:\n  note: a: b"), ["  note: a: b"])
        self.assertEqual(self.plain_scalar_problems("env: x\n  note: a: b"), ["  note: a: b"])
        self.assertEqual(self.plain_scalar_problems("description: a: b"), ["description: a: b"])

    def test_read_only_role_agents_say_they_write_nothing(self):
        # Claude picks an agent from its description; a task whose deliverable is a file must not go here.
        for path in sorted((PLUGIN / "agents").glob("*.md")):
            front = frontmatter(path)
            if front.get("tools") and not re.search(r"\b(?:Edit|Write|NotebookEdit)\b", front["tools"]):
                self.assertRegex(front["description"], r"(?i)writes nothing|can't write files|doesn't fix code", path.name)
            if re.search(r"(?i)writes nothing", front["description"]):
                # An agent with Bash can still change files through it (sub-agents docs).
                self.assertNotRegex(front.get("tools") or "Bash", r"\bBash\b", path.name)

    def test_the_verifier_reports_a_check_that_never_ran_as_not_run(self):
        body = (PLUGIN / "agents" / "verifier.md").read_text(encoding="utf-8").split("---", 2)[2]
        self.assertIn("`NOT RUN`", body)
        self.assertIn("failed to start", body)
        self.assertIn("only parsed or compiled", body)
        self.assertIn("never as a pass", body)

    def test_the_implementer_finishes_the_plan_and_stops_early_only_for_a_wrong_plan(self):
        body = (PLUGIN / "agents" / "implementer.md").read_text(encoding="utf-8").split("---", 2)[2]
        self.assertIn("Finish the planned change. Stop early only when the plan is wrong or needs the user's decision", body)

    def test_the_implementer_reports_each_check_it_ran_and_what_counts_as_one(self):
        body = (PLUGIN / "agents" / "implementer.md").read_text(encoding="utf-8").split("---", 2)[2]
        self.assertIn("- When you change code that can be run, built, or type-checked, run a real check that exercises the change "
                      "before reporting it done: the project's tests, type-checker, or build, or the changed command itself. A "
                      "syntax-only check, or a check command that failed to start, does not count. Only if no real check can run "
                      "here, say which one you did not run and why instead of reporting the change as done.", body)
        self.assertIn("2. Checks you ran, each with its command and result, and any you could not run, with why.", body)
        self.assertNotIn("Run the relevant tests yourself", body)

    def test_each_agent_and_the_route_skill_say_the_sentence_on_clear_instructions(self):
        principle = "For AI models, clear instructions are the exact key to unlocking their potential."
        for name in ("scout", "verifier", "implementer", "reviewer"):
            with self.subTest(agent=name):
                text = (PLUGIN / "agents" / f"{name}.md").read_text(encoding="utf-8")
                self.assertIn(principle + " Where your brief leaves a choice open", text)
                self.assertNotIn("Clear instructions unlock", text)
        architect = (PLUGIN / "agents" / "architect.md").read_text(encoding="utf-8")
        self.assertIn("You are the architect. For AI models, clear instructions are the exact key to unlocking their potential, "
                      "so you produce plans", architect)
        self.assertNotIn("Clear instructions unlock", architect)
        route = (PLUGIN / "skills" / "route" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("- For AI models, clear instructions are the exact key to unlocking their potential, and the agent starts "
                      "without your context", route)
        self.assertNotIn("Clear instructions unlock", route)

    def test_the_four_brief_agents_name_the_likeliest_reading_where_the_brief_is_open(self):
        for name in ("scout", "verifier", "implementer", "reviewer"):
            with self.subTest(agent=name):
                text = (PLUGIN / "agents" / f"{name}.md").read_text(encoding="utf-8")
                self.assertIn("Where your brief leaves a choice open and no rule below says to stop, "
                              "pick the likeliest reading and name it in your report.", text)

    def test_the_refresh_brief_carries_todays_date(self):
        # Haiku 5.5 grounds its answers in recent search results when it is given the date with a search tool.
        refresh = (ROOT / ".claude" / "skills" / "refresh" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("starting the brief with today's date: !`date +%F`", refresh)
        self.assertIn("\n  - Bash(date +%F)\n", refresh)  # the `!` line runs under the skill's own allowed-tools
        self.assertIn("Tell it to use that date as today", refresh)
        self.assertIn("the built-in `general-purpose` agent", refresh)

    def test_the_architect_hands_back_a_file_it_was_asked_to_write(self):
        # Misrouted to it, a write-the-file task still ends with the content the caller can write.
        body = (PLUGIN / "agents" / "architect.md").read_text(encoding="utf-8").split("---", 2)[2]
        self.assertIn("asks you to write a file", body)
        self.assertIn("for the caller to write", body)

    def test_the_route_skill_says_when_to_use_it_in_its_description_alone(self):
        front = frontmatter(PLUGIN / "skills" / "route" / "SKILL.md")
        self.assertNotIn("when_to_use", front)  # it repeated the description, in context in every session
        for phrase in ("which model", "why an agent ran", "split", "routed right"):
            self.assertIn(phrase, front["description"])

    def test_manifest_and_marketplace(self):
        manifest = MANIFEST
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "model-router")
        self.assertFalse(manifest["name"].startswith("claude-"), "reserved for Anthropic's own plugins")
        self.assertEqual(market["name"], "claude-code-model-router")
        self.assertEqual(market["plugins"][0]["name"], manifest["name"])
        self.assertTrue((ROOT / market["plugins"][0]["source"]).is_dir())
        self.assertEqual(manifest["userConfig"]["routing_mode"]["default"], "auto")
        # Claude Code before v2.1.271 can't load a plugin whose userConfig declares options.
        if any("options" in option for option in manifest["userConfig"].values()):
            floor = re.fullmatch(r">=(\d+)\.(\d+)\.(\d+)", manifest["engines"]["claude-code"])
            self.assertGreaterEqual(tuple(map(int, floor.groups())), (2, 1, 271))

    def test_the_installed_plugin_carries_the_license(self):
        # An install copies only the plugin folder, and the license asks for its notice in every copy.
        copy = PLUGIN / "LICENSE"
        self.assertFalse(copy.is_symlink())
        self.assertEqual(copy.read_bytes(), (ROOT / "LICENSE").read_bytes())

    def test_the_marketplace_names_the_product_model_router(self):
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertIn("Model Router, a plugin for Claude Code", market["description"])
        self.assertNotIn("Claude Code Model Router", market["description"])

    def test_the_plugin_has_one_short_description(self):
        # /plugin shows the marketplace entry's description over plugin.json's, so the entry sets none.
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        description = MANIFEST["description"]
        self.assertNotIn("description", market["plugins"][0])
        self.assertLessEqual(description.count(". ") + 1, 2, description)
        self.assertLessEqual(len(description.split()), 50, description)

    def test_each_page_that_names_the_enabled_plugins_way_off_gives_its_way_back(self):
        # `disableAllHooks` false leaves a plugin that `enabledPlugins` turned off still off.
        back = """'{"enabledPlugins": {"model-router@claude-code-model-router": true}}'"""
        for page in ("README.md", "docs/FAQ.md", "docs/GUIDE.md", "docs/SECURITY.md"):
            text = (ROOT / page).read_text(encoding="utf-8")
            if "`enabledPlugins` entry" in text or "its `enabledPlugins` entry" in text:
                self.assertIn(back, text, page)

    def test_the_one_skill_describes_itself_and_runs_no_shell(self):
        skills = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
        self.assertEqual([path.parent.name for path in skills], ["route"])
        for path in skills:
            # Third person ("Shows ..."): the description is injected into the system prompt.
            self.assertRegex(frontmatter(path)["description"], r"^[A-Z][a-z]+s\b", path)
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?m)^!`|^```!|allowed-tools", path)

    def test_the_hooks_file_loads_the_mod_and_starts_each_event_the_settings_hooks_know(self):
        self.assertEqual(HOOKS["modules"], ["./router.ts"])
        started = []
        for groups in HOOKS["hooks"].values():
            for group in groups:
                for hook in group["hooks"]:
                    self.assertEqual((hook["command"], hook["args"][0], len(hook["args"])), ("sh", "${CLAUDE_PLUGIN_ROOT}/scripts/hook.sh", 2))
                    self.assertGreaterEqual(hook["timeout"], 10)
                    started.append(hook["args"][1])
        events = (PLUGIN / "hooks" / "classic" / "events.ts").read_text(encoding="utf-8")
        table = re.search(r"const EVENTS: .*?= \{\n(.*?)\n\}", events, re.S).group(1)
        known = dict(re.findall(r"(\w+): \[\w+, '(\w+)'\]", table))
        self.assertEqual(sorted(started), sorted(known))
        # Each event comes from the hook whose name the answer carries.
        for name, groups in HOOKS["hooks"].items():
            self.assertEqual({known[h["args"][1]] for g in groups for h in g["hooks"]}, {name})

    def test_the_agent_hooks_match_the_agent_tool(self):
        matchers = {h["args"][1]: g.get("matcher") for groups in HOOKS["hooks"].values() for g in groups for h in g["hooks"]}
        self.assertEqual({name: matcher for name, matcher in matchers.items() if matcher},
                         {"opened": "startup|resume|clear|fork", "compacted": "compact", "agent": "Agent", "answered": "Agent", "failed": "Agent", "skill": "Skill", "workflow": "Workflow"})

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
            self.assertNotRegex(text, r"\$\.http\b|\bfetch\(|\bWebSocket\b|[\"'](?:node:)?(?:https?|http2|net|tls|dgram|dns)(?:/promises)?[\"']", path)
        for name in ("guard.sh", "hook.sh"):
            self.assertNotRegex((SCRIPTS / name).read_text(encoding="utf-8"), r"\b(?:curl|wget|nc|ssh)\b", name)
        self.assertNotIn("network", MANIFEST)

    def test_no_call_is_approved_and_the_core_reads_nothing_itself(self):
        for path in [*MOD, *CORE, *CLASSIC, SCRIPTS / "router.mjs", SCRIPTS / "guard.sh"]:
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"permissionDecision\W+allow|['\"]allow['\"]", path)
        for path in CORE:
            text = path.read_text(encoding="utf-8")
            self.assertEqual([name for name in re.findall(r" from '([^']+)'", text) if not name.startswith("./")], [], path)
            self.assertNotRegex(text, r"\$\.|\bprocess\.|\bDate\.now\(", path)


LITERAL = re.compile(r"/\*.*?\*/|//[^\n]*|'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\""
                     r"|`(?:\\.|\$\{[^{}`]*\}|\$(?!\{)|[^`\\$])*`", re.S)


def handed_the_engine_to_a_nested_function(text: str) -> list[str]:
    """Names called with `$` as an argument that the file does not declare at its top level or import, and the
    shapes that carry `$` as a value (an object, an array, a ternary, an alias)."""
    top = {name for pair in re.findall(r"^(?:export )?(?:async )?function (\w+)|^(?:export )?const (\w+)\b", text, re.M)
           for name in pair if name}
    for line in re.findall(r"^import .*? from ", text, re.M):
        top.update(re.findall(r"\w+", line.replace("import type", "import")))
    # Strings and comments in one pass, whichever opens first, so a paren, a quote or a `//` inside one can't end an
    # argument list early; a template keeps the code of each `${}` in it.
    def blank(found: re.Match) -> str:
        part = found[0]
        if part[0] == "/":
            return ""
        if part[0] != "`":
            return "''"
        return "''" + "".join(f" + ({re.sub(LITERAL, blank, code)})" for code in re.findall(r"\$\{([^{}`]*)\}", part))
    text = re.sub(LITERAL, blank, text)
    named = set()
    for call in re.finditer(r"(?<![\w$.])(?<!function )(\w+(?:\??\.\w+)*)(?:<[^<>()]*>)?(?:\?\.)?\(", text):
        depth, start, args = 1, call.end(), []
        for at in range(call.end(), len(text)):
            if text[at] in "([{":
                depth += 1
            elif text[at] in ")]}":
                depth -= 1
                if depth == 0:
                    break
            elif text[at] == "," and depth == 1:
                args.append(text[start:at])
                start = at + 1
        if any(arg.strip() == "$" for arg in [*args, text[start:at]]) and call[1].split(".")[0].rstrip("?") not in top:
            named.add(call[1])
    value = r"(?<![\w$.])\$(?![\w$.{])"  # `$` alone: not `$.ui`, not `${` of a template
    for shape, found in {"{ $ } or [$]": rf"[{{\[,]\s*{value}\s*[,}}\]]", "ternary": rf"\?\s*{value}\s*:|:\s*{value}\s*[,;)}}\]\n]",
                         "alias": rf"=\s*{value}\s*(?:[;,)\n]|$)"}.items():
        if re.search(found, text):
            named.add(shape)
    return sorted(named - top)


class ModLoaderRules(unittest.TestCase):
    """Claude Code's loader silently drops a module that passes `$` to anything but a function declared at the top of a file."""

    def test_the_engine_handle_goes_only_to_functions_declared_at_the_top_of_a_file(self):
        for path in MOD:
            with self.subTest(path.name):
                self.assertEqual(handed_the_engine_to_a_nested_function(path.read_text(encoding="utf-8")), [])
        self.assertEqual(handed_the_engine_to_a_nested_function("\nfunction a(){ lift($) }\nconst b = () => inner(1, $)\n"), ["inner", "lift"])

    def test_no_import_names_a_file_ending(self):
        # The plugin check refuses a .ts import path.
        for path in [*MOD, *CORE, *CLASSIC]:
            self.assertEqual(re.findall(r" from '\.[^']*\.ts'", path.read_text(encoding="utf-8")), [], path)

    def test_the_files_that_draw_start_nothing_and_say_nothing_to_the_model(self):
        self.assertGreater(len(VIEW), 0)
        for path in VIEW:
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"\$\.(?:process|prompt|agent\.spawn)\b", path.name)

    def test_the_check_reads_more_shapes_than_a_plain_call(self):
        text = "function refresh() {}\nfunction later() {}\n"
        for shape in ("x.fn($)", "fn?.($)", "go({ $ })", "go({ engine: $ })", "go([$])", "go(ok ? $ : null)", "go(ok ? null : $)",
                      "const e = $", "go('a)', $)", 'go("a)", $)', "go(`a)`, $)", "go(a /* ) */, $)", "go(a, // )\n $)",
                      "go(`a ${x} )`, $)", "go(`http://h/${x}`, $)", "go(`a\n)`, $)", "go(`${f('a)')}`, $)"):
            with self.subTest(shape=shape):
                self.assertNotEqual(handed_the_engine_to_a_nested_function(f"{text}\n{shape}\n"), [])
        for shape in ("refresh($, opts, live)", "later($, () => ok('a)'))", "$.ui.toast('a)')", "const a = '$'", "const t = `${$.x}`",
                      "const r = /(?=\\s|$)/", "x.fn($.ui)", "// go($)"):
            with self.subTest(shape=shape):
                self.assertEqual(handed_the_engine_to_a_nested_function(f"{text}\n{shape}\n"), [])


if __name__ == "__main__":
    unittest.main()
