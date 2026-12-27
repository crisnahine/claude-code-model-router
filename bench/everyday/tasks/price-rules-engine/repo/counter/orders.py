"""Orders as the web shop and the till send them (docs/quote-format.md)."""
import csv
import io
import json

from counter.errors import OrderError


def check_lines(order):
    """The lines of the order as (sku, quantity) pairs, or OrderError."""
    lines = order.get("lines")
    if not lines:
        raise OrderError("the order has no lines")
    found = []
    for number, line in enumerate(lines, 1):
        quantity = line.get("quantity")
        if type(quantity) is not int or quantity < 1:
            raise OrderError(f"line {number}: {quantity!r} isn't a whole number of 1 or more")
        found.append((line.get("sku"), quantity))
    return found


def read_order(path):
    with open(path, encoding="utf-8") as fh:
        try:
            order = json.load(fh)
        except ValueError as error:
            raise OrderError(f"{path} isn't JSON: {error}") from None
    if not isinstance(order, dict):
        raise OrderError(f"{path} doesn't hold an order")
    return order


def lines_from_csv(text):
    """Lines pasted from a spreadsheet: a code and a quantity on each row, with or without a head row."""
    lines = []
    for number, row in enumerate(csv.reader(io.StringIO(text)), 1):
        cells = [cell.strip() for cell in row if cell.strip()]
        if not cells or (number == 1 and cells[0].lower() in ("sku", "code", "product")):
            continue
        if len(cells) != 2 or not cells[1].isdigit():
            raise OrderError(f"row {number} needs a code and a quantity: {', '.join(cells)}")
        lines.append({"sku": cells[0].upper(), "quantity": int(cells[1])})
    return lines
