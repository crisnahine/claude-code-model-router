"""Holds on titles and on single copies. docs/holds.md says how they work."""
from stacks import branches, catalogue
from stacks.errors import StacksError

OPEN = ("waiting", "ready")


def place(conn, reader, pickup, day, title_id=None, barcode=None):
    """A new hold, on a title or on one copy. Returns its number."""
    copy_id = None
    if barcode is not None:
        found = catalogue.copy(conn, barcode)
        if found["status"] == "withdrawn":
            raise StacksError(f"{barcode} was withdrawn")
        copy_id = found["id"]
    else:
        catalogue.title(conn, title_id)
    pickup = branches.check(conn, pickup)
    twice = conn.execute(
        "SELECT id FROM holds WHERE reader = ? AND title_id IS ? AND copy_id IS ? AND status IN (?, ?)",
        (reader, title_id, copy_id, *OPEN),
    ).fetchone()
    if twice:
        raise StacksError(f"{reader} waits for it already (hold {twice['id']})")
    return conn.execute(
        "INSERT INTO holds (reader, title_id, copy_id, pickup, placed_on) VALUES (?, ?, ?, ?, ?)",
        (reader, title_id, copy_id, pickup, day),
    ).lastrowid


def next_for(conn, copy):
    """The waiting hold that gets this copy when it comes free, or None."""
    return conn.execute(
        """
        SELECT * FROM holds
        WHERE status = 'waiting' AND (copy_id = ? OR title_id = ?)
        ORDER BY placed_on, id
        LIMIT 1
        """,
        (copy["id"], copy["title_id"]),
    ).fetchone()


def ready_for(conn, copy, reader):
    """The hold for which this copy stands ready for the reader, or None."""
    return conn.execute(
        "SELECT * FROM holds WHERE status = 'ready' AND reader = ? AND (copy_id = ? OR title_id = ?) ORDER BY id LIMIT 1",
        (reader, copy["id"], copy["title_id"]),
    ).fetchone()


def set_status(conn, hold_id, status):
    conn.execute("UPDATE holds SET status = ? WHERE id = ?", (status, hold_id))


def cancel(conn, hold_id):
    hold = conn.execute("SELECT * FROM holds WHERE id = ?", (hold_id,)).fetchone()
    if hold is None or hold["status"] not in OPEN:
        raise StacksError(f"no open hold number {hold_id}")
    set_status(conn, hold_id, "cancelled")


def at_branch(conn, branch):
    """The open holds that are picked up at a branch, the longest wait first."""
    return conn.execute(
        """
        SELECT h.id, h.reader, h.placed_on, h.status, c.barcode, t.title
        FROM holds h
        LEFT JOIN copies c ON c.id = h.copy_id
        JOIN titles t ON t.id = COALESCE(h.title_id, c.title_id)
        WHERE h.pickup = ? AND h.status IN ('waiting', 'ready')
        ORDER BY h.placed_on, h.id
        """,
        (branch,),
    ).fetchall()
