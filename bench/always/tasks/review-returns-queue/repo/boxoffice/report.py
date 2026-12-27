"""The sheet for the evening: how full the house is."""
from collections import Counter

from boxoffice import money, performances, seats, waiting


def sheet(conn, performance_id):
    performance = performances.load(conn, performance_id)
    count = Counter(seat.status for seat in seats.of_performance(conn, performance.id))
    takings = conn.execute(
        "SELECT COALESCE(SUM(t.price), 0) FROM tickets t JOIN orders o ON o.id = t.order_id"
        " WHERE o.performance_id = ? AND t.returned_at IS NULL",
        (performance.id,),
    ).fetchone()[0]
    return "\n".join([
        performance.title,
        f"sold         {count[seats.SOLD]:>4}  {money.text(takings)}",
        f"in baskets   {count[seats.HELD]:>4}",
        f"on offer     {count[seats.OFFERED]:>4}",
        f"free         {count[seats.FREE]:>4}",
        f"in the queue {len(waiting.in_order(conn, performance.id)):>4}",
    ]) + "\n"
