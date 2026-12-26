import unittest

from common.settings import SettingError, Settings, load

TREE = {
    "kiln": {"heat": "${KILN_HEAT:-900}", "name": "${KILN_NAME}", "trays": 4},
    "glaze": {"heat": "@kiln.heat", "colours": ["ash", "sea"]},
    "loop": {"a": "@loop.b", "b": "@loop.a"},
}


class Values(unittest.TestCase):
    def test_a_variable_has_a_default(self):
        self.assertEqual(900, Settings(TREE, {}).get("kiln.heat"))
        self.assertEqual(1040.5, Settings(TREE, {"KILN_HEAT": "1040.5"}).get("kiln.heat"))

    def test_a_variable_without_one_has_to_be_there(self):
        with self.assertRaises(SettingError):
            Settings(TREE, {}).get("kiln.name")

    def test_a_setting_can_follow_another(self):
        self.assertEqual(950, Settings(TREE, {"KILN_HEAT": "950"}).get("glaze.heat"))
        self.assertEqual(70, Settings(TREE, {"INK__KILN__HEAT": "70"}).get("glaze.heat"))

    def test_a_program_can_have_its_own(self):
        settings = Settings(TREE, {"INK__KILN__TRAYS": "6", "INK__GLAZE__HEAT": "1200", "KILN_HEAT": "950"})
        self.assertEqual((6, 1200, 950), tuple(settings.get(key) for key in ("kiln.trays", "glaze.heat", "kiln.heat")))

    def test_circles_and_strangers(self):
        for key in ("loop.a", "kiln.colour", "oven.heat"):
            with self.assertRaises(SettingError):
                Settings(TREE, {}).get(key)


class Files(unittest.TestCase):
    def test_an_environment_changes_only_what_it_names(self):
        laptop, staging = load("laptop", {}), load("staging", {})
        self.assertNotEqual(laptop.get("mail.pause_seconds"), staging.get("mail.pause_seconds"))
        self.assertEqual(laptop.get("mail.host"), staging.get("mail.host"))


if __name__ == "__main__":
    unittest.main()
