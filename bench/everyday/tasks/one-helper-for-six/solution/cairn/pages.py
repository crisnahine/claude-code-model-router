"""The page of one walk, and its address."""
from cairn import measures, photos, tags
from cairn.layout import escape, page, paragraphs
from cairn.shared.dates import long_date
from cairn.shared.numbers import duration, kilometres
from cairn.shared.slugs import slug

ADDRESS_LENGTH = 60


def address(walk):
    """walks/hollin-bank-round.html"""
    name = slug(walk.title, ADDRESS_LENGTH) or f"walk-{walk.number}"
    return f"walks/{name}.html"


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
