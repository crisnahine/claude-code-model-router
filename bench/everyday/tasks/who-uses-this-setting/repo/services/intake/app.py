"""Takes the photos that customers upload in the web shop."""
import sys
from email import message_from_bytes
from email.policy import HTTP

from common import settings as config
from common import web
from common.queue import Queue
from common.store import Store
from services.intake import checks

api = web.Api()
settings = config.load()


@api.on("POST", r"/photos")
def upload(environ):
    customer = web.customer_of(environ)
    fields, name, content = _form(environ)
    kind = checks.inspect(content, settings)
    photo = Store(settings).add(customer, name, kind, content, source="web")
    Queue(settings, "proofs").put(photo=photo, album=fields.get("album", ""))
    return 201, {"photo": photo, "kind": kind}


@api.on("GET", r"/photos")
def mine(environ):
    store = Store(settings)
    photos = [{"photo": photo, **store.about(photo)} for photo in store.photos(web.customer_of(environ))]
    return 200, {"photos": sorted(photos, key=lambda each: each["added_at"])}


@api.on("DELETE", r"/photos/(?P<name>[0-9a-f]{32})")
def forget(environ, name):
    store, photo = Store(settings), f"{web.customer_of(environ)}/{name}"
    if not store.path(photo).exists():
        raise web.Refused(404, "not_found", "There is no such photo.")
    if store.about(photo)["ordered"]:
        raise web.Refused(409, "ordered", "This photo is part of an order.")
    store.remove(photo)
    return 200, {"photo": photo}


def _form(environ) -> tuple:
    """The fields of the upload form, and the name and content of its file."""
    head = f"Content-Type: {environ.get('CONTENT_TYPE', '')}\r\n\r\n".encode("latin-1")
    form = message_from_bytes(head + web.body_of(environ), policy=HTTP)
    fields, name, content = {}, "", b""
    for part in form.iter_parts() if form.is_multipart() else ():
        if part.get_filename():
            name, content = part.get_filename(), part.get_payload(decode=True)
        else:
            fields[part.get_param("name", header="content-disposition")] = part.get_payload(decode=True).decode("utf-8")
    if not content:
        raise web.Refused(422, "no_file", "There was no photo in the form.")
    return fields, name, content


if __name__ == "__main__":
    web.serve(api, int(sys.argv[1]))
