from .helpers import MINUTE, PostroomCase


class Customers(PostroomCase):
    def test_no_second_account(self):
        self.post.sign_up("jorun@example.org", "Jorun")
        with self.assertRaisesRegex(ValueError, "has an account"):
            self.post.sign_up("jorun@example.org", "Jorun B")
        self.assertEqual(len(self.post.waiting()), 1)

    def test_who_comes_back_is_welcome_again(self):
        self.post.sign_up("jorun@example.org", "Jorun")
        self.post.work(MINUTE)
        self.post.close_account("jorun@example.org")
        self.post.sign_up("jorun@example.org", "Jorun")
        self.post.work(MINUTE)
        self.assertEqual(self.subjects(), ["Welcome to Tansy & Rook, Jorun"] * 2)
