from middle import of_sorted


def median(values):
    """Return the median of a non-empty sequence of numbers."""
    if not values:
        raise ValueError("median of an empty sequence")
    return of_sorted(sorted(values))
