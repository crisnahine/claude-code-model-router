from tests.helpers import WithRegister


class Cards(WithRegister):
    def test_the_code_of_a_member(self):
        self.assertEqual(self.run_command("card", "M0001")[1], ["HALV-0001-G"])
        self.assertEqual(self.run_command("card", "M0002")[1], ["ODEL-0002-N"])

    def test_a_short_surname_is_filled_up(self):
        self.assertEqual(self.run_command("card", "m0006")[1], ["LIXX-0006-V"])

    def test_a_friend_has_no_card(self):
        code, lines, error = self.run_command("card", "M0003")
        self.assertEqual((code, lines), (2, []))
        self.assertIn("no card", error)

    def test_the_gate_list_has_those_who_may_row_now(self):
        lines = self.run_command("gate-list")[1]
        self.assertEqual([line.split(",")[0] for line in lines], ["M0001", "M0002", "M0005"])
        self.assertEqual(self.run_command("gate-list", "--club", "vel")[1], [lines[2]])

    def test_a_card_opens_when_it_is_in_the_list(self):
        self.assertEqual(self.run_command("check-card", "HALV-0001-G")[1], ["opens: M0001  Ingeborg Halvorsen  HAL  Halsund"])
        for wrong in ("HALV-0001-V", "HALV-0002-G", "LIXX-0006-V", "HALV0001U"):
            self.assertEqual(self.run_command("check-card", wrong)[1], ["doesn't open"])
