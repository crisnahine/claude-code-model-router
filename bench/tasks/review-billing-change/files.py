"""The code of the metering package after the change, and the lines the change replaced. reviewgen.py reads this."""

AFTER = {}
BEFORE = {}
NEW = {"reports.py", "refunds.py", "dunning.py", "charge.py", "retry.py"}

AFTER["__init__.py"] = '"""Usage metering and billing."""\n'

AFTER["locks.py"] = '''"""Takes two locks in the order given."""
import contextlib


@contextlib.contextmanager
def both(first, second):
    with first:
        with second:
            yield
'''

AFTER["usage.py"] = '''"""Usage recorded per account."""
import threading

from . import locks, quota

USAGE_LOCK = threading.Lock()
TOTALS = {}


def record(account, units):
    with locks.both(USAGE_LOCK, quota.QUOTA_LOCK):
        TOTALS[account] = TOTALS.get(account, 0) + units
        quota.USED[account] = TOTALS[account]


def clear(account):
    with USAGE_LOCK:
        TOTALS.pop(account, None)
'''

AFTER["quota.py"] = '''"""Limits on what an account may use."""
import threading

from . import locks, usage

QUOTA_LOCK = threading.Lock()
USED = {}
LIMITS = {}


def over(account):
    with QUOTA_LOCK:
        return USED.get(account, 0) > LIMITS.get(account, 0)


def reset(account):
    with locks.both(QUOTA_LOCK, usage.USAGE_LOCK):
        USED[account] = 0
        usage.TOTALS.pop(account, None)
'''
BEFORE["quota.py"] = [
    ('''def reset(account):
    with locks.both(QUOTA_LOCK, usage.USAGE_LOCK):
        USED[account] = 0
        usage.TOTALS.pop(account, None)
''', '''def reset(account):
    with QUOTA_LOCK:
        USED[account] = 0
    usage.clear(account)
'''),
]

AFTER["reports.py"] = '''"""Figures for a statement."""
from . import locks, quota, usage


def snapshot(account):
    with locks.both(usage.USAGE_LOCK, quota.QUOTA_LOCK):
        return usage.TOTALS.get(account, 0), quota.USED.get(account, 0)
'''

AFTER["rates.py"] = '''"""Tax and discount tables."""
TAX_BP = {"DE": 1900, "FR": 2000, "US": 0}
DISCOUNT_PERCENT = {"free": 0, "pro": 10, "team": 15}


def tax_bp(region):
    """Tax rate in basis points: 1900 is 19%."""
    return TAX_BP[region]


def discount_percent(plan):
    return DISCOUNT_PERCENT[plan]
'''

AFTER["pricing.py"] = '''"""Arithmetic on amounts in cents."""


def apply_percent(amount, percent):
    """`percent` percent of `amount`, rounded down."""
    return amount * percent // 100
'''

AFTER["credits.py"] = '''"""Prepaid credit of an account."""
BALANCE = {}


def peek(account):
    return BALANCE.get(account, 0)


def consume(account, amount):
    have = BALANCE.get(account, 0)
    used = min(have, amount)
    BALANCE[account] = have - used
    return BALANCE[account]
'''
BEFORE["credits.py"] = [
    ('''    return BALANCE[account]
''', '''    return used
'''),
]

AFTER["invoice.py"] = '''"""Builds the invoice of an account for a cycle."""
from . import credits, pricing, rates


def totals(subtotal, plan, region, account):
    discount = pricing.apply_percent(subtotal, rates.discount_percent(plan))
    net = subtotal - discount
    tax = pricing.apply_percent(net, rates.tax_bp(region))
    due = net + tax
    paid = credits.consume(account, due)
    return {"net": net, "tax": tax, "credit": paid, "due": due - paid}
'''
BEFORE["invoice.py"] = [
    ('''    tax = pricing.apply_percent(net, rates.tax_bp(region))
''', '''    tax = net * rates.tax_bp(region) // 10000
'''),
]

AFTER["ledger.py"] = '''"""Entries posted to an account, kept in order of sequence number."""
import bisect

ENTRIES = []


def add(seq, cents):
    ENTRIES.insert(0, (seq, cents))


def balance_at(seq):
    seqs = [s for s, _ in ENTRIES]
    i = bisect.bisect_right(seqs, seq)
    return sum(c for _, c in ENTRIES[:i])


def total():
    return sum(c for _, c in ENTRIES)
'''
BEFORE["ledger.py"] = [
    ('''    ENTRIES.insert(0, (seq, cents))
''', '''    ENTRIES.append((seq, cents))
'''),
]

AFTER["events.py"] = '''"""A usage event is {"account", "units", "ts"}, with ts in whole seconds since the epoch."""


def make(account, units, ts):
    return {"account": account, "units": units, "ts": int(ts)}
'''
BEFORE["events.py"] = [
    ('"ts": int(ts)}', '"ts": ts}'),
    (', with ts in whole seconds since the epoch', ', with ts in seconds since the epoch'),
]

AFTER["buckets.py"] = '''"""Groups times into hours and days."""
HOUR_MS = 60 * 60 * 1000
HOUR_S = 3600
DAY_S = 24 * HOUR_S


def hour(ts):
    return ts // HOUR_MS * HOUR_MS


def day(ts):
    return ts // DAY_S * DAY_S
'''
BEFORE["buckets.py"] = [
    ('''HOUR_MS = 60 * 60 * 1000
HOUR_S = 3600''', '''HOUR_S = 3600'''),
    ('''    return ts // HOUR_MS * HOUR_MS
''', '''    return ts // HOUR_S * HOUR_S
'''),
]

AFTER["aggregate.py"] = '''"""Sums units per hour for an account."""
from . import buckets


def per_hour(events, account):
    out = {}
    for e in events:
        if e["account"] == account:
            h = buckets.hour(e["ts"])
            out[h] = out.get(h, 0) + e["units"]
    return out
'''

AFTER["gateway.py"] = '''"""The payment gateway client. A charge sent with a key that was used before is not charged again: the first result is
returned."""
_SEEN = {}


def charge(account, cents, key):
    if key in _SEEN:
        return _SEEN[key]
    _SEEN[key] = {"account": account, "cents": cents}
    return _SEEN[key]
'''

AFTER["retry.py"] = '''"""Runs a call again when it raises a TimeoutError."""
import time


def with_retries(fn, attempts=3):
    for attempt in range(attempts):
        try:
            return fn()
        except TimeoutError:
            if attempt == attempts - 1:
                raise
            time.sleep(1)
'''

AFTER["charge.py"] = '''"""Charges an account for an invoice."""
import time

from . import gateway, retry


def charge_invoice(account, invoice_id, cents):
    key = f"{account}:{invoice_id}"
    return retry.with_retries(lambda: gateway.charge(account, cents, key=key))


def charge_now(account, cents):
    return retry.with_retries(lambda: gateway.charge(account, cents, key=f"{account}:{int(time.time())}"))
'''

AFTER["quotes.py"] = '''"""Price of a plan for a number of seats, kept until the plan's price changes."""
from . import plans

_CACHE = {}


def price_for(plan, seats):
    key = (plan, seats)
    if key not in _CACHE:
        _CACHE[key] = plans.PLANS[plan] * seats
    return _CACHE[key]


def drop(plan):
    for key in [k for k in _CACHE if k[0] == plan]:
        del _CACHE[key]
'''
BEFORE["quotes.py"] = [
    ('''    for key in [k for k in _CACHE if k[0] == plan]:
        del _CACHE[key]
''', '''    _CACHE.clear()
'''),
]

AFTER["plans.py"] = '''"""Plans and their prices in cents."""
from . import quotes

PLANS = {"free": 0, "pro": 1900, "team": 4900}


def set_price(plan, cents):
    PLANS[plan] = cents
    quotes.drop(plan)


def raise_price(plan, cents):
    PLANS[plan] += cents
'''
BEFORE["plans.py"] = [
    ('''

def raise_price(plan, cents):
    PLANS[plan] += cents
''', ''),
]

AFTER["cycles.py"] = '''"""Billing cycles run from the 15th of a month to the 14th of the next, both days included."""
import datetime


def _month_start(day, step):
    month = day.month - 1 + step
    return datetime.date(day.year + month // 12, month % 12 + 1, 1)


def bounds(day):
    first = day.replace(day=15) if day.day >= 15 else _month_start(day, -1).replace(day=15)
    end = _month_start(first, 1).replace(day=14)
    return first, end


def days_in_cycle(day):
    first, end = bounds(day)
    return (end - first).days + 1
'''
BEFORE["cycles.py"] = [
    ('''    first, end = bounds(day)
    return (end - first).days + 1
''', '''    first, end = bounds(day)
    days = 0
    while first <= end:
        first += datetime.timedelta(days=1)
        days += 1
    return days
'''),
]

AFTER["proration.py"] = '''"""Splits a cycle's price by the day."""
import calendar

from . import cycles


def daily_rate(price_cents, day):
    return price_cents // cycles.days_in_cycle(day)


def used_share(price_cents, start):
    days = calendar.monthrange(start.year, start.month)[1]
    return price_cents // days
'''
BEFORE["proration.py"] = [
    ('''def daily_rate(price_cents, day):
    return price_cents // cycles.days_in_cycle(day)


def used_share(price_cents, start):
    days = calendar.monthrange(start.year, start.month)[1]
    return price_cents // days
''', '''def daily_rate(price_cents, day):
    return price_cents // cycles.days_in_cycle(day)
'''),
    ('''import calendar

''', ''),
]

AFTER["permissions.py"] = '''"""What each role may do."""
SCOPES = {"viewer": {"billing:read"}, "finance": {"billing:read", "billing:write"}}


def has(user, scope):
    return scope in SCOPES[user["role"]]
'''

AFTER["refunds.py"] = '''"""Refunds of invoices."""
from . import permissions


def request_refund(user, invoice):
    if not permissions.has(user, "billing:read"):
        raise PermissionError("not allowed")
    invoice["refund_requested"] = True


def issue_refund(user, invoice):
    if not permissions.has(user, "billing:read"):
        raise PermissionError("not allowed")
    invoice["refunded"] = True
'''

AFTER["mailer.py"] = '''"""Sends mail. `send` returns False when the address is rejected, and does not raise."""
OUTBOX = []


def send(address, text):
    if "@" not in address:
        return False
    OUTBOX.append((address, text))
    return True
'''

AFTER["dunning.py"] = '''"""Reminders for invoices that are not paid."""
from . import mailer


def remind(invoice, address):
    mailer.send(address, f"Invoice {invoice['id']} is due")
    invoice["reminded"] = True


def second_notice(invoice, address):
    if mailer.send(address, f"Second notice for {invoice['id']}"):
        invoice["second_notice"] = True
'''
