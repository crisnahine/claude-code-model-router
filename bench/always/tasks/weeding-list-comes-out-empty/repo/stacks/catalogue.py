"""Titles and copies."""
from stacks.errors import StacksError


def copy(conn, barcode):
    row = conn.execute(
        """
        SELECT c.*, t.title, t.author, t.call_number, t.keep
        FROM copies c JOIN titles t ON t.id = c.title_id
        WHERE c.barcode = ?
        """,
        (barcode,),
    ).fetchone()
    if row is None:
        raise StacksError(f"no copy with the barcode {barcode}")
    return row


def title(conn, title_id):
    row = conn.execute("SELECT * FROM titles WHERE id = ?", (title_id,)).fetchone()
    if row is None:
        raise StacksError(f"no title number {title_id}")
    return row


def find(conn, words):
    """Titles with every one of the words in author or title, with how many copies we have and how many are in."""
    where = " AND ".join("(t.title LIKE ? OR t.author LIKE ?)" for _ in words)
    values = [f"%{word}%" for word in words for _ in range(2)]
    return conn.execute(
        f"""
        SELECT t.id, t.call_number, t.author, t.title, COUNT(c.id) AS copies,
               COALESCE(SUM(c.status = 'on shelf'), 0) AS on_shelf
        FROM titles t LEFT JOIN copies c ON c.title_id = t.id AND c.status NOT IN ('missing', 'withdrawn')
        WHERE {where}
        GROUP BY t.id
        ORDER BY t.call_number, t.id
        """,
        values,
    ).fetchall()


def set_status(conn, copy_id, status):
    conn.execute("UPDATE copies SET status = ? WHERE id = ?", (status, copy_id))
