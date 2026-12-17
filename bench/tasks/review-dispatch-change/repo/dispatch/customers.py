"""Customer records."""


def tz_offset(customer):
    """Hours east of UTC, such as 5.5."""
    return customer["tz_hours"]


def offset_ms(customer):
    return int(customer["tz_hours"] * 60 * 60 * 1000)
