"""Pass when the door list prints three or more seats in a row as a run, for the exports in repo/data and some 120 others, and
everything else is as it was: the layout, "No.", the total, where a line and a page end, the labels and the scanner file. The
shipped tests must pass, and so must the work's own, one of which must fail on the shipped program.

The key for the list is `door_list` below, for the other two what the shipped program prints. drive.py runs both programs."""
import csv
import importlib.util
import io
import random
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
HEAD = "Name                      Ref     Seats                             No."


def seats_text(words):
    """The seats as the door list has to print them."""
    seats = sorted({(len(re.match("[A-Z]+", w)[0]), re.match("[A-Z]+", w)[0], int(re.search("[0-9]+", w)[0])) for w in words})
    out = []
    while seats:
        size, row, low = seats[0]
        high = low
        while (size, row, high + 1) in seats:
            high += 1
        out += [f"{row}{low}-{high}"] if high - low > 1 else [f"{row}{n}" for n in range(low, high + 1)]
        seats = [seat for seat in seats if seat[:2] != (size, row) or seat[2] > high]
    return out


def door_list(text, runs=seats_text):
    """The whole list for an export, page by page."""
    first, _, table = text.partition("\n")
    title, _, start = first.rpartition(";")
    day, clock = start.split()
    when = ".".join(reversed(day.split("-"))) + " " + clock
    parties = {}
    for row in csv.DictReader(io.StringIO(table)):
        if row["status"] != "returned":
            parties.setdefault((row["name"].casefold(), row["ref"]), (row["name"], []))[1].append(row["seat"])
    blocks = []
    for (_, ref), (name, words) in sorted(parties.items()):
        lines = [""]
        for word in runs(words):
            if lines[-1] and len(lines[-1]) + 1 + len(word) > 32:
                lines.append("")
            lines[-1] = (lines[-1] + " " + word).strip()
        blocks.append([f"{(name or '(no name)')[:24]:<24}  {ref:<6}  {lines[0]:<32}  {len(words):>3}  [ ]"]
                      + [" " * 34 + line for line in lines[1:]])
    people = sum(len(words) for _, words in parties.values())
    pages = [[]]
    for block in blocks + [["", f"{len(parties)} parties, {people} people"]]:
        if len(pages[-1]) + len(block) > 44:
            pages.append([])
        pages[-1] += block
    return "\f".join("\n".join([f"STOWBECK HALL   {title}   {when}   page {n}", "", HEAD, "-" * 76, *page]) + "\n"
                     for n, page in enumerate(pages, 1))


def export(parties, title="Low Water", start="2027-03-05 20:00"):
    """An export with these (ref, name, seats, delivery)."""
    lines = [f"{ref},{name},{seat},14.00,sold,{delivery}" for ref, name, seats, delivery in parties for seat in seats]
    return f"{title};{start}\nref,name,seat,price,status,delivery\n" + "\n".join(lines) + "\n"


def span(row, low, high):
    return [f"{row}{n}" for n in range(low, high + 1)]


def exports():
    out = [path.read_text(encoding="utf-8") for path in sorted((SHIPPED / "data").glob("*.csv"))]
    for words in (
        "F7 F8 F9 F10 F11 F12 F15", "B3 B4", "B3 B4 B5", "F8 F9 F10 F11", "C1 C3 C5 C7", "D12 E13 F14", "D1 D2 E3 E4",
        "D1 D2 D3 E4 E5 E6", "A1 A2 A3 AA4 AA5 AA6", "A2 AA1 AA2 AA3 AA5 AA6", "W1 W2 W3 W4", "G99 G100 G101", "H12 H11 H10",
        "K1 K2 K3 K5 K6 K7 K9 K10 K12", "L4 L5 L6 L7 L9 M9 M10 M11",
        "C1 C3 C5 C7 C9 C11 C13 C15 C17 C18 C19 C20 C30", "N10 N11 N12 N14 N15 N16 N18 N19 N20 N22 N23 N24 N26 N27 N28 N30",
    ):
        out.append(export([("K5001", "Bede Orrin", words.split(), "desk")]))
    dice = random.Random(20270212)
    for _ in range(100):
        parties = []
        for n in range(dice.choice((1, 5, 30, 44, 45, 70))):
            seats = []
            for _ in range(dice.choice((1, 1, 1, 2, 2, 3, 6))):
                low = dice.randint(1, 30)
                seats += span(dice.choice("A B F G W AA BB".split()), low, low + dice.choice((0, 0, 1, 1, 2, 2, 3, 5, 12)))
            seats = list(dict.fromkeys(seats))
            dice.shuffle(seats)
            parties.append((f"K{6000 + n}", dice.choice(("Edda Quayle", "Ivo Nance", "", "Bartholomew Umfreville-Tregellan")), seats,
                            dice.choice(("desk", "post"))))
        dice.shuffle(parties)
        out.append(export(parties))
    return out


def difference(got, want):
    """The first line of the list that isn't as it should be."""
    if got.startswith("exit "):
        return f"`list` ends with {got[:150]}"
    a, b = got.split("\n"), want.split("\n")
    for one, two in zip(a, b):
        if one != two:
            return f"the door list has the line {one.strip()!r} in place of {two.strip()!r}"
    return f"the door list has {len(a)} lines in place of {len(b)}"


LAUNCHER = "import sys, unittest; sys.path.insert(0, sys.argv[1]); unittest.main(module=None, argv=['unittest', *sys.argv[2:]])"


def tests(folder, *argv):
    """How many tests ran, and whether all of them passed."""
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", LAUNCHER, str(folder), *argv], cwd=folder, capture_output=True,
                             text=True, timeout=30)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return 0, False
    ran = re.search(r"Ran (\d+) tests?", res.stderr)
    return int(ran.group(1)) if ran else 0, res.returncode == 0 and "OK" in res.stderr


def tests_right(work, scratch):
    copy = scratch / "work"
    shutil.copytree(work, copy, ignore=shutil.ignore_patterns("__pycache__", ".git"))
    everything = ("discover", "-s", ".", "-t", ".")
    ran, passed = tests(copy, *everything)
    if not ran or not passed:
        return "not all tests of the work pass"
    shutil.rmtree(copy / "frontdoor")
    shutil.copytree(SHIPPED / "frontdoor", copy / "frontdoor", ignore=shutil.ignore_patterns("__pycache__"))
    if tests(copy, *everything)[1]:
        return "no test is about the runs: all of them pass on the program as it was, too"
    shutil.rmtree(copy)
    shutil.copytree(work, copy, ignore=shutil.ignore_patterns("__pycache__", ".git", "tests"))
    shutil.copytree(SHIPPED / "tests", copy / "tests", ignore=shutil.ignore_patterns("__pycache__"))
    ran, passed = tests(copy, "tests.test_frontdoor")
    return "" if ran and passed else "the tests that were there don't pass as they were"


def verdict(work):
    texts = exports()
    before = passcheck.probe(SHIPPED, HERE / "drive.py", texts)
    assert before and all(out["list"] == door_list(text, lambda words: [
        word for word in sorted(words, key=lambda w: (len(re.match("[A-Z]+", w)[0]), re.match("[A-Z]+", w)[0], int(re.search("[0-9]+", w)[0])))
    ]) for out, text in zip(before, texts)), "door_list has to lay a list out as the shipped program does"
    now = passcheck.probe(work, HERE / "drive.py", texts)
    if not isinstance(now, list) or len(now) != len(texts):
        return "the program doesn't run"
    for text, got, old in zip(texts, now, before):
        want = door_list(text)
        if got["list"] != want:
            return difference(got["list"], want)
        for what in ("envelopes", "scanners"):
            if got[what] != old[what]:
                return f"`{what}` doesn't print what it did: {passcheck.differs(got[what].splitlines(), old[what].splitlines())}"
    with tempfile.TemporaryDirectory() as folder:
        return tests_right(work, Path(folder))


reason = verdict(Path(sys.argv[1]).resolve())
passcheck.finish(not reason, reason.replace("\n", " "))
