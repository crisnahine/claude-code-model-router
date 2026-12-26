import unittest

from pigeonhole import mailin
from pigeonhole.store import Store
from tests.helpers import RULES, at, case, mail, message


class OwnWords(unittest.TestCase):
    def test_the_quoted_mail_goes(self):
        text = "Thank you!\n\nOn Mon, 2 Mar 2026 at 10:12, Ines wrote:\n> Dear Ada\nmore"
        self.assertEqual(mailin.own_words(text), "Thank you!")

    def test_other_languages(self):
        for line in ("Am 02.03.2026 um 10:12 schrieb Ines:", "Le 2 mars 2026 à 10:12, Ines a écrit :", "Von: Ines <office@wrenfield.example>"):
            with self.subTest(line):
                self.assertEqual(mailin.own_words(f"Danke\n{line}\nDear Ada"), "Danke")

    def test_the_signature_goes(self):
        self.assertEqual(mailin.own_words("Hello\n-- \nAda Moss\nFlat 12"), "Hello")

    def test_a_line_that_only_begins_with_on_stays(self):
        self.assertEqual(mailin.own_words("On Monday it was cold.\nNow it isn't."), "On Monday it was cold.\nNow it isn't.")

    def test_a_very_long_mail_is_cut(self):
        self.assertEqual(len(mailin.own_words("x" * 300_000)), 200_000)


class Take(unittest.TestCase):
    def setUp(self):
        self.store = Store("unused.json", 1002, [case("WH-1001", messages=[message("2026-03-02"), message("2026-03-03", "reply")])])

    def take(self, day="2026-03-05", **fields):
        return mailin.take(self.store, mail(**fields), at(day), RULES)

    def test_a_new_matter_is_a_new_case(self):
        new = self.take(subject="Fwd: Leaking pipe", text="It drips.")
        self.assertEqual((new.number, new.subject, new.team, new.tags), ("WH-1002", "Leaking pipe", "repairs", ["water"]))
        self.assertEqual((new.sender, new.address), ("Ada Moss", "ada.moss@mail.example"))

    def test_a_number_in_the_subject_leads_to_its_case(self):
        self.store.get("WH-1001").status = "waiting"
        same = self.take(subject="Re: [wh-1001] A question", text="And another thing")
        self.assertEqual((same.number, same.status, len(same.messages), len(self.store)), ("WH-1001", "open", 3, 1))

    def test_a_number_that_we_never_gave_starts_a_new_case(self):
        self.assertEqual(self.take(subject="[WH-7777] Hello").number, "WH-1002")

    def test_a_closed_case_opens_again_for_30_days(self):
        self.store.get("WH-1001").status = "closed"
        self.assertEqual(self.take("2026-04-02", subject="[WH-1001]").number, "WH-1001")

    def test_after_that_it_is_a_new_one_with_a_note(self):
        self.store.get("WH-1001").status = "closed"
        new = self.take("2026-04-03", subject="[WH-1001] Again")
        self.assertEqual(new.number, "WH-1002")
        self.assertIn("WH-1001", new.messages[-1].text)

    def test_html_becomes_text(self):
        new = self.take(text="<style>p{}</style><p>Tap &amp; sink</p><p>drip</p>", kind="text/html")
        self.assertEqual(new.messages[0].text, "Tap & sink\ndrip")

    def test_automatic_answers_and_our_own_mails_are_passed_over(self):
        self.assertIsNone(self.take(Auto_Submitted="auto-replied"))
        self.assertIsNone(self.take(sender="Ines <office@wrenfield.example>"))
        self.assertIsNotNone(self.take(Auto_Submitted="no"))
        self.assertEqual(len(self.store), 2)
