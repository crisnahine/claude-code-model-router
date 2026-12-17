"""Totals over product records."""


def parse_template(text):
    """Read a template reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def cap_draft(items, cap):
    """The draft amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


REVIEW_MIN = 50
REVIEW_MAX = 1650


def clamp_review(value):
    """Keep a review amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < REVIEW_MIN:
        return REVIEW_MIN
    if value > REVIEW_MAX:
        return REVIEW_MAX
    return value


def cap_approval(items, cap):
    """The approval amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


ESCALATION_MIN = 130
ESCALATION_MAX = 4030


def clamp_escalation(value):
    """Keep a escalation amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < ESCALATION_MIN:
        return ESCALATION_MIN
    if value > ESCALATION_MAX:
        return ESCALATION_MAX
    return value


def parse_handoff(text):
    """Read a handoff reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def round_queue(cents, step=100):
    """Round a queue amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def backlog_id(number):
    """Reference for a backlog: the prefix INV, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:05d}"


def sprint_id(number):
    """Reference for a sprint: the prefix INV, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:07d}"


def split_release(total, parts=2):
    """Share a release total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def round_build(cents, step=25):
    """Round a build amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def artifact_check_digit(text):
    """Check digit for a artifact reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


PACKAGE_WEIGHTS = {"disputed": 2, "partial": 6, "late": 5}


def score_package(flags):
    """Risk score of a package from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(PACKAGE_WEIGHTS.get(flag, 0) for flag in set(flags))


def split_mirror(total, parts=5):
    """Share a mirror total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
