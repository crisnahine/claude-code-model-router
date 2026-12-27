"""The working hours. Outside them it is night, for Coldwatch."""

OPENS, SHUTS = 7, 18
SATURDAY, SUNDAY = 5, 6
AUCTIONS = (1, 4)  # Tuesday and Friday: the first boxes come out three hours before the others
EARLIER = 3


def of(weekday):
    """(first hour, the hour at which work ends) of a day of the week, 0 for Monday, or None when nobody works."""
    if weekday == SUNDAY:
        return None
    first = OPENS - EARLIER if weekday in AUCTIONS else OPENS
    return first, 12 if weekday == SATURDAY else SHUTS


def working(now):
    hours = of(now.weekday())
    return hours is not None and hours[0] <= now.hour < hours[1]
