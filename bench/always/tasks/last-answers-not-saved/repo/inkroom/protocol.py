"""The lines between a tablet and the server. docs/protocol.md has them."""
import json

LONGEST_LINE = 256 * 1024


class BadLine(ValueError):
    pass


FIELDS = {"hello": {"candidate": str}, "answer": {"item": str, "text": str}, "hand_in": {}, "ping": {}}


def read(line):
    """A line of a tablet as (kind, fields)."""
    try:
        found = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise BadLine("not a line of JSON") from None
    if not isinstance(found, dict) or found.get("do") not in FIELDS:
        raise BadLine("no such request")
    fields = FIELDS[found["do"]]
    for name, kind in fields.items():
        if not isinstance(found.get(name), kind):
            raise BadLine(f"{found['do']} needs {name}")
    return found["do"], {name: found[name] for name in fields}


def line(**fields):
    return json.dumps(fields, ensure_ascii=False).encode("utf-8") + b"\n"
