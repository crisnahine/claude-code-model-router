"""The kinds of value that an option can have: how each is read from the config file, and how messages write it."""
import ipaddress
import re

KIB = 1024
MIB = 1024 * KIB
GIB = 1024 * MIB

# Durations are whole milliseconds everywhere in the code.
SECOND = 1000
MINUTE = 60 * SECOND
HOUR = 60 * MINUTE
DAY = 24 * HOUR


class BadValue(ValueError):
    """A text that isn't a value of its kind."""


class Kind:
    def read(self, text):
        raise NotImplementedError

    def show(self, value):
        return str(value)


class Text(Kind):
    def read(self, text):
        return text


class Path(Kind):
    def read(self, text):
        if "\0" in text:
            raise BadValue("a path can't hold a NUL")
        return text


class Switch(Kind):
    WORDS = {"yes": True, "true": True, "on": True, "1": True, "no": False, "false": False, "off": False, "0": False}

    def read(self, text):
        try:
            return self.WORDS[text.lower()]
        except KeyError:
            raise BadValue(f"{text!r} is neither yes nor no") from None

    def show(self, value):
        return "yes" if value else "no"


class Choice(Kind):
    def __init__(self, *words):
        self.words = words

    def read(self, text):
        if text.lower() not in self.words:
            raise BadValue(f"{text!r} isn't one of {', '.join(self.words)}")
        return text.lower()


class Count(Kind):
    def read(self, text):
        if not re.fullmatch(r"-?[0-9]+", text):
            raise BadValue(f"{text!r} isn't a whole number")
        return int(text)


class Port(Count):
    def read(self, text):
        port = super().read(text)
        if not 0 < port < 65536:
            raise BadValue(f"{port} isn't a port")
        return port


class Measure(Kind):
    """A whole number with a unit. A bare 0 needs none."""

    UNITS = ()

    def read(self, text):
        if text == "0":
            return 0
        match = re.fullmatch(r"([0-9]+) ?([A-Za-z]+)", text)
        units = {name.lower(): factor for name, factor in self.UNITS}
        if not match or match.group(2).lower() not in units:
            raise BadValue(f"{text!r} needs a number and one of {', '.join(name for name, _ in self.UNITS)}")
        return int(match.group(1)) * units[match.group(2).lower()]

    def show(self, value):
        for name, factor in self.UNITS:
            if value and value % factor == 0:
                return f"{value // factor}{name}"
        return str(value)


class Size(Measure):
    UNITS = (("GiB", GIB), ("MiB", MIB), ("KiB", KIB), ("B", 1))


class Duration(Measure):
    UNITS = (("d", DAY), ("h", HOUR), ("m", MINUTE), ("s", SECOND), ("ms", 1))


class Networks(Kind):
    """Addresses and networks, split at commas. Each stays as it was written."""

    def read(self, text):
        parts = tuple(part.strip() for part in text.split(",") if part.strip())
        for part in parts:
            try:
                ipaddress.ip_network(part, strict=False)
            except ValueError:
                raise BadValue(f"{part!r} isn't an address or a network") from None
        return parts

    def show(self, value):
        return ", ".join(value)
