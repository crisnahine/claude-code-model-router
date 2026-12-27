"""Walks, photos and sites for the tests."""
import datetime

from cairn.load import Guide, Photo, Site, Walk


def day(text):
    return datetime.date.fromisoformat(text)


def walk(number=1, title="Hollin Bank Round", **changes):
    """A walk with nothing wrong in it, with some fields changed."""
    fields = dict(number=number, title=title, region="Skarrowdale", km=7.2, ascent=210, grade="easy", place="Hollin Bank car park",
                  lat=54.412, lon=-2.318, tags=["River"], published=day("2021-04-20"), changed=day("2026-04-11"),
                  text="Up through the wood.\n\nBack beside the river.")
    fields.update(changes)
    return Walk(**fields)


def photo(number=1, caption="The ford after rain", **changes):
    return Photo(**dict(dict(walk=1, number=number, caption=caption, by="Hanne Tveit", taken=day("2026-05-16")), **changes))


def site(*walks, guides=(), stray=()):
    return Site(list(walks), list(guides), list(stray))


def guide(body, name="crossing-water", title="Crossing water"):
    return Guide(name, title, body)
