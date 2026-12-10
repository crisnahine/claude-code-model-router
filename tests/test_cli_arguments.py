"""What a person types after a skill command never aborts the skill."""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import sys
import unittest
from pathlib import Path
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from support import PLUGIN, Sandbox, SkillLineSandbox, ledger, settings
from modelrouter import cli
from modelrouter import mod as modpath

HUGE = "9" * 5000  # past int()'s default digit limit on Python 3.11 and later


@unittest.skipUnless(shutil.which("sh"), "needs sh")
class TypedWords(SkillLineSandbox):
    def test_every_skill_line_exits_0_whatever_follows_it(self):
        typed = ("", "30 days", "last week", "14 --verbose", "-r", "--verbose", "reset --force", "--json=1",
                 "--reset=yes", "--max-tier", "--r", "1000000", HUGE, "²", "0", "-3")
        for name in ("route", "models", "usage"):
            for values in (None, self.SET):
                for words in typed:
                    with self.subTest(skill=name, words=words[:20], values=bool(values)):
                        res = self.run_line(name, words, values)
                        self.assertEqual(res.returncode, 0, res.stderr)
                        self.assertNotIn("Traceback", res.stdout + res.stderr)
                        self.assertNotIn("error: unrecognized", res.stdout + res.stderr)

    def test_a_stray_word_is_named_and_the_output_still_shows(self):
        res = self.run_line("usage", "30 days")
        self.assertIn("last 30 days", res.stdout)
        self.assertIn("Ignored 'days': usage takes only a number of days and --json.", res.stdout)
        res = self.run_line("models", "--verbose", self.SET)
        self.assertIn("| haiku |", res.stdout)
        self.assertIn("Ignored '--verbose': models takes only reset, --json and the option flags.", res.stdout)

    def test_a_malformed_flag_gets_one_short_line(self):
        res = self.run_line("usage", "--json=1")
        self.assertEqual(res.stdout.strip().splitlines(),
                         ["model-router usage: argument --json: ignored explicit argument '1'. "
                          "It takes only a number of days and --json, so nothing was shown."])

    def test_under_json_a_malformed_flag_leaves_stdout_empty(self):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(["usage", "--json", "--json=1"]), 0)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("ignored explicit argument '1'", err.getvalue())

    def test_a_day_count_that_means_7_by_default_is_named(self):
        for typed in ("0", "-3", "٠٠"):
            with self.subTest(typed=typed):
                self.assertIn(f"Ignored {typed!r}", self.out("usage", typed))
        for typed in ("7", "07", "٧"):
            with self.subTest(typed=typed):
                self.assertNotIn("Ignored", self.out("usage", typed))

    def test_reset_counts_after_a_flag_like_word(self):
        for words in ("reset --force", "--force reset", "a --x reset"):
            with self.subTest(words=words):
                self.assertIn("availability", self.run_line("models", words, self.SET).stdout.splitlines()[0])

    def test_placeholder_text_typed_as_a_word_is_ignored(self):
        # Through sh a typed ${...} is a bad substitution before Model Router runs; the docs name that limit.
        self.assertIn("Ignored '${user_config.max_tier}'", self.out("usage", "${user_config.max_tier}"))
        self.assertIn("Cap: **none**", self.out("models", "--max-tier=${user_config.max_tier}"))

    def test_reset_typed_after_usage_is_named_as_ignored(self):
        self.assertIn("Ignored 'reset'", self.run_line("usage", "reset").stdout)


SHELL_TEXT = ("last week's", "'7'", "'a b' 7", 'he said "hi"', "$(touch {canary})", "`touch {canary}`", "7; touch {canary}",
              "7 && touch {canary}", "7 | touch {canary}", "7 > {canary}", "a\\b \\n ${{HOME}}", "7\nline two\n\nline four",
              "unicode \u00e9\u65e5\u672c \u2713", "<<EOF", "'", '"', "trailing backslash \\", "-- --json")


@unittest.skipUnless(shutil.which("sh"), "needs sh")
class WordsOnStdin(SkillLineSandbox):
    """The skill lines hand what the person typed to the command as text, so a quote, `$(`, backtick, `;` or newline in
    it is never read by a shell."""

    def test_text_a_shell_would_read_stays_text_and_the_skill_still_shows_its_output(self):
        canary = Path(self.tmp.name) / "PWNED"
        for name, shown in (("usage", "last "), ("models", "| haiku |")):
            for words in SHELL_TEXT:
                typed = words.format(canary=canary.as_posix())
                canary.unlink(missing_ok=True)
                with self.subTest(skill=name, words=typed[:24]):
                    res = self.run_line(name, typed, self.SET)
                    self.assertEqual(res.returncode, 0, res.stderr)
                    self.assertIn(shown, res.stdout)
                    self.assertFalse(canary.exists())
                    self.assertNotIn("Traceback", res.stdout + res.stderr)
                    self.assertNotIn("\nINJ", "\n" + res.stdout)

    def test_quotes_around_a_word_group_it_as_a_shell_would(self):
        self.assertIn("last 7 days", self.run_line("usage", "'7'").stdout)
        self.assertNotIn("Ignored", self.run_line("usage", "'7'").stdout)
        self.assertIn("Ignored 'a b'", self.run_line("usage", "7 'a b'").stdout)
        self.assertIn("availability", self.run_line("models", "'reset'", self.SET).stdout.splitlines()[0])

    def test_an_unbalanced_quote_splits_on_blanks_and_names_the_words(self):
        res = self.run_line("usage", "last week's")
        self.assertEqual(res.returncode, 0)
        self.assertIn("last 7 days", res.stdout)
        self.assertIn("""Ignored "last week's": usage takes only""", res.stdout)

    def test_json_typed_after_the_command_still_gives_json(self):
        self.assertEqual(json.loads(self.run_line("usage", "30 --json").stdout)["days"], 30)
        self.assertIn("schema", json.loads(self.run_line("models", "--json", self.SET).stdout))

    def test_the_end_of_the_text_is_a_word_nobody_types(self):
        for name in ("usage", "models"):
            text = (PLUGIN / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            tags = re.findall(r"<<'(\w+)'", text)
            self.assertEqual(len(tags), 1, name)
            self.assertRegex(tags[0], r"MODEL_ROUTER_[A-Z_]+_[0-9a-f]{8}")
            self.assertEqual(re.findall(r"^%s$" % tags[0], text, re.M), [tags[0]], name)

    def test_the_route_skill_has_no_shell_line_that_takes_the_words(self):
        text = (PLUGIN / "skills" / "route" / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual([line for line in text.splitlines() if line.startswith("!") and "$ARGUMENTS" in line], [])


class StdinWords(Sandbox):
    """`--words-from-stdin` adds the words on stdin to the command's own."""

    class Stdin:
        def __init__(self, data: bytes, tty: bool = False):
            self.buffer, self.tty = io.BytesIO(data), tty

        def isatty(self) -> bool:
            return self.tty

    def typed(self, data: bytes, *argv: str, tty: bool = False) -> str:
        with mock.patch.object(sys, "stdin", self.Stdin(data, tty)):
            return self.out(*argv, "--words-from-stdin")

    def test_the_words_follow_those_on_the_command_line(self):
        self.assertIn("last 30 days", self.typed(b"30\n", "usage"))
        self.assertIn("last 30 days", self.typed(b"30 days\n", "usage"))
        self.assertIn("Ignored 'days'", self.typed(b"30 days\n", "usage"))
        self.assertIn("availability", self.typed(b"reset\n", "models").splitlines()[0])

    def test_an_empty_or_undecodable_text_reads_as_no_words(self):
        self.assertIn("last 7 days", self.typed(b"", "usage"))
        self.assertIn("last 7 days", self.typed(b"\n\n", "usage"))
        self.assertIn("Ignored", self.typed(b"\xff\xfe 7", "usage"))

    def test_a_terminal_is_never_read(self):
        stdin = self.Stdin(b"30", tty=True)
        with mock.patch.object(sys, "stdin", stdin):
            self.assertIn("last 7 days", self.out("usage", "--words-from-stdin"))
        self.assertEqual(stdin.buffer.tell(), 0)

    def test_a_missing_stdin_reads_as_no_words(self):
        with mock.patch.object(sys, "stdin", None):
            self.assertIn("last 7 days", self.out("usage", "--words-from-stdin"))

    def test_no_more_than_64_kib_is_read(self):
        stdin = self.Stdin(b"7 " * 100_000)
        with mock.patch.object(sys, "stdin", stdin):
            self.out("usage", "--words-from-stdin")
        self.assertEqual(stdin.buffer.tell(), 64 * 1024)

    def test_the_flag_typed_as_a_word_reads_nothing_more(self):
        stdin = self.Stdin(b"--words-from-stdin 30")
        with mock.patch.object(sys, "stdin", stdin):
            self.assertIn("last 30 days", self.out("usage", "--words-from-stdin"))
        self.assertEqual(stdin.buffer.tell(), len(b"--words-from-stdin 30"))

    def test_a_malformed_json_flag_typed_there_goes_to_stderr_as_on_the_command_line(self):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err, \
                mock.patch.object(sys, "stdin", self.Stdin(b"--json --json=1")):
            self.assertEqual(cli.main(["usage", "--words-from-stdin"]), 0)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("ignored explicit argument '1'", err.getvalue())

    def test_the_hook_commands_do_not_take_the_flag(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(["stop", "--words-from-stdin"])


class DataDirPlaceholder(Sandbox):
    def test_a_data_dir_that_is_still_a_placeholder_leaves_the_plugin_data_folder_alone(self):
        self.out("--data-dir", "${CLAUDE_PLUGIN_DATA}", "policy")
        self.assertEqual(os.environ["CLAUDE_PLUGIN_DATA"], str(self.data))
        self.out("--data-dir", str(self.data / "other"), "policy")
        self.assertEqual(os.environ["CLAUDE_PLUGIN_DATA"], str(self.data / "other"))


class DayCount(Sandbox):
    def test_a_day_count_is_a_positive_whole_number_capped_at_100_years(self):
        for typed, days in (("7", 7), ("30", 30), ("0030", 30), ("36500", 36500), ("1000000", 36500),
                            (HUGE, 36500), ("١٢", 12), ("٠٠٠٠٠٠٧", 7), ("٠٠٠٠٠١٢", 12), ("²", None),
                            ("0", None), ("٠", None), ("٠٠٠٠٠٠", None), ("-3", None), ("abc", None)):
            with self.subTest(typed=typed[:20]):
                self.assertEqual(cli._days(typed), days)
                days = days or 7
                self.assertIn(f"last {days} days", self.out("usage", typed))


class RouterColumn(Sandbox):
    def test_the_usage_table_says_the_router_rewrote_the_call_not_that_it_set_the_model(self):
        modpath.spawn({"session_id": "s1", "cwd": str(self.project), "parent_model": "claude-opus-5-5",
                       "kind": "subagent", "tool_input": {"subagent_type": "general-purpose",
                                                          "prompt": "list the files", "model": "haiku"}})
        row = next(r for r in ledger.read() if r.get("event") == "spawn")
        self.assertEqual((row["action"], row["model"], row["was"]), ("rewrite", "haiku", "haiku"))
        table = self.out("usage")
        self.assertIn("| Agent | Calls | Rewritten by router | Levels | Ran on |", table)
        self.assertNotIn("Model set by router", table)


class SkillSession(SkillLineSandbox):
    """The route and models skills pass ${CLAUDE_SESSION_ID} (skills.md, string substitutions), so they report the
    lists and the /model-router switch of the session they run in."""

    def setUp(self):
        super().setUp()
        modpath.start({"session_id": "s1", "settings": {"policy": {"availableModels": ["opus"]}}})
        self.advance(1)
        modpath.start({"session_id": "s2", "settings": {"policy": {"availableModels": ["haiku"]}}})

    def test_each_line_that_reads_the_lists_passes_the_session_id(self):
        for name, count in (("route", 2), ("models", 1)):
            text = (PLUGIN / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertEqual(text.count("--session-id='${CLAUDE_SESSION_ID}'"), count, name)

    @unittest.skipUnless(shutil.which("sh"), "needs sh")
    def test_a_skill_reads_its_own_sessions_lists_and_switch(self):
        settings.switch("s1", "off")
        self.assertIn("Routing: **off**. Cap: **none**. Strongest model in use: **opus**",
                      self.run_line("route", session_id="s1").stdout)
        self.assertIn("Routing: **auto**. Cap: **none**. Strongest model in use: **haiku**",
                      self.run_line("route", session_id="s2").stdout)

    def test_an_id_that_is_not_plain_is_ignored(self):
        for typed in ("${CLAUDE_SESSION_ID}", "../s1", "s1 s2", "x" * 129):
            with self.subTest(typed=typed[:20]):
                self.assertIn("Strongest model in use: **haiku**", self.out("policy", f"--session-id={typed}"))

    def test_with_no_id_and_no_record_of_this_project_no_list_applies(self):
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project / "elsewhere")}):
            self.assertIn("Strongest model in use: **fable**", self.out("policy"))


if __name__ == "__main__":
    unittest.main()
