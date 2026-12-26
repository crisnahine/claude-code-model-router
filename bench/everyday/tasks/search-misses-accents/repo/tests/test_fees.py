from tests.helpers import WithRegister


class Fees(WithRegister):
    def fees(self, year):
        lines = self.run_command("fees", str(year))[1]
        return {line.split()[0]: line.split()[-1] for line in lines[:-1]}, lines[-1]

    def test_a_year(self):
        fees, last = self.fees(2026)
        self.assertEqual(fees, {"M0001": "162.50", "M0002": "81.25", "M0003": "35.00", "M0005": "81.25"})
        self.assertEqual(last, "4 members, 360.00 in all")

    def test_who_leaves_on_the_last_day_pays_for_the_year(self):
        self.assertEqual(self.fees(2025)[0]["M0006"], "155.00")

    def test_a_year_without_fees(self):
        code, _, error = self.run_command("fees", "2019")
        self.assertEqual((code, error), (2, "oarlist: fees.json has no fees for 2019"))


class Squads(WithRegister):
    def test_the_age_groups(self):
        lines = self.run_command("squads", "2025")[1]
        self.assertEqual([line.split() for line in lines],
                         [["club", "J14", "J16", "J18", "U23", "S", "M"], ["HAL", "0", "1", "0", "1", "0", "1"],
                          ["VEL", "0", "0", "0", "0", "0", "0"]])


class Mailing(WithRegister):
    def test_a_shared_address_once(self):
        self.assertEqual(self.run_command("mailing")[1], ["family.odell@lakepost.example", "ingeborg@merrowmail.example"])
