"""Which driver takes what, and in what order."""
from collections import defaultdict

from hirebook.queries import bookings, deliveries, sites


class TooHeavy(Exception):
    pass


def by_area(conn, day):
    """The deliveries of a day that have no run yet, grouped by the first part of the postcode."""
    groups = defaultdict(list)
    for row in deliveries.without_run(conn, day, day):
        booking = bookings.get(conn, row["booking_id"])
        site = sites.get(conn, booking["site_id"])
        groups[site["postcode"][:-3]].append(row["id"])
    return dict(groups)


def fill(weights, payload_kg):
    """Heaviest first, each on the first run that still has room. Returns lists of delivery ids."""
    runs = []
    for delivery_id, kg in sorted(weights.items(), key=lambda item: (-item[1], item[0])):
        if kg > payload_kg:
            raise TooHeavy(f"delivery {delivery_id} weighs {kg} kg")
        for run in runs:
            if run["kg"] + kg <= payload_kg:
                run["ids"].append(delivery_id)
                run["kg"] += kg
                break
        else:
            runs.append({"ids": [delivery_id], "kg": kg})
    return [run["ids"] for run in runs]


def assign(conn, day, driver_id, vehicle_id, delivery_ids):
    run = deliveries.run_of_driver(conn, driver_id, day)
    run_id = run["id"] if run else deliveries.add_run(conn, day, driver_id, vehicle_id)
    return deliveries.put_on_run(conn, run_id, delivery_ids)
