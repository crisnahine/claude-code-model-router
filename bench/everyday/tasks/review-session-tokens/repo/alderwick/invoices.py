"""One invoice for each member and month: the plan, and what went beyond it."""
from alderwick import allowances, clock
from alderwick.db import transaction


def _amount(plan, eighths_over):
    """The price of a plan with so much beyond it. Part of a krona counts as a whole one."""
    return plan.price + -(-eighths_over * plan.extra // 8)


def write_month(conn, year, month):
    """Writes the invoices of a month that has ended. Whoever has one keeps it. Returns how many are new."""
    name = f"{year:04d}-{month:02d}"
    new = 0
    with transaction(conn):
        people = conn.execute(
            "SELECT id, plan, active FROM members WHERE id NOT IN (SELECT member_id FROM invoices WHERE month = ?)"
            " ORDER BY id",
            (name,),
        ).fetchall()
        for person in people:
            plan = allowances.PLANS[person["plan"]]
            used = allowances.used(conn, person["id"], year, month)
            if not person["active"] and used == 0:
                continue
            beyond = allowances.over(plan, used)
            amount = _amount(plan, beyond)
            if amount == 0:
                continue
            conn.execute(
                "INSERT INTO invoices (member_id, month, plan_price, eighths_over, amount, at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (person["id"], name, plan.price, beyond, amount, clock.text()),
            )
            new += 1
    return new


def of_member(conn, member_id):
    rows = conn.execute(
        "SELECT month, plan_price, amount FROM invoices WHERE member_id = ? ORDER BY month DESC", (member_id,)
    )
    return [dict(row) for row in rows]
