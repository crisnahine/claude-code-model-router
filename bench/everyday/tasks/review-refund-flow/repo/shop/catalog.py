"""What the shop sells."""
import dataclasses

from shop.errors import BadRequest, NotFound


@dataclasses.dataclass(frozen=True)
class Product:
    sku: str
    title: str
    price: int
    currency: str
    reorder_at: int


def add(conn, sku, title, price, currency, reorder_at=5):
    if price <= 0:
        raise BadRequest("a price is above zero")
    conn.execute(
        "INSERT INTO products (sku, title, price, currency, reorder_at, on_sale) VALUES (?, ?, ?, ?, ?, 1)",
        (sku, title, price, currency, reorder_at),
    )


def find(conn, sku):
    row = conn.execute(
        "SELECT sku, title, price, currency, reorder_at FROM products WHERE sku = ? AND on_sale = 1", (sku,)
    ).fetchone()
    if row is None:
        raise NotFound(f"no product {sku}")
    return Product(*row)


def search(conn, words, limit=20):
    """Products whose title has every one of the words, by title."""
    where, values = ["on_sale = 1"], []
    for word in words.split():
        where.append("title LIKE ? ESCAPE '\\'")
        values.append("%" + word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
    rows = conn.execute(
        "SELECT sku, title, price, currency, reorder_at FROM products WHERE " + " AND ".join(where)
        + " ORDER BY title, sku LIMIT ?",
        (*values, limit),
    )
    return [Product(*row) for row in rows]


def withdraw(conn, sku):
    """Takes a product off sale. Orders keep their lines, and what is on the shelf stays in stock."""
    if conn.execute("UPDATE products SET on_sale = 0 WHERE sku = ?", (sku,)).rowcount == 0:
        raise NotFound(f"no product {sku}")
