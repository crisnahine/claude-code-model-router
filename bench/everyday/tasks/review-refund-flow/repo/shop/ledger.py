"""The ledger. docs/ledger.md has the accounts and their signs."""
import csv
import io

from shop import clock


def post(conn, ref, currency, amounts):
    """Books one event: `amounts` by account, which add up to zero. The caller is inside a transaction."""
    if sum(amounts.values()) != 0:
        raise ValueError(f"the entries of {ref} don't add up to zero")
    conn.executemany(
        "INSERT INTO ledger_entries (ref, account, amount, currency, at) VALUES (?, ?, ?, ?, ?)",
        [
            (ref, account, amount, currency, clock.to_text(clock.now()))
            for account, amount in amounts.items()
            if amount != 0
        ],
    )


def balance(conn, account, currency):
    row = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM ledger_entries WHERE account = ? AND currency = ?", (account, currency)
    ).fetchone()
    return row[0]


def entries(conn, ref):
    """The rows of one event, as (account, amount)."""
    rows = conn.execute("SELECT account, amount FROM ledger_entries WHERE ref = ? ORDER BY id", (ref,))
    return [(row["account"], row["amount"]) for row in rows]


def month(conn, year, number):
    """What each account moved by in a month: {(account, currency): amount}."""
    prefix = f"{year:04d}-{number:02d}-"
    rows = conn.execute(
        "SELECT account, currency, SUM(amount) AS amount FROM ledger_entries WHERE substr(at, 1, 8) = ?"
        " GROUP BY account, currency ORDER BY account, currency",
        (prefix,),
    )
    return {(row["account"], row["currency"]): row["amount"] for row in rows}


def month_csv(conn, year, number):
    """The same as CSV, for finance to import."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["month", "account", "currency", "amount_minor"])
    for (account, currency), amount in month(conn, year, number).items():
        writer.writerow([f"{year:04d}-{number:02d}", account, currency, amount])
    return out.getvalue()
