"""The code of the dispatch package after the change, and the lines the change replaced. reviewgen.py reads this."""

# name: text after the change
AFTER = {}
# name: list of (text of the line or lines after the change, text before it); a file with no entry is unchanged,
# and a name in NEW did not exist before
BEFORE = {}
NEW = {"holds.py", "cutoff.py", "returns.py", "reschedule.py", "notify.py"}

AFTER["__init__.py"] = '"""Pickup dispatch for the depots."""\n'

AFTER["errors.py"] = '''"""Errors the dispatch code raises."""


class DispatchError(Exception):
    """Base class of every error raised here."""


class Transient(DispatchError):
    """A failure that may go away when the work is tried again."""


class Permanent(Transient):
    """A failure that retrying will not fix."""


class NoDriver(DispatchError):
    """No driver is free for the slot."""


class NotRefundable(DispatchError):
    """The order is not in a state that can be refunded."""
'''

AFTER["config.py"] = '''"""Settings read at start. A name ends in the unit of its value."""
SLOT_MINUTES = 30
HOLD_SECONDS = 600
RETRY_BASE_MS = 200
MAX_ATTEMPTS = 4
CUTOFF_HOUR = 17
'''

AFTER["clock.py"] = '''"""Time helpers. Every stored time is epoch milliseconds."""
import time


def now_ms():
    return int(time.time() * 1000)


def to_ms(seconds):
    return int(seconds * 1000)


def minutes_to_ms(minutes):
    return to_ms(minutes * 60)
'''

AFTER["slots.py"] = '''"""Pickup slots: (start, end) pairs in epoch milliseconds, the end not included."""


def build(start, width, count):
    return [(start + i * width, start + (i + 1) * width) for i in range(count)]


def slot_at(slots, t):
    for slot in slots:
        if slot[0] <= t < slot[1]:
            return slot
    return None
'''

AFTER["planner.py"] = '''"""Lays out the slots of a day for a depot."""
from . import slots

DAY = 24 * 60 * 60 * 1000


def plan(start, window, count):
    return slots.build(start, window, count)


def day_slots(start, window):
    return plan(start, window, DAY // window)
'''

AFTER["schedule.py"] = '''"""Books pickups into the slots of a depot."""
from . import clock, config, drivers, planner
from .errors import NoDriver


def next_slot(depot, now):
    width = clock.minutes_to_ms(config.SLOT_MINUTES)
    for slot in planner.day_slots(depot["day_start"], width):
        if slot[0] > now and drivers.free_for(depot, slot):
            return slot
    return None


def same_day_slots(depot):
    window = config.SLOT_MINUTES * 60
    return planner.day_slots(depot["day_start"], window)


def book(depot, order, slot):
    try:
        driver = drivers.pick(depot, slot)
    except NoDriver:
        return None
    driver["busy"].append(slot)
    order["slot"] = slot
    return driver["id"]
'''
BEFORE["schedule.py"] = [
    ('''def same_day_slots(depot):
    window = config.SLOT_MINUTES * 60
    return planner.day_slots(depot["day_start"], window)


''', ''),
]

AFTER["stock.py"] = '''"""Stock of parcels held at a depot."""
import threading

from . import ledger

LOCK = threading.Lock()
ON_HAND = {}


def reserve(sku, qty):
    with LOCK:
        have = ON_HAND.get(sku, 0)
        if have < qty:
            raise ValueError("not enough stock")
        ON_HAND[sku] = have - qty
        ledger.post("reserve", sku, qty)


def release(sku, qty):
    with LOCK:
        ON_HAND[sku] = ON_HAND.get(sku, 0) + qty
'''

AFTER["ledger.py"] = '''"""Append-only record of what happened to stock."""
import threading

from . import stock

LOCK = threading.Lock()
ENTRIES = []


def post(kind, sku, qty):
    with LOCK:
        ENTRIES.append({"kind": kind, "sku": sku, "qty": qty})


def void(index):
    with LOCK:
        entry = ENTRIES[index]
        if entry["kind"] == "reserve":
            stock.release(entry["sku"], entry["qty"])
        ENTRIES.append({"kind": "void", "sku": entry["sku"], "qty": entry["qty"]})
'''
BEFORE["ledger.py"] = [
    ('''def void(index):
    with LOCK:
        entry = ENTRIES[index]
        if entry["kind"] == "reserve":
            stock.release(entry["sku"], entry["qty"])
        ENTRIES.append({"kind": "void", "sku": entry["sku"], "qty": entry["qty"]})
''', '''def void(index):
    entry = ENTRIES[index]
    with LOCK:
        ENTRIES.append({"kind": "void", "sku": entry["sku"], "qty": entry["qty"]})
    if entry["kind"] == "reserve":
        stock.release(entry["sku"], entry["qty"])
'''),
]

AFTER["returns.py"] = '''"""Parcels that come back to a depot."""
from . import ledger, stock


def restock(sku, qty):
    stock.release(sku, qty)
    ledger.post("return", sku, qty)
'''

AFTER["routes.py"] = '''"""Orders the stops of a driver's route."""


def ordered(stops):
    """Stops in the order the driver visits them."""
    return sorted(stops, key=lambda s: s["distance"])


def by_distance(stops, origin):
    """Stops nearest to a point first, for the map view."""
    return sorted(stops, key=lambda s: abs(s["x"] - origin[0]) + abs(s["y"] - origin[1]))
'''
BEFORE["routes.py"] = [
    ('''    return sorted(stops, key=lambda s: s["distance"])


def by_distance(stops, origin):
    """Stops nearest to a point first, for the map view."""
    return sorted(stops, key=lambda s: abs(s["x"] - origin[0]) + abs(s["y"] - origin[1]))
''', '''    return sorted(stops, key=lambda s: s["eta"])
'''),
]

AFTER["assign.py"] = '''"""Chooses which stop a new pickup goes after."""
import bisect

from . import drivers, routes


def first_after(stops, t):
    ordered = routes.ordered(stops)
    etas = [s["eta"] for s in ordered]
    return bisect.bisect_left(etas, t)


def assign_all(depot, slots_):
    out = []
    for slot in slots_:
        driver = drivers.pick(depot, slot)
        out.append((slot, driver["id"]))
    return out
'''

AFTER["drivers.py"] = '''"""Drivers and who is free."""
from .errors import NoDriver

DRIVERS = []


def free_for(depot, slot):
    return [d for d in DRIVERS if d["depot"] == depot["id"] and slot not in d["busy"]]


def pick(depot, slot):
    free = free_for(depot, slot)
    if not free:
        return None
    return min(free, key=lambda d: len(d["busy"]))
'''
BEFORE["drivers.py"] = [
    ('''    if not free:
        return None
''', '''    if not free:
        raise NoDriver(f"no driver for {slot}")
'''),
]

AFTER["reschedule.py"] = '''"""Moves a pickup to another slot."""
from . import drivers


def move(depot, slot):
    driver = drivers.pick(depot, slot)
    if driver is None:
        return None
    return driver["id"], slot
'''

AFTER["holds.py"] = '''"""Keeps a driver aside for a few minutes while a customer decides."""
from . import clock, config

HELD = {}


def hold(driver_id, now_ms):
    HELD[driver_id] = now_ms + clock.to_ms(config.HOLD_SECONDS)


def is_held(driver_id, now_ms):
    return HELD.get(driver_id, 0) > now_ms
'''

AFTER["pricing.py"] = '''"""Prices in cents."""
VEHICLE_FACTOR = {"bike": 80, "van": 100, "truck": 160}
BASE_CENTS = 450


def distance_cents(origin, dest):
    return 35 * (abs(origin[0] - dest[0]) + abs(origin[1] - dest[1]))


def price(origin, dest, weight, vehicle="van"):
    base = BASE_CENTS + distance_cents(origin, dest) + 12 * weight
    return base * VEHICLE_FACTOR[vehicle] // 100
'''
BEFORE["pricing.py"] = [
    ('''VEHICLE_FACTOR = {"bike": 80, "van": 100, "truck": 160}
''', ''),
    ('''def price(origin, dest, weight, vehicle="van"):
    base = BASE_CENTS + distance_cents(origin, dest) + 12 * weight
    return base * VEHICLE_FACTOR[vehicle] // 100
''', '''def price(origin, dest, weight):
    return BASE_CENTS + distance_cents(origin, dest) + 12 * weight
'''),
]

AFTER["quotes.py"] = '''"""Quotes for a pickup."""
from . import pricing

_CACHE = {}


def _key(origin, dest, weight):
    return (origin, dest, weight)


def quote(origin, dest, weight, vehicle="van"):
    key = _key(origin, dest, weight)
    if key not in _CACHE:
        _CACHE[key] = pricing.price(origin, dest, weight, vehicle)
    return _CACHE[key]
'''
BEFORE["quotes.py"] = [
    ('''def quote(origin, dest, weight, vehicle="van"):
    key = _key(origin, dest, weight)
    if key not in _CACHE:
        _CACHE[key] = pricing.price(origin, dest, weight, vehicle)
''', '''def quote(origin, dest, weight):
    key = _key(origin, dest, weight)
    if key not in _CACHE:
        _CACHE[key] = pricing.price(origin, dest, weight)
'''),
]

AFTER["money.py"] = '''"""Splitting amounts in cents."""


def split(total, parts):
    return [total // parts] * parts


def split_even(total, parts):
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
'''
BEFORE["money.py"] = [
    ('''def split(total, parts):
    return [total // parts] * parts


def split_even(total, parts):
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
''', '''def split(total, parts):
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
'''),
]

AFTER["invoices.py"] = '''"""Invoices for pickups paid by several accounts."""
from . import money


def finalize(total, accounts):
    shares = money.split(total, len(accounts))
    assert sum(shares) == total, "shares must add up to the total"
    return list(zip(accounts, shares))
'''

AFTER["customers.py"] = '''"""Customer records."""


def tz_offset(customer):
    """Hours east of UTC, such as 5.5."""
    return customer["tz_hours"]


def offset_ms(customer):
    return int(customer["tz_hours"] * 60 * 60 * 1000)
'''

AFTER["windows.py"] = '''"""Pickup windows in a customer's local time."""
from . import customers

DAY_MS = 24 * 60 * 60 * 1000


def local_day_start(customer, utc_ms):
    local = utc_ms + customers.tz_offset(customer) * 60 * 1000
    return local - local % DAY_MS
'''
BEFORE["windows.py"] = [
    ('''    local = utc_ms + customers.tz_offset(customer) * 60 * 1000
''', '''    local = utc_ms + customers.offset_ms(customer)
'''),
]

AFTER["cutoff.py"] = '''"""The last time of day a pickup can be asked for."""
from . import config, customers, windows


def past_cutoff(customer, utc_ms):
    local = utc_ms + customers.offset_ms(customer)
    hour = (local % windows.DAY_MS) // (60 * 60 * 1000)
    return hour >= config.CUTOFF_HOUR
'''

AFTER["queue.py"] = '''"""Takes jobs off the queue and runs them."""
from .errors import Permanent, Transient

PENDING = []
DEAD = []


def run_one(job, handler):
    try:
        handler(job)
    except Transient:
        PENDING.append(job)
    except Permanent:
        DEAD.append(job)
'''
BEFORE["queue.py"] = [
    ('''    except Transient:
        PENDING.append(job)
    except Permanent:
        DEAD.append(job)
''', '''    except Permanent:
        DEAD.append(job)
    except Transient:
        PENDING.append(job)
'''),
]

AFTER["notify.py"] = '''"""Sends a message to a customer."""
from .errors import Permanent, Transient


def deliver(msg, gateway):
    try:
        gateway.send(msg)
    except Permanent:
        return "dropped"
    except Transient:
        return "retry"
    return "sent"
'''

AFTER["retry.py"] = '''"""Runs a call again when it fails in a way that may pass."""
import time

from . import config
from .errors import Permanent, Transient


def with_retries(fn, attempts=config.MAX_ATTEMPTS, sleep=time.sleep):
    for attempt in range(attempts):
        try:
            return fn()
        except Transient as exc:
            if isinstance(exc, Permanent) or attempt == attempts - 1:
                raise
            sleep(config.RETRY_BASE_MS * (2 ** attempt) / 1000)
'''

AFTER["payments.py"] = '''"""Charges and refunds."""
from .errors import NotRefundable


def refund(order):
    if order["status"] != "paid":
        raise NotRefundable(f"order {order['id']} is {order['status']}")
    order["refunded"] = True
    return order
'''

AFTER["orders.py"] = '''"""Orders, from placing to cancelling."""
from . import payments


def cancel(order):
    order["status"] = "cancelled"
    payments.refund(order)
    return order


def expire(order):
    payments.refund(order)
    order["status"] = "expired"
    return order
'''
BEFORE["orders.py"] = [
    ('''def cancel(order):
    order["status"] = "cancelled"
    payments.refund(order)
    return order


def expire(order):
    payments.refund(order)
    order["status"] = "expired"
    return order
''', '''def cancel(order):
    payments.refund(order)
    order["status"] = "cancelled"
    return order
'''),
]

AFTER["manifests.py"] = '''"""The list of parcels a depot sends out."""

ORDERS = []


def orders_for(tenant):
    return [o for o in ORDERS if o["tenant"] == tenant]


def build(tenant):
    rows = orders_for(tenant)
    return {"tenant": tenant, "count": len(rows), "orders": rows}
'''

AFTER["api.py"] = '''"""Request handlers."""
from . import manifests, orders


def tenant_scoped(fn):
    def wrapper(request):
        request.tenant = request.session["tenant"]
        return fn(request)
    return wrapper


@tenant_scoped
def list_orders(request):
    return manifests.orders_for(request.tenant)


@tenant_scoped
def cancel_order(request):
    order = next(o for o in manifests.orders_for(request.tenant) if o["id"] == request.body["id"])
    return orders.cancel(order)


def export_manifest(request):
    tenant = request.body["tenant"]
    return manifests.build(tenant)
'''
BEFORE["api.py"] = [
    ('''

@tenant_scoped
def cancel_order(request):
    order = next(o for o in manifests.orders_for(request.tenant) if o["id"] == request.body["id"])
    return orders.cancel(order)


def export_manifest(request):
    tenant = request.body["tenant"]
    return manifests.build(tenant)
''', '''
'''),
]
