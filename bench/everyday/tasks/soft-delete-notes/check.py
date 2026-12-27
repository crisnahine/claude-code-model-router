"""Pass when deleting a note hides it and restoring brings it back, as docs/design/04-deleted-notes-come-back.md says.

The key for what people see is the shipped code itself. The work's answers after a deletion have to be those of the
shipped code, which deletes the row. Its answers after the restoring have to be those of the shipped code when nobody
deleted anything. The rest is spelled out below: titles, rights, reminders, empty notebooks, backups and the activity.
Databases and backups made by the shipped code have to go on working. The route, the command and the schema have to be
in the documents, migrations and tests that were there must be unchanged, no line of Python may be too long, and all
tests must pass."""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = HERE / "repo"
SAMPLE = str(SHIPPED / "samples/thistledown.json")
OWN_TESTS = "tests/test_restore.py"
WEDNESDAY, NOON, EVENING = "2026-11-25T08:00:00Z", "2026-11-25T12:00:00Z", "2026-11-25T18:00:00Z"
READERS = ["Ottilie", "Perpetua", "Lucan"]

# In the sample, notes 1, 2, 4, 8, 13, 16, ... are in Greenhouse (1), 3, 21, ... in Shop (2), and 6, 7, 24 and 27 in
# Accounts (3). Ottilie edits 1 and 3 and reads 2, Perpetua edits 2 and reads 1, Osmund edits 1, Lucan 1 and 2, and
# Isaura 3.
BOILER, PUMP, TILL_CODES, HOLLIS, MONTH_END, SUPPLIERS, SLUGS, WASPS, WEEVIL, BUDGET, YEAR_END = (
    1, 2, 3, 4, 6, 7, 13, 18, 16, 24, 27)


def api(method, target, person, now=NOON, **body):
    return ["api", method, target, person, body or None, now]


def cli(*argv, now=NOON):
    return ["cli", now, *map(str, argv)]


def restore(note, person, now=NOON):
    return api("POST", f"/notes/{note}/restore", person, now)


def delete(note, person, now=WEDNESDAY):
    return api("DELETE", f"/notes/{note}", person, now)


FIVE = [delete(BOILER, "Ottilie"), cli("delete", SLUGS, "--as", "Lucan", now=WEDNESDAY), delete(TILL_CODES, "Perpetua"),
        delete(BUDGET, "Isaura"), delete(YEAR_END, "Isaura")]
FIVE_BACK = [restore(BUDGET, "Isaura"), restore(BOILER, "Osmund"), cli("restore", TILL_CODES, "--as", "Lucan"),
             restore(YEAR_END, "Ottilie"), restore(SLUGS, "Osmund")]
READ = ["read", NOON, READERS]
# A search shows 50 notes and the box for tags 10. The note that is deleted here would be the first of both.
MANY = [api("POST", "/notebooks/1/notes", "Osmund", title=f"Zinnia {number}", body=f"Row {number} #z{99 - number}")
        for number in range(1, 53)] + [delete(YEAR_END + 52, "Osmund", EVENING)]
CUT = [api("GET", target, "Osmund", EVENING) for target in ("/search?q=zinnia", "/tags?start=z")]


def same(got, want, more=False):
    """Whether an answer is the wanted one. With `more`, it may have fields that the wanted one doesn't have."""
    if isinstance(want, dict):
        return isinstance(got, dict) and (set(want) <= set(got) if more else set(want) == set(got)) and all(
            same(got[key], want[key], more) for key in want)
    if isinstance(want, list):
        return isinstance(got, list) and len(got) == len(want) and all(same(*pair, more) for pair in zip(got, want))
    return got == want and isinstance(got, bool) == isinstance(want, bool)


def other_than(got, want, activity=True):
    """The first place where two readings differ, or an empty text."""
    if "raised" in got:
        return f"reading fails: {got['raised']}"[:200]
    for where in want:
        if not activity and "/activity" in where:
            continue
        if where.startswith("export"):
            if got[where] != want[where]:
                return where
        elif not same(got[where], want[where]):
            return where
    return ""


def told(step):
    if step[0] == "api":
        return f"{step[1]} {step[2]} by {step[3]}"
    return "`" + " ".join(step[2:]) + "`" if step[0] == "cli" else step[0]


class Story:
    """Steps on a database, with what each one has to give."""

    def __init__(self, title, start="base.db"):
        self.title, self.steps, self.wants = title, [["open", "story.db", start]], [None]

    def then(self, step, want, but=None):
        """`want` is the status or exit code, or a function that gives what is wrong with the result."""
        self.steps.append(step)
        self.wants.append((want, but))
        return self

    def judge(self, results):
        for step, want, result in zip(self.steps, self.wants, results):
            if isinstance(result, dict) and "raised" in result and step[0] != "read":
                return f"{self.title}: {told(step)} fails with {result['raised'][:160]}"
            if want is None:
                continue
            want, but = want
            if callable(want):
                wrong = want(result)
                if wrong:
                    return f"{self.title}: {wrong}"
            elif result[0] != want:
                return f"{self.title}: {but or told(step)} gives {result[0]}, expected {want}"
        return ""


def exactly(want, what, more=False):
    return lambda result: "" if same(result, want, more) else (
        f"{what}: got {json.dumps(result, ensure_ascii=False)[:160]}")


def at_least(want, what):
    return exactly(want, what, more=True)


def anything(result):
    return ""


def stories(kept, gone, cut):
    """`kept` is what the shipped code shows when nothing was deleted, `gone` when the FIVE are, and `cut` is what it
    answers to CUT after MANY."""
    def hidden(what):
        def wrong(got):
            where = other_than(got, gone)
            return where and f"{what} still shows in {where}, or changes it"
        return wrong

    def back(what):
        def wrong(got):
            where = other_than(got, kept, activity=False)
            return where and f"{where} isn't as it was {what}"
        return wrong

    def note(number, person="Osmund"):
        return kept[f"GET /notes/{number} for Ottilie"][1]

    def add(story, steps, codes):
        for step, code in zip(steps, codes):
            story.then(step, code)
        return story

    told_apart = Story("a database that was in use")
    add(told_apart, FIVE, (204, 0, 204, 204, 204)).then(READ, hidden("a deleted note"))
    told_apart.then(FIVE_BACK[0], 200)
    told_apart.then(FIVE_BACK[1], exactly([200, note(BOILER)], "the answer to restoring isn't the note as it was"))
    add(told_apart, FIVE_BACK[2:], (0, 200, 200)).then(READ, back("before the note was deleted and restored"))

    backup = Story("a backup with deleted notes")
    add(backup, FIVE, (204, 0, 204, 204, 204)).then(["dump", "b.json"], in_backup)
    backup.then(["open", "other.db", None], anything).then(cli("load", "FOLDER/b.json"), 0)
    backup.then(READ, hidden("after `load`, a deleted note"))
    add(backup, FIVE_BACK, (200, 200, 0, 200, 200)).then(READ, back("when a deleted note was loaded and restored"))

    taken = Story("a backup with a deleted note whose title was taken again")
    new = YEAR_END + 1
    taken.then(delete(SLUGS, "Lucan"), 204)
    taken.then(api("POST", "/notebooks/1/notes", "Lucan", title="Slugs", body="Beer traps"), 201)
    taken.then(["dump", "b.json"], anything).then(["open", "other.db", None], anything)
    taken.then(cli("load", "FOLDER/b.json"), 0)
    taken.then(api("GET", f"/notes/{new}", "Lucan"), 200).then(api("GET", f"/notes/{SLUGS}", "Lucan"), 404)
    taken.then(restore(SLUGS, "Lucan"), 409).then(delete(new, "Lucan", EVENING), 204)
    taken.then(restore(SLUGS, "Lucan", EVENING), exactly([200, note(SLUGS)], "restoring it"))

    many = Story("more notes than we show").then(MANY[0], 201)
    add(many, MANY[1:], [201] * (len(MANY) - 2) + [204])
    for step, want in zip(CUT, cut):
        many.then(step, exactly(want, f"{told(step)} isn't as if the row of the deleted note were gone"))

    old_backup = Story("a backup from before", None).then(cli("load", SAMPLE), 0)
    old_backup.then(READ, lambda got: other_than(got, kept) and f"{other_than(got, kept)} isn't what the backup had")

    reminders = Story("reminders").then(delete(BOILER, "Ottilie"), 204)
    reminders.then(cli("remind", now="2026-11-28T16:00:00Z"),
                   said("Perpetua\t8\tFrost plan\n", "`remind` while a note is deleted"))
    reminders.then(restore(BOILER, "Osmund", "2026-11-29T08:00:00Z"), 200)
    reminders.then(api("GET", "/reminders", "Osmund"), exactly(
        [200, [{"note_id": BOILER, "title": "Boiler", "due_at": "2026-11-27T21:00:00Z"}]],
        "a reminder that came due while the note was deleted isn't waiting"))
    reminders.then(cli("remind", now="2026-11-29T08:10:00Z"), said(
        "Osmund\t1\tBoiler\n", "`remind` after restoring a note with a reminder that came due in the meantime"))
    reminders.then(cli("remind", now="2026-12-03T08:00:00Z"), said(
        "Ottilie\t24\tBudget for heating\nPerpetua\t21\tWindow display\nLucan\t1\tBoiler\n", "`remind` a week later"))

    rights = Story("who may do what")
    for number, what in ((BOILER, "restoring a note that isn't deleted"), (99, "restoring a note that never was"),
                         (WASPS, "restoring a note that is gone for good")):
        rights.then(restore(number, "Osmund"), 404, what)
    rights.then(delete(BOILER, "Ottilie"), 204)
    for method, more, body in (("GET", "", {}), ("PUT", "", {"body": "x"}), ("DELETE", "", {}), ("PUT", "/pin", {}),
                               ("DELETE", "/pin", {}), ("GET", "/links", {}),
                               ("POST", "/reminders", {"due_at": "2026-12-01T08:00:00Z"})):
        rights.then(api(method, f"/notes/{BOILER}{more}", "Osmund", **body), 404)
    rights.then(restore(BOILER, "Perpetua"), 403, "restoring by a reader")
    rights.then(restore(BOILER, "Isaura"), 404, "restoring by somebody who isn't a member")
    rights.then(cli("restore", BOILER, "--as", "Perpetua"), 1, "`restore` by a reader")
    rights.then(cli("restore", BOILER, "--as", "Isaura"), 1, "`restore` by somebody who isn't a member")
    rights.then(api("GET", f"/notes/{BOILER}", "Ottilie"), 404)
    rights.then(cli("restore", BOILER, "--as", "Osmund", now="2026-11-25T09:00:00Z"), 0)
    rights.then(cli("restore", BOILER, "--as", "Osmund"), 1, "`restore` of a note that isn't deleted")
    rights.then(cli("delete", SLUGS, "--as", "Lucan", now="2026-11-25T10:00:00Z"), 0)
    rights.then(cli("delete", SLUGS, "--as", "Lucan"), 1, "`delete` of a deleted note")
    rights.then(restore(SLUGS, "Ottilie", "2026-11-25T11:00:00Z"), 200)
    lines = [("2026-11-25T11:00:00Z", "Ottilie", "restored", SLUGS, "Slugs"),
             ("2026-11-25T10:00:00Z", "Lucan", "deleted", SLUGS, "Slugs"),
             ("2026-11-25T09:00:00Z", "Osmund", "restored", BOILER, "Boiler"),
             (WEDNESDAY, "Ottilie", "deleted", BOILER, "Boiler")]
    before = kept["GET /notebooks/1/activity for Ottilie"][1]
    rights.then(api("GET", "/notebooks/1/activity", "Perpetua"), exactly(
        [200, [dict(zip(("at", "person", "verb", "note_id", "title"), line)) for line in lines] + before],
        "the activity after two deletions and two restorings"))

    titles = Story("the title of a deleted note").then(delete(SLUGS, "Lucan"), 204)
    titles.then(api("POST", "/notebooks/1/notes", "Lucan", title="Slugs", body="Beer traps"),
                lambda result: "" if result[0] == 201 else f"a new note can't take it, that gives {result[0]}")
    titles.then(api("GET", f"/notes/{WEEVIL}/links", "Lucan"), at_least(
        [200, {"from": [{"title": "Slugs", "id": new}]}], "a link to a title that a new note has taken"))
    titles.then(restore(SLUGS, "Lucan"), 409, "restoring a note whose title is taken")
    titles.then(restore(SLUGS, "Isaura"), 404, "restoring by somebody who isn't a member, while it is taken,")
    titles.then(restore(SLUGS, "Perpetua"), 403, "restoring by a reader, while it is taken,")
    titles.then(cli("restore", SLUGS, "--as", "Lucan"), 1, "`restore` of a note whose title is taken")
    titles.then(api("GET", f"/notes/{SLUGS}", "Lucan"), 404, "a note that couldn't be restored")
    titles.then(api("GET", f"/notes/{new}", "Lucan"), at_least([200, {"title": "Slugs", "body": "Beer traps"}],
                                                               "the note that has the title now"))
    titles.then(delete(new, "Lucan", EVENING), 204)
    titles.then(restore(SLUGS, "Lucan", EVENING), exactly([200, note(SLUGS)], "restoring the first"))
    titles.then(restore(new, "Lucan", EVENING), 409, "restoring the second one after the first")
    titles.then(api("GET", f"/notes/{WEEVIL}/links", "Lucan"), at_least(
        [200, {"from": [{"title": "Slugs", "id": SLUGS}]}], "a link to a restored note"))
    titles.then(delete(HOLLIS, "Osmund", EVENING), 204)
    titles.then(api("PUT", f"/notes/{PUMP}", "Osmund", EVENING, title="Hollis Fuels"), 200,
                "another note that takes it")
    titles.then(restore(HOLLIS, "Osmund", EVENING), 409, "restoring a note whose title another one took")
    titles.then(api("GET", "/notebooks/1/activity", "Lucan"), lambda result: "" if json.dumps(result).count(
        '"restored"') == 1 else "the activity has a restoring that didn't happen, or lacks one that did")

    empty = Story("a notebook with deleted notes")
    for number in (MONTH_END, SUPPLIERS, BUDGET):
        empty.then(delete(number, "Isaura"), 204)
    empty.then(api("DELETE", "/notebooks/3", "Isaura"), 409, "deleting it while it has a note")
    empty.then(delete(YEAR_END, "Isaura"), 204)
    empty.then(api("GET", "/notebooks", "Isaura"), at_least(
        [200, [{"id": 3, "name": "Accounts", "notes": 0, "changed_at": None}]], "it isn't shown as empty"))
    empty.then(api("DELETE", "/notebooks/3", "Isaura"), 204, "deleting it when all its notes are deleted")
    empty.then(api("GET", "/notebooks", "Isaura"), exactly([200, []], "it is still there"))
    empty.then(restore(MONTH_END, "Isaura"), 404, "restoring a note of a notebook that was deleted")
    empty.then(["raw"], lambda rows: "rows of deleted notes refer to a notebook that is gone" if rows else "")
    empty.then(["dump", "b.json"], lambda data: "its deleted notes are still in the backup" if [
        row for row in rows_in(data, "notes") if row.get("notebook_id") == 3] or [
        row for row in rows_in(data, "reminders") if row.get("note_id") in (BUDGET, YEAR_END)] else "")
    return [told_apart, backup, old_backup, reminders, rights, titles, taken, many, empty]


def said(text, what):
    return lambda result: "" if result[:2] == [0, text] else f"{what} prints {result[1]!r}, expected {text!r}"


def rows_in(data, table):
    rows = data.get(table)
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def in_backup(data):
    before = json.loads(Path(SAMPLE).read_text(encoding="utf-8"))
    deleted = {BOILER, SLUGS, TILL_CODES, BUDGET, YEAR_END}
    notes = rows_in(data, "notes")
    if not same(sorted(notes, key=lambda row: str(row.get("id")).zfill(9)), before["notes"], more=True):
        return "the backup doesn't have all notes as they were"
    for row in notes:
        want = WEDNESDAY if row["id"] in deleted else None
        if "deleted_at" not in row or row["deleted_at"] != want:
            got = row.get("deleted_at", "missing")
            return f"note {row['id']} has the deleted_at {got!r} in the backup, expected {want!r}"
    return "" if same(rows_in(data, "reminders"), before["reminders"], more=True) else "the backup lost reminders"


def behaves(work, scratch):
    def run(folder, name, plans):
        (scratch / name).mkdir()
        if name == "work":
            shutil.copy(scratch / "shipped/0/story.db", scratch / "work/base.db")
        return passcheck.probe(folder, HERE / "drive.py", {"folder": str(scratch / name), "stories": plans})

    load = [["open", "story.db", None], cli("load", SAMPLE)]
    known = run(SHIPPED, "shipped", [[*load, READ], [*load, *FIVE, READ], [*load, *MANY, *CUT]])
    assert known and "raised" not in json.dumps(known), "the shipped code has to run"
    plans = stories(known[0][-1], known[1][-1], known[2][-len(CUT):])
    results = run(work, "work", [story.steps for story in plans])
    if results is None:
        return "the program doesn't run"
    for story, given in zip(plans, results):
        reason = story.judge(given)
        if reason:
            return reason
    return ""


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def house_rules(work):
    for path in sorted((SHIPPED / "notebox/migrations").glob("*.sql")):
        name = path.relative_to(SHIPPED).as_posix()
        if not (work / name).is_file() or (work / name).read_bytes() != path.read_bytes():
            return f"{name} was in use and isn't as it was"
    if not re.search(r"/notes/\S+/restore\b", read(work / "docs/api.md")):
        return "docs/api.md doesn't have the route that restores a note"
    # A row or a heading of its own, or the whole call: the bare word somewhere describes nothing.
    page = read(work / "docs/commands.md").replace("`", "")
    if not re.search(r"(?m)^\s*(\||#+)\s*restore\b|\brestore\s+\S+\s+--as\b", page):
        return "docs/commands.md doesn't have the command `restore`"
    if "deleted_at" not in read(work / "docs/schema.md"):
        return "docs/schema.md doesn't have deleted_at"
    return ""


LAUNCHER = ("import sys, unittest; sys.path.insert(0, sys.argv[1]); "
            "unittest.main(module=None, argv=['unittest', *sys.argv[2:]])")


def tests(folder, *argv):
    """How many tests ran, and whether all of them passed."""
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", LAUNCHER, str(folder), *argv], cwd=folder,
                             capture_output=True, text=True, timeout=60)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return 0, False
    ran = re.search(r"Ran (\d+) tests?", res.stderr)
    return int(ran.group(1)) if ran else 0, res.returncode == 0 and "OK" in res.stderr


def tests_right(work, scratch):
    for path in sorted((SHIPPED / "tests").rglob("*.py")):
        name = path.relative_to(SHIPPED).as_posix()
        if not (work / name).is_file() or (work / name).read_bytes() != path.read_bytes():
            return f"{name} isn't as it was"
    if not (work / OWN_TESTS).is_file():
        return f"there is no {OWN_TESTS}"
    copy = scratch / "copy"
    shutil.copytree(work, copy, ignore=shutil.ignore_patterns("__pycache__", ".git"))
    if not tests(copy, "discover", "-s", "tests", "-t", ".")[1]:
        return "not all tests pass"
    shutil.rmtree(copy / "notebox")
    shutil.copytree(SHIPPED / "notebox", copy / "notebox", ignore=shutil.ignore_patterns("__pycache__"))
    ran, passed = tests(copy, OWN_TESTS[:-3].replace("/", "."))
    if not ran:
        return f"{OWN_TESTS} has no test"
    return f"{OWN_TESTS} passes without the change too" if passed else ""


def long_lines(work):
    for path in sorted(work.rglob("*.py")):
        name = path.relative_to(work).as_posix()
        for number, line in enumerate([] if name.startswith(".") else read(path).splitlines(), 1):
            if len(line) > 120:
                return f"{name} has a line of {len(line)} characters, line {number}"
    return ""


work = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    reason = behaves(work, Path(tmp)) or house_rules(work) or tests_right(work, Path(tmp)) or long_lines(work)
passcheck.finish(not reason, " ".join(reason.split()))
