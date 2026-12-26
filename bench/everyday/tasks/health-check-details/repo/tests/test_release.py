import unittest

from lanebook import release


class Ready(unittest.TestCase):
    def wait(self, *answers, tries=30):
        left, self.pauses = list(answers), []

        def ask():
            answer = left.pop(0) if len(left) > 1 else left[0]
            if isinstance(answer, Exception):
                raise answer
            return answer

        return release.wait_until_ready(ask, self.pauses.append, tries)

    def test_at_once(self):
        self.assertEqual(self.wait((200, {"status": "ok"})), 1)
        self.assertEqual(self.pauses, [])

    def test_after_a_while(self):
        self.assertEqual(self.wait(ConnectionRefusedError(), ConnectionRefusedError(), (200, {"status": "ok"})), 3)
        self.assertEqual(self.pauses, [2, 2])

    def test_never(self):
        with self.assertRaisesRegex(release.NotReady, "after 4 tries, the last one gave: 502"):
            self.wait((502, {}), tries=4)
        with self.assertRaisesRegex(release.NotReady, "ConnectionRefusedError"):
            self.wait(ConnectionRefusedError(), tries=2)


if __name__ == "__main__":
    unittest.main()
