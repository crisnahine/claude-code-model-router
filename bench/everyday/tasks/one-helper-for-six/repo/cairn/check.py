"""Looks for mistakes in data/ before they are on the site (docs/publishing.md)."""
from collections import Counter

from cairn import markup, pages, photos, tags
from cairn.load import GRADES, REGIONS


def of_walk(walk):
    found = []
    if walk.region not in REGIONS:
        found.append(f"unknown region {walk.region!r}")
    if walk.grade not in GRADES:
        found.append(f"unknown grade {walk.grade!r}")
    if walk.changed < walk.published:
        found.append("changed before it was published")
    if not (54 <= walk.lat <= 72 and -8 <= walk.lon <= 25):
        found.append("starts in the sea or on another continent")
    for tag in walk.tags:
        try:
            tags.address(tag)
        except ValueError as error:
            found.append(str(error))
    numbers = [photo.number for photo in walk.photos]
    if numbers != list(range(1, len(numbers) + 1)):
        found.append(f"photos are numbered {numbers}")
    found += [f"no caption for {photos.file_name(photo)}" for photo in walk.photos if not photo.caption.strip()]
    return [f"walk {walk.number}: {problem}" for problem in found]


def problems(site):
    """All mistakes, one line each."""
    out = [line for walk in site.walks for line in of_walk(walk)]
    for what, names in (("number", [walk.number for walk in site.walks]), ("address", [pages.address(walk) for walk in site.walks])):
        out += [f"two walks have the {what} {name}" for name, count in Counter(names).items() if count > 1]
    out += [f"photo of walk {photo.walk}, which doesn't exist: {photo.caption}" for photo in site.stray_photos]
    for guide in site.guides:
        out += [f"guide {guide.name}: there is no walk {number}" for number in markup.walks_named(guide.body) if not site.walk(number)]
    return out
