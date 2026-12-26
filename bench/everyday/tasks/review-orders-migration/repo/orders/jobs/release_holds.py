"""Sends orders on hold back to paid once a person wrote [cleared] in their note."""
import sys
from typing import List

from orders import config
from orders.app import App, start
from orders.services import changes
from orders.states import StepNotAllowed

OLD = "SELECT number FROM orders WHERE status = 'hold' AND note LIKE %(mark)s ORDER BY number"
NEW = "SELECT number FROM orders WHERE state = 'on_hold' AND note LIKE %(mark)s ORDER BY number"


def release_cleared(app: App) -> List[str]:
    with app.db.transaction() as cur:
        cur.execute(NEW if app.stage.reads_new else OLD, {"mark": "%[cleared]%"})
        numbers = [row["number"] for row in cur.fetchall()]
    released = []
    for number in numbers:
        try:
            changes.release(app, number)
        except StepNotAllowed:
            continue  # somebody was faster
        released.append(number)
    return released


def main() -> int:
    for number in release_cleared(start(config.load())):
        print(f"{number} released")
    return 0


if __name__ == "__main__":
    sys.exit(main())
