"""What a day in the hall brought, and what is on the clocks. docs/commands.md shows both."""
from fishhall import money


def day_report(hall, day):
    species = {}
    for sale in hall.sales:
        if sale.day == day and sale.boxes:
            row = species.setdefault(sale.boxes[0].species, [0, 0, 0])
            row[0] += len(sale.boxes)
            row[1] += sale.weight
            row[2] += money.price_of(sale.weight, sale.price)
    lines = [f"{name}: {boxes} boxes, {money.kilos(weight)}, {money.euros(cents)}" for name, (boxes, weight, cents) in sorted(species.items())]
    return lines + [f"All: {money.euros(sum(row[2] for row in species.values()))}"]


def on_the_clocks(hall):
    if not hall.clocks:
        return ["The clocks are empty."]
    return [f"{clock}: {lot.name}, {len(lot.left)} of {len(lot.boxes)} boxes left, next {', '.join(f'{box.label:05}' for box in lot.left[:3])}"
            for clock, lot in sorted(hall.clocks.items())]
