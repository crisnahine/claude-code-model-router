"""People, and what each may do in a notebook: a reader reads, an editor writes too."""
from notebox.errors import Conflict, Forbidden, Invalid, NotFound

ROLES = ("reader", "editor")


def add(db, name):
    name = " ".join(name.split())
    if not name:
        raise Invalid("a person needs a name")
    if db.execute("SELECT 1 FROM people WHERE name = ?", (name,)).fetchone():
        raise Conflict(f"there is a {name} already")
    return db.execute("INSERT INTO people (name) VALUES (?)", (name,)).lastrowid


def find(db, name):
    """The id of a person."""
    row = db.execute("SELECT id FROM people WHERE name = ?", (name,)).fetchone()
    if row is None:
        raise NotFound(f"there is no person {name!r}")
    return row["id"]


def set_role(db, notebook_id, name, role):
    if role not in ROLES:
        raise Invalid(f"a role is {' or '.join(ROLES)}, not {role!r}")
    db.execute("INSERT INTO members (notebook_id, person_id, role) VALUES (?, ?, ?) "
               "ON CONFLICT (notebook_id, person_id) DO UPDATE SET role = excluded.role",
               (notebook_id, find(db, name), role))


def require(db, notebook_id, name, role="reader"):
    """Raises unless the person has this role in the notebook. Who isn't a member doesn't learn that it exists."""
    row = db.execute("SELECT role FROM members JOIN people ON people.id = person_id WHERE notebook_id = ? AND name = ?",
                     (notebook_id, name)).fetchone()
    if row is None:
        raise NotFound(f"there is no notebook {notebook_id}")
    if role == "editor" and row["role"] != "editor":
        raise Forbidden(f"{name} may only read this notebook")
