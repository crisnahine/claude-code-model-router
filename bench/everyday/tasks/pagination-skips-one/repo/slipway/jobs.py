"""What happens to a job, from the day a boat comes in until it goes back into the water."""
import datetime

from slipway.db import transaction
from slipway.errors import bad, conflict, missing

STATES = {"open": ("waiting", "done"), "waiting": ("open", "done"), "done": ()}


def get(db, number):
    row = db.execute(
        "SELECT j.*, c.name AS customer_name FROM jobs j JOIN customers c ON c.number = j.customer WHERE j.number = ?",
        (number,)).fetchone()
    if row is None:
        raise missing("job", number)
    parts = db.execute(
        "SELECT p.number, p.name, u.count, p.price FROM used_parts u JOIN parts p ON p.number = u.part WHERE u.job = ? ORDER BY p.number",
        (number,))
    return {**dict(row), "parts": [dict(part) for part in parts]}


def enter(db, now, customer, boat, work, due=None):
    """A new job. It can come without a day: then the boat stays ashore until the owner names one."""
    if db.execute("SELECT 1 FROM customers WHERE number = ?", (customer,)).fetchone() is None:
        raise missing("customer", customer)
    boat, work = " ".join(boat.split()), " ".join(work.split())
    if not boat or not work:
        raise bad("bad_job", "A job needs the name of the boat and the work to do.")
    due = _day(due) if due else None
    return db.execute(
        "INSERT INTO jobs (customer, boat, work, opened, due) VALUES (?, ?, ?, ?, ?)",
        (customer, boat, work, now.isoformat(timespec="minutes"), due)).lastrowid


def move(db, number, due):
    """Another day for the boat, or none at all."""
    job = get(db, number)
    if job["status"] == "done":
        raise conflict(f"Job {number} is done.")
    db.execute("UPDATE jobs SET due = ? WHERE number = ?", (_day(due) if due else None, number))


def set_status(db, now, number, status):
    job = get(db, number)
    if status not in STATES:
        raise bad("bad_status", f"A job is one of {', '.join(STATES)}.")
    if status not in STATES[job["status"]]:
        raise conflict(f"Job {number} is {job['status']}, so it can't become {status}.")
    finished = now.date().isoformat() if status == "done" else None
    db.execute("UPDATE jobs SET status = ?, finished = ? WHERE number = ?", (status, finished, number))


def add_hours(db, number, quarters):
    if get(db, number)["status"] == "done":
        raise conflict(f"Job {number} is done.")
    if quarters < 1:
        raise bad("bad_hours", "Time is entered in quarters of an hour, one at least.")
    db.execute("UPDATE jobs SET quarters = quarters + ? WHERE number = ?", (quarters, number))


def use_part(db, number, part, count):
    """Take parts from the shelf for a job."""
    if get(db, number)["status"] == "done":
        raise conflict(f"Job {number} is done.")
    if count < 1:
        raise bad("bad_count", "Take one at least.")
    with transaction(db):
        row = db.execute("SELECT stock FROM parts WHERE number = ?", (part,)).fetchone()
        if row is None:
            raise missing("part", part)
        if row["stock"] < count:
            raise conflict(f"There are {row['stock']} of part {part} left.")
        db.execute("UPDATE parts SET stock = stock - ? WHERE number = ?", (count, part))
        db.execute(
            "INSERT INTO used_parts VALUES (?, ?, ?) ON CONFLICT (job, part) DO UPDATE SET count = count + excluded.count",
            (number, part, count))


def _day(text):
    try:
        return datetime.date.fromisoformat(text).isoformat()
    except ValueError:
        raise bad("bad_day", f"{text!r} isn't a day like 2026-11-30.") from None
