"""Remote areas. What counts as one differs from carrier to carrier, so each has a file of its own in data/remote/."""
from packroom import files


def number_of(postcode):
    """The digits of a postcode as a number: 1791 for "1791 KC" and for "NL-1791KC"."""
    digits = "".join(c for c in postcode if c.isdigit())
    if not digits:
        raise ValueError(f"{postcode!r} isn't a postcode")
    return int(digits)


def area(code, country, postcode):
    """The name of the remote area for this carrier, or None."""
    number = number_of(postcode)
    for row in files.read_rows(f"data/remote/{code}.csv"):
        if row["country"] == country and int(row["first"]) <= number <= int(row["last"]):
            return row["area"]
    return None


def is_remote(code, country, postcode):
    return area(code, country, postcode) is not None
