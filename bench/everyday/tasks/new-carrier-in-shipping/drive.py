"""Runs in a child on the work folder: asks Packroom for quotes, offers, links and vans, and prints what it says as JSON. It
also notes the percentages that go through money.percent."""
import json
import sys
import traceback
from datetime import date, datetime
from pathlib import Path

sys.dont_write_bytecode = True
WORK = str(Path(sys.argv[1]).resolve())
sys.path.append(WORK)
NEW = "tarnfleet"


def outcome(fn, *args):
    """What fn gives, or the error it ends with, as text."""
    try:
        return fn(*args)
    except Exception as error:
        where = [f"{Path(f.filename).name}:{f.lineno}" for f in traceback.extract_tb(error.__traceback__) if f.filename.startswith(WORK)]
        return {"error": f"{type(error).__name__}: {str(error)[:120]}" + (f" ({where[-1]})" if where else "")}


def main():
    todo = json.load(sys.stdin)
    from packroom import money
    percent, rates = money.percent, []

    def noted(cents, rate):
        rates.append(str(rate))
        return percent(cents, rate)

    money.percent = noted  # before a carrier's module can take the name out of it
    from packroom import carriers, fuel, pickups, quotes, remote, tracking
    from packroom.parcels import Parcel, Shipment

    def shipment(s):
        return Shipment(ship_date=date.fromisoformat(s["day"]), country=s["country"], postcode=s["postcode"],
                        parcels=tuple(Parcel(*p) for p in s["parcels"]), options=frozenset(s["options"]),
                        contents=frozenset(s["contents"]), value_cents=s["value"])

    def quote(code, s):
        try:
            return {"lines": [[line.code, line.cents] for line in quotes.quote(code, shipment(s)).lines]}
        except quotes.Refused as refused:
            return {"refused": refused.reason}

    def percentages(code, s):
        rates.clear()
        quote(code, s)
        return list(rates)

    def offers(s):
        return [[q.carrier, q.total_cents] for q in quotes.offers(shipment(s))]

    def van(code, at):
        return pickups.next_pickup(code, datetime.fromisoformat(at)).isoformat()

    say = {}
    say["quotes"] = [outcome(quote, code, todo["shipments"][n]) for code, n in todo["quotes"]]
    say["offers"] = [outcome(offers, todo["shipments"][n]) for n in todo["offers"]]
    say["percentages"] = [outcome(percentages, NEW, s) for s in todo["percentages"]]
    say["names"] = [outcome(lambda c: str(carriers.get(c).name), code) for code in todo["carriers"]]
    say["numbers"] = [outcome(lambda n: list(tracking.find(n)), n) for n in todo["numbers"]]
    say["vans"] = [outcome(van, code, at) for code, at in todo["vans"]]
    say["accounts"] = [outcome(lambda c: pickups.settings(c)["account"], code) for code in todo["carriers"]]
    say["fuel"] = [outcome(lambda c, d: str(fuel.rate(c, date.fromisoformat(d))), code, day) for code, day in todo["fuel"]]
    say["remote"] = [outcome(lambda *a: bool(remote.is_remote(*a)), *place) for place in todo["remote"]]
    print("\n" + json.dumps(say), flush=True)


main()
