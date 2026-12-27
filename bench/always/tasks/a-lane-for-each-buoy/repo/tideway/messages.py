"""Reads what the buoys send. docs/messages.md has the form."""
import re
from typing import NamedTuple

from tideway.errors import MessageError

VALUES = ("wave", "gust", "pressure")


class Message(NamedTuple):
    buoy: str
    number: int
    values: dict
    lost: tuple  # the numbers of messages that the buoy couldn't send

    def body(self):
        return {"buoy": self.buoy, "number": self.number, **self.values}


class Request(NamedTuple):
    """Asks a buoy to send some messages again."""
    buoy: str
    again: tuple

    def body(self):
        return {"buoy": self.buoy, "again": list(self.again)}


def parse(line):
    words = line.split()
    if len(words) < 3 or not re.fullmatch(r"[A-Z]+\d+", words[0]) or not words[1].isdigit():
        raise MessageError(f"{line!r} is no message")
    values, lost = {}, ()
    for word in words[2:]:
        name, _, text = word.partition("=")
        try:
            if name == "lost":
                first, _, last = text.partition("-")
                lost = tuple(range(int(first), int(last or first) + 1))
            elif name in VALUES and name not in values:
                values[name] = float(text)
            else:
                raise ValueError(name)
        except ValueError:
            raise MessageError(f"{word!r} has no place in {line!r}") from None
    return Message(words[0], int(words[1]), values, lost)
