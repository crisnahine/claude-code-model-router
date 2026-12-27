"""Names of photos and how they stand on a page (docs/data.md)."""
from cairn.layout import escape
from cairn.shared.slugs import slug

NAME_LENGTH = 40


def file_name(photo):
    """14-the-ford-after-rain-2.jpg"""
    return f"{photo.walk}-{slug(photo.caption, NAME_LENGTH) or 'photo'}-{photo.number}.jpg"


def figure(photo, up=""):
    name = file_name(photo)
    return (f'<figure><a href="{up}photos/{name}"><img src="{up}photos/small/{name}" alt="{escape(photo.caption)}"></a>'
            f"<figcaption>{escape(photo.caption)} (Photo: {escape(photo.by)}, {photo.taken.year})</figcaption></figure>")
