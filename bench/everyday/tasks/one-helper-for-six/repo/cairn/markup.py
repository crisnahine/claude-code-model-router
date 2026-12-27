"""Turns the text of a guide into HTML (docs/guides.md)."""
import re

from cairn.headings import anchors
from cairn.layout import escape
from cairn.pages import link

WALK = re.compile(r"\[\[(\d+)\]\]")
LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")


def walks_named(text):
    """Numbers of the walks that a text links to."""
    return [int(number) for number in WALK.findall(text)]


def inline(text, site):
    def to_walk(found):
        walk = site.walk(int(found.group(1)))
        return link(walk, up="../") if walk else escape(found.group(0))

    text = escape(text)
    text = LINK.sub(r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    return WALK.sub(to_walk, text)


def headings_of(body):
    return [line[3:].strip() for line in body.split("\n") if line.startswith("## ")]


def to_html(body, site):
    names = iter(anchors(headings_of(body)))
    out = []
    for block in re.split(r"\n\s*\n", body.strip()):
        lines = block.split("\n")
        while lines and lines[0].startswith("## "):
            out.append(f'<h2 id="{next(names)}">{inline(lines.pop(0)[3:].strip(), site)}</h2>')
        if lines and all(line.startswith("- ") for line in lines):
            out.append("<ul>" + "".join(f"<li>{inline(line[2:], site)}</li>" for line in lines) + "</ul>")
        elif lines:
            out.append(f"<p>{inline(' '.join(lines), site)}</p>")
    return "\n".join(out)
