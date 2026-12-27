"""Customers and their credit."""
from typing import NamedTuple

from boxoffice.errors import NotFound


class Customer(NamedTuple):
    id: int
    name: str
    email: str
    credit: int


def load(conn, customer_id):
    row = conn.execute("SELECT id, name, email, credit FROM customers WHERE id = ?", (customer_id,)).fetchone()
    if row is None:
        raise NotFound("no such customer")
    return Customer(*row)


def add_credit(conn, customer, pence):
    conn.execute("UPDATE customers SET credit = credit + ? WHERE id = ?", (pence, customer.id))
