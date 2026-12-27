from oarlist.text import comparable
from tests.helpers import WithRegister


class Letters(WithRegister):
    def test_marks_and_capitals(self):
        for one, other in (("Łucja", "lucja"), ("Wójtyński", "WOJTYNSKI"), ("Großkopf", "GROSSKOPF"), ("Zoe\u0308", "zoë"), ("İlker", "ilker"), ("Işıl", "ISIL")):
            self.assertEqual(comparable(one), comparable(other))

    def test_no_guessing(self):
        self.assertNotEqual(comparable("Müller"), comparable("mueller"))

    def test_the_card_codes_stay(self):
        path = self.folder / "members.csv"
        path.write_text(path.read_text(encoding="utf-8").replace("Halvorsen", "Śliwka"), encoding="utf-8")
        self.assertEqual(self.run_command("find", "sliw")[1], ["M0001  Ingeborg Śliwka  HAL  Halsund"])
        self.assertTrue(self.run_command("card", "M0001")[1][0].startswith("XLIW-0001-"))
