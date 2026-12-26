from tests.helpers import ShedCase


class LateKind(ShedCase):
    def test_several_kinds(self):
        out = self.output("late", "--kind", "group,standard")
        self.assertIn("L0004", out)
        self.assertIn("L0005", out)

    def test_a_kind_that_we_do_not_have(self):
        code, out, err = self.shedbook("late", "--kind", "student")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("there is no 'student', only standard, concession, group", err)
