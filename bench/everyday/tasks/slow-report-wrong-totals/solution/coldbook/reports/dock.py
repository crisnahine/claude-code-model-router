"""The dock sheet of a site for a day: which doors were used, by whom, and for how many pallets."""
from .. import dates
from ..lookups import Customers

KINDS = {"in": "in", "out": "out", "turn": "turned", "blast": "to blast"}


def build(store, site, day):
    dates.parse(day)
    moves = [move for move in store.scan("moves", "day", day, day) if move["site"] == site]
    customers = Customers(store, {move["customer"] for move in moves})
    doors = {}
    for move in moves:
        door = doors.setdefault(move["door"], {"door": move["door"], "pallets": 0, "moves": []})
        door["pallets"] += move["pallets"]
        door["moves"].append({"id": move["id"], "customer": customers.name(move["customer"]), "kind": move["kind"],
                              "pallets": move["pallets"], "by": move["by"]})
    return {"site": site, "day": day, "doors": [doors[number] for number in sorted(doors)],
            "pallets": sum(door["pallets"] for door in doors.values())}


def page(sheet):
    out = [f"Dock sheet, {sheet['site']}, {dates.spoken(sheet['day'])}", ""]
    for door in sheet["doors"]:
        out.append(f"Door {door['door']}: {door['pallets']} pallets")
        out += [f"  {move['id']}  {move['pallets']:>3} {KINDS[move['kind']]:9} {move['customer'][:32]:32} {move['by']}"
                for move in door["moves"]]
    out += ["", f"{sheet['pallets']} pallets in all"]
    return "\n".join(out) + "\n"
