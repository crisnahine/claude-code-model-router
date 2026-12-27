"""How much went through a meter in a month."""


def used(store, meter, month):
    """The use in thousandths between the last readings of this month and of the one before, or None if one of them is missing.

    A reading that is marked as replaced belongs to a new meter that began at zero, so the use before it ends with the last
    reading of the old one."""
    readings = store.readings_of(meter, month.last.isoformat())
    start = month.before().last.isoformat()
    earlier = [r for r in readings if r["read_on"] <= start]
    inside = [r for r in readings if r["read_on"] > start]
    if not earlier or not inside:
        return None
    total, stood = 0, earlier[-1]["value"]
    for reading in inside:
        total += reading["value"] - (0 if reading["replaced"] else stood)
        stood = reading["value"]
    return total


def missing(store, site, month):
    """The meters of a site without a reading in the month, as the caretaker's list shows them."""
    read = {r["meter"] for r in store.readings_in(site, month.first.isoformat(), month.last.isoformat())}
    return [meter for number, meter in store.meters(site).items() if number not in read]
