import datetime
import unittest

from pigeonhole.query import Query, QueryError, Term, parse


def text(value, negated=False):
    return Term("text", (value,), negated)


class ParserTests(unittest.TestCase):
    def assertTerms(self, typed, *terms):
        self.assertEqual(parse(typed), Query(terms, "newest"))

    def assertFault(self, typed, position):
        with self.assertRaises(QueryError, msg=typed) as caught:
            parse(typed)
        self.assertEqual(caught.exception.position, position, typed)


class WhatComesOut(ParserTests):
    def test_the_example_of_the_page(self):
        self.assertTerms("boiler -tag:closed-block", text("boiler"), Term("tag", ("closed-block",), True))

    def test_the_parts_have_names(self):
        query = parse("-tag:water sort:oldest")
        self.assertEqual(query.sort, "oldest")
        self.assertEqual((query.terms[0].field, query.terms[0].values, query.terms[0].negated), ("tag", ("water",), True))


class WordsAndPhrases(ParserTests):
    def test_white_space_of_any_kind_separates(self):
        self.assertTerms(" cold\t\nwater   tap ", text("cold"), text("water"), text("tap"))

    def test_an_empty_text_has_no_terms(self):
        for typed in ("", "  \t\n"):
            with self.subTest(typed):
                self.assertTerms(typed)

    def test_everything_comes_out_in_small_letters(self):
        self.assertTerms('Boiler "Gas Leak" tag:Heating from:"Ada Moss" status:OPEN', text("boiler"), text("gas leak"),
                         Term("tag", ("heating",), False), Term("from", ("ada moss",), False), Term("status", ("open",), False))

    def test_white_space_in_a_phrase_stays(self):
        self.assertTerms('"no  hot\twater "', text("no  hot\twater "))

    def test_backslashes_in_a_phrase(self):
        self.assertTerms(r'"a 19\" screen"', text('a 19" screen'))
        self.assertTerms(r'"c:\\"', text("c:\\"))
        self.assertTerms(r'"c:\temp"', text(r"c:\temp"))

    def test_backslashes_outside(self):
        self.assertTerms(r"c:\\temp\n", text(r"c:\\temp\n"))

    def test_the_next_term_can_begin_right_behind_a_phrase(self):
        self.assertTerms('"gas leak"cellar "back door""attic"', text("gas leak"), text("cellar"), text("back door"),
                         text("attic"))
        self.assertTerms('from:"ada moss"-tag:water', Term("from", ("ada moss",), False), Term("tag", ("water",), True))

    def test_an_empty_phrase_is_left_out(self):
        self.assertTerms('""')
        self.assertTerms('boiler "" -"" tap', text("boiler"), text("tap"))

    def test_a_mark_within_a_word_is_a_character(self):
        self.assertTerms('19" monitor', text('19"'), text("monitor"))
        self.assertTerms('from:a"b c"', Term("from", ('a"b',), False), text('c"'))

    def test_single_quotes_mean_nothing(self):
        self.assertTerms("o'brien 'two words'", text("o'brien"), text("'two"), text("words'"))


class LeavingOut(ParserTests):
    def test_words_phrases_and_fields(self):
        self.assertTerms('-invoice -"gas leak" -status:closed', text("invoice", True), text("gas leak", True),
                         Term("status", ("closed",), True))

    def test_only_the_first_character_counts(self):
        self.assertTerms("e-mail --draft", text("e-mail"), text("-draft", True))

    def test_a_minus_alone_is_a_word(self):
        self.assertTerms("- boiler", text("-"), text("boiler"))
        self.assertTerms("boiler -", text("boiler"), text("-"))


class Fields(ParserTests):
    def test_every_field(self):
        day = datetime.date(2026, 3, 1)
        for typed, field, value in (("from:ada", "from", "ada"), ("to:rents", "to", "rents"), ("tag:lift", "tag", "lift"),
                                    ("status:waiting", "status", "waiting"), ("before:2026-03-01", "before", day),
                                    ("after:2026-03-01", "after", day)):
            with self.subTest(typed):
                self.assertTerms(typed, Term(field, (value,), False))

    def test_capitals_in_the_name(self):
        self.assertTerms("TAG:lift From:ada", Term("tag", ("lift",), False), Term("from", ("ada",), False))
        self.assertEqual(parse("Sort:oldest").sort, "oldest")

    def test_other_words_with_a_colon(self):
        for typed in ("10:30", "re:boiler", "https://wrenfield.example", ":", "tags:water"):
            with self.subTest(typed):
                self.assertTerms(typed, text(typed))

    def test_a_value_in_quotes(self):
        self.assertTerms('from:"ada  moss" lift', Term("from", ("ada  moss",), False), text("lift"))
        self.assertTerms('before:"2026-03-01"', Term("before", (datetime.date(2026, 3, 1),), False))

    def test_several_values(self):
        self.assertTerms("tag:heating,water status:open,waiting", Term("tag", ("heating", "water"), False),
                         Term("status", ("open", "waiting"), False))

    def test_empty_places_and_second_times_are_skipped(self):
        self.assertTerms("tag:heating,,water,", Term("tag", ("heating", "water"), False))
        self.assertTerms("tag:,heating,water,Heating", Term("tag", ("heating", "water"), False))

    def test_a_comma_in_quotes_or_in_another_field_separates_nothing(self):
        self.assertTerms('tag:"a,b"', Term("tag", ("a,b",), False))
        self.assertTerms("from:moss,ada to:rents,office", Term("from", ("moss,ada",), False), Term("to", ("rents,office",), False))


class Sort(ParserTests):
    def test_every_order_and_no_term(self):
        for order in ("newest", "oldest", "waiting"):
            with self.subTest(order):
                self.assertEqual(parse(f"tap sort:{order} lift"), Query((text("tap"), text("lift")), order))

    def test_the_last_one_counts(self):
        self.assertEqual(parse("sort:oldest tap sort:waiting"), Query((text("tap"),), "waiting"))
        self.assertEqual(parse("sort:oldest sort:newest"), Query((), "newest"))


class Twice(ParserTests):
    def test_the_first_keeps_its_place(self):
        self.assertTerms("boiler tap Boiler", text("boiler"), text("tap"))
        self.assertTerms("tag:water lift tag:WATER,", Term("tag", ("water",), False), text("lift"))

    def test_another_sign_or_field_is_another_term(self):
        self.assertTerms("boiler -boiler tag:boiler", text("boiler"), text("boiler", True), Term("tag", ("boiler",), False))

    def test_the_same_values_in_another_order_are_another_term(self):
        self.assertTerms("tag:heating,water tag:water,heating", Term("tag", ("heating", "water"), False),
                         Term("tag", ("water", "heating"), False))


class Limits(ParserTests):
    TWELVE = "a b c d e f g h i j k l"

    def test_twelve_are_fine(self):
        self.assertEqual(len(parse(self.TWELVE).terms), 12)

    def test_the_thirteenth_is_not(self):
        self.assertFault(self.TWELVE + " m", len(self.TWELVE) + 1)

    def test_what_is_left_out_does_not_count(self):
        self.assertEqual(len(parse(f'"" sort:oldest a a {self.TWELVE} b "" sort:newest').terms), 12)


class Errors(ParserTests):
    def test_it_is_a_value_error(self):
        self.assertTrue(issubclass(QueryError, ValueError))

    def test_a_mark_that_is_never_closed(self):
        self.assertFault('tap "gas leak', 4)
        self.assertFault('tap -from:"ada', 10)
        self.assertFault('"gas leak\\"', 0)

    def test_a_field_without_a_value(self):
        for typed in ("tag:", 'from:""', "tag:,", "tag: heating"):
            with self.subTest(typed):
                self.assertFault("tap " + typed, 4)

    def test_an_unknown_status_or_order(self):
        for typed in ("status:done", "status:open,done", 'status:"open,closed"', "sort:up"):
            with self.subTest(typed):
                self.assertFault("tap " + typed, 4)

    def test_a_day_that_is_none(self):
        for day in ("yesterday", "2026-3-1", "2026-03-1", "26-03-01", "2026-02-30", "2026-13-01", "01.03.2026"):
            with self.subTest(day):
                self.assertFault("tap before:" + day, 4)
                self.assertFault("after:" + day, 0)

    def test_an_order_cannot_be_left_out(self):
        self.assertFault("tap -sort:oldest", 4)

    def test_the_minus_belongs_to_the_term(self):
        self.assertFault("tap -status:done", 4)
