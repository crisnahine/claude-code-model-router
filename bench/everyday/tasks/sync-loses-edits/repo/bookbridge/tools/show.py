"""Finding entries, and printing them with the time of each edit."""
from .. import fields


def find(book, text):
    """The entries with this text in the name, the farm, the town or a number."""
    text = text.lower()
    digits = "".join(sign for sign in text if sign.isdigit()).lstrip("0")
    found = []
    for entry in book.changes()["entries"]:
        words = " ".join(entry["fields"][field] for field in ("name", "farm", "town")).lower()
        if text in words or len(digits) >= 5 and any(digits in number for number in entry["fields"]["phones"]):
            found.append(entry)
    return sorted(found, key=lambda entry: (entry["fields"]["name"], entry["id"]))


def page(entry):
    out = [f"{entry['id']}  {entry['fields']['name']}"]
    for field in fields.ALL[1:]:
        value = entry["fields"][field]
        if value:
            shown = value if field in fields.TEXTS else ", ".join(map(fields.spoken, value) if field == "phones" else value)
            out.append(f"  {field:7} {shown}  ({entry['changed'][field]})")
    return "\n".join(out) + "\n"
