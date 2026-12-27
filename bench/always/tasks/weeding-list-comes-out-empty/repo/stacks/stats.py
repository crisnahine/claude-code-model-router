"""Numbers for the yearly report."""


def titles_never_lent(conn):
    """Titles that we still have and that no reader ever took, the oldest purchase first."""
    return conn.execute(
        """
        SELECT t.id, t.call_number, t.title, MIN(c.bought_on) AS since
        FROM titles t JOIN copies c ON c.title_id = t.id
        WHERE c.status <> 'withdrawn'
          AND t.id NOT IN (SELECT o.title_id FROM loans l JOIN copies o ON o.id = l.copy_id)
        GROUP BY t.id
        ORDER BY since, t.call_number, t.id
        """
    ).fetchall()


def loans_by_branch(conn, year):
    return conn.execute(
        """
        SELECT b.name, COUNT(l.id) AS loans
        FROM branches b LEFT JOIN loans l ON l.branch = b.code AND l.lent_on LIKE ? || '-%'
        GROUP BY b.code
        ORDER BY b.code
        """,
        (str(year),),
    ).fetchall()
