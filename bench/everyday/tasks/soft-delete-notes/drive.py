"""Puts the notebox in the folder given through one or more stories and prints a JSON list with the results of each. The
payload is {"folder": where databases go, "stories": [[step, ...], ...]}, and a step is one of

["open", name, from]          a database of this name, a copy of the file `from` if there is one
["api", method, target, person, body, now]    gives [status, answer]
["cli", now, argument, ...]   gives [exit code, stdout, stderr]
["dump", name]                a backup in the file `name`, gives what is in it
["read", now, people]         gives all that these people and the command line can read then, by where it was read
["raw"]                       gives what SQLite says about broken references

A step that raises gives {"raised": text}."""
import contextlib
import io
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
payload = json.load(sys.stdin)
real = sys.stdout
folder = payload["folder"]
sys.path.append(sys.argv[1])
from notebox import api, db  # noqa: E402
from notebox.cli import main  # noqa: E402

NOTES = range(1, 31)
BOOKS = range(1, 4)
TAGS = ("heating", "oil", "winter", "pests", "till", "accounts", "supplier", "christmas")
QUERIES = ("oil", "fridge", "code*", "hollis", "nematodes+fridge", "litres", "thursday*", "boil*")
STARTS = ("he", "o", "p", "t", "a", "w")


class Story:
    def __init__(self, number):
        self.folder = os.path.join(folder, str(number))
        os.makedirs(self.folder)
        self.db = None

    def open(self, name, start=None):
        if self.db is not None:
            self.db.close()
        self.path = os.path.join(self.folder, name)
        if start:
            shutil.copy(os.path.join(folder, start), self.path)
        self.db = db.connect(self.path)

    def api(self, method, target, person, body, now):
        status, data = api.handle(self.db, method, target, person, body, now)
        return [status, data]

    def cli(self, now, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main(["--db", self.path, "--now", now, *(arg.replace("FOLDER", self.folder) for arg in argv)])
            except SystemExit as stop:
                code = stop.code if isinstance(stop.code, int) else 0 if stop.code is None else 1
        return [code, out.getvalue(), err.getvalue()]

    def dump(self, name):
        code, _, err = self.cli("2026-12-24T02:15:00Z", "backup", f"FOLDER/{name}")
        if code:
            return {"raised": err}
        with open(os.path.join(self.folder, name), encoding="utf-8") as fh:
            return json.load(fh)

    def raw(self):
        return [list(row)[:3] for row in self.db.execute("PRAGMA foreign_key_check")]

    def read(self, now, persons):
        targets = ["/notebooks", "/reminders"]
        for book in BOOKS:
            targets += [f"/notebooks/{book}/{more}" for more in ("notes", "tags", "broken-links", "activity")]
            targets += [f"/notebooks/{book}/notes?tag={tag}" for tag in TAGS]
        for note in NOTES:
            targets += [f"/notes/{note}", f"/notes/{note}/links"]
        targets += [f"/search?q={query}" for query in QUERIES] + [f"/tags?start={start}" for start in STARTS]
        seen = {}
        for person in persons:
            for target in targets:
                status, data = self.api("GET", target, person, None, now)
                seen[f"GET {target} for {person}"] = [status, data if status < 400 else None]
        for name in ("Greenhouse", "Shop", "Accounts"):
            seen[f"digest {name}"] = self.cli(now, "digest", name)[:2]
            target = os.path.join(self.folder, f"export-{name}")
            shutil.rmtree(target, ignore_errors=True)
            files = {}
            code = self.cli(now, "export", name, target)[0]
            for file in sorted(os.listdir(target)) if os.path.isdir(target) else ():
                with open(os.path.join(target, file), encoding="utf-8") as fh:
                    files[file] = fh.read()
            seen[f"export {name}"] = [code, files]
        return seen


results = []
for number, steps in enumerate(payload["stories"]):
    story, given = Story(number), []
    for name, *arguments in steps:
        try:
            given.append(getattr(story, name)(*arguments))
        except Exception as error:
            given.append({"raised": f"{type(error).__name__}: {error}"})
    results.append(given)
print(json.dumps(results), file=real)
