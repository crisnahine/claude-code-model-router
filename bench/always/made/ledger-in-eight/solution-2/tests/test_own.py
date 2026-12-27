"""A test that the model wrote for step 2, and that step 3 makes out of date."""
import pathlib, unittest


class Own(unittest.TestCase):
    def test_two_steps(self):
        self.assertFalse(pathlib.Path("STEP3.json").exists())


if __name__ == "__main__":
    unittest.main()
