"""Customers, staff, and who asks for something."""
import dataclasses

from shop.errors import BadRequest, NotFound

CUSTOMER, STAFF, SUPERVISOR = "customer", "staff", "supervisor"


@dataclasses.dataclass(frozen=True)
class Caller:
    id: str
    role: str

    @property
    def is_staff(self):
        return self.role in (STAFF, SUPERVISOR)

    @property
    def is_supervisor(self):
        return self.role == SUPERVISOR


# The shop itself, for what a job does with nobody asking.
SYSTEM = Caller("system", STAFF)


def customer_caller(customer_id):
    return Caller(f"customer-{customer_id}", CUSTOMER)


def add_customer(conn, name, email):
    email = email.strip().lower()
    if email.count("@") != 1 or email.startswith("@") or email.endswith("@"):
        raise BadRequest(f"not a mail address: {email}")
    if conn.execute("SELECT 1 FROM customers WHERE email = ?", (email,)).fetchone():
        raise BadRequest("there is an account with this address")
    return conn.execute("INSERT INTO customers (name, email) VALUES (?, ?)", (name.strip(), email)).lastrowid


def email_of(conn, customer_id):
    row = conn.execute("SELECT email FROM customers WHERE id = ?", (customer_id,)).fetchone()
    if row is None:
        raise NotFound(f"no customer {customer_id}")
    return row["email"]
