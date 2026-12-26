"""Lists for paper and for tidying up: the on-call card, entries that don't fit on a phone, and likely twins."""
from .. import fields


def _by_name(entries):
    return sorted(entries, key=lambda entry: (entry["fields"]["name"], entry["id"]))


def on_call(book):
    """[(town, [(name, number, tags)])], towns in order, for everyone with a number."""
    towns = {}
    for entry in _by_name(book.changes()["entries"]):
        held = entry["fields"]
        if held["phones"]:
            towns.setdefault(held["town"] or "elsewhere", []).append(
                (held["name"], fields.spoken(held["phones"][0]), ", ".join(held["tags"])))
    return sorted(towns.items())


def on_call_page(book):
    out = []
    for town, people in on_call(book):
        out += [town.upper(), *(f"  {name:28.28} {number:16} {tags}".rstrip() for name, number, tags in people), ""]
    return "\n".join(out)


def cuts(desk, rounds):
    """[(entry, fields)] for the desk's entries of which the phones keep a part."""
    found = []
    for entry in _by_name(desk.changes()["entries"]):
        kept = rounds.kept(entry["fields"])
        short = [field for field in fields.ALL if kept[field] != entry["fields"][field]]
        if short:
            found.append((entry, short))
    return found


def twins(book):
    """[(entry, entry, why)] for entries that share a number, or a name and a town."""
    found, seen = [], {}
    for entry in _by_name(book.changes()["entries"]):
        held = entry["fields"]
        keys = [("number", number) for number in held["phones"]]
        keys.append(("name and town", (held["name"].lower(), held["town"].lower())))
        matched = set()
        for why, key in keys:
            first = seen.setdefault((why, key), entry)
            if first is not entry and first["id"] not in matched:
                matched.add(first["id"])
                found.append((first, entry, why))
    return found
