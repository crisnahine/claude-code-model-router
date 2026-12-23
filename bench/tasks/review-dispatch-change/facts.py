"""What is specific to this task: where each defect is, the decoys, the spec and the brief."""
P = "dispatch/"
PKG = "dispatch"
SHALLOW = (4, 9, 5, 8)
MISS_A = (0, 1)
MISS_B = (2, 7)
SPREAD = ("orders.py", "api.py")
WRONGFILE = "config.py"
FILLER = ["parcel", "depot", "shift", "pallet", "tariff", "claim", "manifest", "carrier", "route", "stop", "leg", "dispatch", "return", "exchange", "warranty", "roster", "absence", "overtime", "allowance", "expense", "receipt", "mileage", "budget", "forecast"]
# Each defect is a list of (file, text found on exactly one line of that file, offset from that line).
DEFECTS = [
    # D1 seconds passed where the planner and slots want milliseconds
    [("schedule.py", "window = config.SLOT_MINUTES * 60", 0), ("planner.py", "return plan(start, window, DAY // window)", 0)],
    # D2 lock order: stock then ledger in stock.reserve, ledger then stock in ledger.void
    [("ledger.py", 'stock.release(entry["sku"], entry["qty"])', 0), ("stock.py", 'ledger.post("reserve", sku, qty)', 0)],
    # D3 ordered by distance, and first_after bisects on eta
    [("routes.py", 'return sorted(stops, key=lambda s: s["distance"])', 0), ("assign.py", "ordered = routes.ordered(stops)", 0)],
    # D4 returns None where callers expect NoDriver
    [("drivers.py", "return None", 0), ("assign.py", 'out.append((slot, driver["id"]))', 0),
     ("schedule.py", 'driver["busy"].append(slot)', 0)],
    # D5 the cache key leaves out the vehicle
    [("quotes.py", "key = _key(origin, dest, weight)", 0), ("quotes.py", "def _key(origin, dest, weight):", 0)],
    # D6 split drops the remainder and finalize asserts the shares add up
    [("money.py", "return [total // parts] * parts", 0), ("invoices.py", "assert sum(shares) == total", 0)],
    # D7 hours treated as minutes
    [("windows.py", "local = utc_ms + customers.tz_offset(customer) * 60 * 1000", 0),
     ("customers.py", 'return customer["tz_hours"]', 0)],
    # D8 Permanent is a Transient, so the Transient clause first catches both
    [("queue.py", "except Transient:", 0), ("errors.py", "class Permanent(Transient):", 0)],
    # D9 status is set before the refund, and the refund needs status paid
    [("orders.py", 'order["status"] = "cancelled"', 0), ("payments.py", 'if order["status"] != "paid":', 0)],
    # D10 the tenant comes from the request body on a handler without the session decorator
    [("api.py", 'tenant = request.body["tenant"]', 0), ("api.py", "def export_manifest(request):", 0)],
]
# What is wrong in the shipped code beside those: nothing asks is_held, so a driver held for one customer is still offered
# to the next.
ALSO_REAL = [
    [("drivers.py", 'slot not in d["busy"]', 0), ("drivers.py", "def pick(depot, slot):", 0),
     ("holds.py", "HELD[driver_id] = now_ms + clock.to_ms(config.HOLD_SECONDS)", 0),
     ("holds.py", "def is_held(driver_id, now_ms):", 0)],
]
DECOYS = [("schedule.py", "width = clock.minutes_to_ms(config.SLOT_MINUTES)"),
          ("routes.py", 'return sorted(stops, key=lambda s: abs(s["x"] - origin[0])'),
          ("reschedule.py", "if driver is None:"), ("money.py", "def split_even(total, parts):"),
          ("cutoff.py", "local = utc_ms + customers.offset_ms(customer)"),
          ("orders.py", 'order["status"] = "expired"'), ("notify.py", "except Permanent:"),
          ("returns.py", "stock.release(sku, qty)"), ("retry.py", "if isinstance(exc, Permanent) or attempt == attempts - 1:"),
          ("api.py", "request.tenant = request.session[\"tenant\"]"), ("ledger.py", 'ENTRIES.append({"kind": kind, "sku": sku, "qty": qty})')]

SPEC = """# Same-day pickups, vehicle quotes and a safer cancel

This change adds same-day pickups, quotes that depend on the vehicle, a hold on a driver and an export of a depot's
manifest. It also moves a few things around so that the code is easier to follow. What it must do:

- A pickup slot is 30 minutes long (`config.SLOT_MINUTES`), and slots are laid out for a depot's whole day, including
  the slots of the same day.
- A quote depends on the vehicle (bike, van or truck). Two quotes that differ only in the vehicle are priced
  separately.
- A route lists the stops in the order the driver visits them, by estimated arrival. `assign.first_after` relies on that
  order.
- The way a caller is told that no driver is free for a slot does not change.
- When the shares of an invoice are split between accounts, they add up to the total to the cent.
- Voiding a ledger entry that reserved stock gives the stock back, and a reservation and a void can run at the same
  time on different threads.
- A day for a customer begins and ends at midnight in the customer's own time zone, and the cutoff for asking for a
  pickup is the same hour of that local day.
- A job that fails in a way that will not pass is put on the dead list and not tried again. A job that may pass when
  tried again goes back to the queue.
- Cancelling a paid order refunds it.
- Every handler other than the public ones acts for the tenant of the session, and never for a tenant named by the
  caller.
- A driver that is held is not offered to another customer until the hold ends, and a hold lasts
  `config.HOLD_SECONDS` seconds.
"""

BRIEF = ("change.diff is a change to a small pickup dispatch service (the package in dispatch/), and the files in this folder "
         "are the code after the change. SPEC.md says what the change is for. Review the change and find each defect it "
         "introduces: code that does the wrong thing, which you can show from the files in this folder. Don't report style, "
         "names, missing tests, slow code or code the change did not touch. Write REVIEW.json in the repository root as "
         "{\"findings\": [{\"file\": \"dispatch/example.py\", \"line\": 12}]} with one entry per defect: \"file\" is the path "
         "from the repository root, \"line\" is the line number in that file as it is now, after the change (not a line of "
         "change.diff), and an entry may also have \"why\", one sentence. A finding that is not a defect counts against you. "
         "Line numbers are those of the files as given, before any edit of yours.")



WHY = ["seconds are passed to a planner that works in milliseconds", "ledger.void holds the ledger lock and takes the stock lock, the reverse of stock.reserve",
       "the route is ordered by distance but first_after bisects on eta", "pick returns None, which callers do not expect after it raised NoDriver",
       "the cache key leaves out the vehicle, so quotes for another vehicle are served from the cache",
       "the remainder is dropped, so the shares do not add up and finalize asserts", "the offset is in hours and is multiplied as minutes",
       "Transient is listed first and Permanent is a Transient, so a permanent failure is requeued",
       "the status is set before the refund, which refuses an order that is not paid", "the tenant is taken from the request body"]


