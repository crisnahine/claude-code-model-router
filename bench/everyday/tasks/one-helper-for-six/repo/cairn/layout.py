"""What all pages have in common."""
import html

SITE = "fellmarkwalks.example"
MENU = (("index.html", "Walks"), ("guides/index.html", "Guides"), ("tags/index.html", "Tags"))


def escape(text):
    return html.escape(str(text), quote=True)


def paragraphs(text):
    """Text with an empty line between the paragraphs, as HTML."""
    return "\n".join(f"<p>{escape(' '.join(part.split()))}</p>" for part in text.split("\n\n") if part.strip())


def page(title, body, up=""):
    """A whole page. `up` leads from its folder to the top of the site."""
    menu = " ".join(f'<a href="{up}{address}">{name}</a>' for address, name in MENU)
    return "\n".join([
        "<!doctype html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">', f"<title>{escape(title)} | Fellmark Walks</title>",
        f'<link rel="stylesheet" href="{up}style.css">', f'<link rel="alternate" type="application/atom+xml" href="{up}feed.xml">',
        "</head>", "<body>", f"<nav>{menu}</nav>", f"<main>{body}</main>",
        "<footer>Fellmark Walks. Tell us when a gate has moved: post@fellmarkwalks.example</footer>", "</body>", "</html>"]) + "\n"
