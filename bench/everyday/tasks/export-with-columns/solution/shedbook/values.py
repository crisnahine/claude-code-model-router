"""Reads the values of options that several commands share."""
from shedbook.errors import UsageError


def names(text, allowed, option):
    """The names in a list such as `drills,Ladders`. They come back in the order of `allowed`, since a filter has none
    of its own."""
    wanted = names_in_order(text, allowed, option)
    return [name for name in allowed if name in wanted]


def names_in_order(text, allowed, option):
    """The names in a list, in the order in which they were typed."""
    wanted = []
    for name in text.split(","):
        name = name.strip().lower()
        if not name:
            raise UsageError(f"{option}: there is an empty name in {text!r}")
        if name not in allowed:
            raise UsageError(f"{option}: there is no {name!r}, only {', '.join(allowed)}")
        if name in wanted:
            raise UsageError(f"{option}: {name!r} is there twice")
        wanted.append(name)
    return wanted


def whole_number(text, option, low, high):
    if not text.strip().isdecimal() or not low <= int(text) <= high:
        raise UsageError(f"{option}: {text!r} is no whole number from {low} to {high}")
    return int(text)
