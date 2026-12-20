"""No docs file gains a sentence over 40 words: each file's count of them is held where it stands, and only goes down."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LONG = 40
# The CHANGELOG is left out: its entries are written once and stay as they were.
# Lower a number when you split a sentence. The count and this table must agree, so the table never lags behind.
ALLOWED = {
    "README.md": 11,
    "CONTRIBUTING.md": 2,
    "docs/ARCHITECTURE.md": 107,
    "docs/BENCHMARKS.md": 28,
    "docs/CLAUDE_CODE_DOCS.md": 56,
    "docs/FAQ.md": 19,
    "docs/GLOSSARY.md": 14,
    "docs/GUIDE.md": 62,
    "docs/PERFORMANCE.md": 2,
    "docs/RELEASING.md": 2,
    "docs/ROADMAP.md": 2,
    "docs/SECURITY.md": 62,
    "docs/TESTING.md": 13,
}


def cells(row: str) -> list[str]:
    """A table row's cells, split on each `|` outside inline code; a separator row has none."""
    found, current, code = [], "", False
    for char in row.strip().strip("|"):
        if char == "`":
            code = not code
        if char == "|" and not code:
            found.append(current)
            current = ""
        else:
            current += char
    found.append(current)
    return [] if all(re.fullmatch(r"\s*:?-+:?\s*", cell) for cell in found) else [cell.strip() for cell in found]


def sentences(text: str) -> list[str]:
    """The prose sentences of a page: no code fence, comment, tag or heading, a link as its text, and each list item,
    each wrapped paragraph and each table cell read as its own run of words."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", lambda code: code[0].replace("<", "{").replace(">", "}"), text)  # `<<EOF` is no tag
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    blocks: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            if current:
                blocks.append(" ".join(current))
                current = []
        elif re.match(r"\s*([-*]|\d+\.) ", line) or line.lstrip().startswith(("|", "#", ">")):
            if current:
                blocks.append(" ".join(current))
            current = [line.strip()]
        else:
            current.append(line.strip())
    if current:
        blocks.append(" ".join(current))
    found: list[str] = []
    for block in blocks:
        if block.startswith("#"):
            continue
        block = re.sub(r"^([-*]|\d+\.) |^> ", "", block)
        for run in cells(block) if block.startswith("|") else [block]:
            found.extend(re.split(r"(?<=[.!?])\s+(?=[A-Z`\[(\"'])", run))
    return found


def long_sentences(text: str) -> list[str]:
    return [s for s in sentences(text) if len(s.split()) > LONG]


def pages() -> list[str]:
    paths = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", *sorted((ROOT / "docs").glob("*.md")),
             ROOT / "plugins" / "model-router" / "README.md"]
    return [path.relative_to(ROOT).as_posix() for path in paths]


class Counter(unittest.TestCase):
    def test_40_words_pass_and_41_fail(self):
        self.assertEqual(long_sentences(" ".join(["word"] * 40) + "."), [])
        self.assertEqual(len(long_sentences(" ".join(["word"] * 41) + ".")), 1)

    def test_two_sentences_of_30_words_are_two_short_ones(self):
        text = " ".join(["word"] * 30) + ". " + " ".join(["More"] * 30) + "."
        self.assertEqual(long_sentences(text), [])

    def test_a_paragraph_wrapped_over_lines_is_one_run_and_a_list_item_counts_alone(self):
        wrapped = "\n".join(["word word word word word"] * 9) + "\n"
        self.assertEqual(len(long_sentences(wrapped)), 1)
        items = "".join(f"- {' '.join(['word'] * 25)}.\n" for _ in range(3))
        self.assertEqual(long_sentences(items), [])
        self.assertEqual(len(long_sentences(f"- {' '.join(['word'] * 41)}.\n- short.\n")), 1)

    def test_a_fence_a_heading_a_comment_and_a_table_separator_are_skipped(self):
        words = " ".join(["word"] * 50)
        text = f"| a | b |\n|---|:---:|\n\n```\n{words}.\n```\n\n# {words}\n\n<!-- {words} -->\n"
        self.assertEqual(long_sentences(text), [])

    def test_each_table_cell_counts_alone(self):
        words = " ".join(["word"] * 30)
        self.assertEqual(long_sentences(f"| {words} | {words} |\n"), [])
        self.assertEqual(len(long_sentences(f"| {words} `a|b` {words}. | x |\n")), 1)

    def test_an_angle_bracket_in_inline_code_is_no_tag(self):
        text = "Run `a <<EOF` and then " + " ".join(["word"] * 30) + " and `b > c` and " + " ".join(["more"] * 10) + "."
        self.assertEqual(len(long_sentences(text)), 1)

    def test_a_tags_attributes_are_not_words(self):
        tag = '<a href="x" class="' + " ".join(["word"] * 50) + '">short end</a>.'
        self.assertEqual(long_sentences(tag), [])

    def test_a_link_counts_as_its_text_and_not_its_address(self):
        target = "https://example.com/" + "a-" * 60
        self.assertEqual(long_sentences(f"[{' '.join(['word'] * 39)}]({target}) end."), [])
        self.assertEqual(len(long_sentences(f"[{' '.join(['word'] * 40)}]({target}) end.")), 1)


class Docs(unittest.TestCase):
    def counts(self) -> dict[str, int]:
        return {name: len(long_sentences((ROOT / name).read_text(encoding="utf-8"))) for name in pages()}

    def test_no_page_has_more_long_sentences_than_its_row_and_a_page_with_no_row_has_none(self):
        counts = self.counts()
        self.assertEqual([name for name in ALLOWED if name not in counts], [], "a row with no page")
        more = {name: (n, ALLOWED.get(name, 0)) for name, n in counts.items() if n > ALLOWED.get(name, 0)}
        self.assertEqual(more, {}, f"a sentence over {LONG} words was added: split it (found, allowed)")

    def test_a_row_that_is_higher_than_its_page_needs_is_lowered(self):
        counts = self.counts()
        stale = {name: (counts.get(name, 0), n) for name, n in ALLOWED.items() if counts.get(name, 0) < n}
        self.assertEqual(stale, {}, "lower these rows in ALLOWED to the count found (found, allowed)")


if __name__ == "__main__":
    unittest.main()
