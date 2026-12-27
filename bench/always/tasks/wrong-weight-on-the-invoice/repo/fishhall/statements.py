"""The vessels' statements, week by week. docs/statements.md says what is on them."""
from fishhall import money
from fishhall.weeks import short, week_of

DUES = 32  # per mille of what the fish brought
LANDING = 45  # cents for a box


def statement(books, vessel, week):
    hall = books.hall
    if vessel not in books.vessels:
        raise ValueError(f"there is no vessel {vessel}")
    ours = [box for box in hall.landings if box.vessel == vessel]
    lines = [f"Statement {week} for {vessel} {books.vessels[vessel]}", ""]
    parts = {}
    for box in ours:
        sale = hall.sale_of(box)
        if sale is not None and week_of(sale.day) == week:
            parts.setdefault(sale.number, []).append(box)
    fish = 0
    for number in sorted(parts):
        sale, weight = hall.sales[number - 1], sum(box.weight for box in parts[number])
        amount = money.price_of(weight, sale.price)
        boxes = f"{len(parts[number])} box" + ("es" if len(parts[number]) > 1 else "")
        lines.append(f"{short(sale.day)}  {sale.lot}  {boxes}, {money.kilos(weight)} at {money.euros(sale.price)} = {money.euros(amount)}")
        fish += amount
    ashore = [box for box in ours if week_of(box.day) == week]
    unsold = [box for box in ashore if box.sale is None]
    dues, landing = money.half_up(fish * DUES, 1000), len(ashore) * LANDING
    lines += ["", f"Fish: {money.euros(fish)}", f"Harbour dues: {money.euros(dues)}",
              f"Landing of {len(ashore)} boxes: {money.euros(landing)}",
              f"To be paid out: {money.euros(fish - dues - landing)}",
              f"Not sold: {len(unsold)} boxes, {money.kilos(sum(box.weight for box in unsold))}"]
    return lines
