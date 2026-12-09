"""No test file gains an `assertIn` or `assertNotIn` on a long text the plugin prints: each file's count is held where it
stands, and only goes down. A wording change then breaks the one test that holds the wording, not a hundred beside it."""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
LONG = 40
# Lower a number when you swap a sentence for a check on a field, a count or a flag. The table and the count must agree.
ALLOWED = {
    "test_bench.py": 79,
    "test_bench_round.py": 23,
    "test_ci.py": 10,
    "test_cli_arguments.py": 5,
    "test_closed_list_invariants.py": 3,
    "test_docs_assets.py": 3,
    "test_live_tools.py": 2,
    "test_mod_and_health.py": 2,
    "test_model_router.py": 138,
    "test_project_trust.py": 9,
    "test_standard_level.py": 1,
    "test_stop_check_commands.py": 16,
    "test_unnamed_calls.py": 13,
    "test_upstream_check.py": 3,
}


def long_literals(source: str) -> list[str]:
    """The first argument of each `assertIn` and `assertNotIn` call that is a text of 40 or more characters: a string, or
    an f-string by the text around its values."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("assertIn", "assertNotIn") and node.args):
            continue
        first = node.args[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            text = first.value
        elif isinstance(first, ast.JoinedStr):
            text = "".join(part.value for part in first.values if isinstance(part, ast.Constant))
        else:
            continue
        if len(text) >= LONG:
            found.append(text)
    return found


def files() -> list[str]:
    return sorted(path.name for path in HERE.glob("test_*.py"))


class Counter(unittest.TestCase):
    def test_a_text_of_40_characters_counts_and_one_of_39_does_not(self):
        self.assertEqual(len(long_literals(f"self.assertIn('{'a' * 40}', x)")), 1)
        self.assertEqual(long_literals(f"self.assertIn('{'a' * 39}', x)"), [])

    def test_assertin_and_assertnotin_count_and_other_calls_do_not(self):
        text = "a" * 45
        self.assertEqual(len(long_literals(f"t.assertNotIn('{text}', x)\nt.assertIn('{text}', x)")), 2)
        self.assertEqual(long_literals(f"t.assertEqual('{text}', x)\nt.assertTrue('{text}')\nassertIn('{text}', x)"), [])

    def test_only_the_first_argument_counts_and_a_name_or_a_short_text_does_not(self):
        text = "a" * 45
        self.assertEqual(long_literals(f"t.assertIn(word, '{text}')\nt.assertIn(x, y)\nt.assertIn()"), [])

    def test_an_f_string_counts_by_the_text_around_its_values(self):
        self.assertEqual(len(long_literals(f"t.assertIn(f'{{x}} {'a' * 40}', y)")), 1)
        self.assertEqual(long_literals(f"t.assertIn(f'{{x}} {{y}} {'a' * 10}', y)"), [])

    def test_a_text_written_over_two_lines_is_one_text(self):
        self.assertEqual(len(long_literals(f"t.assertIn('{'a' * 25}'\n         '{'b' * 25}', x)")), 1)


class Suite(unittest.TestCase):
    def counts(self) -> dict[str, int]:
        return {name: len(long_literals((HERE / name).read_text(encoding="utf-8"))) for name in files()}

    def test_no_file_has_more_long_assertions_than_its_row_and_a_file_with_no_row_has_none(self):
        counts = self.counts()
        self.assertEqual([name for name in ALLOWED if name not in counts], [], "a row with no file")
        more = {name: (n, ALLOWED.get(name, 0)) for name, n in counts.items() if n > ALLOWED.get(name, 0)}
        self.assertEqual(more, {}, f"an assertion on {LONG} or more characters of text was added (found, allowed)")

    def test_a_row_that_is_higher_than_its_file_needs_is_lowered(self):
        counts = self.counts()
        stale = {name: (counts.get(name, 0), n) for name, n in ALLOWED.items() if counts.get(name, 0) < n}
        self.assertEqual(stale, {}, "lower these rows in ALLOWED to the count found (found, allowed)")


if __name__ == "__main__":
    unittest.main()
