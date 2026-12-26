"""The customers, as far as their mail goes."""


class UnknownCustomer(ValueError):
    pass


class Customers:
    def __init__(self, db, clock):
        self.db, self.clock = db, clock

    def add(self, email: str, name: str) -> None:
        """A new customer, or one who had closed the account and is back."""
        known = self.db.one("SELECT closed_at FROM customers WHERE email = ?", email)
        if known and known["closed_at"] is None:
            raise ValueError(f"{email} has an account")
        self.db.run("INSERT OR REPLACE INTO customers (email, name, signed_up_at) VALUES (?, ?, ?)", email, name,
                    self.clock.now())

    def close(self, email: str) -> None:
        self.get(email)
        self.db.run("UPDATE customers SET closed_at = ? WHERE email = ?", self.clock.now(), email)

    def opt_out(self, email: str) -> None:
        self.get(email)
        self.db.run("UPDATE customers SET opted_out_at = ? WHERE email = ?", self.clock.now(), email)

    def get(self, email: str) -> dict:
        found = self.db.one("SELECT * FROM customers WHERE email = ? AND closed_at IS NULL", email)
        if not found:
            raise UnknownCustomer(f"no account for {email}")
        return found

    def readers(self) -> list:
        """Who gets the newsletter."""
        return self.db.rows("SELECT * FROM customers WHERE closed_at IS NULL AND opted_out_at IS NULL ORDER BY email")

    def wants(self, email: str, kind: str) -> bool:
        """Whether a mail of this kind may go to this address now."""
        if kind != "newsletter":
            return True
        found = self.db.one("SELECT opted_out_at FROM customers WHERE email = ? AND closed_at IS NULL", email)
        return found is not None and found["opted_out_at"] is None
