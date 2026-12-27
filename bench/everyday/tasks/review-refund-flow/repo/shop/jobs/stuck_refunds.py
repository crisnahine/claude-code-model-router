"""Tells staff about refunds that Paywick should have settled by now (docs/operations.md)."""
import datetime as dt

from shop import clock, config, money, notifications


def run(conn, gateway):
    """Mails one list of the refunds that have been processing for over a day. Returns how many there are."""
    limit = clock.to_text(clock.now() - dt.timedelta(hours=config.STUCK_AFTER_HOURS))
    rows = conn.execute(
        "SELECT id, order_id, amount, currency, COALESCE(decided_at, created_at) AS since FROM refunds"
        " WHERE status = 'processing' AND since < ? ORDER BY since, id",
        (limit,),
    ).fetchall()
    if rows:
        lines = [
            f"refund-{row['id']}  order {row['order_id']}  {money.format_amount(row['amount'], row['currency'])}"
            f"  since {row['since']}"
            for row in rows
        ]
        notifications.queue(conn, config.STAFF_MAILBOX, f"{len(rows)} refunds are stuck", "\n".join(lines))
    return len(rows)
