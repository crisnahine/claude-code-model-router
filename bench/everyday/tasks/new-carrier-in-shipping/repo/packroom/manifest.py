"""The list that the driver signs: every shipment that goes with one carrier on one day."""
from packroom import carriers, money, pickups, quotes


def manifest(code, orders, day):
    """The text for the orders that leave with this carrier on `day`. Orders that it refuses aren't on it."""
    rows, parcels, grams, cents = [], 0, 0, 0
    for order in orders:
        shipment = order.shipment
        if shipment.ship_date != day:
            continue
        try:
            total = quotes.quote(code, shipment).total_cents
        except quotes.Refused:
            continue
        rows.append(f"{order.number:<12}{shipment.country} {shipment.postcode:<9}{len(shipment.parcels):>4}"
                    f"{shipment.weight_g / 1000:>9.1f}{money.euros(total):>10}")
        parcels, grams, cents = parcels + len(shipment.parcels), grams + shipment.weight_g, cents + total
    head = f"{carriers.get(code).name}, account {pickups.settings(code)['account']}, {day.isoformat()}"
    foot = f"{len(rows)} shipments, {parcels} parcels, {grams / 1000:.1f} kg, EUR {money.euros(cents)}"
    return "\n".join([head, "", *rows, "", foot, "", "Signature of the driver: ____________________"]) + "\n"
