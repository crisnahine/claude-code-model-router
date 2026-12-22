"""Under a limit without the mod, a nested skill runs where the session's transcript records when Claude Code loaded its
folder and its files are unchanged since then, a start skill held back by `paths` runs once the listing shows it
active, and so does a gated bundled skill whose own line the listing gives. With no limit, a nested fork above the
session's model is refused, and a start or personal copy holds the bare name only where Claude Code offers it. The row
shapes were measured on Claude Code 2.1.351 and 2.1.352 against a local endpoint."""
from __future__ import annotations

import datetime
import itertools
import json
import os
import shutil
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

from test_session_plugins import FORK, PLAIN, SessionPluginCase
from modelrouter import hooks, session, skills, store, transcript

NAMED = FORK.replace("---\n", "---\nname: {}\n", 1)
PATHS = FORK.replace("context:", 'paths: "src/**"\ncontext:')
OFF_WINDOWS = unittest.skipIf(os.name == "nt", "Windows sessions keep the strict rule")
# The initial listing's lines for the gated bundled skills, as a signed-in session wrote them on 2.1.351 and 2.1.352.
GATED = {
    "workflow-authoring": "Reference for writing a Workflow tool script (script API and gotchas, resume, quality patterns, "
                          "worked examples). Load before authoring a script for a workflow the user already opted into; it "
                          "does not itself authorize running one.",
    "plugin-authoring": "Make a mod: a change to Claude's own interface or behaviour, such as a theme, a panel or pane that "
                        "stays beside the chat and updates, a band, status line, toast, slash command, or hook on tool "
                        "calls. Use to make, change or debug a mod or its hooks module.",
    "schedule": 'Create, update, list, or run cloud scheduled tasks (formerly "routines"): each starts a cloud agent on a '
                "cron schedule or once at a set time. - When the user wants to schedule a recurring cloud agent, set up "
                "automated tasks, create a cron job for Claude Code, or manage their cloud scheduled tasks (people may "
                'still call them "routines"). Also use when the user wants a one-time scheduled run ("run this once at '
                '3pm", "remind me to check X tomorrow").'}


def stamp(at: float) -> str:
    return datetime.datetime.fromtimestamp(at, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def nested(rel: str = "apps/web", description: str = "d") -> str:
    return description + transcript.NESTED_FROM.format(rel=rel)


def scoped(rel: str = "apps/web", name: str = "deploy", description: str = "d") -> str:
    return description + transcript.NESTED_SCOPED.format(rel=rel, name=name)


class Log:
    """A session's transcript and its subagents', written row by row in the shapes Claude Code writes."""

    def __init__(self, path: Path):
        self.path = path
        self.last: dict[Path, str] = {}

    def file(self, agent: str | None = None) -> Path:
        """The main transcript, a subagent's, or with `wf_run/a1` a Workflow agent's."""
        if agent is None:
            return self.path
        run, _, own = agent.rpartition("/")
        return self.path.with_suffix("") / "subagents" / (f"workflows/{run}" if run else "") / f"agent-{own}.jsonl"

    def add(self, at: float, row: dict, agent: str | None = None, parent: object = "last") -> str:
        path = self.file(agent)
        path.parent.mkdir(parents=True, exist_ok=True)
        made = str(uuid.uuid4())
        row = {"parentUuid": self.last.get(path) if parent == "last" else parent, "isSidechain": agent is not None, **row,
               "uuid": made, "timestamp": stamp(at)}
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n")
        os.utime(path, (at, at))  # written when its last row was
        self.last[path] = made
        return made

    def prompt(self, at: float, text: str = "go", agent: str | None = None, parent: object = "last") -> str:
        return self.add(at, {"type": "user", "message": {"role": "user", "content": text}}, agent, parent)

    def attach(self, at: float, attachment: dict, agent: str | None = None, parent: object = "last") -> str:
        return self.add(at, {"type": "attachment", "attachment": attachment}, agent, parent)

    def listing(self, at: float, *entries: tuple[str, str], agent: str | None = None, initial: bool = False) -> str:
        content = "\n".join(f"- {name}: {text}" for name, text in entries)
        return self.attach(at, {"type": "skill_listing", "content": content, "skillCount": len(entries),
                                "isInitial": initial, "names": [name for name, _ in entries],
                                "digests": ["0" * 16] * len(entries)}, agent)

    def raw_listing(self, at: float, names: list[str], content: str, initial: bool = False) -> str:
        return self.attach(at, {"type": "skill_listing", "content": content, "skillCount": len(names), "isInitial": initial,
                                "names": names, "digests": ["0" * 16] * len(names)})

    def loaded(self, at: float, folder: Path, rel: str, names: list[str], agent: str | None = None,
               parent: object = "last") -> str:
        return self.attach(at, {"type": "dynamic_skill", "skillDir": str(folder), "skillNames": names,
                                "displayPath": f"{rel}/.claude/skills"}, agent, parent)

    def read(self, at: float, folder: Path, rel: str, names: list[str], agent: str | None = None,
             gap: float = 0.1) -> float:
        """A Read in a package that loads its skills folder: the turn's last row, the call, its result and the load row,
        `gap` apart or more. The time the turn began."""
        self.attach(at, {"type": "prompt_snapshot"}, agent)
        self.add(at + 2 * gap, {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "toolu_1", "name": "Read", "input": {"file_path": str(folder)}}]}}, agent)
        self.add(at + 3 * gap, {"type": "user", "toolUseResult": {}, "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "toolu_1", "content": "x"}]}}, agent)
        self.loaded(at + 3.5 * gap, folder, rel, names, agent)
        return at

    def wrote(self, at: float, folder: Path, rel: str, names: list[str], file: Path, tool: str = "Write") -> float:
        """A Write (or `tool`) of `file` that loads a package's skills folder: the call, its result, the hook rows after
        it and the load row. The time the turn began."""
        self.attach(at, {"type": "prompt_snapshot"})
        self.add(at + 0.2, {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "toolu_w", "name": tool, "input": {"file_path": str(file), "content": "x"}}]}})
        self.add(at + 0.3, {"type": "user", "toolUseResult": {"type": "create", "filePath": str(file)}, "message": {
            "role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_w", "content": "File created"}]}})
        self.attach(at + 0.3, {"type": "hook_success"})
        self.attach(at + 0.31, {"type": "prompt_snapshot"})
        self.loaded(at + 0.35, folder, rel, names)
        return at


@OFF_WINDOWS
class NestedCase(SessionPluginCase):
    """A package `apps/web` with a nested skill `deploy` on haiku, under max_tier sonnet, with no mod."""

    def setUp(self):
        super().setUp()
        (self.project / ".git").mkdir()
        self.web = self.project / "apps" / "web"
        self.copy = self.put(FORK.format("haiku").encode(), self.web / ".claude" / "skills", name="deploy")
        self.log = Log(Path(self.tmp.name) / "transcripts" / "s1.jsonl")
        self.t = self.when + 10  # rows start after the process start
        self.set_times_count()
        self.gap = 0.1  # between the rows of a Read that loads a package

    def hook(self, name: str = "deploy", **extra) -> dict:
        return {"session_id": "s1", "cwd": str(self.project), "transcript_path": str(self.log.path), "tool_name": "Skill",
                "tool_input": {"skill": name}, **extra}

    def at(self, name: str = "deploy", **extra) -> str:
        out = hooks.pre_skill(self.hook(name, **extra))
        spec = (out or {}).get("hookSpecificOutput") or {}
        return spec.get("permissionDecisionReason", "") if spec.get("permissionDecision") == "deny" else ""

    def folder(self, rel: str = "apps/web") -> Path:
        return self.project / rel / ".claude" / "skills"

    def loads(self, rel: str = "apps/web", names: list[str] | None = None, agent: str | None = None,
              listed: list[tuple[str, str]] | None = None) -> float:
        """A Read that loads `rel`, then the listing row the main transcript gets for it: at once, or for a load in a
        subagent, at the main turn after it."""
        began = self.log.read(self.t, self.folder(rel), rel, names or ["deploy"], agent, self.gap)
        if agent is not None:
            self.log.prompt(self.t - 1)
        self.log.listing(self.t + (0.35 if agent is None else 3), *(listed or [("deploy", nested(rel))]))
        self.t += 5
        return began


class ANestedSkillWithALoadRecord(NestedCase):
    def test_a_loaded_copy_unchanged_since_its_load_runs_and_is_judged_by_its_model(self):
        self.loads()
        self.assertEqual(self.at(), "")
        self.put(FORK.format("opus").encode(), self.web / ".claude" / "skills", name="deploy")
        os.utime(self.copy, (self.t - 1000, self.t - 1000))
        self.assertIn("forks a subagent on opus", self.at())

    def test_a_copy_dated_ahead_and_unchanged_since_its_load_runs(self):
        self.loads()
        ahead = self.t + 13 * 3600
        with mock.patch.object(skills.launch, "AHEAD_NS", 3 * 10**9):
            for path in (self.copy, self.copy.parent, self.copy.parent.parent):
                os.utime(path, (ahead, ahead))
            self.assertEqual(self.at(), "")

    @unittest.skipIf(skills.WRITE_TIMES, "Windows has no status time to check a set time by")
    def test_a_folder_dated_ahead_does_not_read_as_changed_since(self):
        folder = Path(os.path.realpath(self.web)) / "held"
        (folder / "in").mkdir(parents=True)
        os.utime(folder, (self.t + 13 * 3600,) * 2)
        made = os.lstat(folder)
        since = skills._late(made.st_ctime_ns) + 0.05
        time.sleep(0.1)
        (folder / "in").chmod(0o700)  # its own times are now after `since`
        top = {(made.st_dev, made.st_ino)}
        with mock.patch.object(skills.launch, "AHEAD_NS", 3 * 10**9):
            self.assertEqual(skills._snapshot([(folder / "in", folder / "in")])[str(folder / "in")][3], made.st_ctime_ns)
            self.assertIsNone(skills._swapped(str(folder / "in" / "SKILL.md"), since, top, set()))

    def test_a_typed_command_runs_too(self):
        self.loads()
        hook = {**self.hook(), "hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
                "command_name": "deploy", "command_args": "", "command_source": "projectSettings"}
        self.assertIsNone(hooks.user_prompt(hook))
        del hook["transcript_path"]
        self.assertEqual(hooks.user_prompt(hook)["decision"], "block")

    def test_a_load_by_a_subagent_counts(self):
        self.loads(agent="a1")
        self.assertEqual(self.at(), "")

    def test_a_load_by_a_workflow_agent_counts(self):
        self.loads(agent="wf_1/a1")
        self.assertEqual(self.at(), "")

    def test_a_load_by_an_at_mention_dates_from_the_prompt(self):
        self.log.prompt(self.t, "look at @apps/web/index.txt")
        self.log.attach(self.t + 5, {"type": "file"})
        self.log.loaded(self.t + 5, self.folder(), "apps/web", ["deploy"])
        self.log.listing(self.t + 5, ("deploy", nested()))
        self.assertEqual(self.at(), "")
        os.utime(self.copy, (self.t - 1, self.t - 1))  # within 2 seconds before the prompt
        self.assertIn("changed after that", self.at())
        os.utime(self.copy, (self.t + 1, self.t + 1))  # after the prompt, before the load row
        self.assertIn("changed after that", self.at())

    def test_rows_before_a_compaction_still_count(self):
        self.loads()
        self.log.add(self.t, {"type": "system", "subtype": "compact_boundary", "content": "Conversation compacted",
                              "logicalParentUuid": self.log.last[self.log.path]}, parent=None)
        self.log.prompt(self.t + 1, "This session is being continued")
        self.assertEqual(self.at(), "")

    def test_a_qualified_name_runs_from_its_folders_record(self):
        self.loads()
        self.assertEqual(self.at("apps/web:deploy"), "")
        self.assertIn("in a nested folder", self.at("apps/api:deploy"))

    def test_a_listing_line_cut_short_or_another_shape_refuses(self):
        self.log.read(self.t, self.folder(), "apps/web", ["deploy"])
        for entry, said in ((nested()[:-12] + "\u2026", "in a nested folder"), ("d", "in a nested folder"),
                            (nested() + " x", "in a nested folder"), (nested("apps/api"), "no load record")):
            with self.subTest(entry=entry):
                self.log.listing(self.t + 1, ("deploy", entry))
                self.assertIn(said, self.at())
        self.log.attach(self.t + 2, {"type": "skill_listing", "content": "- deploy: " + nested(),
                                     "names": ["deploy", "other"], "isInitial": False})
        self.assertIn("in a nested folder", self.at())
        self.log.listing(self.t + 3, ("deploy", nested()))
        self.assertEqual(self.at(), "")

    def test_a_listing_with_an_alias_or_a_name_with_no_description_is_read(self):
        # Shapes Claude Code writes: a command name beside the skill's own, and past the listing budget a bare name.
        self.log.read(self.t, self.folder(), "apps/web", ["deploy"])
        self.log.raw_listing(self.t + 1, ["ship-local", "big:s001", "deploy", "big:s002"],
                             "- ship-local (ship): Commit and open a pull request\n- big:s001\n"
                             f"- deploy: {nested()}\n- big:s002")
        self.assertEqual(self.at(), "")

    def test_a_bare_name_or_alias_line_for_the_skill_itself_refuses(self):
        self.log.read(self.t, self.folder(), "apps/web", ["deploy"])
        for at, content in enumerate(("- deploy", f"- deploy (ship): {nested()}", "- deploy (ship)")):
            with self.subTest(content=content[:20]):
                self.log.raw_listing(self.t + 1 + at, ["deploy"], content)
                self.assertIn("in a nested folder", self.at())

    def test_a_listing_line_that_only_starts_with_the_name_is_not_its_line(self):
        self.assertIsNone(transcript.listing_entries({"names": ["deploy"], "content": "- deployx: d"}))
        self.assertIsNone(transcript.listing_entries({"names": ["deploy"], "content": "- deploy (x"}))
        self.assertEqual(transcript.listing_entries({"names": ["a", "b"], "content": "- a: one\n- b"}),
                         {"a": "- a: one", "b": None})

    def test_a_later_row_of_skills_mcp_servers_serve_is_read(self):
        self.loads()
        self.log.raw_listing(self.t, ["srv:deploy"], "The skills below are served by MCP servers. Use them as any other "
                             "skill.\n- srv:deploy: \"Deploys\"\nEnd of the skills that MCP servers serve.")
        self.assertEqual(self.at(), "")
        self.log.raw_listing(self.t + 1, ["srv:deploy"], "A preface the router doesn't know.\n- srv:deploy: \"Deploys\"")
        self.assertIn("in a nested folder", self.at())

    def test_a_listing_with_a_description_over_more_than_one_line_is_read(self):
        self.log.read(self.t, self.folder(), "apps/web", ["deploy"])
        self.log.listing(self.t + 1, ("claude-api", "Reference\nTRIGGER: read first\nSKIP: other providers"),
                         ("deploy", nested()), ("init", "Initialize"))
        self.assertEqual(self.at(), "")

    def test_two_packages_with_one_name_leave_the_bare_name_to_no_one(self):
        self.loads()
        self.log.read(self.t, self.folder("apps/api"), "apps/api", ["apps/api:deploy"])
        self.put(FORK.format("haiku").encode(), self.project / "apps" / "api" / ".claude" / "skills", name="deploy")
        self.log.listing(self.t + 0.35, ("apps/api:deploy", nested("apps/api")), ("apps/web:deploy", nested()))
        self.assertIn("in a nested folder", self.at())
        for name in ("apps/web:deploy", "apps/api:deploy"):
            with self.subTest(name=name):
                self.assertEqual(self.at(name), "")

    def test_a_start_copy_or_a_bundled_or_gated_name_keeps_the_strict_rule(self):
        self.loads()
        named = self.put(NAMED.format("deploy", "haiku").encode(), name="x")
        self.assertIn("in a nested folder", self.at())
        shutil.rmtree(named.parent)
        for name in ("simplify", "schedule"):
            with self.subTest(name=name), mock.patch.dict(os.environ, {"CLAUDE_CODE_DISABLE_BUNDLED_SKILLS": "1"}):
                self.put(FORK.format("haiku").encode(), self.web / ".claude" / "skills", name=name)
                self.log.read(self.t, self.folder(), "apps/web", [name])
                self.log.listing(self.t + 0.35, (name, nested()))
                self.assertIn("nested folder", self.at(name))

    def test_windows_keeps_the_strict_rule(self):
        self.loads()
        with mock.patch.object(skills, "LOAD_RECORDS", False):
            self.assertIn("in a nested folder", self.at())

    def test_a_change_before_the_load_needs_no_restart(self):
        # Made or changed after Claude Code started but before the load: the load record dates the copy.
        self.loads()
        with self.newer(self.copy, self.copy.parent, self.folder()):
            self.assertEqual(self.at(), "")
            self.assertEqual(self.at("apps/web:deploy"), "")

    def test_a_call_that_runs_today_reads_no_transcript(self):
        self.loads()
        self.put(FORK.format("haiku").encode(), name="deploy")
        with mock.patch.object(transcript, "marked", wraps=transcript.marked) as read:
            self.assertEqual(self.at(), "")
            self.assertEqual(read.call_count, 0)


class AResumedSession(NestedCase):
    """Claude Code writes no new listing row for names an earlier process in the transcript listed, so a resumed session
    can't show what it offers (measured on 2.1.351 and 2.1.352)."""

    def earlier(self) -> None:
        self.t = self.when - 100
        self.loads()
        self.t = self.when + 10

    def test_a_nested_copy_the_earlier_process_listed_says_to_start_a_new_session(self):
        self.earlier()
        self.log.read(self.t, self.folder(), "apps/web", ["deploy"], None)
        text = self.at()
        self.assertIn("This session was resumed", text)
        self.assertIn("not a resumed one", text)

    def test_a_gated_skill_the_earlier_process_listed_says_so_too(self):
        self.log.prompt(self.when - 100)
        self.log.listing(self.when - 100, ("deploy", nested()), ("schedule", GATED["schedule"]), initial=True)
        self.assertIn("This session was resumed", self.at("schedule"))

    def test_two_packages_the_earlier_process_listed_keep_the_plain_text(self):
        self.log.prompt(self.when - 100)
        self.log.listing(self.when - 100, ("apps/web:deploy", nested()), ("apps/api:deploy", nested("apps/api")))
        self.log.read(self.t, self.folder(), "apps/web", ["deploy"], None)
        text = self.at()
        self.assertIn("in a nested folder", text)
        self.assertNotIn("resumed", text)

    def test_a_gated_skill_the_earlier_process_listed_with_another_line_keeps_the_plain_text(self):
        self.log.prompt(self.when - 100)
        self.log.listing(self.when - 100, ("deploy", nested()), ("schedule", "Another line"), initial=True)
        self.assertNotIn("resumed", self.at("schedule"))

    def test_a_session_with_no_earlier_listing_keeps_the_plain_text(self):
        self.log.read(self.t, self.folder(), "apps/web", ["deploy"], None)
        self.assertNotIn("resumed", self.at())


@OFF_WINDOWS
class ACopyOfAPackageThatNeverLoaded(NestedCase):
    """Two packages give one name, and the transcript shows only one of them loaded. Claude Code runs that one for the bare
    name (measured on 2.1.352), so with the mod or with no limit the other is not judged. Any doubt leaves both judged."""

    def setUp(self):
        super().setUp()
        self.api = self.put(FORK.format("opus").encode(), self.folder("apps/api"), name="deploy")

    def modes(self):
        for mode in ("mod", "free"):
            with self.subTest(mode=mode), mock.patch.object(session, "mod_runs", lambda *args, mode=mode: mode == "mod"):
                self.options(max_tier="none" if mode == "free" else "sonnet")
                yield mode

    def test_only_the_loaded_one_is_judged(self):
        self.loads()
        for _ in self.modes():
            self.assertEqual(self.at(), "")

    def test_the_loaded_one_is_still_held(self):
        self.put(FORK.format("haiku").encode(), self.folder("apps/api"), name="deploy")
        self.put(FORK.format("opus").encode(), self.folder(), name="deploy")
        self.loads()
        for _ in self.modes():
            self.assertIn("above", self.at())

    def test_with_none_or_both_loaded_each_is_judged(self):
        for _ in self.modes():
            self.assertIn("above", self.at())
        self.loads()
        self.log.read(self.t, self.folder("apps/api"), "apps/api", ["apps/api:deploy"])
        self.log.listing(self.t + 0.35, ("apps/api:deploy", nested("apps/api")), ("apps/web:deploy", nested()))
        for _ in self.modes():
            self.assertIn("above", self.at())

    def test_a_loaded_one_changed_since_leaves_each_judged(self):
        self.loads()
        os.utime(self.copy, (self.t + 5, self.t + 5))
        for _ in self.modes():
            self.assertIn("deploy", self.at())

    def test_a_start_copy_of_the_name_leaves_each_judged(self):
        self.loads()
        self.put(NAMED.format("deploy", "opus").encode(), name="x")
        for _ in self.modes():
            self.assertIn("above", self.at())

    def test_a_missing_transcript_leaves_each_judged(self):
        for _ in self.modes():
            self.assertIn("above", self.at(transcript_path=str(self.log.path) + ".none"))


@OFF_WINDOWS
class ANestedCopyWithNoLimit(NestedCase):
    """With no cap and no floor, a project's nested copy above the session's model is refused, and the line says to
    restart Claude Code. Claude Code keeps any copy it loaded, so once this process's hook refused a file that way, a
    change, a removal or a rename after the refusal is refused until a restart, unless the transcript shows Claude Code
    first loaded the file after the refusal and it is unchanged since. Any other change is judged by its file."""

    def setUp(self):
        super().setUp()
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
        self.put(FORK.format("fable").encode(), self.web / ".claude" / "skills", name="deploy")

    def lower(self, began: float) -> None:
        self.put(FORK.format("haiku").encode(), self.web / ".claude" / "skills", name="deploy")
        os.utime(self.copy, (began + 1, began + 1))

    def typed(self) -> dict | None:
        return hooks.user_prompt({**self.hook(), "hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
                                  "command_name": "deploy", "command_args": "", "command_source": "projectSettings"})

    def refused_at(self) -> float:
        (kept,) = json.loads(store.part_path("refused-skills", "499994242").read_text())["files"].values()
        return kept["at"]

    def refuse(self, at: float | None = None) -> str:
        """The call, refused at `at`, by default at this step: after the rows so far, as in a session."""
        with mock.patch.object(store, "_clock", lambda: self.t if at is None else at):
            return self.at()

    def test_a_first_refusal_asks_for_a_restart_with_or_without_a_load_row(self):
        for load in (False, True):
            with self.subTest(load=load):
                if load:
                    self.loads()
                text = self.at()
                self.assertIn("above the session's model", text)
                self.assertIn("a new session or this one resumed", text)

    def test_a_refused_copy_lowered_after_its_load_refuses_until_a_restart(self):
        began = self.loads()
        self.assertIn("above the session's model", self.at())
        self.lower(began)
        text = self.at()
        self.assertIn("changed after that", text)
        self.assertIn("restart Claude Code", text)
        self.assertNotIn("not a resumed one", text)
        self.assertIsNone(self.typed())

    def test_a_new_session_runs_the_lowered_copy(self):
        began = self.loads()
        self.at()
        self.lower(began)
        self.began(self.t + 100)
        self.assertEqual(self.at(), "")

    def test_a_refused_copy_removed_after_its_load_refuses_until_a_restart(self):
        self.loads()
        self.assertIn("above the session's model", self.at())
        shutil.rmtree(self.copy.parent)
        for name in ("deploy", "apps/web:deploy"):
            with self.subTest(name=name):
                text = self.at(name)
                self.assertIn("removed or renamed after that", text)
                self.assertIn("restart Claude Code", text)
        for name in ("other", "apps/api:deploy"):
            with self.subTest(name=name):
                self.assertEqual(self.at(name), "")
        self.assertIsNone(self.typed())
        self.began(self.t + 100)
        self.assertEqual(self.at(), "")

    def test_a_refused_copy_whose_folder_is_renamed_refuses_too(self):
        self.loads()
        self.at()
        self.copy.parent.rename(self.copy.parent.with_name("deploy-old"))
        self.assertIn("removed or renamed after that", self.at())

    def test_another_file_that_took_the_name_refuses(self):
        # The refused file, unchanged since its refusal, no longer has the name, and another file does.
        shutil.rmtree(self.copy.parent)
        held = self.put(NAMED.format("deploy", "fable").encode(), self.web / ".claude" / "skills", name="ship")
        self.assertIn("above the session's model", self.refuse(self.t + 100))
        held.write_bytes(NAMED.format("other", "fable").encode())
        self.put(FORK.format("haiku").encode(), self.project / "apps" / "api" / ".claude" / "skills", name="deploy")
        self.assertIn("another skill file took its name", self.at())

    def test_a_refused_copy_with_no_load_row_refuses_once_lowered_or_removed(self):
        # With no load row the hook can't tell whether Claude Code loaded the copy, so it refuses.
        self.assertIn("above the session's model", self.at())
        self.lower(self.t)
        self.assertIn("changed after that", self.at())
        shutil.rmtree(self.copy.parent)
        self.assertIn("removed or renamed after that", self.at())

    def test_where_no_load_is_read_as_on_windows_a_lowered_copy_refuses(self):
        with mock.patch.object(skills, "LOAD_RECORDS", False):
            began = self.loads()
            self.assertIn("restart Claude Code", self.at())
            self.lower(began)
            self.assertIn("changed after that", self.at())

    def test_a_transcript_too_large_or_with_too_many_subagents_still_refuses(self):
        for limit, agent in (("LOAD_BYTES", None), ("LOAD_FILES", "a1")):
            with self.subTest(limit=limit):
                began = self.loads(agent=agent)
                self.assertIn("above the session's model", self.at())
                self.lower(began)
                with mock.patch.object(skills, limit, 0):
                    self.assertIn("changed after that", self.at())
                self.put(FORK.format("fable").encode(), self.web / ".claude" / "skills", name="deploy")
                self.began(self.t + 100)

    def test_a_whole_second_file_time_counts_from_before_the_refusal(self):
        self.loads()
        self.refuse()
        whole = int(self.refused_at()) * 10 ** 9
        os.utime(self.copy, ns=(whole, whole))
        self.assertIn("changed after that", self.at())

    def test_a_file_unchanged_since_the_refusal_is_judged_by_its_file(self):
        self.loads()
        self.refuse()
        before = int((self.refused_at() - 0.5) * 10 ** 9) | 1
        os.utime(self.copy, ns=(before, before))
        text = self.at()
        self.assertIn("above the session's model", text)
        self.assertNotIn("after that", text)

    def test_a_copy_never_refused_runs_after_a_change(self):
        for text in (PLAIN, FORK.format("haiku")):
            with self.subTest(text=text):
                self.put(text.encode(), self.web / ".claude" / "skills", name="deploy")
                os.utime(self.copy, (self.when - 100, self.when - 100))
                began = self.loads()
                self.assertEqual(self.at(), "")
                self.copy.write_bytes(self.copy.read_bytes() + b"more\n")
                os.utime(self.copy, (began + 1, began + 1))
                self.assertEqual(self.at(), "")

    def test_a_typed_command_leaves_no_record(self):
        began = self.loads()
        self.assertIsNone(self.typed())
        self.lower(began)
        self.assertEqual(self.at(), "")

    def test_a_record_of_another_process_counts_for_nothing(self):
        began = self.loads()
        self.at()
        self.lower(began)
        os.environ["CLAUDE_PID"] = "499994343"
        self.assertEqual(self.at(), "")

    def test_the_record_keeps_a_path_a_time_and_a_name_and_drops_a_gone_process(self):
        gone, other = store.part_path("refused-skills", "999"), store.part_path("refused-skills", "499994343")
        gone.parent.mkdir(parents=True, exist_ok=True)
        for path in (gone, gone.with_name(gone.name + ".flock"), other):
            path.write_text(json.dumps({"started": 5.0, "files": {"/x/SKILL.md": 6.0}}))
        os.utime(other, (self.when + 1, self.when + 1))  # written while its process runs
        with mock.patch.object(skills.launch, "started", lambda pid: None if pid == "999" else self.when):
            self.at("apps/web:deploy")
        self.assertEqual(sorted(p.name for p in gone.parent.glob("refused-skills-*")),
                         ["refused-skills-499994242.json", "refused-skills-499994242.json.flock", "refused-skills-499994343.json"])
        data = json.loads(store.part_path("refused-skills", "499994242").read_text())
        self.assertEqual(set(data), {"started", "files"})
        (file, kept), = data["files"].items()
        self.assertTrue(file.endswith("apps/web/.claude/skills/deploy/SKILL.md"))
        self.assertEqual(set(kept), {"at", "name", "qualified"})
        self.assertIsInstance(kept["at"], float)
        self.assertEqual(kept["name"], "deploy")
        self.assertIs(kept["qualified"], True)

    def test_a_call_that_runs_reads_no_transcript(self):
        self.put(FORK.format("haiku").encode(), self.web / ".claude" / "skills", name="deploy")
        os.utime(self.copy, (self.when - 100, self.when - 100))
        self.loads()
        with mock.patch.object(transcript, "marked", wraps=transcript.marked) as read:
            self.assertEqual(self.at(), "")
            self.assertEqual(read.call_count, 0)


@OFF_WINDOWS
class ARootSkillOfTheNameWithNoLimit(NestedCase):
    """With no limit, a start, personal or command copy holds the bare name over a nested one, which Claude Code offers as
    `folder:name`. A refusal of `folder:name` holds nothing back from the bare name."""

    def setUp(self):
        super().setUp()
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
        self.put(FORK.format("fable").encode(), self.web / ".claude" / "skills", name="deploy")

    def refuse(self, name: str) -> str:
        with mock.patch.object(store, "_clock", lambda: self.t + 100):
            return self.at(name)

    def owner(self, root: Path, text: str) -> Path:
        start = self.put(text.encode(), root, name="deploy") if root.name == "skills" else root / "deploy.md"
        if root.name == "commands":
            start.parent.mkdir(parents=True, exist_ok=True)
            start.write_text(text)
        for path in (start, self.copy):
            os.utime(path, (self.when - 100, self.when - 100))
        self.loads(listed=[("deploy", "d"), ("apps/web:deploy", "d")])
        return start

    def test_the_bare_name_runs_after_its_nested_copy_is_refused(self):
        commands = self.project / ".claude" / "commands"
        for where, root, text in (("start", self.project / ".claude" / "skills", PLAIN),
                                  ("start fork", self.project / ".claude" / "skills", FORK.format("haiku")),
                                  ("personal", store.claude_home() / "skills", PLAIN), ("command", commands, PLAIN)):
            with self.subTest(where=where):
                start = self.owner(root, text)
                self.assertIn("above the session's model", self.refuse("apps/web:deploy"))
                self.assertEqual(self.at("deploy"), "")
                store.part_path("refused-skills", os.environ["CLAUDE_PID"]).unlink()
                if start.name == "SKILL.md":
                    shutil.rmtree(start.parent)
                else:
                    start.unlink()

    def test_the_bare_name_runs_once_the_refused_folder_is_gone_and_the_qualified_name_stays_refused(self):
        self.owner(self.project / ".claude" / "skills", PLAIN)
        self.assertIn("above the session's model", self.refuse("apps/web:deploy"))
        shutil.rmtree(self.copy.parent)
        self.assertEqual(self.at("deploy"), "")
        self.assertIn("removed or renamed after that", self.at("apps/web:deploy"))

    def test_a_qualified_record_holds_the_bare_name_the_lookup_finds(self):
        # With no start copy the bare name reaches the nested file, so its record counts though it named a folder.
        with mock.patch.object(store, "_clock", lambda: self.t):
            self.assertIn("above the session's model", self.at("apps/web:deploy"))
        self.put(FORK.format("haiku").encode(), self.web / ".claude" / "skills", name="deploy")
        os.utime(self.copy, (self.t + 1, self.t + 1))
        self.assertIn("changed after that", self.at("deploy"))

    def test_the_qualified_name_stays_refused_once_lowered(self):
        self.owner(self.project / ".claude" / "skills", PLAIN)
        with mock.patch.object(store, "_clock", lambda: self.t):
            self.assertIn("above the session's model", self.at("apps/web:deploy"))
        self.put(FORK.format("haiku").encode(), self.web / ".claude" / "skills", name="deploy")
        os.utime(self.copy, (self.t + 1, self.t + 1))
        self.assertIn("changed after that", self.at("apps/web:deploy"))


@OFF_WINDOWS
class APathsStartCopyWithNoLimit(NestedCase):
    """With no limit, a start skill held back by `paths` holds the bare name only where the listing shows its plain line.
    Until then Claude Code gives the name to a nested copy, which is judged as any other (measured on 2.1.351 and
    2.1.352). With no transcript to read, the nested copy is judged, so only one above the session's model is refused."""

    def setUp(self):
        super().setUp()
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
        self.put(FORK.format("fable").encode(), self.web / ".claude" / "skills", name="deploy")
        self.start_copy = self.put(PLAIN.replace("---\n", '---\npaths: "src/**"\n', 1).encode(), name="deploy")

    def test_held_back_a_nested_fork_above_the_session_is_refused(self):
        self.loads()
        self.assertIn("above the session's model", self.at())

    def test_active_the_bare_name_runs_the_start_copy(self):
        self.loads(listed=[("deploy", "d"), ("apps/web:deploy", scoped())])
        self.assertEqual(self.at(), "")

    def test_refused_while_held_back_then_runs_once_active(self):
        self.loads()
        with mock.patch.object(store, "_clock", lambda: self.t):
            self.assertIn("above the session's model", self.at())
        self.log.listing(self.t + 1, ("deploy", "d"), ("apps/web:deploy", scoped()))
        self.assertEqual(self.at(), "")

    def test_with_no_nested_copy_it_runs(self):
        shutil.rmtree(self.copy.parent)
        self.log.prompt(self.t)
        self.assertEqual(self.at(), "")

    def test_a_line_the_router_cant_match_leaves_the_nested_copy_judged(self):
        self.loads(listed=[("deploy", "something else"), ("apps/web:deploy", scoped())])
        self.assertIn("above the session's model", self.at())

    def test_with_no_transcript_only_a_nested_fork_above_the_session_is_refused(self):
        missing = str(Path(self.tmp.name) / "missing.jsonl")
        shutil.rmtree(self.copy.parent)
        for path in ("", missing):
            with self.subTest(path=path):
                self.assertEqual(self.at(transcript_path=path), "")
        for model, refused in (("haiku", False), ("fable", True)):
            self.put(FORK.format(model).encode(), self.web / ".claude" / "skills", name="deploy")
            for path in ("", missing):
                with self.subTest(model=model, path=path):
                    self.assertEqual("above the session's model" in self.at(transcript_path=path), refused)

    def test_a_start_copy_with_no_paths_reads_no_transcript(self):
        self.start_copy.write_bytes(PLAIN.encode())
        self.loads(listed=[("deploy", "d"), ("apps/web:deploy", "d")])
        with mock.patch.object(transcript, "marked", wraps=transcript.marked) as read:
            self.assertEqual(self.at(), "")
            self.assertEqual(read.call_count, 0)

    def test_under_a_cap_the_paths_rule_is_unchanged(self):
        self.options(max_tier="sonnet")
        self.loads()
        self.assertIn("`paths`", self.at())
        self.log.listing(self.t + 1, ("deploy", "d"), ("apps/web:deploy", scoped()))
        self.assertEqual(self.at(), "")

    def resumed(self) -> None:
        """An earlier process listed the start copy active, and a resumed one lists no skill again that it listed."""
        earlier = self.when - 100
        self.log.prompt(earlier)
        self.log.listing(earlier + 0.1, ("deploy", "d"))
        self.log.prompt(self.t)

    def test_a_resumed_session_asks_for_a_new_one(self):
        self.resumed()
        for listed in (False, True):
            with self.subTest(listed=listed):
                if listed:
                    self.loads(listed=[("deploy", nested())])
                else:
                    self.log.loaded(self.t + 1, self.folder(), "apps/web", ["deploy"])
                text = self.at()
                self.assertIn("above the session's model", text)
                self.assertIn("This session was resumed", text)
                self.assertIn("SKILL.md, which its `paths` key", text)
                self.assertIn("work on a matching file first", text)
                self.assertEqual(text.count("not a resumed one"), 1)
                self.assertIn("this one resumed", text)

    def test_a_resumed_session_runs_the_start_copy_once_a_load_names_the_nested_one_by_its_folder(self):
        # Measured on 2.1.352: after a matching file, the load row named the nested copy `apps/web:deploy`.
        self.resumed()
        self.log.loaded(self.t + 1, self.folder(), "apps/web", ["apps/web:deploy"])
        self.assertEqual(self.at(), "")

    def test_a_resumed_session_with_a_bare_load_or_another_folder_still_refuses(self):
        other = self.project / "apps" / "api" / ".claude" / "skills"
        for rows in ([(self.folder(), "apps/web", ["deploy"]), (self.folder(), "apps/web", ["apps/web:deploy"])],
                     [(other, "apps/web", ["apps/web:deploy"])]):
            with self.subTest(rows=len(rows)):
                self.log.path.unlink(missing_ok=True)
                self.resumed()
                for i, (folder, rel, names) in enumerate(rows):
                    self.log.loaded(self.t + 1 + i, folder, rel, names)
                self.assertIn("above the session's model", self.at())

    def test_a_new_session_with_a_load_named_by_its_folder_still_refuses(self):
        self.log.prompt(self.t)
        self.log.loaded(self.t + 1, self.folder(), "apps/web", ["apps/web:deploy"])
        self.assertIn("above the session's model", self.at())

    def test_a_new_session_refusal_says_restart_either_way(self):
        self.loads()
        text = self.at()
        self.assertNotIn("This session was resumed", text)
        self.assertIn("this one resumed", text)

    def test_a_literal_or_plain_description_over_lines_is_matched(self):
        for cap, (front, line) in itertools.product(("none", "sonnet"), (
                ("description: |\n  d\n  more\n", "d more"), ("description: |-\n  d\n\n  more\n", "d more"),
                ("description: d\n  more\n  words\n", "d more words"))):
            with self.subTest(cap=cap, front=front):
                self.options(max_tier=cap)
                self.start_copy.write_bytes(f'---\n{front}paths: "src/**"\n---\nx\n'.encode())
                os.utime(self.start_copy, (self.when - 100, self.when - 100))
                self.loads(listed=[("deploy", line), ("apps/web:deploy", scoped())])
                self.assertEqual(self.at(), "")

    def test_a_shape_not_measured_stays_unmatched(self):
        self.start_copy.write_bytes(b'---\ndescription: |2\n   d\n   more\npaths: "src/**"\n---\nx\n')
        self.loads(listed=[("deploy", "d more"), ("apps/web:deploy", scoped())])
        self.assertIn("above the session's model", self.at())

    def test_a_start_folder_changed_after_the_listing_leaves_it_active(self):
        self.loads(listed=[("deploy", "d"), ("apps/web:deploy", scoped())])
        other = self.put(PLAIN.encode(), name="other")
        for path in (other, other.parent, other.parent.parent, self.start_copy):
            os.utime(path, (self.t, self.t))
        self.assertEqual(self.at(), "")
        self.options(max_tier="sonnet")
        self.assertIn("changed after this session started", self.at())


@OFF_WINDOWS
class ASourceLeftOutWithNoLimit(NestedCase):
    """With no limit, a start or personal copy holds the bare name only where `--setting-sources` loads its source, as
    under a cap. Claude Code loads no personal skill or command without "user", and no project or nested one without
    "project" (measured on 2.1.351 and 2.1.352). Where the arguments can't be read, the copy holds the name."""

    def setUp(self):
        super().setUp()
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
        self.put(FORK.format("fable").encode(), self.web / ".claude" / "skills", name="deploy")

    def personal(self, kind: str) -> Path:
        if kind == "skill":
            return self.put(PLAIN.encode(), store.claude_home() / "skills", name="deploy")
        path = store.claude_home() / "commands" / "deploy.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(PLAIN.encode())
        return path

    def test_a_personal_copy_with_user_left_out_leaves_the_nested_fork_refused(self):
        for kind in ("skill", "command"):
            with self.subTest(kind=kind):
                held = self.personal(kind)
                self.started(["claude", "-p", "--setting-sources", "project"])
                self.loads()
                self.assertIn("above the session's model", self.at())
                shutil.rmtree(held.parent) if kind == "skill" else held.unlink()
                store.part_path("refused-skills", os.environ["CLAUDE_PID"]).unlink()

    def test_with_user_in_the_personal_copy_runs(self):
        for kind in ("skill", "command"):
            for argv in (["claude", "-p", "--setting-sources", "user,project"], ["claude", "-p"]):
                with self.subTest(kind=kind, argv=argv):
                    held = self.personal(kind)
                    self.started(argv)
                    self.loads(listed=[("deploy", "d"), ("apps/web:deploy", "d")])
                    self.assertEqual(self.at(), "")
                    shutil.rmtree(held.parent) if kind == "skill" else held.unlink()

    def test_with_no_arguments_read_the_personal_copy_runs(self):
        self.personal("skill")
        self.started(None)
        self.loads(listed=[("deploy", "d"), ("apps/web:deploy", "d")])
        self.assertEqual(self.at(), "")

    def test_with_project_left_out_no_nested_copy_is_judged(self):
        # Claude Code loads neither the start copy nor the nested one, so no project copy holds the name.
        start = self.put(PLAIN.encode(), name="deploy")
        for argv in (["claude", "-p", "--setting-sources", "user"], ["claude", "-p", "--setting-sources", "local"]):
            with self.subTest(argv=argv):
                self.started(argv)
                self.loads()
                self.assertEqual(self.at(), "")
                shutil.rmtree(start.parent, ignore_errors=True)
                self.assertEqual(self.at(), "")
        self.started(["claude", "-p"])
        self.assertIn("above the session's model", self.at())

    def test_under_a_cap_a_source_left_out_is_unchanged(self):
        self.options(max_tier="sonnet")
        self.personal("skill")
        self.started(["claude", "-p", "--setting-sources", "project"])
        self.loads()
        self.assertIn("--setting-sources", self.at())


@OFF_WINDOWS
class TheLoadDatesFromItsStep(NestedCase):
    """Claude Code reads a package's skills folder after the step whose tool results its load row follows, so it loads a
    copy the step itself wrote or edited, or one changed just before (measured on 2.1.351 and 2.1.352). A change counts
    from that step's last result, or with file times in whole seconds, from 2 seconds before the turn."""

    def wrote(self, file: Path, tool: str = "Write") -> float:
        turn = self.t
        os.utime(file, (turn + 0.25, turn + 0.25))
        self.log.wrote(turn, self.folder(), "apps/web", ["deploy"], file, tool)
        self.log.listing(turn + 0.35, ("deploy", nested()))
        self.t += 5
        return turn

    def test_a_copy_the_loading_step_wrote_runs(self):
        self.wrote(self.copy)
        self.assertEqual(self.at(), "")

    def test_a_copy_the_loading_step_edited_runs(self):
        self.wrote(self.copy, "Edit")
        self.assertEqual(self.at(), "")

    def test_a_copy_changed_just_before_the_loading_read_runs(self):
        began = self.loads()
        os.utime(self.copy, (began - 1, began - 1))
        self.assertEqual(self.at(), "")

    def test_a_change_after_the_steps_result_refuses(self):
        turn = self.wrote(self.copy, "Edit")
        os.utime(self.copy, (turn + 0.32, turn + 0.32))
        self.assertIn("changed after that", self.at())

    def test_whole_second_file_times_count_from_before_the_turn(self):
        turn = self.wrote(self.copy)
        whole = int(turn + 0.2) * 10 ** 9
        os.utime(self.copy, ns=(whole, whole))
        self.assertIn("changed after that", self.at())
        os.utime(self.copy, ns=(whole - 3 * 10 ** 9, whole - 3 * 10 ** 9))
        self.assertEqual(self.at(), "")

    def test_with_no_limit_a_refused_copy_lowered_by_the_write_that_loads_it_runs(self):
        os.environ.pop("CLAUDE_PLUGIN_OPTION_MAX_TIER", None)
        self.put(FORK.format("fable").encode(), self.web / ".claude" / "skills", name="deploy")
        self.assertIn("above the session's model", self.at())
        self.put(FORK.format("haiku").encode(), self.web / ".claude" / "skills", name="deploy")
        self.wrote(self.copy)
        self.assertEqual(self.at(), "")


class ALoadedCopyUnderACap(NestedCase):
    def test_a_copy_above_the_cap_asks_for_a_new_session_after_the_change(self):
        self.put(FORK.format("opus").encode(), self.web / ".claude" / "skills", name="deploy")
        os.utime(self.copy, (self.when - 100, self.when - 100))
        self.loads()
        text = self.at()
        self.assertIn("forks a subagent on opus", text)
        self.assertIn("start a new Claude Code session", text)


class TheSearchIsKept(NestedCase):
    def searched(self, name: str = "deploy") -> list[int]:
        found: list = []

        def counted(*args, **kwargs):
            got = real(*args, **kwargs)
            found.append(got)
            return got
        real = transcript.marked
        with mock.patch.object(transcript, "marked", counted):
            self.at(name)
        return [-1 if got is None else got.searched for got in found]

    def test_a_later_call_searches_only_what_was_written_since(self):
        self.loads()
        self.assertEqual(self.at(), "")
        for marks in store.data_dir().glob("transcript-marks-*.json"):
            marks.unlink()
        size = self.log.path.stat().st_size
        self.assertEqual(self.searched(), [2 * size])  # once for listing rows, once for load rows
        self.assertEqual(self.searched(), [0])
        self.log.prompt(self.t, "x" * 300)
        self.assertEqual(self.searched(), [2 * (self.log.path.stat().st_size - size)])

    def test_a_call_that_needs_only_the_listing_searches_for_no_load_row(self):
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", nested()), ("schedule", GATED["schedule"]), initial=True)
        self.assertEqual(self.searched("schedule"), [self.log.path.stat().st_size])

    def test_a_transcript_written_anew_is_searched_again(self):
        self.loads()
        self.assertEqual(self.at(), "")
        rows = self.log.path.read_text().splitlines(keepends=True)
        fresh = self.log.path.with_name("fresh.jsonl")
        fresh.write_text("".join(row for row in rows if '"dynamic_skill"' not in row))
        os.replace(fresh, self.log.path)
        self.assertIn("no load record", self.at())


class TheTranscriptMustBeReadable(NestedCase):
    def test_no_transcript_or_one_that_cant_be_read_refuses(self):
        self.loads()
        for path in ("", str(self.log.path) + ".gone", str(self.project)):
            with self.subTest(path=path):
                self.assertIn("in a nested folder", self.at(transcript_path=path))

    def test_no_process_start_time_refuses(self):
        self.loads()
        self.began(None)
        self.assertIn("in a nested folder", self.at())

    def test_a_transcript_over_the_budget_refuses_unless_its_tail_holds_every_row_of_this_process(self):
        for n in range(200):
            self.log.prompt(self.when - 500 + n, "x" * 200)
        self.loads()
        size = self.log.path.stat().st_size
        with mock.patch.object(skills, "LOAD_BYTES", size // 4):
            self.assertEqual(self.at(), "")
        with mock.patch.object(skills, "LOAD_BYTES", 600):
            self.assertIn("in a nested folder", self.at())

    def test_rows_from_an_earlier_process_count_for_nothing(self):
        self.t = self.when - 100
        self.loads()
        self.assertIn("in a nested folder", self.at())
        self.t = self.when + 10
        self.log.listing(self.t, ("deploy", nested()), initial=True)
        self.assertIn("no load record", self.at())

    def test_more_subagent_transcripts_than_are_read_refuse(self):
        self.loads(agent="a1")
        with mock.patch.object(skills, "LOAD_FILES", 0):
            self.assertIn("in a nested folder", self.at())


class TheLoadRecord(NestedCase):
    def test_a_folder_loaded_with_no_load_row_as_by_a_cd_refuses(self):
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", nested()), initial=True)
        text = self.at()
        self.assertIn("no load record", text)
        self.assertIn("start Claude Code in apps/web", text)

    def test_a_listing_before_the_load_row_refuses(self):
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", nested()), initial=True)
        self.t += 5
        self.loads()
        self.assertIn("no load record", self.at())

    def test_a_load_row_for_another_folder_or_of_another_shape_refuses(self):
        for folder in (self.folder("apps/api"), Path("apps/web/.claude/skills"), self.project / "apps" / "web"):
            with self.subTest(folder=folder.as_posix()):
                self.log = Log(self.log.path.with_name(f"{uuid.uuid4()}.jsonl"))
                self.log.read(self.t, folder, "apps/web", ["deploy"])
                self.log.listing(self.t + 0.35, ("deploy", nested()))
                self.assertIn("in a nested folder", self.at())

    def test_two_load_rows_that_name_two_folders_refuse(self):
        self.loads()
        self.log.read(self.t, self.folder("apps/api"), "apps/web", ["deploy"])
        self.assertIn("in a nested folder", self.at())

    def test_a_chain_that_breaks_before_the_turn_refuses(self):
        self.log.prompt(self.t)
        self.log.loaded(self.t + 1, self.folder(), "apps/web", ["deploy"], parent=str(uuid.uuid4()))
        self.log.listing(self.t + 1, ("deploy", nested()))
        self.assertIn("in a nested folder", self.at())

    def test_a_chain_that_ends_at_a_compaction_refuses(self):
        self.log.add(self.t, {"type": "system", "subtype": "compact_boundary", "content": "Conversation compacted"},
                     parent=None)
        self.log.attach(self.t, {"type": "file"})
        self.log.loaded(self.t, self.folder(), "apps/web", ["deploy"])
        self.log.listing(self.t, ("deploy", nested()))
        self.assertIn("in a nested folder", self.at())


class TheCopyIsAsItWasLoaded(NestedCase):
    def test_a_skill_file_changed_after_the_loading_steps_result_refuses(self):
        began = self.loads()
        os.utime(self.copy, (began + 0.32, began + 0.32))
        text = self.at()
        self.assertIn("changed after that", text)
        self.assertIn("start a new Claude Code session", text)
        os.utime(self.copy, (began + 0.28, began + 0.28))
        self.assertEqual(self.at(), "")

    def test_a_skill_file_gone_since_the_load_refuses(self):
        self.loads()
        self.copy.unlink()
        self.assertIn("changed after that", self.at())

    def test_a_link_on_the_way_refuses(self):
        self.loads()
        moved = Path(self.tmp.name) / "elsewhere"
        shutil.move(str(self.copy.parent), str(moved))
        try:
            os.symlink(moved, self.copy.parent, target_is_directory=True)
        except OSError:
            self.skipTest("no links here")
        self.assertIn("in a nested folder", self.at())

    def test_a_network_disk_refuses(self):
        self.loads()
        for kind in ("nfs", "smbfs", "fuse.sshfs", None):
            with self.subTest(kind=kind), mock.patch.object(skills, "_disk", lambda path: kind):
                self.assertIn("in a nested folder", self.at())

    def test_this_machines_disk_reads_as_local(self):
        self.assertIn(skills._disk(str(self.project)), skills.LOCAL_DISKS)

    def test_a_mount_table_gives_the_deepest_mount(self):
        table = ("22 1 8:1 / / rw - ext4 /dev/sda1 rw\n"
                 "40 22 0:5 / /srv/my\\040share rw shared:2 - nfs host:/x rw\n"
                 "41 22 0:6 / /srv rw - xfs /dev/sdb rw\n")
        for path, kind in (("/home/x", "ext4"), ("/srv/my share/a", "nfs"), ("/srv/other", "xfs"), ("/srv", "xfs"),
                           ("/srvx", "ext4")):
            with self.subTest(path=path):
                self.assertEqual(skills._mount_type(table, path), kind)


@OFF_WINDOWS
class AChangeAfterTheLoad(NestedCase):
    """With real file times: each step a tenth of a second after the last, and no margin."""

    def setUp(self):
        super().setUp()
        self.spare = self.put(FORK.format("haiku").encode(), self.project / "apps" / "next" / ".claude" / "skills",
                              name="deploy")
        patch = mock.patch.object(skills, "LOAD_MARGIN", 0.0)
        patch.start()
        self.addCleanup(patch.stop)
        time.sleep(0.1)
        self.began(time.time())
        time.sleep(0.1)
        self.t, self.gap = time.time(), 0.01
        self.loads()
        time.sleep(0.1)

    def test_an_edit_beside_the_skill_folder_changes_nothing(self):
        for folder in (self.web, self.copy.parent.parent):
            with self.subTest(folder=folder.name):
                fresh = folder / "notes.tmp"
                fresh.write_bytes(b"x")
                os.replace(fresh, folder / "notes.md")
                self.assertEqual(self.at(), "")

    def test_a_package_swapped_in_by_a_rename_refuses(self):
        os.rename(self.web, self.project / "apps" / "old")
        os.rename(self.spare.parents[3], self.web)
        self.assertIn("changed after that", self.at())

    def test_a_skill_folder_swapped_in_by_a_rename_refuses(self):
        os.rename(self.copy.parent, self.copy.parent.with_name("was"))
        os.rename(self.spare.parent, self.copy.parent)
        self.assertIn("changed after that", self.at())


@OFF_WINDOWS
class ATreeDatedAhead(NestedCase):
    """With real file times: a package and the folders above it dated ahead of the clock, as `unzip` or `rsync -a` can
    leave them."""

    def dated(self) -> None:
        ahead = time.time() + 13 * 3600
        for path in [self.copy, *list(self.copy.parents)[:5]]:
            os.utime(path, (ahead, ahead))

    def setUp(self):
        super().setUp()
        patch = mock.patch.object(skills.launch, "AHEAD_NS", 3 * 10**9)
        patch.start()
        self.addCleanup(patch.stop)
        self.dated()
        time.sleep(0.1)
        self.began(time.time())
        self.t, self.gap = time.time(), 0.01
        self.loads()
        time.sleep(0.1)

    def test_a_file_added_in_the_package_changes_nothing(self):
        (self.web / "new.ts").write_bytes(b"x")
        self.assertEqual(self.at(), "")

    def test_a_package_swapped_in_and_dated_ahead_too_refuses(self):
        os.rename(self.web, self.project / "apps" / "old")
        self.put(FORK.format("haiku").encode(), self.web / ".claude" / "skills", name="deploy")
        self.dated()
        self.assertIn("changed after that", self.at())


@OFF_WINDOWS
class ChurnAfterTheLoad(NestedCase):
    """With real file times and no margin: ordinary changes in and around the package after a load, the skill file
    untouched. A folder counts as moved only where no record shows it is the folder it was."""

    def setUp(self):
        super().setUp()
        (self.project / "package.json").write_text("{}")
        (self.web / "index.txt").write_text("x")
        self.spare = self.put(FORK.format("haiku").encode(), self.project / "apps" / "next" / ".claude" / "skills",
                              name="deploy")
        patch = mock.patch.object(skills, "LOAD_MARGIN", 0.0)
        patch.start()
        self.addCleanup(patch.stop)
        time.sleep(0.1)
        self.began(time.time())
        self.start()
        time.sleep(0.1)
        self.t, self.gap = time.time(), 0.01
        self.loads()
        time.sleep(0.1)

    def edited(self, path: Path) -> None:
        """An Edit by Claude Code, which writes a new file in place of the old one, and the hook after it."""
        fresh = path.with_name(path.name + ".tmp")
        fresh.write_text("y")
        os.replace(fresh, path)
        hooks.post_edit({"session_id": "s1", "cwd": str(self.project), "tool_name": "Edit",
                         "tool_input": {"file_path": str(path)}})

    def test_a_new_package_then_a_root_file_saved_by_a_rename_runs(self):
        (self.project / "apps" / "admin").mkdir()
        self.assertEqual(self.at(), "")
        self.edited(self.project / "package.json")
        self.assertEqual(self.at(), "")

    def test_an_edit_in_the_package_then_a_new_package_runs(self):
        self.edited(self.web / "index.txt")
        (self.project / "apps" / "admin").mkdir()
        self.assertEqual(self.at(), "")

    def test_a_new_file_in_the_package_a_call_then_a_note_beside_it_runs(self):
        (self.web / "README.md").write_text("x")
        self.assertEqual(self.at(), "")
        (self.project / "apps" / ".DS_Store").write_text("x")
        self.assertEqual(self.at(), "")

    def test_a_file_at_the_top_and_one_beside_the_repository_runs(self):
        (self.project / "notes.md").write_text("x")
        (self.project.parent / "clone").mkdir()
        self.assertEqual(self.at(), "")

    def test_a_package_or_skill_folder_swapped_in_still_refuses(self):
        self.edited(self.web / "index.txt")
        self.assertEqual(self.at(), "")
        os.rename(self.web, self.project / "apps" / "old")
        os.rename(self.spare.parents[3], self.web)
        self.assertIn("changed after that", self.at())

    def test_a_skill_folder_swapped_in_after_a_recorded_call_still_refuses(self):
        self.assertEqual(self.at(), "")
        os.rename(self.copy.parent, self.copy.parent.with_name("was"))
        os.rename(self.spare.parent, self.copy.parent)
        self.assertIn("changed after that", self.at())

    def checkout(self) -> None:
        """A `git checkout` after the load: a file in the package written anew and a package added beside it."""
        fresh = self.web / "index.tmp"
        fresh.write_text("y")
        os.replace(fresh, self.web / "index.txt")
        (self.project / "apps" / "admin").mkdir()

    def test_a_checkout_in_a_package_the_session_start_recorded_runs(self):
        self.checkout()
        self.assertEqual(self.at(), "")

    def test_without_a_record_an_edit_then_a_new_package_refuses(self):
        store.part_path("folder-records", os.environ["CLAUDE_PID"]).unlink()
        self.checkout()
        self.assertIn("changed after that", self.at())


class LinuxStartTimes:
    """Each read of the process start is up to 0.03 seconds late and differs from the last, as Linux reads it."""

    def began(self, when: float | None) -> None:
        self.when, step = when, itertools.count()
        patch = mock.patch.object(skills.launch, "started",
                                  lambda pid: None if when is None else when + next(step) % 300 / 10000)
        patch.start()
        self.addCleanup(patch.stop)


class ChurnAfterTheLoadWithLinuxStartTimes(LinuxStartTimes, ChurnAfterTheLoad):
    def test_one_process_keeps_one_record_entry(self):
        for _ in range(3):
            self.edited(self.web / "index.txt")
        self.assertEqual([path.name for path in store.data_dir().glob("folder-records-*.json")],
                         ["folder-records-499994242.json"])


class TheSearchIsKeptWithLinuxStartTimes(LinuxStartTimes, TheSearchIsKept):
    pass


@OFF_WINDOWS
class TheFolderRecords(NestedCase):
    """What a session start keeps of the start folder stays small, and a record goes once its process ends."""

    def records(self) -> dict:
        return {path.stem.rsplit("-", 1)[1]: json.loads(path.read_text())
                for path in store.data_dir().glob("folder-records-*.json")}

    def test_a_gone_process_record_goes_at_the_next_write(self):
        path = store.part_path("folder-records", "999")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"started": 5.0, "rows": [], "records": [{"at": 6.0, "ids": []}]}))
        with mock.patch.object(skills.launch, "started", lambda pid: self.when if pid == "499994242" else None):
            self.start()
        self.assertEqual(list(self.records()), ["499994242"])
        self.assertEqual(self.records()["499994242"]["started"], self.when)

    def test_the_start_keeps_a_few_top_folders_and_the_way_to_each_shallow_package(self):
        for name in ("a", "b", "c", "d"):
            (self.project / name).mkdir()
        deep = self.put(FORK.format("haiku").encode(), self.project / "x" / "y" / "z" / ".claude" / "skills",
                        name="deploy")
        with mock.patch.object(skills, "START_FOLDERS", 2):
            self.start()
        (entry,) = self.records().values()
        kept = {Path(entry["rows"][n][0]) for record in entry["records"] for n in record["ids"]}
        self.assertLessEqual(len([f for f in kept if f.parent == self.project]), 3)
        self.assertIn(self.web, kept)
        self.assertIn(self.folder(), kept)
        self.assertNotIn(deep.parents[3], kept)

    def test_a_start_with_many_folders_lists_only_some_of_them_and_still_finds_each_package_directly_in_it(self):
        packages = [self.project / f"p{n}" / ".claude" / "skills" for n in range(6)]
        for package in packages:
            package.mkdir(parents=True)
        with mock.patch.object(skills, "HOLDER_LISTS", 2), mock.patch.object(skills.os, "scandir", wraps=os.scandir) as listed:
            self.start()
        tops = [call.args[0] for call in listed.call_args_list if Path(call.args[0]).parent == self.project]
        self.assertEqual(len([top for top in tops if Path(top).name != ".claude"]), 2)
        (entry,) = self.records().values()
        self.assertLessEqual({str(package) for package in packages}, {row[0] for row in entry["rows"]})

    def test_a_folder_reached_through_a_link_or_gone_leaves_no_row_and_no_row_below_it(self):
        inside = self.project / "real" / "pkg" / "deep"
        inside.mkdir(parents=True)
        try:
            os.symlink(self.project / "real", self.project / "linked", target_is_directory=True)
        except OSError:
            self.skipTest("no links here")
        top = self.project
        taken = skills._snapshot([(top / "linked" / "pkg" / "deep", top), (top / "gone" / "pkg", top)])
        self.assertEqual(list(taken), [str(top)])
        self.assertEqual(set(skills._snapshot([(inside, top)])), {str(p) for p in (top, top / "real", inside.parent, inside)})

    def test_a_folder_is_read_after_each_one_in_it(self):
        inside = self.web / ".claude" / "skills"
        with mock.patch.object(skills.os, "lstat", wraps=os.lstat) as read:
            skills._snapshot([(self.web, self.project), (inside, self.project)])
        order = [Path(call.args[0]) for call in read.call_args_list]
        self.assertEqual(len(order), len(set(order)))
        for path in order:
            self.assertFalse(any(path in later.parents for later in order[order.index(path):]), path)

    def remember(self, taken: dict) -> None:
        with mock.patch.object(skills, "_snapshot", lambda chains: taken):
            skills.remember_chains([(self.project, None)])

    def test_each_record_reads_back_as_it_was_taken(self):
        # A folder swapped each time, and in the last record one folder whose parent was written apart from its siblings'.
        steps = [{"/s": [1, 2, 3, 40], "/s/a": [1, 5, 6, 7], "/s/b": [1, 8, 9, 7]},
                 {"/s": [1, 2, 3, 41], "/s/a": [1, 5, 6, 8], "/s/c": [1, 10, 11, 8]},
                 {"/s": [1, 2, 4, 41], "/s/a": [1, 5, 6, 9], "/s/b": [1, 8, 9, 8], "/s/c": [1, 12, 13, 8]}]
        for taken in steps:
            self.remember(taken)
        paths = ("/s", "/s/a", "/s/b", "/s/c")
        self.assertEqual([{path: record["folders"].get(path) for path in paths} for record in skills._records()],
                         [{path: taken.get(path) for path in paths} for taken in steps])

    def test_a_hook_reads_only_its_own_process_record(self):
        self.start()
        store.part_path("folder-records", "999").write_text(json.dumps({"started": self.when, "rows": [], "records": []}))
        with mock.patch.object(store, "load_state_file", wraps=store.load_state_file) as read:
            skills._records()
        self.assertEqual([call.args[0].name for call in read.call_args_list], ["folder-records-499994242.json"])

    def test_past_its_byte_cap_a_process_file_drops_middle_records_and_keeps_the_latest(self):
        with mock.patch.object(skills, "RECORDS_BYTES", 600):
            for n in range(12):
                self.remember({f"/s/t{n}-{i}": [1, 100 * n + i, 3, 4] for i in range(5)})
        self.assertLessEqual(store.part_path("folder-records", "499994242").stat().st_size, 600)
        self.assertLess(len(skills._records()), 12)
        self.assertEqual(skills._records()[0]["folders"].get("/s/t0-0"), [1, 0, 3, 4])
        self.assertFalse(any(record["folders"].get("/s/t6-0") for record in skills._records()))
        self.assertEqual(skills._records()[-1]["folders"].get("/s/t11-0"), [1, 1100, 3, 4])

    def test_a_start_folder_off_a_local_disk_looks_for_no_skills_folder(self):
        with mock.patch.object(skills, "_disk", lambda path: "smbfs"), \
                mock.patch.object(skills, "_shallow_skills", side_effect=AssertionError) as walk:
            self.start()
        self.assertEqual(walk.call_count, 0)
        (entry,) = self.records().values()
        kept = {Path(entry["rows"][n][0]) for record in entry["records"] for n in record["ids"]}
        self.assertIn(self.project, kept)


@OFF_WINDOWS
class AnActivePathsStartCopy(NestedCase):
    """A start skill with `paths` holds its name once the listing shows its plain line; before that a nested copy may."""

    def setUp(self):
        super().setUp()
        self.start_copy = self.put(PATHS.format("haiku").encode(), name="deploy")
        self.put(FORK.format("opus").encode(), self.web / ".claude" / "skills", name="deploy")

    def test_not_active_refuses(self):
        self.log.prompt(self.t)
        self.assertIn("`paths`", self.at())

    def test_active_runs(self):
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", "d"))
        self.assertEqual(self.at(), "")

    def test_active_then_a_nested_load_runs(self):
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", "d"))
        self.loads(names=["apps/web:deploy"], listed=[("apps/web:deploy", scoped())])
        self.assertEqual(self.at(), "")

    def test_a_nested_load_then_active_runs(self):
        self.loads()
        self.log.listing(self.t, ("deploy", "d"), ("apps/web:deploy", scoped()))
        self.assertEqual(self.at(), "")

    def test_active_with_a_nested_load_in_one_row_runs(self):
        self.log.prompt(self.t)
        self.loads(names=["apps/web:deploy"], listed=[("deploy", "d"), ("apps/web:deploy", scoped())])
        self.assertEqual(self.at(), "")

    def test_a_later_nested_line_that_may_hold_the_name_refuses(self):
        for at, line in enumerate((nested("apps/api"), scoped()[:-5] + "\u2026")):
            with self.subTest(line=line[-20:]):
                self.log = Log(Path(self.tmp.name) / "transcripts" / f"later{at}.jsonl")
                self.log.prompt(self.t)
                self.log.listing(self.t, ("deploy", "d"))
                self.log.listing(self.t + 1, ("apps/api:deploy", line))
                self.assertIn("`paths`", self.at())

    def test_a_nested_copy_listed_last_refuses(self):
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", "d"))
        self.log.listing(self.t + 1, ("deploy", nested()))
        self.assertIn("`paths`", self.at())

    def test_rows_from_an_earlier_process_refuse(self):
        self.log.prompt(self.when - 100)
        self.log.listing(self.when - 100, ("deploy", "d"))
        text = self.at()
        self.assertIn("`paths`", text)
        self.assertIn("This session was resumed", text)

    def test_an_earlier_row_with_another_line_gives_no_new_session_advice(self):
        self.log.prompt(self.when - 100)
        self.log.listing(self.when - 100, ("deploy", "another"))
        text = self.at()
        self.assertIn("`paths`", text)
        self.assertNotIn("resumed", text)

    def test_another_description_refuses(self):
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", "something else"))
        self.assertIn("`paths`", self.at())
        self.start_copy.write_bytes(PATHS.format("haiku").replace("description: d\n", "").encode())
        self.log.listing(self.t + 1, ("deploy", "y"))
        self.assertIn("`paths`", self.at())

    def test_the_line_is_built_as_claude_code_lists_it(self):
        # The listing gives `when_to_use` after the description, the body's first line where no description is set,
        # a folded description joined into one line, and < and > as entities (measured on 2.1.351 and 2.1.352).
        shapes = (("description: forked skill\nwhen_to_use: When the user asks to ship\n",
                   "forked skill - When the user asks to ship"),
                  ("", "Say PATHS-BODY."),
                  ("description: >\n  Deploy the\n  app now\n", "Deploy the app now"),
                  ("description: >-\n  Deploy the\n  app now\n", "Deploy the app now"),
                  ('description: "Deploy: the app"\n', "Deploy: the app"),
                  ("description: ship to <env>\n", "ship to &lt;env&gt;"))
        for at, (front, line) in enumerate(shapes):
            with self.subTest(line=line):
                self.start_copy.write_text(f"---\n{front}paths: \"src/**\"\ncontext: fork\nmodel: haiku\n---\n\nSay PATHS-BODY.\n")
                self.log = Log(Path(self.tmp.name) / "transcripts" / f"shape{at}.jsonl")
                self.log.prompt(self.t)
                self.log.listing(self.t, ("deploy", line))
                self.assertEqual(self.at(), "")

    def test_folded_blocks_and_a_heading_are_built_as_claude_code_lists_them(self):
        # Blank lines in a folded block give one space, a leading one none, `when_to_use: >` keeps a trailing space and a
        # body heading's opening hashes go (measured on 2.1.351 and 2.1.352).
        shapes = (("description: >\n  First para\n  line two\n\n  Second para\n", "x", "First para line two Second para"),
                  ("description: >\n  First para\n\n\n  Second para\n", "x", "First para Second para"),
                  ("description: >-\n  First para\n\n  Second para\n", "x", "First para Second para"),
                  ("description: >\n  One para\n\n", "x", "One para"),
                  ("description: Deploy it\nwhen_to_use: >\n  When the user\n  asks to ship\n", "x",
                   "Deploy it - When the user asks to ship "),
                  ("description: Deploy it\nwhen_to_use: >-\n  When the user\n  asks to ship\n", "x",
                   "Deploy it - When the user asks to ship"),
                  ("description: Deploy it\nwhen_to_use: >\n  When asked\n\n  or told\n", "x", "Deploy it - When asked or told "),
                  ("", "# Deploy helper\n\nBody.", "Deploy helper"),
                  ("", "## Two hashes", "Two hashes"),
                  ("", "####### Seven", "Seven"),
                  ("", "#   Wide gap", "Wide gap"),
                  ("", "# Closed heading #", "Closed heading #"),
                  ("", "#NoSpace here", "#NoSpace here"),
                  ("", "  # Indented heading", "Indented heading"),
                  ("", "#\tTab gap", "Tab gap"),
                  ("description: >\n\n  Leading blank\n", "x", "Leading blank"),
                  ("", "Say PATHS-BODY.", "Say PATHS-BODY."))
        for at, (front, body, line) in enumerate(shapes):
            with self.subTest(line=line):
                self.start_copy.write_text(f"---\n{front}paths: \"src/**\"\ncontext: fork\nmodel: haiku\n---\n{body}\n")
                self.log = Log(Path(self.tmp.name) / "transcripts" / f"fold{at}.jsonl")
                self.log.prompt(self.t)
                self.log.listing(self.t, ("deploy", line))
                self.assertEqual(self.at(), "")

    def test_a_heading_shape_not_measured_says_it_cant_match(self):
        for at, body in enumerate(("\t# Tab indent", "  #Indented", "###")):
            with self.subTest(body=body):
                self.start_copy.write_text(f"---\npaths: \"src/**\"\ncontext: fork\nmodel: haiku\n---\n{body}\n")
                self.log = Log(Path(self.tmp.name) / "transcripts" / f"odd{at}.jsonl")
                self.log.prompt(self.t)
                self.log.listing(self.t, ("deploy", body.strip().lstrip("#").strip() or "x"))
                self.assertIn("can't match", self.at())

    def test_its_own_line_cut_short_says_so(self):
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", "\u2026"))
        self.assertIn("can't match", self.at())

    def test_a_plain_line_the_router_cant_match_says_so(self):
        self.start_copy.write_text("---\ndescription: |2\n  Deploy\npaths: \"src/**\"\ncontext: fork\nmodel: haiku\n---\nx\n")
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", "Deploy"))
        text = self.at()
        self.assertIn("can't match", text)
        self.assertNotIn("until Claude Code works on", text)

    def test_every_other_start_copy_check_still_runs(self):
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", "d"))
        try:
            os.symlink(self.start_copy.parent, self.project / ".claude" / "skills" / "aaa", target_is_directory=True)
        except OSError:
            self.skipTest("no links here")
        self.assertIn("leads to the same file", self.at())


class AGatedBundledSkillTheListingShows(NestedCase):
    """A gated bundled skill holds its bare name over a nested copy once this process's listing gives its own line."""

    TURNS_ON = "turns it on"

    def listed(self, *entries: tuple[str, str], at: float | None = None) -> None:
        self.log.prompt(self.t if at is None else at)
        self.log.listing(self.t if at is None else at, ("deploy", nested()), *entries, initial=True)

    def bare(self, name: str, **extra) -> str:
        hook = {**self.hook(name), **extra}
        del hook["transcript_path"]
        out = hooks.pre_skill(hook)
        spec = (out or {}).get("hookSpecificOutput") or {}
        return spec.get("permissionDecisionReason", "") if spec.get("permissionDecision") == "deny" else ""

    def test_each_runs_inline_once_listed(self):
        for name, line in GATED.items():
            with self.subTest(name=name):
                self.assertIn(self.TURNS_ON, self.at(name))
                self.listed((name, line))
                self.assertEqual(self.at(name), "")
                self.t += 5

    def test_a_first_row_with_aliases_and_bare_names_still_shows_the_line(self):
        self.log.prompt(self.t)
        self.log.raw_listing(self.t, ["ship-local", "big:s001", "schedule", "deploy"],
                             f"- ship-local (ship): Commit\n- big:s001\n- schedule: {GATED['schedule']}\n- deploy: {nested()}",
                             initial=True)
        self.assertEqual(self.at("schedule"), "")

    def test_another_description_refuses(self):
        self.listed(("schedule", GATED["schedule"][:-1]))
        self.assertIn(self.TURNS_ON, self.at("schedule"))

    def test_a_nested_line_that_may_hold_the_name_refuses(self):
        cases = ((("schedule", GATED["schedule"]), ("schedule", nested())),
                 (("schedule", GATED["schedule"]), ("apps/api:schedule", nested("apps/api"))),
                 (("schedule", GATED["schedule"]), ("apps/web:schedule", scoped(name="schedule")[:-5] + "\u2026")))
        for at, (first, later) in enumerate(cases):
            with self.subTest(later=later[0]):
                self.log = Log(Path(self.tmp.name) / "transcripts" / f"gated{at}.jsonl")
                self.listed(first)
                self.log.listing(self.t + 1, later)
                self.assertIn(self.TURNS_ON, self.at("schedule"))

    def test_a_later_scoped_nested_line_still_runs(self):
        self.put(FORK.format("opus").encode(), self.web / ".claude" / "skills", name="plugin-authoring")
        self.listed(("plugin-authoring", GATED["plugin-authoring"]))
        self.loads(names=["apps/web:plugin-authoring"],
                   listed=[("apps/web:plugin-authoring", scoped(name="plugin-authoring"))])
        self.assertEqual(self.at("plugin-authoring"), "")

    def test_rows_from_an_earlier_process_refuse(self):
        self.listed(("schedule", GATED["schedule"]), at=self.when - 100)
        self.assertIn(self.TURNS_ON, self.at("schedule"))

    def test_a_start_copy_keeps_todays_verdict(self):
        self.listed(("schedule", GATED["schedule"]))
        for text in (FORK.format("haiku"), FORK.format("opus"), PATHS.format("haiku")):
            with self.subTest(text=text[:60]):
                copy = self.put(text.encode(), name="schedule")
                self.assertEqual(self.at("schedule"), self.bare("schedule"))
                shutil.rmtree(copy.parent)
        self.assertEqual(self.at("schedule"), "")

    def test_a_typed_command_is_unchanged(self):
        self.put(FORK.format("haiku").encode(), self.web / ".claude" / "skills", name="schedule")
        self.listed(("schedule", GATED["schedule"]))
        hook = {**self.hook("schedule"), "hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
                "command_name": "schedule", "command_args": "", "command_source": "projectSettings"}
        self.assertEqual(hooks.user_prompt(hook)["decision"], "block")

    def test_another_gated_name_with_a_plain_line_refuses(self):
        self.listed(("claude-in-chrome", "Automates your Chrome browser."))
        self.assertIn(self.TURNS_ON, self.at("claude-in-chrome"))
        self.assertEqual(self.at("schedule"), self.bare("schedule"))


if __name__ == "__main__":
    unittest.main()
