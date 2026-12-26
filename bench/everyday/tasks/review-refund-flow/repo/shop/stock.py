"""What is on the shelf. Every change is a movement; the level of a product is the sum of its movements."""
import datetime as dt

from shop import clock
from shop.errors import Conflict


def level(conn, sku):
    row = conn.execute("SELECT COALESCE(SUM(units), 0) FROM stock_movements WHERE sku = ?", (sku,)).fetchone()
    return row[0]


def _move(conn, sku, units, ref):
    conn.execute(
        "INSERT INTO stock_movements (sku, units, ref, at) VALUES (?, ?, ?, ?)",
        (sku, units, ref, clock.to_text(clock.now())),
    )


def receive(conn, sku, units, ref):
    """A delivery from a supplier, or what a customer sent back and the warehouse checked."""
    if units <= 0:
        raise ValueError("a delivery has at least one unit")
    _move(conn, sku, units, ref)


def take(conn, sku, units, ref):
    """Takes units for an order. The caller is inside a transaction, so the level can't change in between."""
    left = level(conn, sku)
    if units > left:
        raise Conflict(f"{left} of {sku} left, {units} asked for")
    _move(conn, sku, -units, ref)


def put_back(conn, sku, units, ref):
    """Puts back what an order took and never left the warehouse."""
    _move(conn, sku, units, ref)


def running_low(conn):
    """(sku, title, level) of what is on sale and at or below its reorder mark, the emptiest first."""
    rows = conn.execute(
        "SELECT p.sku, p.title, COALESCE(SUM(m.units), 0) AS level FROM products p"
        " LEFT JOIN stock_movements m ON m.sku = p.sku"
        " WHERE p.on_sale = 1 GROUP BY p.sku HAVING level <= p.reorder_at ORDER BY level, p.sku"
    )
    return [tuple(row) for row in rows]


def listing(conn, day):
    """The list for the warehouse: every product with a movement, and how it moved in the seven days up to this one."""
    _, until = clock.day_bounds(day)
    since, _ = clock.day_bounds(day - dt.timedelta(days=6))
    rows = conn.execute(
        "SELECT p.sku, p.title,"
        " SUM(m.units) AS level,"
        " SUM(CASE WHEN m.at >= ? AND m.units > 0 THEN m.units ELSE 0 END) AS came_in,"
        " SUM(CASE WHEN m.at >= ? AND m.units < 0 THEN -m.units ELSE 0 END) AS went_out"
        " FROM products p JOIN stock_movements m ON m.sku = p.sku WHERE m.at < ?"
        " GROUP BY p.sku ORDER BY p.sku",
        (since, since, until),
    )
    lines = [f"{'sku':<12}{'level':>7}{'in':>6}{'out':>6}  title"]
    lines += [f"{r['sku']:<12}{r['level']:>7}{r['came_in']:>6}{r['went_out']:>6}  {r['title']}" for r in rows]
    return "\n".join(lines) + "\n"
