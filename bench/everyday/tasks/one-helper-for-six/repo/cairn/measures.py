"""How long a walk takes, and which walks start near it (docs/data.md)."""
from math import asin, cos, radians, sin, sqrt

EARTH_KM = 6371.0
WITHIN_KM = 15
MOST = 3
PER_KM = 15
PER_100_M = 10


def minutes(walk):
    """Minutes without rests, rounded to ten."""
    # In fifths of a minute, so that a hard walk stays a whole number.
    fifths = round(walk.km * PER_KM * 5) + walk.ascent * PER_100_M // 20
    if walk.grade == "hard":
        fifths = fifths * 6 // 5
    return (fifths + 25) // 50 * 10


def distance(one, other):
    """Kilometres between two starts, as the crow flies."""
    lat1, lat2 = radians(one.lat), radians(other.lat)
    half = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin(radians(other.lon - one.lon) / 2) ** 2
    return 2 * EARTH_KM * asin(sqrt(half))


def walks_near(walks, walk):
    found = sorted((distance(walk, other), other.number, other) for other in walks if other.number != walk.number)
    return [other for away, _, other in found if away <= WITHIN_KM][:MOST]
