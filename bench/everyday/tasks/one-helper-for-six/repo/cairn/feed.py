"""The feed: the walks that were published last. Its readers go by the id of an entry, so an id must never change."""
import itertools
import string
import unicodedata

from cairn import pages
from cairn.layout import SITE, escape
from cairn.shared.dates import stamp

ENTRIES = 15
KEPT = frozenset(string.ascii_lowercase + string.digits)
CHANGES = (("&", " and "), ("'", ""), ("’", ""), ("ß", "ss"), ("æ", "ae"), ("œ", "oe"), ("ø", "o"), ("ð", "d"), ("þ", "th"), ("ł", "l"))


def _ident(text):
    letters = unicodedata.normalize("NFKD", text).lower()
    for old, new in CHANGES:
        letters = letters.replace(old, new)
    letters = itertools.filterfalse(unicodedata.combining, letters)
    words = "".join(char if char in KEPT else " " for char in letters).split()
    ident = "-".join(words)
    if len(ident) > 80:
        ident = ident[:80].rstrip("-")
    return ident if ident else "untitled"


def entry_id(walk):
    """tag:fellmarkwalks.example,2026-03-07:hollin-bank-round"""
    return f"tag:{SITE},{walk.published}:{_ident(walk.title)}"


def entry(walk):
    summary = walk.text.split("\n\n")[0]
    return "\n".join([
        " <entry>", f"  <title>{escape(walk.title)}</title>", f"  <id>{entry_id(walk)}</id>",
        f'  <link href="https://{SITE}/{pages.address(walk)}"/>', f"  <updated>{stamp(walk.changed)}</updated>",
        f"  <summary>{escape(summary)}</summary>", " </entry>"])


def feed(walks):
    """The Atom feed as text."""
    newest = sorted(walks, key=lambda walk: (walk.published, walk.number), reverse=True)[:ENTRIES]
    head = ['<?xml version="1.0" encoding="utf-8"?>', '<feed xmlns="http://www.w3.org/2005/Atom">', " <title>Fellmark Walks</title>",
            f" <id>https://{SITE}/</id>"]
    if newest:
        head.append(f" <updated>{stamp(max(walk.changed for walk in newest))}</updated>")
    return "\n".join(head + [entry(walk) for walk in newest] + ["</feed>"]) + "\n"
