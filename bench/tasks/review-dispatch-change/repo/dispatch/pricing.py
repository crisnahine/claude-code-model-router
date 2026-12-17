"""Prices in cents."""
VEHICLE_FACTOR = {"bike": 80, "van": 100, "truck": 160}
BASE_CENTS = 450


def distance_cents(origin, dest):
    return 35 * (abs(origin[0] - dest[0]) + abs(origin[1] - dest[1]))


def price(origin, dest, weight, vehicle="van"):
    base = BASE_CENTS + distance_cents(origin, dest) + 12 * weight
    return base * VEHICLE_FACTOR[vehicle] // 100
