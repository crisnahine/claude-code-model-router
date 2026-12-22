"""The folders a skill or command lookup reads, as Claude Code walks them: the home folder, links, drive roots,
linked worktrees and a hook cwd outside the launch folder."""
from __future__ import annotations

import json
import os
import shutil
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import test_skill_forks as tsf
from support import SLOWDOWN, Sandbox
from modelrouter import agents, config as cfg, hooks, settings, skills, store

# What JavaScript's trim() takes, and what it keeps that Python's strip() takes or that looks like a space.
JS_TRIMS = "\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029" \
    "\u202f\u205f\u3000\ufeff"
JS_KEEPS = "\x1c\x1d\x1e\x1f\x85\u180e\u200b\u2060"


class SkillWalkEdges(tsf.SkillCase):
    def at_home(self, home: Path):
        # HOME for POSIX, USERPROFILE for Windows; the Claude config folder stays elsewhere
        return mock.patch.dict(os.environ, {"HOME": str(home), "USERPROFILE": str(home)})

    def test_the_home_folder_is_left_out_of_a_project_chain(self):
        self.options(max_tier="sonnet")
        self.held()
        base = Path(self.tmp.name)
        proj = base / "h" / "proj"
        proj.mkdir(parents=True)
        self.put("context: fork\nmodel: opus\n", base / "h" / ".claude" / "skills", name="deploy")
        (base / "h" / ".git").mkdir()  # a dotfiles repository in the home folder
        with self.at_home(base / "h"), mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(proj)}):
            self.assertEqual(cfg._skill_walk(proj), [proj])
            self.assertFalse(self.denied(proj))

    def test_a_home_folder_reached_through_a_link_is_still_the_home_folder(self):
        base = Path(self.tmp.name)
        real, link = base / "real", base / "link"
        (real / "proj").mkdir(parents=True)
        try:
            os.symlink(real, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("no links here")
        if link.resolve() != real.resolve():
            self.skipTest("links not followed here (Wine)")
        with self.at_home(link):
            self.assertEqual(cfg._skill_walk(real / "proj"), [real / "proj"])
            self.assertEqual(cfg._skill_walk(link / "proj"), [link / "proj"])

    def test_a_session_started_in_the_home_folder_reads_its_own_folder(self):
        self.options(max_tier="sonnet")
        base = Path(self.tmp.name)
        self.put("context: fork\nmodel: opus\n", self.project / ".claude" / "skills", name="deploy")
        with self.at_home(self.project), mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project)}):
            self.assertEqual(cfg._skill_walk(self.project), [self.project])
            self.assertEqual(cfg.skill_folders(self.project), [self.project])
            self.assertTrue(self.denied(self.project))

    def test_with_no_repository_the_walk_from_outside_the_home_folder_ends_at_the_filesystem_root(self):
        proj = Path(self.tmp.name) / "a" / "b"
        proj.mkdir(parents=True)
        above = [proj, *proj.parents]
        stop = next((i for i, f in enumerate(above) if (f / ".git").exists()), len(above) - 1)
        with self.at_home(Path(self.tmp.name) / "elsewhere"):
            self.assertEqual(cfg._skill_walk(proj), above[:stop + 1])

    def test_git_link_files_are_trimmed_and_bounded_as_claude_code_reads_them(self):
        main = Path(self.tmp.name) / "main"
        (main / "common" / "worktrees" / "w1").mkdir(parents=True)
        tree = Path(self.tmp.name) / "tree"
        tree.mkdir()
        gitdir = str(main / "common" / "worktrees" / "w1").encode("utf-8")
        bom = "\ufeff".encode("utf-8")
        cases = (
            (b" " * 5000 + b"gitdir: " + gitdir + b" " * 5000, b"../..\n", main / "common"),
            (bom + b"gitdir: " + gitdir + b"\n", bom + b"../..\n", main / "common"),
            (b"gitdir:" + bom + gitdir + b"\r\n", b"\t../..\t\n", main / "common"),
            (b"gitdir: " + gitdir + b" " * (1 << 20), b"../..\n", None),
            (b"gitdir: " + gitdir + b"\n", b"../.." + b" " * (1 << 20), None),
        )
        for git, common, want in cases:
            with self.subTest(git=git[:12], common=common[:8], want=want):
                (tree / ".git").write_bytes(git)
                (main / "common" / "worktrees" / "w1" / "commondir").write_bytes(common)
                self.assertEqual(cfg.main_checkout(tree), want)

    def test_a_session_in_the_home_folder_walks_no_folder_below_it(self):
        self.options(max_tier="sonnet")
        self.held()
        self.put("context: fork\nmodel: opus\n", self.project / "apps" / "web" / ".claude" / "skills", name="deploy")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project)}):
            self.assertTrue(self.denied(self.project))
            with self.at_home(self.project):
                self.assertFalse(self.denied(self.project))

    def test_a_git_fifo_or_a_broken_link_does_not_stop_the_walk(self):
        proj = Path(self.tmp.name) / "up" / "proj"
        proj.mkdir(parents=True)
        (proj.parent / ".git").mkdir()
        kinds = ["missing"]
        if hasattr(os, "mkfifo"):
            kinds.append("fifo")
        try:
            os.symlink(proj / "nowhere", proj / "probe-link")
            os.unlink(proj / "probe-link")
            kinds.append("broken link")
        except (OSError, NotImplementedError):
            pass
        for kind in kinds:
            with self.subTest(kind=kind):
                if os.path.lexists(proj / ".git"):
                    os.unlink(proj / ".git")
                if kind == "fifo":
                    os.mkfifo(proj / ".git")
                elif kind == "broken link":
                    os.symlink(proj / "nowhere", proj / ".git")
                with self.at_home(Path(self.tmp.name) / "elsewhere"):
                    self.assertEqual(cfg._skill_walk(proj), [proj, proj.parent])

    def test_a_drive_or_filesystem_root_is_a_chain_of_one(self):
        root = Path(Path.cwd().anchor)
        self.assertEqual(cfg._skill_walk(root), [root])


def linked_worktree(main: Path, text_for) -> Path:
    """A worktree of `main` at .claude/worktrees/w1, its .git file holding text_for(gitdir, tree)."""
    (main / ".git" / "worktrees" / "w1").mkdir(parents=True)
    (main / ".git" / "worktrees" / "w1" / "commondir").write_bytes(b"../..\n")
    tree = main / ".claude" / "worktrees" / "w1"
    tree.mkdir(parents=True)
    (tree / ".git").write_bytes(text_for(main / ".git" / "worktrees" / "w1", tree))
    return tree


class MainCheckoutEdges(tsf.SkillCase):
    def test_the_gitdir_as_git_writes_it_on_any_system(self):
        spellings = {
            "str": lambda gd, tree: b"gitdir: " + str(gd).encode() + b"\n",
            "posix": lambda gd, tree: b"gitdir: " + gd.as_posix().encode() + b"\n",
            "relative": lambda gd, tree: b"gitdir: " + os.path.relpath(gd, tree).replace(os.sep, "/").encode() + b"\n",
            "crlf": lambda gd, tree: b"gitdir: " + gd.as_posix().encode() + b"\r\n",
            "no newline": lambda gd, tree: b"gitdir: " + gd.as_posix().encode(),
            "spaces": lambda gd, tree: b"gitdir:   " + gd.as_posix().encode() + b"  \n",
        }
        for label, text_for in spellings.items():
            with self.subTest(label=label):
                tree = linked_worktree(self.project, text_for)
                self.assertEqual(cfg.main_checkout(tree), self.project)
                shutil.rmtree(self.project / ".git")
                shutil.rmtree(self.project / ".claude")

    def test_a_git_file_it_can_not_read_names_no_main_checkout(self):
        folder = self.project / "sub"
        folder.mkdir()
        (self.project / ".git" / "worktrees" / "w1").mkdir(parents=True)
        (self.project / ".git" / "worktrees" / "w1" / "commondir").write_bytes(b"../..\n")
        real = (self.project / ".git" / "worktrees" / "w1").as_posix().encode()
        for text in (b"gitdir: \xff" + real, b"gitdir: " + real + b"\0x", b"gitdir " + real, b"GITDIR: " + real, b"gitdir:"):
            with self.subTest(text=text):
                (folder / ".git").write_bytes(text)
                self.assertIsNone(cfg.main_checkout(folder))

    def test_a_long_gitdir_line_reads(self):
        deep = self.project
        for _ in range(3):
            deep = deep / ("d" * 90)
        gd = deep / ".git" / "worktrees" / "w1"
        gd.mkdir(parents=True)
        (gd / "commondir").write_bytes(b"../..\n")
        tree = deep / "t"
        tree.mkdir()
        (tree / ".git").write_bytes(b"gitdir: " + gd.as_posix().encode() + b"\n")
        self.assertGreater(len(gd.as_posix()), 270)
        self.assertEqual(cfg.main_checkout(tree), deep)


class FoldersTheLookupReads(tsf.SkillCase):
    FORK = "context: fork\nmodel: opus\n"

    def reason(self, cwd: Path, name: str = "deploy") -> str:
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(cwd), "tool_name": "Skill", "tool_input": {"skill": name}})
        spec = (out or {}).get("hookSpecificOutput") or {}
        return spec.get("permissionDecisionReason", "") if spec.get("permissionDecision") == "deny" else ""

    def worktree(self, relative: bool = False) -> Path:
        def text_for(gd: Path, tree: Path) -> bytes:
            text = os.path.relpath(gd, tree).replace(os.sep, "/") if relative else str(gd)
            return b"gitdir: " + text.encode("utf-8") + b"\n"
        return linked_worktree(self.project, text_for)

    def test_a_relative_gitdir_reads_the_main_checkouts_skills(self):
        self.options(max_tier="sonnet")
        tree = self.worktree(relative=True)
        self.put(self.FORK, name="deploy")
        self.assertEqual(cfg.main_checkout(tree), self.project)
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.assertTrue(self.reason(tree))

    def test_a_worktrees_main_skills_are_read_from_a_folder_below_its_root(self):
        self.options(max_tier="sonnet")
        tree = self.worktree()
        web = tree / "apps" / "web"
        web.mkdir(parents=True)
        self.put(self.FORK, name="deploy")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(web)}):
            self.assertTrue(self.reason(web))
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.assertTrue(self.reason(web))  # cwd moved below the start folder

    def test_a_worktree_root_another_user_owns_still_reads_its_main_checkouts_skills(self):
        self.options(max_tier="sonnet")
        tree = self.worktree()
        web = tree / "apps" / "web"
        web.mkdir(parents=True)
        self.put(self.FORK, name="deploy")
        with mock.patch.object(skills.cfg, "_mine", lambda path: False), \
                mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(web)}):
            self.assertTrue(self.reason(web))

    def test_a_worktrees_own_commands_folder_alone_does_not_hide_the_main_checkouts_skills(self):
        self.options(max_tier="sonnet")
        tree = self.worktree()
        (tree / ".claude" / "commands").mkdir(parents=True)
        self.put(self.FORK, name="deploy")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.assertTrue(self.reason(tree))

    def test_a_worktrees_own_skills_folder_alone_does_not_hide_the_main_checkouts_commands(self):
        self.options(max_tier="sonnet")
        tree = self.worktree()
        (tree / ".claude" / "skills").mkdir(parents=True)
        (self.project / ".claude" / "commands").mkdir(parents=True)
        (self.project / ".claude" / "commands" / "ship.md").write_bytes(b"---\ncontext: fork\nmodel: opus\n---\nBody\n")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.assertTrue(self.reason(tree, "ship"))

    def test_a_main_checkouts_skill_is_a_project_skill(self):
        # no max_tier: only a project skill is held to the session's model
        tree = self.worktree()
        self.put(self.FORK, name="deploy")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.assertTrue(self.reason(tree))
        self.assertTrue(self.reason(self.project))  # same skill read straight from the main checkout: the control

    def test_a_colon_command_in_the_main_checkout_is_read(self):
        self.options(max_tier="sonnet")
        tree = self.worktree()
        folder = self.project / ".claude" / "commands" / "apps"
        folder.mkdir(parents=True)
        (folder / "deploy.md").write_bytes(b"---\ncontext: fork\nmodel: opus\n---\nBody\n")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.assertTrue(self.reason(tree, "apps:deploy"))

    def test_a_colon_named_skill_in_the_main_checkout_is_read(self):
        self.options(max_tier="sonnet")
        tree = self.worktree()
        (tree / ".claude" / "commands").mkdir(parents=True)
        path = self.project / ".claude" / "skills" / "x" / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"---\nname: apps:deploy\ndescription: d\ncontext: fork\nmodel: opus\n---\nBody\n")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.assertTrue(self.reason(tree, "apps:deploy"))

    def test_a_main_checkouts_exact_skill_does_not_settle_the_lookup(self):
        tree = self.worktree()
        self.put("effort: high\n", name="eff")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.assertEqual(self.walks("eff", tree)[0], 1)

    def test_a_settled_lookup_still_reads_a_personal_skill_of_the_name(self):
        self.options(max_tier="sonnet")
        (self.project / ".git").mkdir()
        self.put("effort: high\n", name="deploy")
        self.put(self.FORK, self.home / "skills", name="deploy")
        self.assertTrue(self.reason(self.project))

    def test_a_cwd_outside_the_launch_repository_still_reads_the_launch_folders(self):
        self.options(max_tier="sonnet")
        (self.project / ".git").mkdir()
        self.put(self.FORK, name="deploy")
        other = Path(self.tmp.name) / "other"
        other.mkdir()
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project)}):
            self.assertTrue(self.reason(other))

    def test_a_cwd_outside_the_launch_repository_reads_its_own_folders_too(self):
        self.options(max_tier="sonnet")
        (self.project / ".git").mkdir()
        other = Path(self.tmp.name) / "other"
        self.put(self.FORK, other / ".claude" / "skills", name="deploy")
        (other / ".git").mkdir()
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project)}):
            self.assertTrue(self.reason(other))

    def test_the_start_folders_skill_runs_over_a_nested_twin_with_the_hooks_cwd_beside_the_twin(self):
        # A skill folder of exactly the name in the start folder runs over a nested one (skills.md), wherever a `cd` went.
        self.options(max_tier="sonnet")
        (self.project / ".git").mkdir()
        web = self.project / "apps" / "web"
        self.put("context: fork\nmodel: haiku\n", web / ".claude" / "skills", name="deploy")
        self.put(self.FORK, name="deploy")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project)}):
            self.assertIn("opus", self.reason(web))

    def test_a_launch_repository_another_user_owns_still_settles_a_root_skill(self):
        (self.project / ".git").mkdir()
        web = self.project / "apps" / "web"
        web.mkdir(parents=True)
        self.put("effort: high\n", name="eff")
        with mock.patch.object(skills.cfg, "_mine", lambda path: False), \
                mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(web)}):
            self.assertEqual(self.walks("eff", web)[0], 0)

    def test_a_main_checkouts_command_is_a_project_command(self):
        tree = self.worktree()
        (self.project / ".claude" / "commands").mkdir(parents=True)
        (self.project / ".claude" / "commands" / "ship.md").write_bytes(b"---\ncontext: fork\nmodel: opus\n---\nBody\n")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(tree)}):
            self.assertTrue(self.reason(tree, "ship"))

    def test_a_launch_repository_another_user_owns_is_read_from_a_cwd_outside_it(self):
        self.options(max_tier="sonnet")
        (self.project / ".git").mkdir()
        self.put(self.FORK, name="deploy")
        web = self.project / "apps" / "web"
        web.mkdir(parents=True)
        other = Path(self.tmp.name) / "other"
        other.mkdir()
        with mock.patch.object(skills.cfg, "_mine", lambda path: False), \
                mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(web)}):
            self.assertTrue(self.reason(other))

    def test_a_cwd_outside_the_launch_folder_with_no_repository_reads_the_folders_above_it(self):
        self.options(max_tier="sonnet")
        self.put(self.FORK, name="deploy")  # project/.claude/skills, no .git anywhere
        web = self.project / "apps" / "web"
        web.mkdir(parents=True)
        other = Path(self.tmp.name) / "other"
        other.mkdir()
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(other)}):
            self.assertTrue(self.reason(web))


class WindowsSpellings(Sandbox):
    def test_home_spelled_in_another_case(self):
        base = Path(self.tmp.name)
        proj = base / "HomeDir" / "proj"
        proj.mkdir(parents=True)
        other = base / "homedir"
        if os.name != "nt" or not other.exists():
            self.skipTest("Windows, which folds case")
        with mock.patch.dict(os.environ, {"HOME": str(other), "USERPROFILE": str(other)}):
            chain = cfg._skill_walk(proj)
        self.assertEqual(chain, [proj])

    @unittest.skipUnless(os.name == "nt", "Windows paths")
    def test_drive_roots(self):
        for root in (Path("C:/"), Path("C:\\")):
            with self.subTest(root=str(root)):
                self.assertEqual(cfg._skill_walk(root), [root])

    def test_a_short_name_spelling_of_the_home_folder(self):
        # the Windows runner's temp folder sits under C:\Users\RUNNER~1; resolve() expands it to the real name
        home = Path.home()
        proj = Path(self.tmp.name) / "p"
        proj.mkdir()
        chain = cfg._skill_walk(proj)
        self.assertEqual(chain[0], proj)
        self.assertNotIn(home.resolve(), [c.resolve() for c in chain])

    @unittest.skipUnless(os.name == "nt", "Windows paths")
    def test_gitdir_with_a_drive_letter_and_forward_slashes(self):
        main = Path(self.tmp.name) / "main"
        (main / ".git" / "worktrees" / "w1").mkdir(parents=True)
        (main / ".git" / "worktrees" / "w1" / "commondir").write_bytes(b"../..\n")
        tree = main / "t"
        tree.mkdir()
        text = (main / ".git" / "worktrees" / "w1").as_posix()
        for line in (text, text.replace("/", "\\"), os.path.relpath(main / ".git" / "worktrees" / "w1", tree).replace("\\", "/")):
            with self.subTest(line=line):
                (tree / ".git").write_bytes(b"gitdir: " + line.encode() + b"\n")
                self.assertEqual(cfg.main_checkout(tree), main)


class HomeThatCanNotBeFound(tsf.SkillCase):
    def repo(self):
        (self.project / ".git").mkdir()
        web = self.project / "apps" / "web"
        web.mkdir(parents=True)
        return web, [web, web.parent, self.project]

    def test_every_way_the_home_folder_fails_leaves_both_walks_whole(self):
        web, whole = self.repo()
        for error in (OSError("x"), RuntimeError("x"), KeyError("x")):
            with self.subTest(error=type(error).__name__), mock.patch.object(Path, "home", side_effect=error):
                self.assertEqual(cfg._skill_walk(web), whole)
                self.assertEqual(cfg._walk_up(web), whole)
                self.assertEqual(cfg._skill_walk(web, keep=False), whole)

    def test_a_home_that_resolves_with_an_error_leaves_both_walks_whole(self):
        web, whole = self.repo()
        broken = mock.Mock(resolve=mock.Mock(side_effect=RuntimeError("loop")))
        with mock.patch.object(Path, "home", return_value=broken):
            self.assertEqual(cfg._skill_walk(web), whole)
            self.assertEqual(cfg._walk_up(web), whole)

    def test_a_failed_home_stops_the_walk_nowhere_it_should_not(self):
        (self.project / "apps" / "web").mkdir(parents=True)
        web = self.project / "apps" / "web"
        with mock.patch.object(Path, "home", side_effect=RuntimeError("x")):
            chain = cfg._skill_walk(web)
        above = [web, *web.parents]
        stop = next((i for i, f in enumerate(above) if (f / ".git").is_dir() or (f / ".git").is_file()), len(above) - 1)
        self.assertEqual(chain, above[:stop + 1])


class TheProjectWalkLeavesTheHomeFolderOut(tsf.SkillCase):
    def at_home(self, home):
        return mock.patch.dict(os.environ, {"HOME": str(home), "USERPROFILE": str(home)})

    def test_a_repository_in_the_home_folder_is_not_a_project_root(self):
        base = Path(self.tmp.name)
        proj = base / "h" / "proj"
        proj.mkdir(parents=True)
        (base / "h" / ".git").mkdir()
        with self.at_home(base / "h"):
            self.assertEqual(cfg._walk_up(proj), [proj])
            self.assertEqual(cfg._up_to_root(proj), [proj])

    def test_the_home_folder_is_left_out_when_reached_through_a_link(self):
        base = Path(self.tmp.name)
        real, link = base / "real", base / "link"
        (real / "proj").mkdir(parents=True)
        (real / ".git").mkdir()
        try:
            os.symlink(real, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("no links here")
        if link.resolve() != real.resolve():
            self.skipTest("links not followed here")
        with self.at_home(link):
            self.assertEqual(cfg._walk_up(real / "proj"), [real / "proj"])
            self.assertEqual(cfg._walk_up(link / "proj"), [link / "proj"])


class SkillFoldersAtTheHomeFolder(tsf.SkillCase):
    def test_a_cwd_that_is_the_home_folder_is_read_with_or_without_a_launch_folder(self):
        home = Path(self.tmp.name) / "h"
        home.mkdir()
        other = Path(self.tmp.name) / "other"
        other.mkdir()
        with mock.patch.dict(os.environ, {"HOME": str(home), "USERPROFILE": str(home)}):
            os.environ.pop("CLAUDE_PROJECT_DIR", None)
            self.assertEqual(cfg.skill_folders(home), [home])
            os.environ["CLAUDE_PROJECT_DIR"] = str(other)
            self.assertIn(home, cfg.skill_folders(home))

    def test_a_launch_in_the_home_folder_still_reads_it_from_a_cwd_below(self):
        home = Path(self.tmp.name) / "h"
        (home / "proj").mkdir(parents=True)
        with mock.patch.dict(os.environ, {"HOME": str(home), "USERPROFILE": str(home), "CLAUDE_PROJECT_DIR": str(home)}):
            self.assertEqual(cfg.skill_folders(home / "proj"), [home / "proj", home])


def opus_agent(folder: Path, name: str = "general-purpose") -> None:
    (folder / ".claude" / "agents").mkdir(parents=True, exist_ok=True)
    (folder / ".claude" / "agents" / f"{name}.md").write_bytes(
        f"---\nname: {name}\ndescription: d\nmodel: opus\n---\nDo it.\n".encode("utf-8"))


class LinkedCheckoutCase(tsf.SkillCase):
    def link(self, main: Path, name: str = ".git", commondir: bytes = b"../..\n", tree: Path | None = None) -> Path:
        gd = main / name / "worktrees" / "w1"
        gd.mkdir(parents=True)
        (gd / "commondir").write_bytes(commondir)
        tree = tree or (Path(self.tmp.name) / "tree")
        tree.mkdir(parents=True, exist_ok=True)
        (tree / ".git").write_bytes(b"gitdir: " + str(gd).encode() + b"\n")
        return tree

    def launched(self, folder: Path):
        home = Path(self.tmp.name) / "elsewhere"
        return mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(folder), "HOME": str(home), "USERPROFILE": str(home)})


class MainCheckoutReads(LinkedCheckoutCase):
    def test_a_fifo_for_the_git_file_does_not_hang_the_hook(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("no fifos")
        folder = Path(self.tmp.name) / "f"
        folder.mkdir()
        os.mkfifo(folder / ".git")
        out = []
        thread = threading.Thread(target=lambda: out.append(cfg.main_checkout(folder)), daemon=True)
        thread.start()
        thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(out, [None])

    def test_a_commondir_longer_than_the_first_few_bytes_reads(self):
        main = Path(self.tmp.name) / ("m" * 100)
        tree = self.link(main, commondir=str(main / ".git").encode() + b"\n")
        self.assertGreater(len(str(main / ".git")), 64)
        self.assertEqual(cfg.main_checkout(tree), main)

    def test_a_main_checkout_with_spaces_in_its_path_reads(self):
        main = Path(self.tmp.name) / "my project"
        for commondir in (b"../..\n", str(main / ".git").encode() + b"\n"):
            with self.subTest(commondir=commondir):
                tree = self.link(main, commondir=commondir, tree=Path(self.tmp.name) / "my tree")
                self.assertEqual(cfg.main_checkout(tree), main)
                (tree / ".git").unlink()
                shutil.rmtree(main)

    def test_a_nul_late_in_the_commondir_line_names_nothing(self):
        main = Path(self.tmp.name) / "main"
        tree = self.link(main, commondir=b"../.." + b"/x" * 30 + b"\0y/.git\n")
        self.assertIsNone(cfg.main_checkout(tree))

    def test_a_common_directory_with_a_dot_name_that_is_not_git_is_read_itself(self):
        main = Path(self.tmp.name) / "main"
        for name in (".bare", ".git.bare", "git"):
            with self.subTest(name=name):
                tree = self.link(main, name=name, tree=Path(self.tmp.name) / f"t{name}")
                self.assertEqual(cfg.main_checkout(tree), main / name)


class GitLinkFilesReadAsClaudeCodeReadsThem(tsf.SkillCase):
    def link(self, git: bytes, common: bytes) -> Path:
        main = Path(self.tmp.name) / "main"
        gd = main / "common" / "worktrees" / "w1"
        gd.mkdir(parents=True, exist_ok=True)
        (gd / "commondir").write_bytes(common)
        tree = Path(self.tmp.name) / "tree"
        tree.mkdir(exist_ok=True)
        (tree / ".git").write_bytes(git.replace(b"GD", str(gd).encode()))
        self.gd, self.main = gd, main
        return tree

    def test_every_javascript_space_is_trimmed_from_both_files_and_after_the_colon(self):
        for ch in JS_TRIMS:
            with self.subTest(ch=hex(ord(ch))):
                c = ch.encode("utf-8")
                tree = self.link(c * 2 + b"gitdir:" + c + b"GD" + c * 2, c + b"../.." + c)
                self.assertEqual(cfg.main_checkout(tree), self.main / "common")

    def test_what_javascript_does_not_trim_stays_on_the_commondir_line(self):
        for ch in JS_KEEPS:
            with self.subTest(ch=hex(ord(ch))):
                tree = self.link(b"gitdir: GD\n", b"../.." + ch.encode("utf-8") + b"\n")
                want = Path(os.path.normpath(self.gd / ("../.." + ch)))
                self.assertEqual(cfg.main_checkout(tree), want)

    def test_the_size_bound_is_exactly_one_mebibyte(self):
        gd = str(Path(self.tmp.name) / "main" / "common" / "worktrees" / "w1").encode()
        for size, ok in (((1 << 20) - 1, True), (1 << 20, True), ((1 << 20) + 1, False)):
            line = b"gitdir: " + gd
            for which in ("git", "commondir"):
                with self.subTest(size=size, file=which):
                    if which == "git":
                        tree = self.link(line + b" " * (size - len(line)), b"../..\n")
                    else:
                        tree = self.link(b"gitdir: GD\n", b"../.." + b" " * (size - 5))
                    self.assertEqual(cfg.main_checkout(tree), self.main / "common" if ok else None)

    def test_bytes_that_are_not_utf_8_in_the_commondir_read_as_the_replacement_character(self):
        tree = self.link(b"gitdir: GD\n", b"../..\xff\n")
        self.assertEqual(cfg.main_checkout(tree), Path(os.path.normpath(self.gd / "../..\ufffd")))


class AFolderThatCanNotResolve(tsf.SkillCase):
    def test_a_folder_that_can_not_resolve_by_either_error_leaves_the_project_walk_at_its_start(self):
        (self.project / ".git").mkdir()
        web = self.project / "apps" / "web"
        web.mkdir(parents=True)
        real = cfg.Path.resolve
        for error in (OSError("denied"), RuntimeError("loop")):
            def resolve(me, *a, **k):
                if me == self.project:
                    raise error
                return real(me, *a, **k)
            with self.subTest(error=type(error).__name__), mock.patch.object(Path, "resolve", resolve):
                self.assertEqual(cfg._walk_up(web), [web])
                self.assertEqual(cfg._skill_walk(web), [web, web.parent])


class AForkSkillsAgentIsReadWhereClaudeCodeLoadsAgents(LinkedCheckoutCase):
    def setUp(self):
        super().setUp()
        self.options(max_tier="sonnet")
        self.sub = self.project / "sub"
        self.put("context: fork\n", self.sub / ".claude" / "skills", name="deploy")

    def test_an_agent_file_above_a_launch_folder_with_no_repository_is_read(self):
        opus_agent(self.project)
        with self.launched(self.sub):
            self.assertTrue(self.denied(self.sub))

    def test_an_agent_file_above_a_git_fifo_is_read(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("no FIFOs here")
        (self.project / ".git").mkdir()
        os.mkfifo(self.sub / ".git")
        opus_agent(self.project)
        with self.launched(self.sub):
            self.assertTrue(self.denied(self.sub))

    def test_a_git_folder_at_the_launch_folder_ends_the_agent_walk_as_it_ends_claude_codes(self):
        (self.sub / ".git").mkdir()
        opus_agent(self.project)
        with self.launched(self.sub):
            self.assertFalse(self.denied(self.sub))

    def test_a_linked_worktree_with_no_agents_folder_reads_its_main_checkouts(self):
        main = Path(self.tmp.name) / "main"
        self.link(main, tree=self.sub)
        opus_agent(main)
        with self.launched(self.sub):
            self.assertEqual(cfg.main_checkout(self.sub), main)
            self.assertTrue(self.denied(self.sub))
            opus_agent(self.sub, name="other")
            self.assertFalse(self.denied(self.sub))


class AForkSkillsAgentFromWhereClaudeCodeRanksAgents(tsf.SkillCase):
    def setUp(self):
        super().setUp()
        self.options(max_tier="sonnet")
        self.put("context: fork\nagent: reviewer\n", name="deploy")

    def agent(self, folder: Path, model: str) -> None:
        (folder / ".claude" / "agents").mkdir(parents=True, exist_ok=True)
        (folder / ".claude" / "agents" / "reviewer.md").write_bytes(
            f"---\nname: reviewer\ndescription: d\nmodel: {model}\n---\nDo it.\n".encode("utf-8"))

    def denied(self, *argv: str, cwd: Path | None = None) -> bool:
        # The mod runs, so the skill file the test made after the start it sets doesn't refuse by its own times.
        with mock.patch.object(skills.launch, "argv", lambda pid: ["claude", *argv]), \
                mock.patch("modelrouter.session.mod_runs", lambda *args: True, create=True):
            out = hooks.pre_skill({"session_id": "s1", "cwd": str(cwd or self.project), "tool_name": "Skill",
                                   "tool_input": {"skill": "deploy"}})
        return bool(out) and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    def file(self, name: str, body: bytes | dict) -> str:
        (self.project / name).write_bytes(body if isinstance(body, bytes) else json.dumps(body).encode("utf-8"))
        return name

    def test_an_added_folders_agent_is_read(self):
        extra = Path(self.tmp.name) / "extra"
        self.agent(extra, "sonnet")
        self.assertFalse(self.denied("--add-dir", str(extra)))
        self.agent(extra, "opus")
        self.assertTrue(self.denied("--add-dir", str(extra)))

    def listing(self, holder: Path, *names: str) -> Path:
        """The settings.local.json of `holder`, listing `names` in `permissions.additionalDirectories`."""
        path = holder / ".claude" / "settings.local.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(json.dumps({"permissions": {"additionalDirectories": list(names)}}).encode("utf-8"))
        return path

    def test_the_agent_of_a_folder_a_local_settings_file_lists_is_read_from_where_the_session_started(self):
        extra, sub, deep = Path(self.tmp.name) / "extra", self.project / "sub", self.project / "a" / "b" / "c"
        (self.project / ".git").mkdir()
        sub.mkdir()
        deep.mkdir(parents=True)
        # The repository root's file, which Windows leaves with the root's own sessions, then the starting folder's.
        for holder in (sub,) if os.name == "nt" else (self.project, sub):
            for name in (str(extra), "../../extra"):
                with self.subTest(holder=holder.name, name=name), mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(sub)}):
                    path = self.listing(holder, name)
                    self.agent(extra, "opus")
                    self.assertTrue(self.denied(cwd=deep))
                    self.agent(extra, "sonnet")
                    self.assertFalse(self.denied(cwd=deep))
                    path.unlink()

    def test_a_folder_listed_where_the_session_may_have_moved_to_is_read_too(self):
        extra, other = Path(self.tmp.name) / "extra", Path(self.tmp.name) / "other"
        (self.project / ".git").mkdir()
        (other / ".git").mkdir(parents=True)
        self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills", name="far")
        self.listing(other, "../extra")
        call = {"session_id": "s1", "cwd": str(other), "tool_name": "Skill", "tool_input": {"skill": "far"}}
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project / "x" / "y")}):
            self.assertEqual(hooks.pre_skill(call)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_a_listed_folders_agent_ranks_below_the_projects_and_above_the_users(self):
        """Measured on Claude Code 2.1.349."""
        extra = Path(self.tmp.name) / "extra"
        (self.project / ".git").mkdir()
        self.listing(self.project, str(extra))
        self.agent(extra, "opus")
        self.agent(self.project, "sonnet")
        self.assertFalse(self.denied())
        shutil.rmtree(self.project / ".claude" / "agents")
        (self.home / "agents").mkdir()
        shutil.copy(extra / ".claude" / "agents" / "reviewer.md", self.home / "agents")
        self.assertTrue(self.denied())
        self.agent(extra, "sonnet")
        self.assertFalse(self.denied())

    def test_with_no_limit_a_listed_folders_agent_does_not_hide_the_projects(self):
        extra = Path(self.tmp.name) / "extra"
        (self.project / ".git").mkdir()
        self.options()
        self.listing(self.project, str(extra))
        self.agent(extra, "haiku")
        self.agent(self.project, "opus")
        self.assertTrue(self.denied())

    def test_only_a_change_to_the_agents_own_file_in_a_listed_folder_refuses(self):
        self.fine_times()
        extra = Path(self.tmp.name) / "extra"
        (self.project / ".git").mkdir()
        self.listing(self.project, str(extra))
        self.agent(extra, "sonnet")
        began = time.time() + 0.3
        time.sleep(0.5)
        (extra / ".claude" / "agents" / "other.md").write_bytes(b"---\nname: other\ndescription: d\n---\nx\n")
        self.assertFalse(self.checked(began))
        self.agent(extra, "haiku")
        self.assertTrue(self.checked(began))

    def test_a_folder_listed_at_the_start_still_counts_after_the_list_is_gone(self):
        """Measured on Claude Code 2.1.349: it keeps the skills it loaded at the start."""
        self.held()
        extra = Path(self.tmp.name) / "extra"
        (self.project / ".git").mkdir()
        self.put("context: fork\nmodel: opus\n", extra / ".claude" / "skills", name="far")
        path = self.listing(self.project, str(extra))
        os.environ["CLAUDE_PID"], began = "499994242", time.time() + 60
        call = {"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill", "tool_input": {"skill": "far"}}
        with mock.patch.object(agents.launch, "started", return_value=began), \
                mock.patch.object(skills.launch, "argv", lambda pid: ["claude"]):
            hooks.session_start({"session_id": "s1", "source": "startup", "cwd": str(self.project)})
            path.unlink()
            self.assertEqual(hooks.pre_skill(call)["hookSpecificOutput"]["permissionDecision"], "deny")
            os.environ["CLAUDE_PID"] = "499994343"  # a session that started with no list
            self.assertIsNone(hooks.pre_skill(call))

    def test_a_relative_added_folder_is_read_from_where_the_session_started(self):
        self.agent(self.project, "sonnet")
        self.agent(self.project / "extra", "opus")
        sub = self.project / "sub"
        sub.mkdir()
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project)}):
            self.assertTrue(self.denied("--add-dir", "extra", cwd=sub))

    def test_an_agent_given_with_agents_outranks_the_projects(self):
        cli = lambda model: json.dumps({"reviewer": {"description": "d", "prompt": "p", "model": model}})
        self.agent(self.project, "sonnet")
        self.assertFalse(self.denied())
        self.assertTrue(self.denied("--agents", cli("opus")))
        self.assertTrue(self.denied(f"--agents={cli('opus')}"))
        self.agent(self.project, "opus")
        self.assertTrue(self.denied())
        self.assertFalse(self.denied("--agents", cli("sonnet")))
        self.assertTrue(self.denied("--model", "opus", "--", "--agents", cli("sonnet")))

    def test_an_agents_file_is_read_and_one_that_can_not_be_read_refuses(self):
        self.agent(self.project, "opus")
        (self.project / "agents.json").write_bytes(json.dumps({"reviewer": {"model": "sonnet"}}).encode("utf-8"))
        self.assertFalse(self.denied("-p", "--agents", "agents.json"))
        self.assertFalse(self.denied("-p", "--agents", str(self.project / "agents.json")))
        self.agent(self.project, "sonnet")
        (self.project / "agents.json").write_bytes(json.dumps({"reviewer": {"model": "opus"}}).encode("utf-8"))
        self.assertTrue(self.denied("-p", "--agents", "agents.json"))
        for bad in ("{", json.dumps({"reviewer": "x"}), json.dumps({"reviewer": {"model": 3}}), "missing.json"):
            with self.subTest(bad=bad):
                self.assertTrue(self.denied("--agents", bad))
        self.assertFalse(self.denied("--agents", json.dumps({"other": {"model": "opus"}})))

    def test_an_agents_file_that_holds_no_object_or_is_too_long_refuses(self):
        self.agent(self.project, "sonnet")
        for body in (b"[1]", b"null", b'"x"'):
            with self.subTest(body=body):
                self.assertTrue(self.denied("-p", "--agents", self.file("agents.json", body)))
        self.agent(self.project, "opus")
        head = json.dumps({"reviewer": {"model": "sonnet"}}).encode("utf-8")
        self.assertFalse(self.denied("-p", "--agents", self.file("agents.json", head)))
        self.assertTrue(self.denied("-p", "--agents", self.file("big.json", head + b" " * (agents.AGENTS_JSON_MAX + 1 - len(head)))))
        long = b'{"reviewer": {"model": "sonnet"}, "x": ' + b"1" * (agents.AGENTS_JSON_MAX - 60) + b"}"
        start = time.monotonic()
        self.assertFalse(self.denied("-p", "--agents", self.file("agents.json", long)))
        self.assertLess(time.monotonic() - start, 2.0 * SLOWDOWN)

    def test_an_agents_value_is_read_as_claude_code_reads_it(self):
        self.agent(self.project, "opus")
        sonnet = {"reviewer": {"model": "sonnet"}}
        self.assertFalse(self.denied("--agents", json.dumps({"reviewer": {"model": "inherit"}})))
        self.assertFalse(self.denied("--agents", " \n" + json.dumps(sonnet)))
        self.assertFalse(self.denied("-p", "--agents", self.file("agents.json", b'{"reviewer": {"model": "sonnet", "d": "\xff"}}')))
        (self.home.parent / "mine.json").write_bytes(json.dumps(sonnet).encode("utf-8"))
        with mock.patch.dict(os.environ, {"HOME": str(self.home.parent), "USERPROFILE": str(self.home.parent)}):
            self.assertFalse(self.denied("-p", "--agents", "~/mine.json"))
        cli = lambda model: json.dumps({"reviewer": {"model": model}})
        self.assertTrue(self.denied("--agents", cli("sonnet"), "--agents", cli("opus")))
        self.assertFalse(self.denied("--agents", cli("opus"), "--agents", cli("sonnet")))

    def test_a_relative_agents_file_is_read_from_where_the_session_started(self):
        self.agent(self.project, "sonnet")
        sub = self.project / "sub"
        sub.mkdir()
        self.file("agents.json", {"reviewer": {"model": "opus"}})
        (sub / "agents.json").write_bytes(json.dumps({"reviewer": {"model": "sonnet"}}).encode("utf-8"))
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project)}):
            self.assertTrue(self.denied("-p", "--agents", "agents.json", cwd=sub))

    def test_an_agents_file_changed_after_the_session_started_refuses(self):
        self.agent(self.project, "opus")
        name = self.file("agents.json", {"reviewer": {"model": "sonnet"}})
        with mock.patch.object(agents.launch, "started", return_value=time.time() + 60):
            self.assertFalse(self.denied("-p", "--agents", name))
        with mock.patch.object(agents.launch, "started", return_value=time.time() - 60):
            self.assertTrue(self.denied("-p", "--agents", name))
            self.assertFalse(self.denied("--agents", json.dumps({"reviewer": {"model": "sonnet"}})))

    def test_a_project_agent_file_changed_after_the_session_started_refuses(self):
        self.agent(self.project, "sonnet")
        self.agent(self.project / "sub", "sonnet")
        for began, want in ((time.time() + 60, False), (time.time() - 60, True), (None, False)):
            with self.subTest(began=began), mock.patch.object(agents.launch, "started", return_value=began):
                self.assertEqual(self.denied(), want)
                self.assertEqual(self.denied(cwd=self.project / "sub"), want)

    def test_an_option_whose_value_looks_like_a_flag_is_read_as_claude_code_reads_it(self):
        self.agent(self.project, "sonnet")
        opus = json.dumps({"reviewer": {"model": "opus"}})
        extra = Path(self.tmp.name) / "extra"
        self.agent(extra, "opus")
        self.assertFalse(self.denied("--append-system-prompt", f"--agents={opus}"))
        self.assertFalse(self.denied("--append-system-prompt", "--agents", opus))
        self.assertTrue(self.denied("--append-system-prompt", "--", "--agents", opus))
        self.assertFalse(self.denied("--append-system-prompt", "--add-dir", str(extra)))
        self.assertTrue(self.denied("--append-system-prompt", "--", "--add-dir", str(extra)))
        self.assertTrue(self.denied("-r", "--agents", opus))

    def test_where_the_arguments_cant_be_read_for_sure_every_fork_is_refused_under_a_limit(self):
        # A --bg session's process is a worker started before the command, which gets its arguments another way.
        self.agent(self.project, "sonnet")
        other = json.dumps({"other": {"model": "opus"}})
        self.assertFalse(self.denied("--agents", other))
        for argv in (["--not-an-option", "--agents", other], ["--bg-spare", "/tmp/claim.sock"], ["--not-an-option"]):
            with self.subTest(argv=argv):
                self.assertTrue(self.denied(*argv))
        with mock.patch.object(skills.launch, "argv", lambda pid: ["claude", "--bg-spare", "/tmp/claim.sock"]):
            out = hooks.pre_skill({"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill",
                                   "tool_input": {"skill": "deploy"}})
        for words in ("launch arguments can't be read", "without --bg", "/config"):  # the cause, not a missing agent
            self.assertIn(words, out["hookSpecificOutput"]["permissionDecisionReason"])
        with mock.patch.object(skills.launch, "argv", lambda pid: None):  # nothing read at all, as on Windows
            out = hooks.pre_skill({"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill",
                                   "tool_input": {"skill": "deploy"}})
        # Without the mod, no skill holds a name then: --setting-sources may leave the project's unloaded.
        self.assertIn("launch arguments can't be read for sure", out["hookSpecificOutput"]["permissionDecisionReason"])
        self.held()
        with mock.patch.object(skills.launch, "argv", lambda pid: None):
            self.assertIsNone(hooks.pre_skill({"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill",
                                               "tool_input": {"skill": "deploy"}}))
        self.options(max_tier="none")
        self.assertFalse(self.denied("--bg-spare", "/tmp/claim.sock"))
        self.assertTrue(agents.blind(agents.above_project("reviewer", None, ["claude", "--bg-spare", "x"], self.project)))
        self.assertIsNone(agents.above_project("reviewer", None, None, self.project))
        # With no limit, what can't be read leaves the project's agents to the session bound.
        self.assertIsNone(agents.above_project("reviewer", None, ["claude", "--bg-spare", "x"], self.project, False))
        self.assertIsNone(agents.above_project("reviewer", None, ["claude", "-w", "--agents", "a.json"], self.project, False))

    def test_a_relative_file_or_folder_in_a_session_a_worktree_moved_refuses(self):
        # Claude Code reads it from the folder it started in, and CLAUDE_PROJECT_DIR names the new worktree.
        self.agent(self.project, "sonnet")
        name = self.file("agents.json", {"reviewer": {"model": "sonnet"}})
        (self.project / "extra").mkdir()
        self.assertFalse(self.denied("--agents", name))
        self.assertFalse(self.denied("--add-dir", "extra"))
        for argv in (["-w", "wt", "--agents", name], ["--worktree", "--agents", name], ["-w", "wt", "--add-dir", "extra"],
                     ["--project-config-root", "q", "--agents", name], ["--checkout-stand-in", "a", "b", "--add-dir", "extra"],
                     ["--deep-link-repo", "r", "--agents", name], ["--teleport", "--add-dir", "extra"]):
            with self.subTest(argv=argv):
                self.assertTrue(self.denied(*argv))
        self.assertFalse(self.denied("-w", "wt", "--agents", str(self.project / name)))
        self.assertFalse(self.denied("-w", "wt", "--add-dir", str(self.project / "extra")))

    def fine_times(self) -> None:
        probe = self.project / "probe"
        probe.write_bytes(b"x")
        if probe.stat().st_mtime_ns % 10**9 == 0:
            self.skipTest("this file system keeps whole seconds")

    def test_a_rewrite_that_sets_the_change_time_back_still_counts(self):
        self.agent(self.project, "sonnet")
        folder = self.project / ".claude" / "agents"
        old = time.time() - 7200
        for path in (folder / "reviewer.md", folder):
            os.utime(path, (old, old))
        if (folder / "reviewer.md").stat().st_ctime < old + 3600:
            self.skipTest("this system moves the status time back with the change time, as Wine does")
        with mock.patch.object(agents.launch, "started", return_value=time.time() - 60):
            self.assertTrue(self.denied())
        with mock.patch.object(agents.launch, "started", return_value=time.time() + 60):
            self.assertFalse(self.denied())

    def test_another_agent_file_changed_after_the_session_started_refuses_too(self):
        self.fine_times()
        self.agent(self.project, "sonnet")
        began = time.time() + 0.3
        time.sleep(0.5)
        other = self.project / ".claude" / "agents" / "other.md"
        other.write_bytes(b"---\nname: other\ndescription: d\n---\nx\n")
        with mock.patch.object(agents.launch, "started", return_value=began):
            self.assertTrue(self.denied())
        began = time.time() + 0.3
        time.sleep(0.5)
        other.unlink()  # a file gone since then may be one Claude Code still runs
        with mock.patch.object(agents.launch, "started", return_value=began):
            self.assertTrue(self.denied())

    def test_an_agent_file_added_to_or_removed_from_a_folder_inside_the_agents_folder_after_the_start_refuses(self):
        self.fine_times()
        self.agent(self.project, "sonnet")
        inner = self.project / ".claude" / "agents" / "team"
        inner.mkdir()
        began = time.time() + 0.3
        time.sleep(0.5)
        (inner / "other.md").write_bytes(b"---\nname: other\ndescription: d\n---\nx\n")
        with mock.patch.object(agents.launch, "started", return_value=began):
            self.assertTrue(self.denied())
        began = time.time() + 0.3
        time.sleep(0.5)
        (inner / "other.md").unlink()  # the folder now holds no agent file, but its own times moved
        with mock.patch.object(agents.launch, "started", return_value=began):
            self.assertTrue(self.denied())
        with mock.patch.object(agents.launch, "started", return_value=time.time() + 60):
            self.assertFalse(self.denied())

    def test_any_new_file_in_the_agents_folder_after_the_start_refuses_an_editors_swap_file_too(self):
        self.fine_times()
        self.agent(self.project, "sonnet")
        began = time.time() + 0.3
        time.sleep(0.5)
        (self.project / ".claude" / "agents" / ".reviewer.md.swp").write_bytes(b"x")
        with mock.patch.object(agents.launch, "started", return_value=began):
            self.assertTrue(self.denied())

    def remember(self, began: float, pid: str = "499994242") -> None:
        os.environ["CLAUDE_PID"] = pid
        with mock.patch.object(agents.launch, "started", return_value=began):
            agents.remember_folders([self.project])

    def checked(self, began: float, cwd: Path | None = None) -> bool:
        with mock.patch.object(agents.launch, "started", return_value=began):
            return self.denied(cwd=cwd)

    @unittest.skipIf(os.name == "nt", "Windows gives no start time, so nothing is recorded, and links need a privilege")
    def test_a_project_agents_folder_swapped_removed_or_linked_elsewhere_after_the_start_refuses(self):
        # Every time here is before the start, so only what the folder is, not when it changed, can tell.
        claude, spare, other = self.project / ".claude", Path(self.tmp.name) / "spare", Path(self.tmp.name) / "other"
        if os.stat(self.tmp.name).st_ino == 0:
            self.skipTest("this file system gives no inode numbers")
        self.agent(spare, "sonnet")
        self.put("context: fork\nagent: reviewer\n", spare / ".claude" / "skills", name="deploy")
        self.agent(other, "sonnet")
        self.agent(self.project, "sonnet")
        self.agent(Path(self.tmp.name), "sonnet")  # a folder the record doesn't hold counts as it is
        began = time.time() + 60
        self.remember(began)
        self.assertFalse(self.checked(began))
        claude.rename(self.project / "kept")
        (spare / ".claude").rename(claude)
        self.assertTrue(self.checked(began))
        self.remember(began)  # a later start of a session in the same process keeps the first record
        self.assertTrue(self.checked(began))
        claude.rename(spare / ".claude")
        (self.project / "kept").rename(claude)
        self.assertFalse(self.checked(began))
        self.remember(began + 5)  # a reused pid starts at another time
        self.assertIsNone(agents._remembered(began))
        self.assertFalse(self.checked(began + 5))
        shutil.rmtree(claude / "agents")
        (self.home / "agents").mkdir()
        shutil.copy(other / ".claude" / "agents" / "reviewer.md", self.home / "agents")
        self.assertTrue(self.checked(began + 5))
        (claude / "agents").symlink_to(other / ".claude" / "agents", target_is_directory=True)
        self.remember(began + 10)
        self.assertFalse(self.checked(began + 10))
        (claude / "agents").unlink()
        (claude / "agents").symlink_to(spare / ".claude" / "agents", target_is_directory=True)
        self.assertTrue(self.checked(began + 10))
        (claude / "agents").unlink()
        (claude / "agents").symlink_to(other / ".claude" / "agents", target_is_directory=True)
        os.environ["CLAUDE_PID"] = "499994343"  # no record: as before, only times count
        self.assertFalse(self.checked(began + 10))

    def test_a_folder_the_start_loaded_from_still_counts_after_a_git_init_below_it(self):
        # The walk up stops at the first .git, so one made later in the launch folder would hide the root's skill and agent.
        sub = self.project / "sub"
        sub.mkdir()
        (self.project / ".git").mkdir()
        self.agent(self.project, "opus")
        os.environ.update(CLAUDE_PID="499994242", CLAUDE_PROJECT_DIR=str(sub))
        began = time.time() + 60
        with mock.patch.object(agents.launch, "started", return_value=began), \
                mock.patch.object(skills.launch, "argv", lambda pid: ["claude"]):
            hooks.session_start({"session_id": "s1", "source": "startup", "cwd": str(sub)})
        self.assertTrue(self.checked(began, sub))
        (sub / ".git").mkdir()
        self.assertTrue(self.checked(began, sub))
        os.environ["CLAUDE_PID"] = "499994343"  # no record: every folder up to the home folder is searched
        self.assertTrue(self.checked(began, sub))
        with mock.patch.object(agents.Path, "home", return_value=self.project):
            self.assertFalse(self.checked(began, sub))
        # The agent lookup too: the root's opus agent, not the user's sonnet one of that name, is what Claude Code runs.
        os.environ["CLAUDE_PID"] = "499994242"
        (sub / ".claude").mkdir()
        shutil.move(str(self.project / ".claude" / "skills"), str(sub / ".claude" / "skills"))
        (self.home / "agents").mkdir()
        (self.home / "agents" / "reviewer.md").write_bytes(b"---\nname: reviewer\ndescription: d\nmodel: sonnet\n---\nx\n")
        self.assertTrue(self.checked(began, sub))
        os.environ["CLAUDE_PID"] = "499994343"
        self.assertTrue(self.checked(began, sub))
        elsewhere = Path(self.tmp.name) / "elsewhere"  # a hook run outside the folder the session started in
        elsewhere.mkdir()
        self.assertTrue(self.checked(began, elsewhere))
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(elsewhere)}):  # the hook's own folder counts too
            self.assertTrue(self.checked(began, sub))

    def linked(self, pid: str = "499994242") -> tuple[Path, float]:
        """A linked worktree of the project, outside it, whose session started with the opus agent in the project."""
        main, tree = self.project, Path(self.tmp.name) / "w1"
        (main / ".git" / "worktrees" / "w1").mkdir(parents=True, exist_ok=True)
        (main / ".git" / "worktrees" / "w1" / "commondir").write_bytes(b"../..\n")
        tree.mkdir(exist_ok=True)
        (tree / ".git").write_bytes(f"gitdir: {(main / '.git' / 'worktrees' / 'w1').as_posix()}\n".encode("utf-8"))
        self.agent(main, "opus")
        os.environ.update(CLAUDE_PID=pid, CLAUDE_PROJECT_DIR=str(tree))
        began = time.time() + 60
        with mock.patch.object(agents.launch, "started", return_value=began), \
                mock.patch.object(skills.launch, "argv", lambda pid: ["claude"]):
            hooks.session_start({"session_id": "s1", "source": "startup", "cwd": str(tree)})
        return tree, began

    def test_a_linked_worktrees_main_checkout_still_counts_after_its_git_file_goes(self):
        # Claude Code loaded the main checkout's skill and agent at start, through the worktree's .git file.
        tree, began = self.linked()
        self.assertTrue(self.checked(began, tree))
        (tree / ".git").unlink()
        self.assertTrue(self.checked(began, tree))
        os.environ["CLAUDE_PID"] = "499994343"  # with no record the main checkout can't be found
        self.assertFalse(self.checked(began, tree))
        os.environ["CLAUDE_PID"] = "499994242"
        (tree / ".claude" / "skills").mkdir(parents=True)  # a folder made after the start loads nothing in its place
        self.assertTrue(self.checked(began, tree))

    def test_a_worktree_folder_made_after_claude_code_started_counts_as_none_unless_it_made_the_worktree(self):
        # Claude Code reads the folders as it starts, before the session start hook runs, or after making a --worktree.
        tree, _ = self.linked()
        time.sleep(0.1)
        (tree / ".claude" / "skills").mkdir(parents=True)
        made = [max(info.st_mtime, info.st_ctime) for info in map(os.lstat, (tree / ".git", tree / ".claude" / "skills"))]
        cases = (([], made[1] + 5, True), ([], sum(made) / 2, False), ([], made[0] - 5, False),
                 (["--worktree"], made[0] - 5, True), (["-w"], sum(made) / 2, False))
        for pid, (flags, began, had) in enumerate(cases, 499995000):
            os.environ["CLAUDE_PID"] = str(pid)  # a process's first record stands, so each case is its own process
            with self.subTest(flags=flags, began=began), mock.patch.object(agents.launch, "started", return_value=began), \
                    mock.patch.object(agents.launch, "argv", lambda pid: ["claude", *flags]):
                agents.remember_folders([], [tree])
                self.assertEqual([entry[2] for entry in agents.recorded_through()], [had])

    @unittest.skipIf(os.name == "nt", "Windows gives no start time, so nothing is recorded, and links need a privilege")
    def test_a_link_or_a_time_set_back_after_the_start_cant_make_a_worktree_folder_count_as_there(self):
        tree, _ = self.linked()
        old = Path(self.tmp.name) / "old" / ".claude"
        (old / "skills").mkdir(parents=True)
        before = max(max(info.st_mtime, info.st_ctime) for info in map(os.lstat, (old, old / "skills")))
        time.sleep(0.1)
        (tree / ".claude").symlink_to(old, target_is_directory=True)
        began = (before + os.lstat(tree / ".claude").st_ctime) / 2
        for pid, shape in enumerate(("linked", "reset"), 499995000):
            if shape == "reset":
                (tree / ".claude").unlink()
                (tree / ".claude" / "skills").mkdir(parents=True)
                for path in (tree / ".claude" / "skills", tree / ".claude"):
                    os.utime(path, (before - 10, before - 10))
            os.environ["CLAUDE_PID"] = str(pid)
            with self.subTest(shape=shape), mock.patch.object(agents.launch, "started", return_value=began):
                agents.remember_folders([], [tree])
                self.assertEqual([entry[2] for entry in agents.recorded_through()], [False])

    def test_a_worktree_claude_code_made_counts_its_agent_files_as_its_first_session_start_found_them(self):
        # --worktree checks the worktree out after the process starts, so all its files are newer than that start.
        main, tree = self.project, Path(self.tmp.name) / "w1"
        (main / ".git" / "worktrees" / "w1").mkdir(parents=True)
        (main / ".git" / "worktrees" / "w1" / "commondir").write_bytes(b"../..\n")
        self.agent(main, "opus")
        began = time.time()
        time.sleep(0.1)
        tree.mkdir()
        (tree / ".git").write_bytes(f"gitdir: {(main / '.git' / 'worktrees' / 'w1').as_posix()}\n".encode("utf-8"))
        self.agent(tree, "sonnet")
        self.put("context: fork\nagent: reviewer\n", tree / ".claude" / "skills", name="deploy")
        # A record a clear, a compaction or an in-session resume kept first came after the start, so names nothing made.
        for pid, flags, source, refused in (("499994242", ["--worktree"], "startup", False), ("499994343", [], "startup", True),
                                            ("4444", ["--worktree"], "compact", True), ("4545", ["--worktree"], "clear", True),
                                            ("4646", ["--worktree"], "resume", True), ("4747", ["--worktree"], "fork", True),
                                            ("4848", ["--worktree", "--resume", "x"], "resume", False),
                                            ("4949", ["--worktree", "-c"], "resume", False)):
            os.environ.update(CLAUDE_PID=pid, CLAUDE_PROJECT_DIR=str(tree))
            time.sleep(0.1)  # past the slack `launch.changed_by` gives the last edit
            with self.subTest(flags=flags, source=source), mock.patch.object(agents.launch, "started", return_value=began), \
                    mock.patch.object(agents.launch, "argv", lambda pid: ["claude", *flags]):
                with mock.patch.object(agents.store, "now", time.time):  # the record keeps the real time it was made
                    hooks.session_start({"session_id": "s1", "source": source, "cwd": str(tree)})
                self.assertEqual(self.denied(*flags, cwd=tree), refused)
                if not refused:  # an edit after the first session start still counts
                    time.sleep(0.1)
                    self.agent(tree, "sonnet")
                    self.assertTrue(self.denied(*flags, cwd=tree))

    @unittest.skipIf(os.name == "nt", "Windows gives no start time, so nothing is recorded, and links need a privilege")
    def test_a_skills_folder_made_after_the_start_behind_a_linked_claude_folder_counts_as_none(self):
        tree, _ = self.linked()
        old = Path(self.tmp.name) / "old" / ".claude"
        old.mkdir(parents=True)
        (tree / ".claude").symlink_to(old, target_is_directory=True)
        before = max(max(info.st_mtime, info.st_ctime) for info in map(os.lstat, (old, tree / ".claude")))
        time.sleep(0.1)
        (old / "skills").mkdir()
        os.environ["CLAUDE_PID"] = "499995000"
        with mock.patch.object(agents.launch, "started", return_value=(before + os.lstat(old / "skills").st_ctime) / 2):
            agents.remember_folders([], [tree])
            self.assertEqual([entry[2] for entry in agents.recorded_through()], [False])

    def test_a_main_checkouts_command_counts_by_the_worktrees_commands_folder_at_start(self):
        shutil.rmtree(self.project / ".claude" / "skills" / "deploy")
        (self.project / ".claude" / "commands").mkdir(parents=True)
        (self.project / ".claude" / "commands" / "deploy.md").write_bytes(b"---\ncontext: fork\nagent: reviewer\n---\nShip it.\n")
        tree, began = self.linked()
        (tree / ".git").unlink()
        (tree / ".claude" / "commands").mkdir(parents=True)
        self.assertTrue(self.checked(began, tree))
        # A worktree that started with a commands folder of its own runs its own command.
        (tree / ".claude" / "commands" / "deploy.md").write_bytes(b"---\ndescription: d\n---\nShip it.\n")
        tree, began = self.linked(pid="499994343")
        (tree / ".git").unlink()
        self.assertFalse(self.checked(began, tree))

    def test_a_worktree_that_started_with_its_own_skills_folder_never_loads_its_main_checkouts(self):
        tree = Path(self.tmp.name) / "w1"
        self.put("description: d\n", tree / ".claude" / "skills", name="deploy")
        tree, began = self.linked()
        self.assertFalse(self.checked(began, tree))
        (tree / ".git").unlink()
        self.assertFalse(self.checked(began, tree))

    def test_a_record_lasts_while_its_process_runs_and_a_dead_ones_goes(self):
        path = store.data_dir() / f"{agents.FOLDERS}.json"
        dead = {str(pid): {"started": 5.0, "folders": {}, "roots": []} for pid in range(1, 301)}
        store.try_update(path, lambda data: data.update(dead, **{"77": {"started": 50.0, "folders": {}, "roots": []}}))
        os.environ["CLAUDE_PID"] = "499994242"
        with mock.patch.object(agents.launch, "started", side_effect=lambda pid: {"499994242": 1000.0, "77": 50.0}.get(str(pid))):
            agents.remember_folders([self.project])
            self.assertEqual(sorted(store.load_state_file(path, durable=False)), ["499994242", "77"])
            self.assertEqual(agents.recorded(self.project), [self.project])

    def test_each_process_keeps_its_skill_record_apart_and_a_dead_ones_goes(self):
        folder = store.data_dir()
        (folder / f"{agents.FOLDERS}-1.json").write_text('{"started": 5.0, "skills": {}}')
        os.utime(folder / f"{agents.FOLDERS}-1.json", (time.time() - 120, time.time() - 120))
        (folder / f"{agents.FOLDERS}-5.json").write_text('{"started": 5.0, "skills": {}}')
        (folder / f"{agents.FOLDERS}-77.json").write_text('{"started": 50.0, "skills": {"held": {}}}')
        store.try_update(folder / f"{agents.FOLDERS}.json", lambda data: data.update({"77": {"started": 50.0, "skills": True}}))
        os.environ["CLAUDE_PID"] = "499994242"
        with mock.patch.object(agents.launch, "started", side_effect=lambda pid: {"499994242": 1000.0, "77": 50.0}.get(str(pid))):
            agents.remember_folders([self.project], skills=lambda made: {"held": {"x": None}})
            self.assertEqual(agents.recorded_skills(), {"held": {"x": None}})
        self.assertEqual(sorted(p.name for p in folder.glob(f"{agents.FOLDERS}-*.json")),
                         [f"{agents.FOLDERS}-499994242.json", f"{agents.FOLDERS}-5.json", f"{agents.FOLDERS}-77.json"])
        self.assertIs(store.load_entry(agents.FOLDERS, "499994242")["skills"], True)

    def test_a_session_start_records_each_project_agents_folder_once_per_process(self):
        self.agent(self.project, "sonnet")
        os.environ["CLAUDE_PID"] = "499994242"
        with mock.patch.object(agents.launch, "started", return_value=1000.0), \
                mock.patch.object(skills.launch, "argv", lambda pid: ["claude"]):
            hooks.session_start({"session_id": "s1", "source": "startup", "cwd": str(self.project)})
        seen = agents._remembered(1000.0)
        self.assertTrue(agents.same_folder(self.project / ".claude" / "agents", seen[str(self.project / ".claude" / "agents")]))
        with mock.patch.object(agents.launch, "started", return_value=None):
            agents.remember_folders([Path(self.tmp.name)])  # no start time read, as on Windows: nothing is kept
        self.assertEqual(agents._remembered(1000.0), seen)

    def test_a_file_that_cant_be_looked_at_counts_as_changed_once_a_start_is_known(self):
        self.assertTrue(agents._changed(self.project / "gone.md", time.time()))
        self.assertFalse(agents._changed(self.project / "gone.md", None))

    def test_with_no_limit_a_changed_agent_file_is_read_as_it_is(self):
        self.options(max_tier="none")
        self.agent(self.project, "sonnet")
        # The skill file setUp made reads as the one Claude Code read at the start.
        with mock.patch.object(skills.launch, "started", return_value=time.time() - 60), \
                mock.patch.object(skills, "_unloaded", return_value=""):
            self.assertFalse(self.denied())

    def test_a_plugin_agents_name_given_with_agents_outranks_the_plugins(self):
        self.put("context: fork\nagent: model-router:scout\n", name="deploy")
        self.assertFalse(self.denied())
        self.assertTrue(self.denied("--agents", json.dumps({"model-router:scout": {"model": "opus"}})))

    def test_a_managed_agent_outranks_the_rest(self):
        managed = Path(self.tmp.name) / "managed"
        self.agent(managed, "opus")
        self.agent(self.project, "sonnet")
        with mock.patch.object(settings, "MANAGED_SETTINGS", (str(managed / "managed-settings.json"),)):
            self.assertTrue(self.denied())
            self.assertTrue(self.denied("--agents", json.dumps({"reviewer": {"model": "sonnet"}})))
        other = Path(self.tmp.name) / "prefs"
        self.agent(other, "sonnet")
        shape = (str(managed / "managed-settings.json"), str(managed / "managed-settings.d"), str(other / "x.plist"))
        with mock.patch.object(settings, "MANAGED_SETTINGS", shape):
            self.assertTrue(self.denied())


class AFolderOnlyMaybeAddedOutranksNoNestedSkill(tsf.SkillCase):
    def test_the_nested_fork_is_still_read(self):
        self.options(max_tier="sonnet")
        (self.project / ".git").mkdir()
        extra = Path(self.tmp.name) / "extra"
        self.put("description: d\n", extra / ".claude" / "skills", name="ship")
        self.put("context: fork\nmodel: opus\n", self.project / "sub" / ".claude" / "skills", name="ship")

        def denied(*argv: str) -> bool:
            with mock.patch.object(skills.launch, "argv", lambda pid: ["claude", *argv]):
                return bool(self.asked("ship"))
        self.assertTrue(denied())
        self.assertFalse(denied("-p", "--add-dir", str(extra)))
        self.assertTrue(denied("--add-dir", str(extra)))
        self.assertTrue(denied("-p", "--not-an-option", "--add-dir", str(extra)))


class AGitLinkThatCanNotBeLookedAt(tsf.SkillCase):
    def test_ends_no_walk_and_breaks_no_lookup(self):
        self.options(max_tier="sonnet")
        sub = self.project / "sub"
        sub.mkdir()
        try:
            os.symlink("a" * 300 + "/x", sub / ".git")
        except (OSError, NotImplementedError):
            self.skipTest("no links here")
        self.put("context: fork\nmodel: opus\n", name="deploy")
        home = Path(self.tmp.name) / "elsewhere"
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(sub), "HOME": str(home), "USERPROFILE": str(home)}):
            self.assertFalse(cfg.has_git(sub))
            self.assertEqual(cfg._skill_walk(sub)[:2], [sub, self.project])
            skills._Ignore(sub)
            out = hooks.pre_skill({"session_id": "s1", "cwd": str(sub), "tool_name": "Skill", "tool_input": {"skill": "deploy"}})
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
            typed = hooks.user_prompt({"session_id": "s1", "cwd": str(sub), "hook_event_name": "UserPromptExpansion",
                                       "expansion_type": "slash_command", "command_name": "deploy", "command_args": "",
                                       "command_source": "projectSettings", "prompt": "/deploy"})
            self.assertEqual((typed or {}).get("decision"), "block")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs FIFOs")
    def test_ends_no_walk_to_the_project_files_either(self):
        (self.project / ".git").mkdir()
        link, pipe = self.project / "link", self.project / "pipe"
        link.mkdir()
        pipe.mkdir()
        try:
            os.symlink("a" * 300 + "/x", link / ".git")
        except (OSError, NotImplementedError):
            self.skipTest("no links here")
        os.mkfifo(pipe / ".git")
        home = Path(self.tmp.name) / "elsewhere"
        with mock.patch.dict(os.environ, {"HOME": str(home), "USERPROFILE": str(home)}):
            os.environ.pop("CLAUDE_PROJECT_DIR", None)
            for sub in (link, pipe):
                with self.subTest(sub=sub.name):
                    self.assertEqual(cfg.project_folders(sub), [sub, self.project])


class EveryLinkedWorktreeReadsThrough(LinkedCheckoutCase):
    def setUp(self):
        super().setUp()
        self.options(max_tier="sonnet")

    def worktree(self, name: str) -> tuple[Path, Path]:
        main = Path(self.tmp.name) / f"main-{name}"
        return main, self.link(main, tree=Path(self.tmp.name) / f"tree-{name}")

    def test_a_hook_cwd_below_a_worktrees_root_still_reads_the_main_checkouts_agents(self):
        main, tree = self.worktree("a")
        deep = tree / "deep"
        deep.mkdir()
        self.put("context: fork\n", tree / ".claude" / "skills", name="deploy")
        opus_agent(main)
        with self.launched(tree):
            self.assertTrue(self.denied(deep))

    def test_every_linked_worktree_in_the_chain_reads_through_not_only_the_last(self):
        main_b, tree_b = self.worktree("b")
        main_a, tree_a = self.worktree("a")
        self.put("context: fork\n", tree_a / ".claude" / "skills", name="deploy")
        opus_agent(main_b)
        with self.launched(tree_b):
            self.assertTrue(self.denied(tree_a))

    def test_an_agents_path_that_is_a_file_is_no_agents_folder(self):
        main, tree = self.worktree("a")
        self.put("context: fork\n", tree / ".claude" / "skills", name="deploy")
        (tree / ".claude" / "agents").write_bytes(b"not a folder")
        opus_agent(main)
        with self.launched(tree):
            self.assertTrue(self.denied(tree))


class IgnoreRulesNeedAGitFolderOrFile(tsf.SkillCase):
    def setUp(self):
        super().setUp()
        self.options(max_tier="sonnet")
        self.held()
        self.put("context: fork\nmodel: opus\n", self.project / "node_modules" / "pkg" / ".claude" / "skills", name="forky")
        (self.project / ".gitignore").write_text("node_modules/\n", encoding="utf-8")

    def verdict(self) -> str:
        out = hooks.pre_skill({"session_id": "s1", "cwd": str(self.project), "tool_name": "Skill", "tool_input": {"skill": "forky"}})
        return out["hookSpecificOutput"]["permissionDecision"] if out else ""

    def test_a_git_file_makes_the_ignore_file_apply(self):
        (self.project / ".git").write_bytes(b"gitdir: /nowhere\n")
        self.assertEqual(self.verdict(), "")

    def test_a_git_folder_makes_the_ignore_file_apply(self):
        (self.project / ".git").mkdir()
        self.assertEqual(self.verdict(), "")

    def test_a_git_fifo_does_not(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("no FIFOs here")
        os.mkfifo(self.project / ".git")
        self.assertEqual(self.verdict(), "deny")
