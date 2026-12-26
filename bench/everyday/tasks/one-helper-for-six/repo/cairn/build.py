"""Puts the whole site together and writes it. No other module writes files."""
from pathlib import Path

from cairn import feed, markup, oldlinks, pages, tags
from cairn.layout import SITE, escape, page
from cairn.load import REGIONS
from cairn.shared.dates import stamp
from cairn.shared.numbers import kilometres

STYLE = """body { font: 1.05rem/1.55 Georgia, serif; max-width: 44rem; margin: 0 auto; padding: 0 1rem; color: #24302a }
nav a { margin-right: 1rem } a { color: #1d6148 }
dl { display: grid; grid-template-columns: 11rem 1fr } dt { color: #5c6b63 } dd { margin: 0 }
figure { margin: 1.5rem 0 } img { max-width: 100% } figcaption, .changed, footer { font-size: .85rem; color: #5c6b63 }
.tags a { border: 1px solid #b9c7bf; border-radius: 1rem; padding: .1rem .7rem; text-decoration: none }
"""


def front_page(site):
    parts = ["<h1>Walks</h1>"]
    for region in REGIONS:
        walks = sorted((walk for walk in site.walks if walk.region == region), key=lambda walk: walk.title.lower())
        if walks:
            lines = "".join(f"<li>{pages.link(walk)}, {kilometres(walk.km)}, {walk.grade}</li>" for walk in walks)
            parts.append(f"<h2>{escape(region)}</h2><ul>{lines}</ul>")
    return page("Walks", "\n".join(parts))


def list_page(title, links):
    return page(title, f"<h1>{title}</h1><ul>" + "".join(f"<li>{link}</li>" for link in links) + "</ul>", up="../")


def sitemap(site):
    lines = [f"<url><loc>https://{SITE}/{pages.address(walk)}</loc><lastmod>{stamp(walk.changed)}</lastmod></url>"
             for walk in site.walks]
    lines += [f"<url><loc>https://{SITE}/guides/{guide.name}.html</loc></url>" for guide in site.guides]
    return "\n".join(['<?xml version="1.0" encoding="utf-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
                      *lines, "</urlset>"]) + "\n"


def files(site):
    """Everything that belongs on the server but the pictures: a dict of path and text."""
    out = {"index.html": front_page(site), "style.css": STYLE, "feed.xml": feed.feed(site.walks), "sitemap.xml": sitemap(site),
           "redirects.txt": oldlinks.redirects(site.walks)}
    for walk in site.walks:
        out[pages.address(walk)] = pages.walk_page(site, walk)
    for tag in site.tags():
        out[tags.address(tag)] = tags.tag_page(tag, tags.with_tag(site.walks, tag), pages.link)
    out["tags/index.html"] = list_page("Tags", [tags.link(tag, up="../") for tag in site.tags()])
    for guide in site.guides:
        body = f"<h1>{escape(guide.title)}</h1>\n{markup.to_html(guide.body, site)}"
        out[f"guides/{guide.name}.html"] = page(guide.title, body, up="../")
    out["guides/index.html"] = list_page("Guides", [f'<a href="{guide.name}.html">{escape(guide.title)}</a>' for guide in site.guides])
    return out


def write(site, folder):
    """Write the site. A file that is the same already isn't touched, so that the copy to the server stays short."""
    changed = 0
    for name, text in files(site).items():
        path = Path(folder) / name
        if path.is_file() and path.read_bytes() == text.encode("utf-8"):
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        changed += 1
    return changed
