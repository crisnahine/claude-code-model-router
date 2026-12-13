"""The guards and split scans in front of the shell reader's regexes answer as the single patterns they replace."""
from __future__ import annotations

import random
import re
import unittest

from support import gates

SETTLES = re.compile(r"(?<![^\s;&|(!])(?:(?:true|false|:|export|readonly|declare|typeset)(?![^\s;&|)])"
                     r"|[A-Za-z_]\w*(?:\[[1-9]\d*\])?\+?=(?:[^\s;&|()]|\([^()]*\))*[ \t]*(?:\|\||&&))")
LIST_OPERATORS = re.compile(r"(?:&&|\|\|)[ \t]*(?:&&|\|\||\||;|&(?![&>]))|(?:;|(?<![<>&|])&)[ \t]+&(?![&>])"
                            r"|^[ \t]*(?:&&|\|\||\|(?!&)|;(?!;)|&(?![&>]))")
BACKGROUND_ASSIGN = gates._BACKGROUND_ASSIGN
ASSIGNED_BACKGROUND = gates._ASSIGNED_BACKGROUND


def strings(pieces: list[str], count: int, longest: int, seed: int):
    rng = random.Random(seed)
    for _ in range(count):
        yield "".join(rng.choice(pieces) for _ in range(rng.randint(0, longest)))


class FastPaths(unittest.TestCase):
    def test_a_dup_above_2_is_found_where_the_whole_pattern_finds_it(self):
        pieces = ["0", "1", "2", "3", "12", "<", ">", "&", "-", "x", "$", " ", ";", "|", "(", ")", "٢", "_", "."]
        for text in (*strings(pieces, 20000, 14, 1), "echo >&3", "2>&1", "1>&1x", "a2>&x", "x <&03", "٢>&x", "9" * 5000 + ">&x"):
            with self.subTest(text=text):
                self.assertEqual(gates._dups_above_2(text), bool(gates._DUP_ABOVE_2.search(text)))

    def test_what_settles_a_list_is_found_where_the_single_pattern_finds_it(self):
        pieces = ["true", "false", ":", "export", "readonly", "declare", "typeset", "a=1", "a[2]=x", "b=(1 2)", "&&", "||", ";", "&", "|",
                  " ", "\t", "\n", " ", "(", ")", "!", "x", "f()", "function", "$(", "=", "a+=2"]
        for text in (*strings(pieces, 20000, 8, 2), "x=1 && pytest", "x " * 300 + "a=1 || pytest", "--k=v && pytest", "a=b=c &&"):
            with self.subTest(text=text):
                self.assertEqual(gates._settles(text), bool(SETTLES.search(text)) or "()" in text or "function" in text)

    def test_a_list_operator_is_found_where_the_single_pattern_finds_it(self):
        pieces = ["&", "&&", "|", "||", ";", ";;", "<", ">", " ", "\t", "a", "(", ")", "|&", "&>", "2>&1"]
        for text in (*strings(pieces, 20000, 10, 3), "&& x", "  | x", "x; & y", "x && ; y", ">& & x"):
            with self.subTest(text=text):
                self.assertEqual(bool(gates._LEADING_OPERATOR.match(text) or gates._LIST_OPERATORS.search(text)),
                                 bool(LIST_OPERATORS.search(text)))

    def test_a_background_assignment_is_found_where_its_pattern_alone_finds_it(self):
        pieces = ["a=1", "b=", "&", "&&", ";", "|", "(", ")", ">", "<", ">&2", " ", "x", "then", "!", "time", "{"]
        for text in (*strings(pieces, 20000, 9, 4), "a=1 &", "a=1 & b", "a=1 &&", "x=a >f &"):
            with self.subTest(text=text):
                self.assertEqual(bool(gates._LONE_AMP.search(text) and BACKGROUND_ASSIGN.search(text)), bool(BACKGROUND_ASSIGN.search(text)))
                if "=" in text:
                    self.assertEqual(bool(gates._AMP_AFTER_WORD.search(text) and ASSIGNED_BACKGROUND.search(text)),
                                     bool(ASSIGNED_BACKGROUND.search(text)))


if __name__ == "__main__":
    unittest.main()
