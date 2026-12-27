"""Plays one history on the work in sys.argv[1]: people edit two books that keep to docs/books.md, and syncs run in
between. Prints what the books hold after each sync. It knows no right answer."""
import datetime
import json
import sys

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])
UTC = datetime.timezone.utc
LISTS, TEXTS = ("phones", "emails", "tags"), ("name", "farm", "town", "notes")


class Book:
    """`side` is "desk" or "rounds". In a history a person goes by the farm, which nobody edits there."""

    def __init__(self, side, play):
        self.side, self.play = side, play
        self.count, self.expired, self.offset = 0, 0, 60
        self.entries, self.gone, self.open, self.writes = {}, {}, set(), 0

    # What a sync can ask.

    def changes(self, token=None):
        since = 0
        if token is not None:
            assert token.startswith(self.side + "/"), f"the {self.side} book gets the token {token!r}"
            since = int(token.split("/")[1])
            if since < self.expired:
                raise self.play.errors.TokenExpired("too old")
        entries = sorted((entry for entry in self.entries.values() if entry["rev"] > since), key=lambda entry: entry["rev"])
        return {"entries": [self._copy(entry) for entry in entries], "token": f"{self.side}/{self.count}",
                "deleted": [] if token is None else [entry_id for entry_id, rev in self.gone.items() if rev > since]}

    def get(self, entry_id):
        return self._copy(self.entries[entry_id]) if entry_id in self.entries else None

    def kept(self, fields):
        found = self._apart(fields)
        if self.side == "rounds":
            for field, most in (("notes", 160), ("phones", 3)):
                if field in found:
                    found[field] = found[field][:most]
        return found

    def create(self, fields, changed=None):
        self._writing()
        return self._create(fields, changed)

    def update(self, entry_id, rev, fields, changed=None):
        self._writing()
        self._check(entry_id, rev)
        return self._put(entry_id, fields, changed)

    def delete(self, entry_id, rev):
        self._writing()
        self._check(entry_id, rev)
        self._delete(entry_id)

    @staticmethod
    def _apart(fields):
        return {field: list(value) if isinstance(value, list) else value for field, value in fields.items()}

    def _copy(self, entry):
        return {"id": entry["id"], "rev": entry["rev"], "fields": self._apart(entry["fields"]), "changed": dict(entry["changed"])}

    def _writing(self):
        self.play.meanwhile()
        self.writes += 1

    def _check(self, entry_id, rev):
        if entry_id in self.open:
            raise self.play.errors.Locked(f"{entry_id} is open")
        if entry_id not in self.entries or self.entries[entry_id]["rev"] != rev:
            raise self.play.errors.Stale(f"{entry_id} isn't at {rev} any more")

    # What people do.

    def _create(self, fields, changed=None):
        entry_id = f"D{self.count + 1:05}" if self.side == "desk" else f"r{(self.count + 1) * 2654435761 % 2 ** 32:08x}"
        blank = {**dict.fromkeys(TEXTS, ""), **{field: [] for field in LISTS}}
        self.entries[entry_id] = {"id": entry_id, "rev": 0, "fields": blank, "changed": {}}
        return self._put(entry_id, {**blank, **fields}, changed)

    def _put(self, entry_id, fields, changed=None):
        entry = self.entries[entry_id]
        for field, value in self.kept(fields).items():
            assert field in entry["fields"] and isinstance(value, list if field in LISTS else str), f"{field} can't be {value!r}"
            entry["fields"][field] = value
            entry["changed"][field] = (changed or {}).get(field) or self.play.stamp(self)
        self.count += 1
        entry["rev"] = self.count
        return self.get(entry_id)

    def _delete(self, entry_id):
        del self.entries[entry_id]
        self.count += 1
        self.gone[entry_id] = self.count

    def of(self, farm):
        found = [entry_id for entry_id, entry in self.entries.items() if entry["fields"]["farm"] == farm]
        assert len(found) == 1, f"{farm} is there {len(found)} times"
        return found[0]


class Play:
    def __init__(self, sync, errors):
        self.sync, self.errors = sync, errors
        self.now = datetime.datetime(2026, 11, 2, 8, 0, tzinfo=UTC)
        self.books = {side: Book(side, self) for side in ("desk", "rounds")}
        self.state, self.waiting = None, []

    def stamp(self, book):
        if book.side == "desk":
            return self.now.strftime("%Y-%m-%dT%H:%M:%SZ")
        return self.now.astimezone(datetime.timezone(datetime.timedelta(minutes=book.offset))).isoformat(timespec="seconds")

    def meanwhile(self):
        """What people do while the sync writes."""
        steps, self.waiting = self.waiting, []
        for step in steps:
            self.do(step)

    def do(self, step):
        what, rest = step[0], step[1:]
        if what == "wait":
            self.now += datetime.timedelta(seconds=rest[0])
        elif what == "during":
            self.waiting.append(rest[0])
        elif what == "old state":  # both books and the state that the version in use has left
            pairs = [{"desk": self.books["desk"]._create(fields)["id"], "rounds": self.books["rounds"]._create(fields)["id"],
                      "fields": fields} for fields in rest[0]]
            self.state = {"version": 1, "tokens": {side: book.changes()["token"] for side, book in self.books.items()}, "pairs": pairs}
        elif what == "sync":
            return self.run()
        else:
            book = self.books[rest[0]]
            if what == "add":
                book._create(rest[1])
            elif what == "offset":
                book.offset = rest[1]
            elif what == "expire":
                book.expired = book.count + 1
                book.gone = {}
                book.count += 1
            elif what == "close":
                book.open.clear()
            else:
                entry_id = book.of(rest[1])
                if what == "remove":
                    book._delete(entry_id)
                elif what == "open":
                    book.open.add(entry_id)
                elif what == "edit":
                    book._put(entry_id, {field: self.edited(book.entries[entry_id]["fields"][field], value) for field, value in rest[2].items()})
        return None

    @staticmethod
    def edited(old, new):
        if not isinstance(new, dict):
            return new
        return [item for item in old if item not in new.get("remove", ())] + new.get("add", [])

    def run(self):
        books = self.books
        ids = {side: {entry["fields"]["farm"]: entry_id for entry_id, entry in book.entries.items()} for side, book in books.items()}
        for book in books.values():
            book.writes = 0
        state = self.sync(books["desk"], books["rounds"], self.state)[0]
        self.state = json.loads(json.dumps(state))
        self.meanwhile()
        return {"ids": ids, "writes": sum(book.writes for book in books.values()),
                "books": {side: [[entry["id"], book._apart(entry["fields"])] for entry in book.entries.values()] for side, book in books.items()}}


def main():
    from bookbridge.books import errors
    from bookbridge.sync import sync
    found = []
    for steps in json.load(sys.stdin):
        play, seen = Play(sync, errors), []
        try:
            for step in steps:
                answer = play.do(step)
                if answer:
                    seen.append(answer)
        except Exception as err:
            seen.append({"error": f"{type(err).__name__}: {err}"[:300]})
        found.append(seen)
    print()
    print(json.dumps(found))


main()
