"""Tags and the page that each of them has."""
import unicodedata

from cairn.layout import escape, page
from cairn.shared.numbers import plural

PLAIN = {"ß": "ss", "æ": "ae", "œ": "oe", "ø": "o", "ð": "d", "þ": "th", "ł": "l", "&": "-and-", "'": "", "’": ""}


def tag_key(tag):
    """Two tags with the same key are the same tag: "Dog friendly" and "dog-friendly". Says so when nothing is left."""
    key = ""
    for char in unicodedata.normalize("NFKD", tag).lower():
        if unicodedata.combining(char):
            continue
        for piece in PLAIN.get(char, char):
            if "a" <= piece <= "z" or "0" <= piece <= "9":
                key += piece
            elif key and key[-1] != "-":
                key += "-"
    if key.endswith("-"):
        key = key[:-1]
    if not key:
        raise ValueError(f"a tag needs a letter or a digit: {tag!r}")
    return key


def address(tag):
    """tags/dog-friendly.html"""
    return f"tags/{tag_key(tag)}.html"


def link(tag, up=""):
    return f'<a href="{up}{address(tag)}">{escape(tag)}</a>'


def tag_page(tag, walks, link_to):
    """The page of a tag. `link_to` makes the link to a walk."""
    lines = "".join(f"<li>{link_to(walk, up='../')}</li>" for walk in walks)
    return page(tag, f"<h1>{escape(tag)}</h1><p>{plural(len(walks), 'walk')}</p><ul>{lines}</ul>", up="../")


def with_tag(walks, tag):
    """The walks that have a tag, however it's written."""
    wanted = tag_key(tag)
    return [walk for walk in walks if wanted in map(tag_key, walk.tags)]
