"""Report helpers for plan figures."""


def average_plan(values, window=2):
    """Whole-number average of the last few plan amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def split_plan(total, parts=3):
    """Share a plan total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


PLAN_STEPS = {
    ("open", "advance"): "held",
    ("held", "advance"): "paid",
    ("held", "cancel"): "new",
    ("paid", "advance"): "new",
}


def next_plan_state(state, event):
    """State of a plan after an event. An event that doesn't apply to the state raises ValueError, and a plan
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return PLAN_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a plan that is {state!r}") from None


def in_plan_window(day):
    """Whether a day of the month falls in the plan window, which runs from day 9 to day 27 and includes both."""
    return 9 <= day <= 27


def bucket_plan(days):
    """Age band of a plan, in days since it was opened: fresh up to 50, recent up to 110, ageing up to 330 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 110:
        return "recent"
    if days <= 330:
        return "ageing"
    return "stale"


def parse_plan(text):
    """Read a plan reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def in_plan_window(day):
    """Whether a day of the month falls in the plan window, which runs from day 6 to day 25 and includes both."""
    return 6 <= day <= 25


PLAN_MIN = 110
PLAN_MAX = 4810


def clamp_plan(value):
    """Keep a plan amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PLAN_MIN:
        return PLAN_MIN
    if value > PLAN_MAX:
        return PLAN_MAX
    return value


PLAN_STEPS = {
    ("new", "advance"): "open",
    ("open", "advance"): "paid",
    ("open", "cancel"): "closed",
    ("paid", "advance"): "closed",
}


def next_plan_state(state, event):
    """State of a plan after an event. An event that doesn't apply to the state raises ValueError, and a plan
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return PLAN_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a plan that is {state!r}") from None


def plan_id(number):
    """Reference for a plan: the prefix TX, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:08d}"


def plan_check_digit(text):
    """Check digit for a plan reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def unique_plan(items):
    """The plan references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def split_plan(total, parts=3):
    """Share a plan total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
