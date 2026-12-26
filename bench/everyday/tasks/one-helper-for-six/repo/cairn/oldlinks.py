"""Addresses of the site before 2020 and where they lead now."""
import datetime
import re

from cairn import pages

NEW_SITE = datetime.date(2020, 1, 1)


def _old_name(title):
    text = title.lower().encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", text).lstrip("-")[:50]


def old_address(walk):
    """/walk/hollin-bank-round.htm, or None for a walk that the old site never had."""
    return f"/walk/{_old_name(walk.title)}.htm" if walk.published < NEW_SITE else None


def redirects(walks):
    """The lines of redirects.txt."""
    pairs = [(old_address(walk), f"/{pages.address(walk)}") for walk in walks]
    return "".join(f"{old} {new}\n" for old, new in sorted(pair for pair in pairs if pair[0]))
