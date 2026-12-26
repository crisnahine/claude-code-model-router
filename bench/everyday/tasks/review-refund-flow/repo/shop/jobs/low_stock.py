"""Tells the buyers what is about to run out."""
from shop import config, notifications, stock


def run(conn, gateway):
    """Mails one list, the emptiest first. Returns how many products are on it."""
    low = stock.running_low(conn)
    if low:
        lines = [f"{level:>5}  {sku}  {title}" for sku, title, level in low]
        notifications.queue(conn, config.BUYERS_MAILBOX, f"{len(low)} products are running low", "\n".join(lines))
    return len(low)
