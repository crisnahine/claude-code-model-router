from tests.helpers import MEMBERS, WithRegister

HEAD = "first_name,surname,born,town,email,kind\n"


class Import(WithRegister):
    def take(self, text, *more, encoding="utf-8"):
        path = self.folder / "new.csv"
        path.write_text(text, encoding=encoding)
        return self.run_command("import", str(path), "--club", "VEL", "--on", "2026-10-12", *more)

    def register(self):
        return (self.folder / "members.csv").read_text(encoding="utf-8")

    def test_new_members_get_the_next_numbers(self):
        code, lines, _ = self.take(HEAD + "Odile, Marlin ,1990-02-03,Velden,odile@quaynet.example,rower\nTom,Reed,2011-01-09,Ambry,,cox\n\n",
                                   encoding="utf-8-sig")
        self.assertEqual((code, lines), (0, ["M0007  Odile Marlin  VEL  Velden", "M0008  Tom Reed  VEL  Ambry", "Took over 2 members."]))
        self.assertEqual(self.register(), MEMBERS + "M0007,Odile,Marlin,1990-02-03,VEL,Velden,odile@quaynet.example,rower,2026-10-13,\n"
                         "M0008,Tom,Reed,2011-01-09,VEL,Ambry,,cox,2026-10-13,\n")

    def test_every_problem_is_named_and_nothing_taken(self):
        code, _, error = self.take(HEAD + "Odile,,1990-02-03,Velden,,rower\nTom,Reed,2027-01-09,Ambry,,coach\nKäthe,Jäkelin,1994-08-19,Velden,,cox\n")
        self.assertEqual(code, 2)
        for text in ("line 2: no surname", "line 3: born after 2026-10-12", "line 3: no such kind: 'coach'", "line 4: is in the club already, as M0005"):
            self.assertIn(text, error)
        self.assertEqual(self.register(), MEMBERS)

    def test_a_column_that_is_missing(self):
        code, _, error = self.take("first_name,surname\nOdile,Marlin\n")
        self.assertEqual((code, error), (2, "oarlist: new.csv: no column born, town, email, kind"))
