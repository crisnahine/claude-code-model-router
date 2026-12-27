"""Lists and numbers."""


def overdue(conn, day):
    return conn.execute(
        """
        SELECT l.*, r.name FROM loans l JOIN readers r ON r.number = l.reader
        WHERE l.back_on IS NULL AND l.due_on < ?
        ORDER BY l.due_on, l.barcode
        """,
        (day,),
    ).fetchall()


def stock(conn):
    return conn.execute(
        """
        SELECT b.code, b.name, COUNT(c.barcode) AS copies
        FROM branches b LEFT JOIN copies c ON c.branch = b.code
        GROUP BY b.code ORDER BY b.code
        """
    ).fetchall()


def year(conn, number):
    return conn.execute(
        """
        SELECT b.name, COUNT(l.id) AS loans
        FROM branches b LEFT JOIN loans l ON l.lent_at = b.code AND substr(l.lent_on, 1, 4) = ?
        GROUP BY b.code ORDER BY b.code
        """,
        (f"{number:04d}",),
    ).fetchall()


def year_at_stops(conn, number):
    """The loans from all stops together, or None while there is no stop."""
    if conn.execute("SELECT 1 FROM stops").fetchone() is None:
        return None
    return conn.execute(
        "SELECT COUNT(*) FROM loans WHERE lent_at IN (SELECT code FROM stops) AND substr(lent_on, 1, 4) = ?",
        (f"{number:04d}",),
    ).fetchone()[0]
