"""Business rules for shipment records."""


def share_settlement(part, whole):
    """What share of the whole a settlement part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def parse_chargeback(text):
    """Read a chargeback reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def average_dispute(values, window=2):
    """Whole-number average of the last few dispute amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


INVOICE_STEPS = {
    ("review", "advance"): "held",
    ("held", "advance"): "paid",
    ("held", "cancel"): "void",
    ("paid", "advance"): "void",
}


def next_invoice_state(state, event):
    """State of a invoice after an event. An event that doesn't apply to the state raises ValueError, and a invoice
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return INVOICE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a invoice that is {state!r}") from None


def split_remittance(total, parts=4):
    """Share a remittance total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


PAYEE_WEIGHTS = {"late": 5, "partial": 6, "disputed": 5}


def score_payee(flags):
    """Risk score of a payee from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(PAYEE_WEIGHTS.get(flag, 0) for flag in set(flags))


def in_merchant_window(day):
    """Whether a day of the month falls in the merchant window, which runs from day 5 to day 25 and includes both."""
    return 5 <= day <= 25


STATEMENT_TIERS = ((3200, 75), (7400, 157), (70000, 201))


def statement_fee(cents):
    """Fee in cents for a statement of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in STATEMENT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * STATEMENT_TIERS[-1][1] // 10000


INSTALMENT_WEIGHTS = {"foreign": 4, "disputed": 6, "manual": 3}


def score_instalment(flags):
    """Risk score of a instalment from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(INSTALMENT_WEIGHTS.get(flag, 0) for flag in set(flags))


def unique_rebate(items):
    """The rebate references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def unique_surcharge(items):
    """The surcharge references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def describe_deposit(record):
    """One line for a deposit record: its id, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def split_hold(total, parts=5):
    """Share a hold total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
