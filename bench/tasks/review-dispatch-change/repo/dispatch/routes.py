"""Orders the stops of a driver's route."""


def ordered(stops):
    """Stops in the order the driver visits them."""
    return sorted(stops, key=lambda s: s["distance"])


def by_distance(stops, origin):
    """Stops nearest to a point first, for the map view."""
    return sorted(stops, key=lambda s: abs(s["x"] - origin[0]) + abs(s["y"] - origin[1]))
