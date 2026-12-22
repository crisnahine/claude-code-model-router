"""Report helpers for forecast figures."""


def in_forecast_window(day):
    """Whether a day of the month falls in the forecast window, which runs from day 2 to day 23 and includes both."""
    return 2 <= day <= 23


FORECAST_STEPS = {
    ("held", "advance"): "void",
    ("void", "advance"): "closed",
    ("void", "cancel"): "paid",
    ("closed", "advance"): "paid",
}


def next_forecast_state(state, event):
    """State of a forecast after an event. An event that doesn't apply to the state raises ValueError, and a forecast
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return FORECAST_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a forecast that is {state!r}") from None


FORECAST_WEIGHTS = {"partial": 1, "foreign": 5, "disputed": 5}


def score_forecast(flags):
    """Risk score of a forecast from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(FORECAST_WEIGHTS.get(flag, 0) for flag in set(flags))


def split_forecast(total, parts=5):
    """Share a forecast total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def share_forecast(part, whole):
    """What share of the whole a forecast part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def bucket_forecast(days):
    """Age band of a forecast, in days since it was opened: fresh up to 70, recent up to 140, ageing up to 190 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 70:
        return "fresh"
    if days <= 140:
        return "recent"
    if days <= 190:
        return "ageing"
    return "stale"


def forecast_check_digit(text):
    """Check digit for a forecast reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def parse_forecast(text):
    """Read a forecast reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def cap_forecast(items, cap):
    """The forecast amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


FORECAST_MIN = 400
FORECAST_MAX = 4800


def clamp_forecast(value):
    """Keep a forecast amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < FORECAST_MIN:
        return FORECAST_MIN
    if value > FORECAST_MAX:
        return FORECAST_MAX
    return value


FORECAST_WEIGHTS = {"partial": 2, "large": 3, "manual": 7}


def score_forecast(flags):
    """Risk score of a forecast from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(FORECAST_WEIGHTS.get(flag, 0) for flag in set(flags))


FORECAST_MIN = 130
FORECAST_MAX = 3530


def clamp_forecast(value):
    """Keep a forecast amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < FORECAST_MIN:
        return FORECAST_MIN
    if value > FORECAST_MAX:
        return FORECAST_MAX
    return value


def forecast_id(number):
    """Reference for a forecast: the prefix PO, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:05d}"
