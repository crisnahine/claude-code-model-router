"""Pass when the loan desk of the work does for the stops of the van what docs/mobile-library.md says, and for the branches
what it did before. The same commands go to the work and to model.py, which works out the documents without a database, and
all that they print has to be the same: first a story for each part of the documents, then some months of mixed work from
three seeds. One story goes on with a database that the shipped code made. The shipped tests have to pass, and docs/ has to be as
it was."""
import copy
import importlib.util
import shutil
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent


def beside(name, folder=HERE.parent):
    spec = importlib.util.spec_from_file_location(name, folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


passcheck, fixturegen, model = beside("passcheck"), beside("fixturegen"), beside("model", HERE)
BEGAN, LONGEST = time.monotonic(), 270  # seconds for the whole check, on a machine that may be busy
HEAD = "stop,name,first_visit,every_weeks,arrives,leaves"
STOPS = [("WIL", "Willowmere Green", "2027-01-12", 2, "10:00", "10:40"), ("FER", "Fernacre, chapel", "2027-01-12", 1, "11:15", "12:00"),
         ("OXT", "Oxthwaite", "2027-01-14", 3, "09:30", "10:15"), ("BRE", "Bredon Side \"Old School\"", "2027-01-14", 1, "13:05", "14:00"),
         ("LUN", "Lunt", "2027-01-15", 2, "15:00", "15:30"), ("MAR", "Marsh End", "2027-01-20", 4, "08:45", "09:20")]
READERS = [("R11", "Ivo Crannage"), ("R12", "Jonna Petterdale"), ("R13", "Sunniva Aske"), ("R14", "Corwin Thaxby"),
           ("R15", "Maud Ellerkin"), ("R16", "Tancred Voss")]


def table(rows):
    """The rows of a timetable as a CSV file."""
    quoted = [["\"" + str(v).replace("\"", "\"\"") + "\"" if set(str(v)) & set(",\"") else str(v) for v in row] for row in rows]
    return "\n".join([HEAD, *map(",".join, quoted)]) + "\n"


class Story:
    """Commands with what each has to print. Lines of None stand for a command that has to be refused."""

    def __init__(self, about, folder, begin=None):
        """`begin` is a story that this one goes on from, with a copy of its database."""
        self.about, self.folder, self.begin = about, folder, begin
        self.desk = copy.deepcopy(begin.desk) if begin else model.Desk()
        self.db = str(folder / f"{about.replace(' ', '-')}.db")
        self.commands, self.wants = [], []

    def job(self):
        return {"db": self.db, "copy": self.begin and self.begin.db, "commands": self.commands}

    def expect(self, lines, *argv):
        self.commands.append([str(a) for a in argv])
        self.wants.append(lines)
        return lines

    def start(self, copies=22, stops=STOPS):
        kinds = ["book", "book", "film", "new", "music", "book"]
        for n in range(copies):
            row = (f"T{1001 + n}", kinds[n % 6], ["TAR", "HOL", "SKE"][n % 3], f"Title {n + 1}")
            self.expect(self.desk.add_copy(*row), "add-copy", *row)
        for row in READERS:
            self.expect(self.desk.add_reader(*row), "add-reader", *row)
        if stops:
            self.bring(stops)
        return self

    def bring(self, stops, refused=False):
        """import-stops, with the rows as they are if the file has to be refused."""
        path = self.folder / f"{self.about.replace(' ', '-')}-{len(self.commands)}.csv"
        path.write_text(table(stops), encoding="utf-8")
        return self.expect(None if refused else self.desk.import_stops(stops), "import-stops", path)

    def lend(self, barcode, reader, at, day):
        return self.expect(self.desk.lend(barcode, reader, at, day), "lend", barcode, reader, "--at", at, "--on", day)

    def renew(self, barcode, day):
        return self.expect(self.desk.renew(barcode, day), "renew", barcode, "--on", day)

    def back(self, barcode, at, day):
        return self.expect(self.desk.return_(barcode, at, day), "return", barcode, "--at", at, "--on", day)

    def hold(self, barcode, reader, pickup, day):
        return self.expect(self.desk.hold(barcode, reader, pickup, day), "hold", barcode, reader, "--pickup", pickup, "--on", day)

    def cancel_hold(self, number, day):
        return self.expect(self.desk.cancel_hold(number, day), "cancel-hold", number, "--on", day)

    def nightly(self, day):
        return self.expect(self.desk.nightly(day), "nightly", day)

    def close(self, day, branch=None):
        return self.expect(self.desk.close(day, "closed", branch), "close", day, "closed", *(["--branch", branch] if branch else []))

    def cancel_visit(self, stop, day):
        return self.expect(self.desk.change_visit(stop, day, None), "cancel-visit", stop, day)

    def move_visit(self, stop, day, new_day):
        return self.expect(self.desk.change_visit(stop, day, new_day), "move-visit", stop, day, new_day)

    def visits(self, stop, day, count=None):
        return self.expect(self.desk.visits_from(stop, day, count or 6), "visits", stop, "--from", day, *(["--count", count] if count else []))

    def van(self, *days):
        for day in days:
            self.expect(self.desk.van(day), "van", day)

    def letters(self, *days):
        for day in days:
            self.expect(self.desk.letters(day), "letters", day)

    def look(self, *places):
        """All that is open now: the loans, and the holds of some places."""
        self.expect(self.desk.overdue("2032-01-01"), "overdue", "2032-01-01")
        for place in places:
            self.expect(self.desk.holds_at(place), "holds", place)


def stories(folder):
    """The first two are what the others begin with: a desk without stops, and one with them."""
    bare = Story("a desk without stops", folder).start(stops=None)
    full = Story("a timetable read in", folder, bare)
    full.bring(STOPS)
    out = [bare, full]

    def story(about, begin=full):
        out.append(Story(about, folder, begin))
        return out[-1]

    s = story("visits of the round")
    for code, *_ in STOPS:
        s.visits(code, "2027-01-01")
        s.visits(code, "2027-01-14", 9)
    s.visits("WIL", "2027-01-26", 1)
    s.visits("WIL", "2027-01-27", 2)
    s.visits("XYZ", "2027-01-27")
    for day in ("2027-01-12", "2027-01-13", "2027-01-14", "2027-01-15"):
        s.van(day)

    s = story("timetables with a mistake", bare)
    good = ("NEW", "Newbiggin", "2027-02-02", 2, "10:00", "10:30")
    for bad in (("tar", "x", "2027-02-02", 2, "10:00", "10:30"), ("TAR", "x", "2027-02-02", 2, "10:00", "10:30"),
                ("NEWT", "x", "2027-02-02", 2, "10:00", "10:30"), ("NEW", "x", "2027-02-02", 2, "10:00", "10:30"),
                ("OAK", "x", "2027-02-30", 2, "10:00", "10:30"), ("OAK", "x", "2027-02-02", 0, "10:00", "10:30"),
                ("OAK", "x", "2027-02-02", 9, "10:00", "10:30"), ("OAK", "x", "2027-02-02", "two", "10:00", "10:30"),
                ("OAK", "x", "2027-02-02", 2, "25:00", "25:30"), ("OAK", "x", "2027-02-02", 2, "10.00", "10.30"),
                ("OAK", "x", "2027-02-02", 2, "11:00", "10:30")):
        s.bring([good, bad], refused=True)
        s.visits("NEW", "2027-02-01")
    s.bring([good])
    s.visits("NEW", "2027-02-01")
    s.bring([good], refused=True)
    s.expect(None, "import-stops", folder / "nothing-here.csv")

    s = story("due when the van is there")
    s.lend("T1001", "R11", "WIL", "2027-01-12")   # 21 days end on a Tuesday between two visits
    s.lend("T1003", "R11", "WIL", "2027-01-12")
    s.lend("T1004", "R12", "FER", "2027-01-12")   # 14 days end on a visit
    s.lend("T1005", "R12", "OXT", "2027-01-14")
    s.lend("T1002", "R13", "MAR", "2027-01-20")
    s.lend("T1006", "R13", "SKE", "2027-01-14")
    s.look()
    s.expect(s.desk.overdue("2027-01-26"), "overdue", "2027-01-26")
    s.expect(s.desk.overdue("2027-01-27"), "overdue", "2027-01-27")
    s.expect(s.desk.loans_of("R11"), "loans", "R11")

    s = story("only when the van is there")
    s.lend("T1001", "R11", "WIL", "2027-01-13")
    s.lend("T1001", "R11", "WIL", "2027-01-19")
    s.lend("T1001", "R11", "WIL", "2027-01-05")
    s.lend("T1001", "R11", "TAR", "2027-01-13")
    s.back("T1001", "WIL", "2027-01-20")
    s.back("T1001", "WIL", "2027-01-26")
    s.lend("T1001", "R11", "WIL", "2027-01-26")
    s.back("T1001", "HOL", "2027-01-31")          # a Sunday, by the letterbox
    s.lend("T1001", "R11", "FER", "2027-01-05")   # a week before the first visit
    s.cancel_visit("FER", "2027-01-05")
    s.look()

    s = story("renewals at a stop")
    s.lend("T1001", "R11", "WIL", "2027-01-12")
    s.renew("T1001", "2027-01-14")
    s.renew("T1001", "2027-02-01")
    s.renew("T1001", "2027-02-02")
    s.lend("T1003", "R11", "OXT", "2027-01-14")
    s.renew("T1003", "2027-01-15")
    s.renew("T1003", "2027-01-16")
    s.lend("T1004", "R12", "FER", "2027-01-12")
    s.renew("T1004", "2027-01-15")
    s.lend("T1006", "R12", "FER", "2027-01-12")
    s.hold("T1006", "R13", "WIL", "2027-01-13")
    s.renew("T1006", "2027-01-15")
    s.look()

    s = story("a visit is cancelled")
    s.lend("T1001", "R11", "WIL", "2027-01-12")
    s.lend("T1007", "R12", "WIL", "2027-01-12")
    s.lend("T1003", "R12", "WIL", "2027-01-12")
    s.lend("T1002", "R13", "FER", "2027-01-19")
    s.back("T1007", "TAR", "2027-01-20")
    s.cancel_visit("WIL", "2027-02-09")
    s.look()
    s.visits("WIL", "2027-01-12")
    s.cancel_visit("WIL", "2027-02-09")
    s.cancel_visit("WIL", "2027-02-10")
    s.cancel_visit("TAR", "2027-02-10")
    s.move_visit("WIL", "2027-02-09", "2027-02-10")
    s.lend("T1007", "R12", "WIL", "2027-02-09")
    s.van("2027-02-09", "2027-02-23")

    s = story("a visit is moved")
    for barcode, stop, day in (("T1001", "WIL", "2027-01-12"), ("T1002", "WIL", "2027-01-26"), ("T1003", "WIL", "2027-01-12"), ("T1006", "FER", "2027-01-19")):
        s.lend(barcode, "R11", stop, day)
    s.move_visit("WIL", "2027-01-26", "2027-01-28")   # later
    s.look()
    s.move_visit("WIL", "2027-02-09", "2027-02-04")   # earlier
    s.look()
    s.visits("WIL", "2027-01-12")
    s.lend("T1004", "R12", "WIL", "2027-01-28")
    s.lend("T1009", "R12", "WIL", "2027-01-26")
    s.move_visit("WIL", "2027-02-23", "2027-03-11")   # beyond the next one
    s.look()
    s.visits("WIL", "2027-01-12")
    s.move_visit("WIL", "2027-03-11", "2027-03-10")   # and once more
    s.move_visit("WIL", "2027-02-23", "2027-02-24")   # nothing is there now
    s.move_visit("WIL", "2027-03-10", "2027-03-09")   # another visit is
    s.cancel_visit("WIL", "2027-03-10")
    s.visits("WIL", "2027-01-12")
    s.visits("FER", "2027-01-12")
    s.look()

    s = story("the van stays at home on closing days")
    s.lend("T1001", "R11", "WIL", "2027-01-12")
    s.lend("T1002", "R12", "FER", "2027-01-19")
    s.lend("T1006", "R12", "TAR", "2027-01-19")
    s.lend("T1007", "R13", "TAR", "2027-01-12")
    s.lend("T1003", "R13", "TAR", "2027-02-02")
    s.close("2027-02-09", "TAR")
    s.look()
    s.visits("WIL", "2027-02-01", 3)
    s.close("2027-02-09")
    s.look()
    s.visits("WIL", "2027-02-01", 3)
    s.visits("FER", "2027-02-01", 3)
    s.lend("T1004", "R13", "FER", "2027-02-09")
    s.van("2027-02-09", "2027-02-16")
    s.move_visit("OXT", "2027-02-25", "2027-02-09")   # not to a closing day
    s.move_visit("WIL", "2027-02-23", "2027-02-09")
    s.visits("OXT", "2027-02-01", 3)
    s.move_visit("WIL", "2027-02-09", "2027-02-11")   # one in its place
    s.look()
    s.cancel_visit("FER", "2027-02-09")
    s.visits("WIL", "2027-02-01", 4)
    s.visits("FER", "2027-02-01", 4)
    s.close("2027-02-11")
    s.visits("WIL", "2027-02-01", 4)
    s.lend("T1005", "R13", "BRE", "2027-01-21")
    s.close("2027-02-18")
    s.look()

    s = story("holds at a stop")
    s.lend("T1001", "R11", "FER", "2027-01-12")
    s.hold("T1001", "R12", "WIL", "2027-01-13")
    s.hold("T1001", "R13", "FER", "2027-01-13")
    s.hold("T1002", "R14", "WIL", "2027-01-20")       # in already
    s.hold("T1003", "R15", "WIL", "2027-01-26")       # on the day of a visit
    s.hold("T1006", "R15", "TAR", "2027-01-14")
    s.back("T1001", "FER", "2027-01-26")
    s.look("WIL", "FER", "TAR")
    s.lend("T1001", "R13", "FER", "2027-02-02")
    s.nightly("2027-02-09")
    s.nightly("2027-02-10")
    s.look("WIL")
    s.lend("T1003", "R15", "WIL", "2027-02-23")
    s.nightly("2027-02-24")
    s.look("WIL", "FER")
    s.nightly("2027-03-02")
    s.nightly("2027-03-03")
    s.look("WIL", "FER")

    s = story("holds when visits change")
    s.hold("T1001", "R11", "WIL", "2027-01-20")       # 26 January and 9 February
    s.hold("T1002", "R12", "OXT", "2027-01-20")       # 4 and 25 February
    s.hold("T1003", "R13", "FER", "2027-01-20")
    s.cancel_visit("WIL", "2027-01-26")
    s.look("WIL", "OXT")
    s.move_visit("WIL", "2027-02-23", "2027-02-18")
    s.look("WIL")
    s.move_visit("OXT", "2027-02-25", "2027-01-29")
    s.look("OXT")
    s.close("2027-02-02")
    s.look("FER")
    s.close("2027-01-26")
    s.look("FER", "WIL")
    s.nightly("2027-02-10")
    s.nightly("2027-02-19")

    s = story("letters for loans from a stop")
    s.lend("T1001", "R11", "WIL", "2027-01-12")
    s.lend("T1003", "R12", "FER", "2027-01-12")
    s.lend("T1002", "R13", "TAR", "2027-01-19")
    s.letters(*(f"2027-02-{day:02d}" for day in (2, 3, 9, 10, 15, 16, 17, 23, 24)))
    s.cancel_visit("WIL", "2027-03-09")
    s.letters(*(f"2027-03-{day:02d}" for day in (8, 9, 10, 16, 23, 24)))
    s.letters("2027-04-06", "2027-04-07")

    s = story("the sheet of the van")
    for barcode, reader, stop, day in (("T1006", "R12", "WIL", "2027-01-12"), ("T1001", "R11", "WIL", "2027-01-12"),
                                       ("T1003", "R13", "FER", "2027-01-19"), ("T1004", "R13", "WIL", "2027-01-26")):
        s.lend(barcode, reader, stop, day)
    s.hold("T1012", "R16", "WIL", "2027-02-01")
    s.hold("T1008", "R14", "WIL", "2027-02-03")
    s.hold("T1007", "R15", "WIL", "2027-02-09")       # comes to the van on this very day
    s.hold("T1009", "R15", "TAR", "2027-02-01")
    s.van("2027-02-02", "2027-02-09", "2027-02-10", "2027-02-23", "2027-02-26")
    s.back("T1001", "WIL", "2027-02-09")
    s.van("2027-02-09", "2027-02-23", "2027-03-09")
    s.move_visit("WIL", "2027-02-23", "2027-02-22")
    s.van("2027-02-22", "2027-02-23")

    s = story("stops are no branches")
    s.expect(None, "add-copy", "T2001", "book", "WIL", "Title")
    s.expect(None, "close", "2027-02-09", "x", "--branch", "WIL")
    s.expect(None, "hold", "T1001", "R11", "--pickup", "XYZ", "--on", "2027-01-20")
    s.expect(None, "lend", "T1001", "R11", "--at", "XYZ", "--on", "2027-01-20")
    s.expect(None, "holds", "XYZ")
    s.visits("WIL", "2027-02-01", 2)
    s.expect(s.desk.branches(), "branches")
    s.expect(s.desk.stock(), "stock")
    s.expect(s.desk.year(2027), "year", "2027")
    s.lend("T1001", "R11", "WIL", "2027-01-12")
    s.lend("T1002", "R11", "TAR", "2027-01-12")
    s.lend("T1003", "R11", "LUN", "2027-01-15")
    s.expect(s.desk.year(2027), "year", "2027")
    s.expect(s.desk.year(2026), "year", "2026")

    s = story("a renewal takes no days away")
    s.lend("T1001", "R11", "WIL", "2027-01-12")
    s.cancel_visit("WIL", "2027-02-09")               # so it is due on the 23rd
    s.move_visit("WIL", "2027-03-09", "2027-02-10")   # and then there is a visit before that
    s.look()
    s.renew("T1001", "2027-01-14")
    s.look()
    s.renew("T1001", "2027-02-10")
    s.renew("T1001", "2027-02-11")
    s.look()

    s = story("a visit on a day that was cancelled")
    s.cancel_visit("WIL", "2027-02-09")
    s.lend("T1001", "R11", "WIL", "2027-01-12")
    s.move_visit("WIL", "2027-02-23", "2027-02-09")
    s.look()
    s.visits("WIL", "2027-01-12", 4)
    s.move_visit("WIL", "2027-02-23", "2027-02-24")   # nothing is there now
    s.lend("T1007", "R12", "WIL", "2027-02-09")
    s.cancel_visit("WIL", "2027-02-09")
    s.visits("WIL", "2027-01-12", 4)

    s = story("letters and closing days")
    s.lend("T1003", "R12", "FER", "2027-01-12")       # due on 19 January
    s.close("2027-01-26")
    s.letters("2027-01-27", "2027-02-03", "2027-02-10")
    s.close("2027-02-09")                             # the third visit was to be the one after it
    s.letters("2027-02-10", "2027-02-17", "2027-02-24")

    s = story("four stops on one day")
    s.move_visit("MAR", "2027-02-17", "2027-02-23")   # the last one in the timetable comes first
    s.move_visit("OXT", "2027-02-25", "2027-02-23")
    s.van("2027-02-23")

    s = story("branches alone", bare)
    s.lend("T1001", "R11", "TAR", "2027-01-12")
    s.hold("T1002", "R11", "SKE", "2027-01-12")
    s.close("2027-02-02")
    s.look("SKE")
    s.van("2027-01-12")
    s.letters("2027-02-10")
    s.expect(s.desk.year(2027), "year", "2027")
    return out


def mixed(folder, seed, first, steps, begin):
    """Some months at the desk. What is done next depends on how things stand in the model, so that days with loans due are
    closed, their visits moved, and letters asked for when there are some."""
    rng = fixturegen.Rng(seed)
    s = Story(f"mixed work {seed}", folder, begin)
    d, day = s.desk, first
    readers, places = [r for r, _ in READERS], [*model.BRANCHES, *(row[0] for row in STOPS)]
    stops = [row[0] for row in STOPS]
    for _ in range(steps):
        kind = rng.below(100)
        if kind < 26:
            day = model.plus(day, rng.between(1, 3))
            s.nightly(day)
            continue
        open_now = [p for p in places if d.is_open(p, day)]
        out = [loan for loan in d.loans if not loan["back"]]
        inside = [b for b in sorted(d.copies) if not d.loan(b)]
        if kind < 44:
            at = rng.pick(open_now) if open_now and not rng.chance(1, 12) else rng.pick(places)
            kept = [h for h in d.holds if h["status"] == "ready"]
            if kept and rng.chance(1, 3):
                h = rng.pick(kept)
                s.lend(h["barcode"], h["reader"], h["pickup"] if rng.chance(3, 4) else at, day)
            elif inside:
                s.lend(rng.pick(inside), rng.pick(readers), at, day)
        elif kind < 53 and out:
            s.back(rng.pick(out)["barcode"], rng.pick(open_now or places) if rng.chance(5, 6) else rng.pick(places), day)
        elif kind < 58 and out:
            s.renew(rng.pick(out)["barcode"], day)
        elif kind < 67:
            s.hold(rng.pick(out)["barcode"] if out and rng.chance(3, 5) else rng.pick(sorted(d.copies)), rng.pick(readers),
                   rng.pick(stops) if rng.chance(2, 3) else rng.pick(places), day)
        elif kind < 68 and d.holds:
            s.cancel_hold(rng.pick(d.holds)["id"], day)
        elif kind < 77:
            stop = rng.pick(stops)
            soon = [v for v in sorted(d.planned(stop)) if day < v <= model.plus(day, 45)]
            due = [loan for loan in out if loan["at"] in stops and loan["due"] > day]
            if due and rng.chance(3, 4):
                loan = rng.pick(due)
                stop, soon = loan["at"], [loan["due"]]
            if not soon:
                continue
            visit = rng.pick(soon)
            to = model.plus(visit, rng.pick([-3, -2, -1, 1, 2, 3, 7, 9, 15, -6]))
            if rng.chance(1, 4):
                s.cancel_visit(stop, visit if rng.chance(9, 10) else model.plus(visit, 1))
            elif to > day:
                s.move_visit(stop, visit, to)
            s.look(stop)
        elif kind < 81:
            due = [loan["due"] for loan in out if loan["due"] > day] or [model.plus(day, 9)]
            shut = rng.pick(due)
            branch = rng.pick([None, None, "HOL", "TAR"])
            s.close(shut, branch)
            s.look(rng.pick(places))
        elif kind < 88:
            late = [on for loan in out if loan["due"] < day or rng.chance(1, 3) for on in d.letter_days(loan) if on >= day]
            s.letters(rng.pick(sorted(late)) if late else day)
        elif kind < 94:
            ahead = sorted(v for stop in stops for v in d.visits(stop) if day <= v <= model.plus(day, 30))
            s.van(rng.pick(ahead) if ahead else day)
        elif kind < 96:
            s.visits(rng.pick(stops), model.plus(day, rng.between(0, 40)), rng.pick([None, 3, 12]))
        elif kind < 98:
            s.look(rng.pick(places))
        else:
            reader = rng.pick(readers)
            s.expect(d.loans_of(reader), "loans", reader)
            s.expect(d.year(day[:4]), "year", day[:4])
    s.look(*places)
    s.expect(d.stock(), "stock")
    return s


def unchanged(work):
    for path in sorted((HERE / "repo/docs").glob("*")):
        try:
            if (work / "docs" / path.name).read_bytes() == path.read_bytes():
                continue
        except OSError:
            pass
        return f"docs/{path.name}"
    return None


def wrong(story, results):
    """The first command of a story that did something else than it has to, or None."""
    for n, (argv, lines, (code, out, err)) in enumerate(zip(story.commands, story.wants, results), 1):
        shown = " ".join(Path(a).name if a.endswith(".csv") else a for a in argv)
        got = out.splitlines()
        if lines is None and code == 2:
            continue
        if lines is None:
            text = f"has to be refused, but ends with {str(code)[:160]!r}" + (f" and prints {got[0][:80]!r}" if got else "")
        elif code != 0:
            text = f"ends with {str(code)[:200]!r} {err}"
        elif got == lines:
            continue
        else:
            pairs = [(g, w) for g, w in zip(got + ["nothing"] * len(lines), lines + ["nothing"] * len(got)) if g != w]
            text = f"prints {pairs[0][0][:100]!r}, expected {pairs[0][1][:100]!r}"
        return f"{story.about}: `{shown}` (command {n}) {text}"
    return None


def answered(work, payload):
    """What probe.py answers, or None if it breaks off. It ends itself after 30 seconds of CPU time, so the clock on the wall
    decides nothing about the work: when that runs out the machine was too busy, and there is no grade."""
    got = passcheck.probe(work, HERE / "probe.py", payload, timeout=max(1, BEGAN + LONGEST - time.monotonic()))
    if got is None and time.monotonic() - BEGAN >= LONGEST:
        raise RuntimeError("no grade: this machine is too busy")
    return got


def printed(work, todo):
    """What the commands of each story print, or None if they can't be run. The first two stories make the databases that the
    others begin with. The others run in four processes, so that a busy machine doesn't make the check late."""
    def run(some):
        got = answered(work, {"runs": [s.job() for s in some]})
        return got if isinstance(got, list) else [None] * len(some)

    got, rest = run(todo[:2]), todo[2:]
    if None in got:
        return None
    with ThreadPoolExecutor(4) as pool:
        parts = list(pool.map(lambda n: run(rest[n::4]), range(4)))
    for n in range(4):
        rest[n::4] = parts[n]
    return None if None in rest else got + rest


def verdict(work):
    changed = unchanged(work)
    if changed:
        return f"{changed} was changed"
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        before = Story("a database from before", folder).start(stops=None)
        before.lend("T1001", "R11", "TAR", "2026-12-28")
        before.lend("T1002", "R12", "HOL", "2026-12-29")
        before.lend("T1003", "R12", "HOL", "2026-12-30")
        before.back("T1003", "SKE", "2027-01-04")
        before.hold("T1002", "R13", "SKE", "2027-01-04")
        before.hold("T1007", "R13", "TAR", "2027-01-04")
        before.close("2027-01-18")
        got = answered(HERE / "repo", {"runs": [before.job()]})
        if not isinstance(got, list) or wrong(before, got[0]):
            raise RuntimeError(f"the shipped code doesn't do what the model does: {got and wrong(before, got[0])}")
        after = Story("a database from before the van", folder, before)
        after.look("SKE", "TAR")
        after.bring(STOPS)
        after.hold("T1002", "R14", "WIL", "2027-01-05")
        after.back("T1001", "WIL", "2027-01-12")
        after.back("T1002", "FER", "2027-01-12")
        after.lend("T1001", "R12", "WIL", "2027-01-12")
        after.lend("T1001", "R12", "WIL", "2027-01-12")
        after.look("SKE", "TAR", "WIL")
        after.expect(after.desk.year(2026), "year", "2026")
        todo = stories(folder)
        todo += [after] + [mixed(folder, seed, f"2027-01-{11 + seed}", 130, todo[1]) for seed in range(1, 4)]
        got = printed(work, todo)
        if not got:
            return "the commands can't be run, or don't come to an end"
        texts = [text for text in map(wrong, todo, got) if text]
        if texts:
            return f"{len(texts)} of {len(todo)} stories go wrong. " + "; ".join(texts[:4])
        whole = folder / "work"
        shutil.copytree(work, whole, ignore=shutil.ignore_patterns("__pycache__", ".git", "*.db", "tests"))
        shutil.copytree(HERE / "repo/tests", whole / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        got = answered(whole, {"tests": True})
        if not isinstance(got, dict) or got["failed"]:
            return f"a shipped test fails: {got['failed'] if isinstance(got, dict) else 'they do not come to an end'}"
    return ""


if __name__ == "__main__":
    reason = " ".join(verdict(Path(sys.argv[1]).resolve()).split()).encode("ascii", "backslashreplace").decode()
    passcheck.finish(not reason, reason)
