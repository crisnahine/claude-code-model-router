"""Under a limit without the mod, a nested skill runs where the session's transcript records when Claude Code loaded its
folder and its files are unchanged since then, a start skill held back by `paths` runs once the listing shows it
active, and so does a gated bundled skill whose own line the listing gives. The row shapes were measured on Claude Code 2.1.351 and 2.1.352 against a local endpoint."""
from __future__ import annotations

import datetime
import json
import os
import shutil
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

from test_session_plugins import FORK, SessionPluginCase
from modelrouter import hooks, skills, transcript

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
        return self.path if agent is None else self.path.with_suffix("") / "subagents" / f"agent-{agent}.jsonl"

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

    def loaded(self, at: float, folder: Path, rel: str, names: list[str], agent: str | None = None,
               parent: object = "last") -> str:
        return self.attach(at, {"type": "dynamic_skill", "skillDir": str(folder), "skillNames": names,
                                "displayPath": f"{rel}/.claude/skills"}, agent, parent)

    def read(self, at: float, folder: Path, rel: str, names: list[str], agent: str | None = None) -> float:
        """A Read in a package that loads its skills folder: the turn's last row, the call, its result and the load row.
        The time the turn began."""
        self.attach(at, {"type": "prompt_snapshot"}, agent)
        self.add(at + 0.2, {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "toolu_1", "name": "Read", "input": {"file_path": str(folder)}}]}}, agent)
        self.add(at + 0.3, {"type": "user", "toolUseResult": {}, "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "toolu_1", "content": "x"}]}}, agent)
        self.loaded(at + 0.35, folder, rel, names, agent)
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
        began = self.log.read(self.t, self.folder(rel), rel, names or ["deploy"], agent)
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

    def test_a_load_by_an_at_mention_dates_from_the_prompt(self):
        self.log.prompt(self.t, "look at @apps/web/index.txt")
        self.log.attach(self.t, {"type": "file"})
        self.log.loaded(self.t, self.folder(), "apps/web", ["deploy"])
        self.log.listing(self.t, ("deploy", nested()))
        self.assertEqual(self.at(), "")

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
                            (nested() + " x", "in a nested folder"), (nested("apps/api"), "no record of when")):
            with self.subTest(entry=entry):
                self.log.listing(self.t + 1, ("deploy", entry))
                self.assertIn(said, self.at())
        self.log.attach(self.t + 2, {"type": "skill_listing", "content": "- deploy: " + nested(),
                                     "names": ["deploy", "other"], "isInitial": False})
        self.assertIn("in a nested folder", self.at())
        self.log.listing(self.t + 3, ("deploy", nested()))
        self.assertEqual(self.at(), "")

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
        with mock.patch.object(transcript, "since", wraps=transcript.since) as read:
            self.assertEqual(self.at(), "")
            self.assertEqual(read.call_count, 0)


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
        self.assertIn("no record of when", self.at())

    def test_more_subagent_transcripts_than_are_read_refuse(self):
        self.loads(agent="a1")
        with mock.patch.object(skills, "LOAD_FILES", 0):
            self.assertIn("in a nested folder", self.at())


class TheLoadRecord(NestedCase):
    def test_a_folder_loaded_with_no_load_row_as_by_a_cd_refuses(self):
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", nested()), initial=True)
        text = self.at()
        self.assertIn("no record of when", text)
        self.assertIn("start Claude Code in apps/web", text)

    def test_a_listing_before_the_load_row_refuses(self):
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", nested()), initial=True)
        self.t += 5
        self.loads()
        self.assertIn("no record of when", self.at())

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
    def test_a_skill_file_changed_inside_the_margin_refuses(self):
        began = self.loads()
        os.utime(self.copy, (began - 1, began - 1))
        text = self.at()
        self.assertIn("changed after that", text)
        self.assertIn("restart Claude Code", text)
        os.utime(self.copy, (began - 3, began - 3))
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
        self.t = time.time()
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
        self.assertIn("`paths`", self.at())

    def test_another_description_refuses(self):
        self.log.prompt(self.t)
        self.log.listing(self.t, ("deploy", "something else"))
        self.assertIn("`paths`", self.at())
        self.start_copy.write_bytes(PATHS.format("haiku").replace("description: d\n", "").encode())
        self.log.listing(self.t + 1, ("deploy", "x"))
        self.assertIn("`paths`", self.at())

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
