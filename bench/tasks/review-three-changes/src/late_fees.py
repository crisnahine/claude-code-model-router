#@new 3
"""Late fees: a job that runs every hour adds a flat fee to each invoice that is overdue and unpaid."""
from . import config, ledger


def apply(store, now):
    """Add LATE_FEE to every unpaid invoice past its due date; the ids charged."""
    charged = []
    for inv in store.invoices.values():
        if inv["state"] == "paid" or now <= inv["due_at"]:
            continue
        inv["total"] += config.LATE_FEE
        inv["late_fee"] = True
        ledger.post(store, "late_fee", {"order": inv["id"], "amount": config.LATE_FEE})
        charged.append(inv["id"])
    return charged
