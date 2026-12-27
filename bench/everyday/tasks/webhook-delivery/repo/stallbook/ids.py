"""IDs: a prefix and a number that counts up per prefix, such as BK-000123 or we_000004."""
import re

SHAPE = re.compile(r"^[A-Za-z]+[-_][0-9]{6,}$")


def next_id(db, prefix):
    """The next ID of this prefix. The prefix holds its own separator: "BK-", "we_". A number is never given twice,
    unless the transaction that took it is rolled back. Call it inside the transaction that stores the ID."""
    if not db.in_transaction:
        raise RuntimeError("next_id needs a transaction")
    db.execute("INSERT OR IGNORE INTO counters (prefix, last) VALUES (?, 0)", (prefix,))
    db.execute("UPDATE counters SET last = last + 1 WHERE prefix = ?", (prefix,))
    number = db.one("SELECT last FROM counters WHERE prefix = ?", (prefix,))["last"]
    return f"{prefix}{number:06d}"


def looks_like_id(text, prefix):
    return bool(SHAPE.match(text)) and text.startswith(prefix)
