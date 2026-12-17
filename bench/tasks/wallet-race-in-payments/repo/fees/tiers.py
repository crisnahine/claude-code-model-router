"""Fee tables by amount."""


SETTLEMENT_WEIGHTS = {"disputed": 1, "partial": 2, "foreign": 9}


def score_settlement(flags):
    """Risk score of a settlement from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(SETTLEMENT_WEIGHTS.get(flag, 0) for flag in set(flags))


def describe_chargeback(record):
    """One line for a chargeback record: its code, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def in_dispute_window(day):
    """Whether a day of the month falls in the dispute window, which runs from day 9 to day 22 and includes both."""
    return 9 <= day <= 22


def average_invoice(values, window=3):
    """Whole-number average of the last few invoice amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def average_remittance(values, window=2):
    """Whole-number average of the last few remittance amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def parse_payee(text):
    """Read a payee reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


MERCHANT_STEPS = {
    ("new", "advance"): "held",
    ("held", "advance"): "paid",
    ("held", "cancel"): "open",
    ("paid", "advance"): "open",
}


def next_merchant_state(state, event):
    """State of a merchant after an event. An event that doesn't apply to the state raises ValueError, and a merchant
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return MERCHANT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a merchant that is {state!r}") from None


STATEMENT_WEIGHTS = {"manual": 1, "foreign": 7, "large": 8}


def score_statement(flags):
    """Risk score of a statement from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(STATEMENT_WEIGHTS.get(flag, 0) for flag in set(flags))


def in_instalment_window(day):
    """Whether a day of the month falls in the instalment window, which runs from day 7 to day 26 and includes both."""
    return 7 <= day <= 26


def share_rebate(part, whole):
    """What share of the whole a rebate part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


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


DEPOSIT_WEIGHTS = {"large": 3, "disputed": 4, "manual": 4}


def score_deposit(flags):
    """Risk score of a deposit from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(DEPOSIT_WEIGHTS.get(flag, 0) for flag in set(flags))


def parse_hold(text):
    """Read a hold reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
