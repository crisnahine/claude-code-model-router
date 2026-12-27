"""The two ways this code writes JSON. docs/conventions.md says which one goes where."""
import json


def canonical(value):
    """The bytes of a value: the same value always gives the same bytes. For all that is hashed, signed or compared."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return text.encode("utf-8")


def readable(value):
    """For answers of the API and for files a person opens."""
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode("ascii")


def loads(data):
    return json.loads(data)
