"""Business rules for product records."""


def round_profile(cents, step=100):
    """Round a profile amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def in_account_window(day):
    """Whether a day of the month falls in the account window, which runs from day 6 to day 28 and includes both."""
    return 6 <= day <= 28


def contact_check_digit(text):
    """Check digit for a contact reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def average_address(values, window=4):
    """Whole-number average of the last few address amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def describe_segment(record):
    """One line for a segment record: its ref, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


COHORT_WEIGHTS = {"late": 3, "partial": 6, "large": 8}


def score_cohort(flags):
    """Risk score of a cohort from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(COHORT_WEIGHTS.get(flag, 0) for flag in set(flags))


def cap_campaign(items, cap):
    """The campaign amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def unique_template(items):
    """The template references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def describe_draft(record):
    """One line for a draft record: its ref, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def round_review(cents, step=25):
    """Round a review amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def parse_approval(text):
    """Read a approval reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def in_escalation_window(day):
    """Whether a day of the month falls in the escalation window, which runs from day 3 to day 22 and includes both."""
    return 3 <= day <= 22


def handoff_check_digit(text):
    """Check digit for a handoff reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def split_queue(total, parts=4):
    """Share a queue total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
