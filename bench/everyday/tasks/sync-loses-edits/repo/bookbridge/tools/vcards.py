"""The desk's book as vCards 3.0 (RFC 2426)."""

WIDTH = 75  # bytes in a line, at most


def _escaped(text):
    return text.replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")


def _folded(line):
    """A long line goes on in the next one after a blank. No character is cut in two."""
    out, size = "", 0
    for sign in line:
        length = len(sign.encode())
        if size + length > WIDTH:
            out, size = out + "\r\n ", 1
        out, size = out + sign, size + length
    return out + "\r\n"


def card(entry):
    fields = entry["fields"]
    first, _, last = fields["name"].rpartition(" ")
    lines = ["BEGIN:VCARD", "VERSION:3.0", f"UID:{entry['id']}", f"FN:{_escaped(fields['name'])}",
             f"N:{_escaped(last)};{_escaped(first)};;;"]
    if fields["farm"]:
        lines.append(f"ORG:{_escaped(fields['farm'])}")
    if fields["town"]:
        lines.append(f"ADR;TYPE=work:;;;{_escaped(fields['town'])};;;")
    lines += [f"TEL;TYPE={'pref' if n == 0 else 'voice'}:{number}" for n, number in enumerate(fields["phones"])]
    lines += [f"EMAIL;TYPE=internet:{address}" for address in fields["emails"]]
    if fields["tags"]:
        lines.append("CATEGORIES:" + ",".join(map(_escaped, fields["tags"])))
    if fields["notes"]:
        lines.append(f"NOTE:{_escaped(fields['notes'])}")
    return "".join(_folded(line) for line in lines + ["END:VCARD"])


def write(book, path):
    entries = sorted(book.changes()["entries"], key=lambda entry: (entry["fields"]["name"], entry["id"]))
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write("".join(card(entry) for entry in entries))
    return len(entries)
