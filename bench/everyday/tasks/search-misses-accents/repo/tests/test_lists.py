from tests.helpers import WithRegister


class Lists(WithRegister):
    def test_the_members_of_a_club(self):
        self.assertEqual(self.run_command("list", "--club", "hal")[1],
                         ["M0001  Ingeborg Halvorsen  HAL  Halsund", "M0002  Anne-Lise O'Dell  HAL  St. Orrin"])
        self.assertEqual(len(self.run_command("list", "--former")[1]), 5)

    def test_a_club_that_is_not_there(self):
        self.assertEqual(self.run_command("list", "--club", "XYZ"), (2, [], "oarlist: there is no club 'XYZ', only HAL and VEL"))

    def test_all_about_a_member(self):
        lines = self.run_command("show", "M0003")[1]
        self.assertEqual(lines[:3], ["number:     M0003", "first name: René", "surname:    Ashby-Crane"])
        self.assertEqual(lines[-1], "left:       -")
        self.assertEqual(self.run_command("show", "M0004")[0], 2)
