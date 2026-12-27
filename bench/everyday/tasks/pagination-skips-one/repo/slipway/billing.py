"""Invoices: hours and parts of a job that is done."""
from slipway import jobs, money
from slipway.errors import conflict, missing


def lines(job):
    """(text, cents) for each line of the invoice, without VAT."""
    out = [(f"{job['quarters'] / 4:g} h in the shed", (job["quarters"] * money.RATE + 2) // 4)] if job["quarters"] else []
    return out + [(f"{part['count']} x {part['name']}", part["count"] * part["price"]) for part in job["parts"]]


def issue(db, now, number):
    """Write the invoice of a job, and return its number."""
    job = jobs.get(db, number)
    if job["status"] != "done":
        raise conflict(f"Job {number} isn't done yet.")
    if db.execute("SELECT 1 FROM invoices WHERE job = ? AND total > 0", (number,)).fetchone():
        raise conflict(f"Job {number} has an invoice.")
    unpriced = [part["name"] for part in job["parts"] if part["price"] is None]
    if unpriced:
        raise conflict(f"These parts have no price yet: {', '.join(unpriced)}.")
    total = money.with_vat(sum(cents for _, cents in lines(job)))
    return db.execute(
        "INSERT INTO invoices (job, issued, total) VALUES (?, ?, ?)", (number, now.date().isoformat(), total)).lastrowid


def credit(db, now, number):
    """Take an invoice back with another one over the same amount below zero. Both count as paid from then on."""
    row = db.execute("SELECT * FROM invoices WHERE number = ?", (number,)).fetchone()
    if row is None:
        raise missing("invoice", number)
    if row["total"] <= 0 or row["paid"]:
        raise conflict(f"Invoice {number} can't be taken back.")
    today = now.date().isoformat()
    db.execute("UPDATE invoices SET paid = ? WHERE number = ?", (today, number))
    return db.execute(
        "INSERT INTO invoices (job, issued, total, paid) VALUES (?, ?, ?, ?)", (row["job"], today, -row["total"], today)).lastrowid


def pay(db, day, number):
    if db.execute("UPDATE invoices SET paid = ? WHERE number = ? AND paid IS NULL", (day, number)).rowcount == 0:
        raise conflict(f"Invoice {number} is paid, or there is none with this number.")


def owed(db, customer):
    """What a customer still has to pay, in cents."""
    return db.execute(
        "SELECT COALESCE(SUM(i.total), 0) FROM invoices i JOIN jobs j ON j.number = i.job WHERE j.customer = ? AND i.paid IS NULL",
        (customer,)).fetchone()[0]
