"""Titles in the form in which they can stand in an address or a file name (docs/slugs.md)."""
import re
import unicodedata

LETTERS = {"ß": "ss", "æ": "ae", "œ": "oe", "ø": "o", "ð": "d", "þ": "th", "ł": "l"}


def slug(text, limit=None):
    """The slug of a title, at most `limit` characters long. Empty when the title has no letter and no digit."""
    text = unicodedata.normalize("NFKD", text).lower()
    for letter, plain in LETTERS.items():
        text = text.replace(letter, plain)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub("['’]", "", text).replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:limit].rstrip("-")
