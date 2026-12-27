"""No page that is written by hand for people has a sentence over 40 words. Left out are docs/BENCHMARKS.md, which bench/analyze.py writes, the changelog, the
RULES.md of each round, which was fixed before the round, and the texts that the plugin has for Claude. The pages that say where
`session_routing: auto` acts name the version of Opus that the code does."""
from __future__ import annotations

import re
import unittest

from support import PLUGIN, ROOT

LONG = 40


def sentences(text: str) -> list[str]:
    """The prose sentences of a page: no code fence, comment, tag or heading, a link as its text, and each list item,
    each wrapped paragraph and each table cell read as its own run of words."""
    text = re.sub(r"```.*?```|<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", lambda code: re.sub("[<>|]", "_", code[0]), text)  # `<<EOF` is no tag, and `a|b` no cell
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    runs = [""]
    for line in text.splitlines():
        if re.match(r"\s*(?:[-*>]|\d+\.) ", line) or not line.strip():
            runs.append(line)
        elif line.startswith(("#", "|")):
            runs += [*(line.split("|") if line.startswith("|") else []), ""]
        else:
            runs[-1] += " " + line
    return [sentence for run in runs for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z`\[(\"'])", re.sub(r"^\s*(?:[-*>]|\d+\.) ", "", run))]


def long_sentences(text: str) -> list[str]:
    return [one for one in sentences(text) if len(one.split()) > LONG]


class Docs(unittest.TestCase):
    def test_no_page_written_by_hand_has_a_long_sentence(self):
        for path in sorted({*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md"), *(ROOT / "bench").glob("*.md"), PLUGIN / "README.md"}):
            if path.name not in ("BENCHMARKS.md", "CHANGELOG.md"):
                with self.subTest(path.relative_to(ROOT).as_posix()):
                    self.assertEqual(long_sentences(path.read_text(encoding="utf-8")), [], f"split a sentence over {LONG} words")

    def test_the_rules_that_each_claude_session_here_reads_stay_short(self):
        self.assertLessEqual(len((ROOT / "CLAUDE.md").read_text(encoding="utf-8").splitlines()), 60)

    def test_no_page_holds_the_marks_of_an_unsettled_merge(self):
        for path in [*ROOT.glob("*.md"), *PLUGIN.rglob("*.md"), *(ROOT / "docs").glob("*.md"), *(ROOT / "bench").glob("*.md"), *(ROOT / "site").iterdir()]:
            if path.is_file():
                with self.subTest(path.relative_to(ROOT).as_posix()):
                    self.assertNotRegex(path.read_text(encoding="utf-8"), r"(?m)^(?:<{7}|={7}|>{7})(?: |$)")

    def test_each_page_names_the_version_of_opus_that_auto_acts_on(self):
        major, minor = re.search(r"\bisTested = .*\[(\d+), (\d+)\]", (PLUGIN / "hooks/core/ids.ts").read_text(encoding="utf-8")).groups()
        for path in (ROOT / "README.md", *(ROOT / "docs" / name for name in ("GUIDE.md", "FAQ.md", "TESTING.md")), ROOT / "site/index.html",
                     ROOT / "site/llms.txt", PLUGIN / "README.md", PLUGIN / ".claude-plugin/plugin.json"):
            with self.subTest(path.relative_to(ROOT).as_posix()):
                text = re.sub(r"<!--f [\w-]+-->.*?<!--/f-->", " ", path.read_text(encoding="utf-8"), flags=re.S)  # a round's figures name what it ran on
                told = [one for one in sentences(text) if re.search(r"\bauto\b", one) and "benchmark" not in one]
                named = [version for one in told for version in re.findall(r"\bOpus (\d+\.\d+)", one)]
                self.assertEqual({*named}, {f"{major}.{minor}"}, "hooks/core/ids.ts (isTested) and this page name another Opus for `session_routing: auto`")

    def test_only_words_that_run_on_count(self):
        def words(count: int) -> str:
            return " ".join(["word"] * count)

        for text in (f"{words(41)}.", "\n".join([words(5)] * 9), f"- {words(41)}.\n- short.", f"| {words(41)} | x |", f"[{words(40)}](x) end.",
                     f"`a <<EOF` {words(38)} `b > c`."):
            self.assertEqual(len(long_sentences(text)), 1, text)
        for text in (f"{words(40)}.", f"{words(30)}. More {words(30)}.", f"- {words(25)}\n" * 3, f"| {words(30)} | {words(30)} |", f"# {words(50)}",
                     f"```\n{words(50)}\n```\n<!-- {words(50)} -->", f'<a class="{words(50)}">end</a>.', f"[{words(39)}](https://example.com/a) end."):
            self.assertEqual(long_sentences(text), [], text)


if __name__ == "__main__":
    unittest.main()
