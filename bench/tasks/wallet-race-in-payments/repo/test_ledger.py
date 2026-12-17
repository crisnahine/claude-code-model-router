import unittest

from ledger import wallet
from ledger.store import Store


class TestWallet(unittest.TestCase):
    def test_a_new_wallet_holds_nothing(self):
        self.assertEqual(wallet.balance(Store(), "w"), 0)

    def test_credits_add_up(self):
        store = Store()
        wallet.credit(store, "w", 30)
        wallet.credit(store, "w", 12)
        self.assertEqual(wallet.balance(store, "w"), 42)

    def test_a_transfer_moves_cents(self):
        store = Store()
        wallet.credit(store, "a", 100)
        wallet.transfer(store, "a", "b", 60)
        self.assertEqual((wallet.balance(store, "a"), wallet.balance(store, "b")), (40, 60))

    def test_a_transfer_past_the_balance_is_refused_and_changes_nothing(self):
        store = Store()
        wallet.credit(store, "a", 10)
        with self.assertRaises(wallet.InsufficientFunds):
            wallet.transfer(store, "a", "b", 11)
        self.assertEqual((wallet.balance(store, "a"), wallet.balance(store, "b")), (10, 0))

    def test_the_store_compares_before_it_puts(self):
        store = Store()
        self.assertTrue(store.compare_and_put("k", None, 1))
        self.assertFalse(store.compare_and_put("k", None, 2))
        self.assertTrue(store.compare_and_put("k", 1, 3))
        self.assertEqual(store.get("k"), 3)
