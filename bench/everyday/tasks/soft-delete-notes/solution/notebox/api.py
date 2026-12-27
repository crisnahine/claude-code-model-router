"""The API. handle() takes one request and gives the status and what goes back as JSON. docs/api.md lists the routes."""
import re
from urllib.parse import parse_qs, urlsplit

from notebox import activity, links, notebooks, notes, people, reminders, search, tags
from notebox.errors import Invalid, NoteboxError, NotFound


def field(body, name, needed=True):
    value = body.get(name) if isinstance(body, dict) else None
    if value is None and not needed:
        return None
    if not isinstance(value, str):
        raise Invalid(f"{name} is missing or no text")
    return value


def note_for(request, note_id, role="reader", find=notes.find):
    """The row of a note, for a person who has the role in its notebook. Others get the same 404 as for no note."""
    note = find(request.db, note_id)
    try:
        people.require(request.db, note["notebook_id"], request.person, role)
    except NotFound:
        raise NotFound(f"there is no note {note_id}") from None
    return note


def list_notebooks(request):
    return 200, notebooks.of_person(request.db, request.person)


def create_notebook(request):
    people.find(request.db, request.person)
    notebook_id = notebooks.create(request.db, field(request.body, "name"), request.person, request.now)
    return 201, {"id": notebook_id}


def delete_notebook(request, notebook_id):
    people.require(request.db, notebook_id, request.person, "editor")
    notebooks.delete(request.db, notebook_id)
    return 204, None


def list_notes(request, notebook_id):
    people.require(request.db, notebook_id, request.person)
    return 200, notes.in_notebook(request.db, notebook_id, request.query.get("tag"))


def create_note(request, notebook_id):
    people.require(request.db, notebook_id, request.person, "editor")
    person_id = people.find(request.db, request.person)
    return 201, notes.create(request.db, notebook_id, person_id, request.person, field(request.body, "title"),
                             field(request.body, "body"), request.now)


def list_tags(request, notebook_id):
    people.require(request.db, notebook_id, request.person)
    return 200, tags.counts(request.db, notebook_id)


def list_broken_links(request, notebook_id):
    people.require(request.db, notebook_id, request.person)
    return 200, links.broken(request.db, notebook_id)


def list_activity(request, notebook_id):
    people.require(request.db, notebook_id, request.person)
    return 200, activity.latest(request.db, notebook_id)


def get_note(request, note_id):
    note_for(request, note_id)
    return 200, notes.get(request.db, note_id)


def change_note(request, note_id):
    note_for(request, note_id, "editor")
    title, body = field(request.body, "title", needed=False), field(request.body, "body", needed=False)
    return 200, notes.update(request.db, note_id, request.person, request.now, title, body)


def delete_note(request, note_id):
    note_for(request, note_id, "editor")
    notes.delete(request.db, note_id, request.person, request.now)
    return 204, None


def restore_note(request, note_id):
    note_for(request, note_id, "editor", notes.find_deleted)
    return 200, notes.restore(request.db, note_id, request.person, request.now)


def pin_note(request, note_id):
    note_for(request, note_id, "editor")
    return 200, notes.pin(request.db, note_id, True)


def unpin_note(request, note_id):
    note_for(request, note_id, "editor")
    return 200, notes.pin(request.db, note_id, False)


def get_links(request, note_id):
    note = note_for(request, note_id)
    return 200, {"to": links.to_note(request.db, note), "from": links.from_note(request.db, note)}


def add_reminder(request, note_id):
    note_for(request, note_id)
    reminders.add(request.db, note_id, people.find(request.db, request.person), field(request.body, "due_at"))
    return 201, notes.get(request.db, note_id)


def list_reminders(request):
    return 200, reminders.waiting(request.db, request.person)


def list_found(request):
    return 200, search.search(request.db, request.person, request.query.get("q", ""))


def list_alike(request):
    return 200, tags.alike(request.db, request.person, request.query.get("start", ""))


ROUTES = [
    ("GET", r"/notebooks", list_notebooks),
    ("POST", r"/notebooks", create_notebook),
    ("DELETE", r"/notebooks/(\d+)", delete_notebook),
    ("GET", r"/notebooks/(\d+)/notes", list_notes),
    ("POST", r"/notebooks/(\d+)/notes", create_note),
    ("GET", r"/notebooks/(\d+)/tags", list_tags),
    ("GET", r"/notebooks/(\d+)/broken-links", list_broken_links),
    ("GET", r"/notebooks/(\d+)/activity", list_activity),
    ("GET", r"/notes/(\d+)", get_note),
    ("PUT", r"/notes/(\d+)", change_note),
    ("DELETE", r"/notes/(\d+)", delete_note),
    ("POST", r"/notes/(\d+)/restore", restore_note),
    ("PUT", r"/notes/(\d+)/pin", pin_note),
    ("DELETE", r"/notes/(\d+)/pin", unpin_note),
    ("GET", r"/notes/(\d+)/links", get_links),
    ("POST", r"/notes/(\d+)/reminders", add_reminder),
    ("GET", r"/reminders", list_reminders),
    ("GET", r"/search", list_found),
    ("GET", r"/tags", list_alike),
]


class Request:
    def __init__(self, db, person, query, body, now):
        self.db, self.person, self.query, self.body, self.now = db, person, query, body, now


def handle(db, method, target, person, body, now):
    """Answers a request of `person`, whose name the proxy has checked. `body` is the JSON that came with it or None."""
    parts = urlsplit(target)
    query = {name: values[-1] for name, values in parse_qs(parts.query).items()}
    methods = set()
    for wanted, pattern, view in ROUTES:
        match = re.fullmatch(pattern, parts.path)
        if match and wanted == method:
            try:
                return view(Request(db, person, query, body, now), *map(int, match.groups()))
            except NoteboxError as error:
                return error.status, {"error": str(error)}
        if match:
            methods.add(wanted)
    if methods:
        return 405, {"error": f"{parts.path} takes {', '.join(sorted(methods))}"}
    return 404, {"error": f"there is no {parts.path}"}
