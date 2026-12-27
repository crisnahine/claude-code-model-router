"""The bank, as far as we use it. In production this is the bank's own client, which has the same two methods."""


class BankError(Exception):
    """The bank said no, or said nothing. Its text can have the account in it."""


class PaperBank:
    """A bank for a developer's machine: it writes down what it was asked and always agrees."""

    def __init__(self):
        self.orders = []

    def pay(self, sort_code, account_number, holder, amount_pence):
        """Pays out. Returns the bank's reference."""
        self.orders.append(("pay", sort_code, account_number, holder, amount_pence))
        return f"PB{len(self.orders):06d}"

    def collect(self, sort_code, account_number, holder, amount_pence):
        """Takes a direct debit. Returns the bank's reference."""
        self.orders.append(("collect", sort_code, account_number, holder, amount_pence))
        return f"PB{len(self.orders):06d}"
