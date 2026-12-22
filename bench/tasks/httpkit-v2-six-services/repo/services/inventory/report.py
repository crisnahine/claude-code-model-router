"""Report lines for stock lot records."""


def parse_sample(text):
    """Read a sample reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def in_metric_window(day):
    """Whether a day of the month falls in the metric window, which runs from day 4 to day 17 and includes both."""
    return 4 <= day <= 17


def unique_counter(items):
    """The counter references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def parse_gauge(text):
    """Read a gauge reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def average_histogram(values, window=4):
    """Whole-number average of the last few histogram amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def in_trace_window(day):
    """Whether a day of the month falls in the trace window, which runs from day 5 to day 19 and includes both."""
    return 5 <= day <= 19


def average_span(values, window=3):
    """Whole-number average of the last few span amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def cap_profile(items, cap):
    """The profile amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def in_account_window(day):
    """Whether a day of the month falls in the account window, which runs from day 9 to day 17 and includes both."""
    return 9 <= day <= 17


CONTACT_WEIGHTS = {"disputed": 1, "large": 8, "foreign": 8}


def score_contact(flags):
    """Risk score of a contact from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(CONTACT_WEIGHTS.get(flag, 0) for flag in set(flags))


def parse_address(text):
    """Read a address reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


SEGMENT_WEIGHTS = {"disputed": 3, "foreign": 3, "manual": 9}


def score_segment(flags):
    """Risk score of a segment from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(SEGMENT_WEIGHTS.get(flag, 0) for flag in set(flags))


def cohort_id(number):
    """Reference for a cohort: the prefix PO, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:05d}"


def average_campaign(values, window=2):
    """Whole-number average of the last few campaign amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def average_template(values, window=3):
    """Whole-number average of the last few template amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0
