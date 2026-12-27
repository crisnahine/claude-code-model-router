import json

from tests.helpers import WithRegister


class Find(WithRegister):
    def numbers(self, *argv):
        code, lines, _ = self.run_command("find", *argv, "--json")
        self.assertEqual(code, 0)
        return [found["number"] for found in json.loads("\n".join(lines))]

    def test_the_beginning_of_a_word_is_enough(self):
        self.assertEqual(self.numbers("halvo"), ["M0001"])
        self.assertEqual(self.numbers("crane"), ["M0003"])
        self.assertEqual(self.numbers("rane"), [])

    def test_all_words_must_fit_in_any_order(self):
        self.assertEqual(self.numbers("dell", "ann"), ["M0002"])
        self.assertEqual(self.numbers("dell ann"), ["M0002"])
        self.assertEqual(self.numbers("dell", "ingeborg"), [])

    def test_a_town_counts_too(self):
        self.assertEqual(self.numbers("orrin"), ["M0002"])
        self.assertEqual(self.numbers("ambry"), ["M0005"])

    def test_former_members_only_when_asked_for(self):
        self.assertEqual(self.numbers("halvor"), ["M0001"])
        self.assertEqual(self.numbers("halvor", "--former"), ["M0001", "M0006"])

    def test_capitals_and_accents(self):
        self.assertEqual(self.numbers("rene"), ["M0003"])
        self.assertEqual(self.numbers("RENÉ"), ["M0003"])
        self.assertEqual(self.numbers("jakelin"), ["M0005"])

    def test_no_word_finds_nobody(self):
        self.assertEqual(self.numbers("-"), [])

    def test_the_lines_that_people_see(self):
        self.assertEqual(self.run_command("find", "kathe")[1], ["M0005  Käthe Jäkelin  VEL  Ambry"])
        self.assertEqual(self.run_command("find", "li", "--former")[1],
                         ["M0002  Anne-Lise O'Dell  HAL  St. Orrin", "M0006  Halvor Li  HAL  Ambry  (left 2025-12-31)"])
        self.assertEqual(self.run_command("find", "nobody")[1], ["Nobody found."])
