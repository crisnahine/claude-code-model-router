from stacks.errors import StacksError


def check(conn, code):
    """The code of a branch, as the database writes it."""
    row = conn.execute("SELECT code FROM branches WHERE code = ?", (code.upper(),)).fetchone()
    if row is None:
        known = ", ".join(r["code"] for r in conn.execute("SELECT code FROM branches ORDER BY code"))
        raise StacksError(f"no branch {code} (there are {known})")
    return row["code"]


def name(conn, code):
    return conn.execute("SELECT name FROM branches WHERE code = ?", (code,)).fetchone()["name"]
