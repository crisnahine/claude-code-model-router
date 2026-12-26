"""The headings of a guide and the anchors for links to them."""
import re
import unicodedata

LETTERS = {"ß": "ss", "æ": "ae", "œ": "oe", "ø": "o", "ð": "d", "þ": "th", "ł": "l"}


def _anchor(heading):
    text = unicodedata.normalize("NFKD", heading).lower()
    for letter, plain in LETTERS.items():
        text = text.replace(letter, plain)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub("['’]", "", text).replace("&", " and ")
    return re.sub(r"[^a-z0-9_]+", "-", text).strip("-")


def anchors(headings):
    """One anchor for each heading of a page, all different."""
    given, counts = [], {}
    for heading in headings:
        name = _anchor(heading) or "part"
        counts[name] = counts.get(name, 0) + 1
        given.append(name if counts[name] == 1 else f"{name}-{counts[name]}")
    return given
