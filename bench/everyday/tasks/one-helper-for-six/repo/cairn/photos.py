"""Names of photos and how they stand on a page (docs/data.md)."""
import re
import unicodedata

from cairn.layout import escape

NAME_LENGTH = 40
SPELLED = str.maketrans({"ß": "ss", "æ": "ae", "œ": "oe", "ø": "o", "ð": "d", "þ": "th", "ł": "l", "&": " and ",
                         "'": None, "\N{RIGHT SINGLE QUOTATION MARK}": None})


def clean_name(caption):
    """What a caption gives for the name of a file."""
    plain = unicodedata.normalize("NFKD", caption).lower().translate(SPELLED)
    plain = "".join(filter(lambda char: not unicodedata.combining(char), plain))
    name = "-".join(re.findall("[a-z0-9]+", plain))
    return name[:NAME_LENGTH].rstrip("-")


def file_name(photo):
    """14-the-ford-after-rain-2.jpg"""
    return f"{photo.walk}-{clean_name(photo.caption) or 'photo'}-{photo.number}.jpg"


def figure(photo, up=""):
    name = file_name(photo)
    return (f'<figure><a href="{up}photos/{name}"><img src="{up}photos/small/{name}" alt="{escape(photo.caption)}"></a>'
            f"<figcaption>{escape(photo.caption)} (Photo: {escape(photo.by)}, {photo.taken.year})</figcaption></figure>")
