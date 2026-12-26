"""The page of one walk, and its address."""
import re
import unicodedata

from cairn import measures, photos, tags
from cairn.layout import escape, page, paragraphs
from cairn.shared.dates import long_date
from cairn.shared.numbers import duration, kilometres

_LETTERS = {"ß": "ss", "æ": "ae", "œ": "oe", "ø": "o", "ð": "d", "þ": "th", "ł": "l"}


def _slug(title, number):
    """The part of the address that comes from the title. Without one, the number of the walk has to do."""
    text = unicodedata.normalize("NFKD", title).lower()
    for letter, plain in _LETTERS.items():
        text = text.replace(letter, plain)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub("['’]", "", text).replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:60].rstrip("-") or f"walk-{number}"


def address(walk):
    """walks/hollin-bank-round.html"""
    return f"walks/{_slug(walk.title, walk.number)}.html"


def link(walk, up=""):
    return f'<a href="{up}{address(walk)}">{escape(walk.title)}</a>'


def facts(walk):
    rows = [("Start", walk.place), ("Length", kilometres(walk.km)), ("Climbing", f"{walk.ascent} m"), ("Grade", walk.grade),
            ("Time without rests", duration(measures.minutes(walk)))]
    return "<dl>" + "".join(f"<dt>{name}</dt><dd>{escape(value)}</dd>" for name, value in rows) + "</dl>"


def walk_page(site, walk):
    """The whole page as HTML."""
    parts = [f"<h1>{escape(walk.title)}</h1>", facts(walk), paragraphs(walk.text)]
    parts += [photos.figure(photo, up="../") for photo in walk.photos]
    if walk.tags:
        parts.append("<p class=tags>" + " ".join(tags.link(tag, up="../") for tag in walk.tags) + "</p>")
    others = measures.walks_near(site.walks, walk)
    if others:
        parts.append("<h2>Near here</h2><ul>" + "".join(f"<li>{link(other, up='../')}</li>" for other in others) + "</ul>")
    parts.append(f"<p class=changed>Walked and checked on {long_date(walk.changed)}</p>")
    return page(walk.title, "\n".join(parts), up="../")
