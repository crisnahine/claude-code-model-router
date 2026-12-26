import unittest

from stockroom.settings import Settings, SettingsError, from_environment


class SettingsTest(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(from_environment({}), Settings())

    def test_values(self):
        settings = from_environment({"STOCKROOM_WAREHOUSES": "HAL, NOR", "STOCKROOM_ONLINE_WAREHOUSES": "NOR",
                                     "STOCKROOM_CACHE_ENABLED": "0", "STOCKROOM_CACHE_TTL_SECONDS": "10"})
        self.assertEqual((settings.warehouses, settings.online_warehouses), (("HAL", "NOR"), ("NOR",)))
        self.assertEqual((settings.cache_enabled, settings.cache_ttl_seconds), (False, 10))

    def test_mistakes_stop_the_start(self):
        for environ in ({"STOCKROOM_CACHE_ENABLED": "yes"}, {"STOCKROOM_LOW_STOCK": "-1"}, {"STOCKROOM_WAREHOUSES": "HAL,ALL"},
                        {"STOCKROOM_ONLINE_WAREHOUSES": "KVI"}, {"STOCKROOM_CACHE_MAX_ENTRIES": "0"}):
            with self.assertRaises(SettingsError, msg=environ):
                from_environment(environ)


if __name__ == "__main__":
    unittest.main()
