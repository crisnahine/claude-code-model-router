"""Groups times into hours and days."""
HOUR_MS = 60 * 60 * 1000
HOUR_S = 3600
DAY_S = 24 * HOUR_S


def hour(ts):
    return ts // HOUR_MS * HOUR_MS


def day(ts):
    return ts // DAY_S * DAY_S
