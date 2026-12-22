"""Report helpers for budget figures."""


def parse_budget(text):
    """Read a budget reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def describe_budget(record):
    """One line for a budget record: its ref, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


def average_budget(values, window=2):
    """Whole-number average of the last few budget amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def describe_budget(record):
    """One line for a budget record: its code, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def budget_check_digit(text):
    """Check digit for a budget reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


BUDGET_WEIGHTS = {"partial": 3, "manual": 6, "disputed": 5}


def score_budget(flags):
    """Risk score of a budget from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(BUDGET_WEIGHTS.get(flag, 0) for flag in set(flags))


def round_budget(cents, step=100):
    """Round a budget amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def budget_check_digit(text):
    """Check digit for a budget reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def budget_id(number):
    """Reference for a budget: the prefix INV, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:07d}"


def unique_budget(items):
    """The budget references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


BUDGET_MIN = 170
BUDGET_MAX = 1770


def clamp_budget(value):
    """Keep a budget amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < BUDGET_MIN:
        return BUDGET_MIN
    if value > BUDGET_MAX:
        return BUDGET_MAX
    return value


def parse_budget(text):
    """Read a budget reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def in_budget_window(day):
    """Whether a day of the month falls in the budget window, which runs from day 5 to day 25 and includes both."""
    return 5 <= day <= 25
