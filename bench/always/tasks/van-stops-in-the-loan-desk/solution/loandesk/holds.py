"""Holds. docs/holds.md has the rules."""
from loandesk import opening, places, stock, stops
from loandesk.errors import DeskError

KEPT_OPEN_DAYS = 7
KEPT_VISITS = 2


def _keep_until(conn, pickup, ready_on):
    count = KEPT_VISITS if stops.is_stop(conn, pickup) else KEPT_OPEN_DAYS
    return opening.nth_open_after(conn, pickup, ready_on, count)


def _one(conn, barcode, status):
    return conn.execute(
        "SELECT * FROM holds WHERE barcode = ? AND status = ? ORDER BY id LIMIT 1", (barcode, status)
    ).fetchone()


def ready_for(conn, barcode):
    """The hold for which this copy is kept, or None."""
    return _one(conn, barcode, "ready")


def waiting(conn, barcode):
    """The hold that gets this copy next, or None."""
    return _one(conn, barcode, "waiting")


def place(conn, barcode, reader, pickup, day):
    """Returns the new hold, which is ready already if the copy is in."""
    stock.copy(conn, barcode)
    reader, pickup = stock.reader(conn, reader)["number"], places.check(conn, pickup)
    loan = conn.execute("SELECT reader FROM loans WHERE barcode = ? AND back_on IS NULL", (barcode,)).fetchone()
    if loan and loan["reader"] == reader:
        raise DeskError(f"{reader} has {barcode}")
    if conn.execute(
        "SELECT 1 FROM holds WHERE barcode = ? AND reader = ? AND status IN ('waiting', 'ready')", (barcode, reader)
    ).fetchone():
        raise DeskError(f"{reader} waits for {barcode} already")
    number = conn.execute(
        "INSERT INTO holds (barcode, reader, pickup, placed_on) VALUES (?, ?, ?, ?)", (barcode, reader, pickup, day)
    ).lastrowid
    if loan is None and ready_for(conn, barcode) is None:
        hand_on(conn, barcode, day)
    return conn.execute("SELECT * FROM holds WHERE id = ?", (number,)).fetchone()


def hand_on(conn, barcode, day):
    """The copy is in: the next hold that waits for it becomes ready. Returns that hold, or None."""
    hold = waiting(conn, barcode)
    if hold is None:
        return None
    conn.execute(
        "UPDATE holds SET status = 'ready', ready_on = ?, keep_until = ? WHERE id = ?",
        (day, _keep_until(conn, hold["pickup"], day), hold["id"]),
    )
    return ready_for(conn, barcode)


def end(conn, number, status):
    conn.execute("UPDATE holds SET status = ? WHERE id = ?", (status, number))


def cancel(conn, number, day):
    hold = conn.execute("SELECT * FROM holds WHERE id = ? AND status IN ('waiting', 'ready')", (number,)).fetchone()
    if hold is None:
        raise DeskError(f"no open hold {number}")
    end(conn, number, "cancelled")
    if hold["status"] == "ready":
        hand_on(conn, hold["barcode"], day)


def lapse(conn, day):
    """End the holds that were kept until a day before this one. Returns their numbers."""
    rows = conn.execute(
        "SELECT id, barcode FROM holds WHERE status = 'ready' AND keep_until < ? ORDER BY id", (day,)
    ).fetchall()
    for row in rows:
        end(conn, row["id"], "lapsed")
        hand_on(conn, row["barcode"], day)
    return [row["id"] for row in rows]


def work_out_again(conn, pickup):
    """The days on which this place is open have changed: set anew until when its ready holds are kept."""
    for row in conn.execute("SELECT id, ready_on FROM holds WHERE pickup = ? AND status = 'ready'", (pickup,)).fetchall():
        conn.execute("UPDATE holds SET keep_until = ? WHERE id = ?", (_keep_until(conn, pickup, row["ready_on"]), row["id"]))


def at_branch(conn, branch):
    return conn.execute(
        "SELECT * FROM holds WHERE pickup = ? AND status IN ('waiting', 'ready') ORDER BY id",
        (places.check(conn, branch),),
    ).fetchall()
