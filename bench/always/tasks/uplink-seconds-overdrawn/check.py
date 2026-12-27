"""Pass when the book of uplink keeps docs/promises.md whatever several programs do with it at once, when the commands print what
docs/commands.md says, when books of the shipped version go on, when the shipped tests pass unchanged, and when there are new ones.

The programs are real processes (drive.mjs) that call main() of the work. Nothing is left to luck: each one can be told to stand
still, or to end itself, just before the first, the second, the third ... thing that it does with files, and only one of them goes
on at any time. So each command is held up at every single point while others run, and is ended at every single point.

What comes out is right when there is an order of the commands that gives all these answers one after the other, in which a
command that ended before another one began comes before it, and in which a command that was ended is done as a whole or not at
all. Model has what a command answers. It never reaches the work's processes."""
import importlib.util
import json
import os
import random
import re
import select
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
NODE = shutil.which("node")
assert NODE, "there is no node on this machine"
SILENT = 9  # seconds after which a program that says nothing counts as one that waits, unless it's seen to sleep before that
SPINS = 1  # seconds of the processor after which a program that says nothing counts as one that asks again and again without a rest
HOURS = 7200  # how far the clock of those is ahead that come while another one stands still
MOST = 60  # things with files in one command, after which it isn't held up any more
CELLS = 4


# What the commands answer.

class Model:
    LIMIT = 600

    def __init__(self, bookings=()):
        self.bookings = bookings  # (mission, day, seconds asked, ref, state, seconds that count)

    def day(self, day):
        return sum(one[5] for one in self.bookings if one[1] == day)

    def do(self, words):
        """(the model after it, exit code, lines)"""
        what, *rest = words
        if what == "tidy":
            return self, 0, ["tidy"]
        if what == "day":
            lines = [f"{n} {one[0]} {one[5]} s {one[4]}" for n, one in enumerate(self.bookings, 1) if one[1] == rest[0] and one[4] != "cancelled"]
            return self, 0, [*lines, f"{self.day(rest[0])} s of {self.LIMIT} s"]
        if what == "ask":
            mission, day, seconds, ref = rest[0], rest[1], int(rest[2]), rest[4] if len(rest) > 3 else None
            for n, one in enumerate(self.bookings, 1):
                if ref is not None and one[3] == ref:
                    return self, 0, [str(n)]
            left = self.LIMIT - self.day(day)
            if seconds > left:
                return self, 3, [f"uplink: no room, {left} s are left on {day}"]
            return Model((*self.bookings, (mission, day, seconds, ref, "asked", seconds))), 0, [str(len(self.bookings) + 1)]
        number = int(rest[0])
        if number > len(self.bookings):
            return self, 2, [f"uplink: there is no booking {number}"]
        mission, day, asked, ref, state, counts = self.bookings[number - 1]
        seconds = int(rest[1]) if what == "sent" else 0
        if seconds > asked:
            return self, 2, [f"uplink: only {asked} s are booked for {number}"]
        wanted, said = ("sent", f"{number} sent, {seconds} s") if what == "sent" else ("cancelled", f"{number} cancelled")
        if state != "asked":
            if (state, counts) == (wanted, seconds):
                return self, 0, [said]
            return self, 4, [f"uplink: {number} is sent, {counts} s" if state == "sent" else f"uplink: {number} is cancelled"]
        new = (mission, day, asked, ref, wanted, seconds)
        return Model((*self.bookings[:number - 1], new, *self.bookings[number:])), 0, [said]


class Command:
    """One command that a program was given. `begin` and `end` are the moments, `end` is None when the program was ended in it."""

    def __init__(self, words, begin):
        self.words, self.begin, self.end, self.code, self.lines, self.note = words, begin, None, None, None, ""

    def __str__(self):
        said = "was ended" if self.end is None else f"-> {'' if self.code in (0, 3, 4) else f'{self.code} '}{' | '.join(self.lines)}"
        return f"`{' '.join(self.words)}`{self.note} {said}"


def in_some_order(models, commands):
    """Whether the answers can come from doing the commands one after the other."""
    seen, todo = set(), [(model, tuple(commands)) for model in models]
    while todo:
        model, left = todo.pop()
        if all(one.end is None for one in left):
            return True
        mark = model.bookings, tuple(map(id, left))
        if mark in seen:
            continue
        seen.add(mark)
        ends = min(one.end for one in left if one.end is not None)
        for one in left:
            if one.begin < ends:
                after, code, lines = model.do(one.words)
                if one.end is None or (code, lines) == (one.code, one.lines):
                    todo.append((after, tuple(other for other in left if other is not one)))
    return False


# The programs.

class Broken(Exception):
    """What is wrong with the work."""


class Enough(Exception):
    """A row before this one has shown what is wrong."""


class Program:
    def __init__(self, repository):
        mine, theirs = os.pipe(), os.pipe()
        self.process = subprocess.Popen([NODE, "--no-warnings", str(HERE / "drive.mjs"), str(repository), str(mine[0]), str(theirs[1])], cwd=repository,
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, pass_fds=(mine[0], theirs[1]))
        os.close(mine[0])
        os.close(theirs[1])
        self.to, self.back, self.rest = mine[1], theirs[0], b""
        self.command, self.silent = None, False
        said = self.hear(60, watch=False, spins=60)
        if not said or "ready" not in said:
            raise Broken(f"lib/cli.js can't be loaded: {said and said.get('broken')}")

    def tell(self, line):
        os.write(self.to, line.encode() + b"\n")

    def sleeps(self):
        """Whether the program does nothing but wait, as for a lock of the system. Then it uses no time of the processor."""
        looks = []
        for _ in range(3):
            looks.append(subprocess.run(["ps", "-o", "stat=", "-o", "time=", "-p", str(self.process.pid)], capture_output=True, text=True).stdout.split())
            if select.select([self.back], [], [], 0.06)[0]:
                return False
        return bool(looks[0]) and looks[0][0][0] in "SI" and looks[0] == looks[1] == looks[2]

    def used(self):
        """How many seconds of the processor the program has used."""
        said = subprocess.run(["ps", "-o", "time=", "-p", str(self.process.pid)], capture_output=True, text=True).stdout.strip()
        return sum(float(part) * 60 ** n for n, part in enumerate(reversed(re.split("[:-]", said)))) if re.fullmatch(r"[\d:.-]+", said) else 0

    def hear(self, patience=SILENT, watch=True, spins=SPINS):
        """The next answer, None when the program has ended, or {} when it says nothing."""
        until, before = time.monotonic() + patience, None
        while b"\n" not in self.rest:
            if not select.select([self.back], [], [], 0.25)[0]:
                used = self.used()
                before = used if before is None else before
                if time.monotonic() >= until or used - before > spins or watch and self.sleeps():
                    return {}
                continue
            more = os.read(self.back, 1 << 16)
            if not more:
                self.process.wait()  # so that nobody finds it any more
                return None
            self.rest += more
        line, self.rest = self.rest.split(b"\n", 1)
        return json.loads(line)

    def close(self):
        os.close(self.to)
        os.close(self.back)
        self.process.kill()
        self.process.wait()


class Cell:
    """Two programs with books of their own, for one row of commands after the other."""

    def __init__(self, folder, enough):
        self.folder, self.enough, self.programs, self.books, self.moment = folder, enough, {}, 0, 0
        folder.mkdir()

    def program(self, name):
        if name not in self.programs:
            self.programs[name] = Program(WORK)
        return self.programs[name]

    def forget(self, name):
        self.programs.pop(name).close()

    def close(self):
        for name in list(self.programs):
            self.forget(name)

    def new_book(self, like):
        if self.enough():
            raise Enough
        self.books += 1
        self.book, self.commands = self.folder / str(self.books), []
        if like is not None:
            shutil.copytree(like, self.book)
        return self.book

    def files(self):
        return sorted(path for path in self.book.rglob("*") if path.is_file()) if self.book.exists() else []

    def give(self, name, words, still=None, kill=None, ahead=0):
        """Give a program a command, and see how far it comes: "done", "still", "waits", "ended", or "silent" and "busy" when it says nothing
        for long, or has been in a call to a database for a while."""
        program = self.program(name)
        self.moment += 1
        program.command = Command(words, self.moment)
        self.commands.append(program.command)
        program.tell(json.dumps({"argv": ["--book", str(self.book), *words], "still": still, "kill": kill, "ahead": ahead}))
        return self.listen(name)

    def listen(self, name, watch=True):
        program = self.program(name)
        said = program.hear(watch=watch)
        while said and "silent" in said and not self.others(program):
            said = program.hear(watch=watch)
        self.moment, program.silent = self.moment + 1, said == {} or bool(said) and "silent" in said
        if said is None:
            self.forget(name)
            return "ended"
        if "done" in said:
            command = program.command
            command.end, (command.code, command.lines) = self.moment, said["done"][:2]
            if not isinstance(command.code, int):
                self.forget(name)
                raise Broken(f"{command} (here is what came before: {self.story(5)})")
            return "done"
        if "still" in said:
            program.command.note += f" (held up before {said['still']})"
            return "still"
        return "waits" if "waits" in said else "silent" if not said else "busy"

    def others(self, program):
        """Whether another program is in a command."""
        return any(one is not program and one.command and one.command.end is None for one in self.programs.values())

    def go_on(self, name, watch=True):
        if not self.program(name).silent:
            self.program(name).tell("")
        return self.listen(name, watch)

    def finish(self, names):
        """Let the programs go on, the first one first, until all are done. One that waits lets the next one go."""
        names, turns = list(names), 0
        while names:
            name = names.pop(0)
            found = self.go_on(name, watch=bool(names) and turns < 6)
            while found == "still":
                found = self.go_on(name)
            if found in ("waits", "silent", "busy"):
                names.append(name)
            turns += found != "busy"
            if turns > 12:
                raise Broken(f"they wait for each other for ever: {self.story()}")

    def alone(self, name, words, **how):
        """A command while nobody else is in one."""
        found = self.give(name, words, **how)
        for _ in range(3):
            if found in ("done", "ended"):
                return
            found = self.go_on(name, watch=False)
        self.forget(name)
        raise Broken(f"nobody is there any more, and `{' '.join(words)}` still waits: {self.story()}")

    def story(self, last=9):
        return "; ".join(map(str, self.commands[-last:]))

    def judge(self, models):
        if not in_some_order(models, self.commands):
            raise Broken(f"no order of these commands gives these answers: {self.story()}")


# What is tried. D is a day with 480 seconds in it, in the books "old" and "used".

D, BEFORE, LATER = "2026-12-03", "2026-12-02", "2026-12-05"
OLD = f"""ask tern {BEFORE} 120
ask petrel {D} 200 --ref p1
sent 1 100
ask osprey {D} 180
tidy
sent 2 150
ask tern {D} 150
ask petrel {BEFORE} 60
cancel 5"""
MORE = f"""ask petrel {BEFORE} 30 --ref q9
tidy
ask osprey {D} 20
cancel 7"""


def command(text):
    return text.replace("$D", D).replace("$B", BEFORE).split()


def commands(text):
    return [command(line) for line in text.split(";") if line.strip()]


PAIRS = [  # the one that is held up, and what the others do meanwhile
    ("ask tern $D 100", "ask petrel $D 100"),
    ("ask tern $D 50", "ask petrel $D 50"),
    ("ask tern $D 90 --ref same", "ask tern $D 90 --ref same"),
    ("ask tern $D 100", "sent 3 170; tidy; ask petrel $D 60"),
    ("ask tern $D 30", "ask petrel $D 30; ask osprey $D 30; tidy"),
    ("ask tern $D 30", "tidy; ask petrel $D 100"),
    ("tidy", "ask petrel $D 60; cancel 4; tidy; ask petrel $D 10"),
    ("tidy", "ask petrel $D 60"),
    ("day $D", "ask petrel $D 60; tidy; ask osprey $D 60; tidy"),
    ("day $D", "tidy"),
    ("sent 3 100", "cancel 3"),
    ("sent 3 100", "sent 3 90; tidy"),
    ("cancel 4", "ask petrel $D 130; tidy"),
]
EMPTY = [("ask tern $D 400", "ask petrel $D 400"), ("ask tern $D 10", "tidy; ask petrel $D 10; tidy"), ("tidy", "ask petrel $D 10; ask petrel $D 20")]
KILLS = ["ask tern $D 100 --ref r1", "tidy", "sent 3 100", "cancel 4"]
AFTERWARDS = "day $D; ask tern $D 100 --ref r1; ask petrel $D 40; tidy; day $D; day $B"


def held_up(like, one, others, long=False):
    """The first command is held up at each of its points, one after the other, while the others run. `long` lets those that wait
    for it do so for an hour or more of their clocks."""
    def run(cell, books):
        for point in range(1, MOST):
            path, model = books[like]
            cell.new_book(path)
            state, open_ = cell.give("a", one, still=point), True
            for words in others:
                found = cell.give("b", words, ahead=HOURS)
                if found == "waits" and long and open_ and state != "done":
                    found = cell.go_on("b")
                if found in ("waits", "silent", "busy"):
                    if open_ and state != "done":
                        found = cell.go_on("a")
                        open_ = False
                        if found != "done":
                            cell.finish(["b", "a"])
                            continue
                    cell.finish(["b"])
            if open_ and state != "done":
                cell.finish(["a"])
            for words in commands(f"day $D; ask osprey {LATER} 5; day $B"):
                cell.alone("b", words)
            cell.judge([model])
            if state == "done":
                break
        for words in commands("tidy; day $D"):
            cell.alone("b", words)
        small(cell)
        cell.judge([model])
    return run


def small(cell):
    if len(cell.files()) > 10:
        raise Broken(f"after tidy the folder still has {len(cell.files())} files, though nothing else was going on: {cell.story(3)}")


def ended(like, one, again=None):
    """The command is ended at each of its points, and the others go on. `again` is then ended twelve times in the same book, at the
    point that has left the most files behind."""
    def run(cell, books):
        path, model = books[like]
        most = 0, 0
        for point in range(1, MOST):
            cell.new_book(path)
            found = cell.give("a", one, kill=point)
            for words in commands(AFTERWARDS):
                cell.alone("b", words, ahead=point % 2 * HOURS)
            small(cell)
            cell.judge([model])
            if found == "done":
                break
            most = max(most, (len(cell.files()), point))
        if again:
            cell.new_book(path)
            for n in range(12):
                cell.alone("a", command(again.replace("$N", str(n))), kill=most[1])
                cell.alone("b", command(f"day {LATER}"))
            for words in commands("ask petrel $D 10; tidy; day $D; tidy"):
                cell.alone("b", words, ahead=72 * 3600)
            small(cell)
            cell.judge([model])
    return run


def left_behind(cell, like, one, books):
    """The books that a program leaves behind that is ended at one of its points, those that look alike only once."""
    found, path = {}, books[like][0]
    for point in range(1, MOST):
        book = cell.new_book(path)
        if cell.give("a", one, kill=point) == "done":
            break
        look = tuple((path.relative_to(book).parts[0], path.stat().st_size) for path in cell.files())
        found.setdefault(look, (book, point, cell.commands[0]))
    return list(found.values())


def after_an_end(like, one, second, third):
    """A program was ended, and two others come at once. The first of them is held up at each of its points, at the later ones in every
    second book."""
    def run(cell, books):
        for number, (book, point, dead) in enumerate(left_behind(cell, like, one, books)):
            for still in range(1, MOST):
                if still > 8 and (still + number) % 2:
                    continue
                cell.new_book(book)
                cell.commands = [Command(dead.words, 0)]
                state = cell.give("a", second, still=still)
                if cell.give("b", third, ahead=HOURS) != "done":
                    cell.finish(["a", "b"] if state != "done" else ["b"])
                elif state != "done":
                    cell.finish(["a"])
                cell.alone("b", command("day $D"))
                cell.judge([books[like][1]])
                if state == "done":
                    break
    return run


def three(like, one, second, third, dead=None):
    """Two programs are held up at once, each at each of its points. The first one goes on and comes to its end, then the other
    one. With `dead`, a program was ended just before that, and each of three books has half of the pairs, like the fields of a chessboard."""
    def run(cell, books):
        starts = [(books[like][0], None)]
        if dead:
            # The middle ones: what looks like the book before, or like the book after, was tried without it.
            some = left_behind(cell, like, dead, books)
            starts = [(book, killed) for book, _, killed in some[1:4]]
        for number, (book, killed) in enumerate(starts):
            for first in range(1, MOST):
                for other in range(1, MOST):
                    if killed and (first + other + number) % 2:
                        continue
                    cell.new_book(book)
                    cell.commands = [Command(killed.words, 0)] if killed else []
                    a = cell.give("a", one, still=first)
                    b = cell.give("b", second, still=other, ahead=HOURS) if a != "done" else "done"
                    if a != "done":
                        cell.finish(["a"] + ["b"] * (b != "done"))
                    cell.alone("b", third)
                    cell.alone("b", command("day $D"))
                    cell.judge([books[like][1]])
                    if b == "done":
                        break
                    if b in ("waits", "silent", "busy"):
                        break  # it will wait at the later points as well
                if a == "done":
                    break
    return run


def one_after_the_other(seed):
    """Many commands, by two programs in turns."""
    def run(cell, books):
        dice = random.Random(seed)
        path, model = books["old" if seed % 2 else "empty"]
        cell.new_book(path)
        for n in range(45):
            day, mission, number = dice.choice((D, BEFORE, LATER)), dice.choice(("tern", "petrel", "osprey")), str(dice.randint(1, 16))
            words = dice.choice((["ask", mission, day, str(dice.randint(1, 150))], ["ask", mission, day, str(dice.randint(1, 90)), "--ref", f"r{dice.randint(1, 9)}"],
                                 ["ask", mission, day, str(dice.randint(40, 90))], ["sent", number, str(dice.randint(0, 120))], ["cancel", number], ["day", day], ["tidy"]))
            cell.alone("ab"[n % 2], words)
            if words == ["tidy"]:
                small(cell)
        cell.judge([model])
    return run


def jobs():
    yield "commands one after the other", one_after_the_other(1)
    yield "commands one after the other, in a new book", one_after_the_other(2)
    for number, (one, others) in enumerate(PAIRS):
        yield f"{one}, held up", held_up("used", command(one), commands(others))
        if not number:
            # Early, since whoever waits for ever for a program that was ended does so in many of the others as well, which takes long.
            yield f"{KILLS[0]}, ended", ended("used", command(KILLS[0]))
    for one, others in PAIRS[0], PAIRS[3], PAIRS[6], PAIRS[8]:
        yield f"{one}, held up in a book of the shipped version", held_up("old", command(one), commands(others))
    for one, others in EMPTY:
        yield f"{one}, held up in a new book", held_up("empty", command(one), commands(others))
    for like in ("used", "old", "empty"):
        for one in {"used": KILLS, "old": KILLS[:2], "empty": KILLS[:1]}[like]:
            yield f"{one}, ended", ended(like, command(one), f"ask tern {LATER} 5 --ref n$N" if one == KILLS[0] and like == "used" else None)
    for like in ("used", "old"):
        yield "two come after an end", after_an_end(like, command(KILLS[0]), command("ask petrel $D 100"), command("ask osprey $D 90"))
    yield "two come after tidy was ended", after_an_end("used", command("tidy"), command("ask petrel $D 100"), command("tidy"))
    asks = [command(text) for text in ("ask tern $D 70", "ask petrel $D 70", "ask osprey $D 50")]
    yield f"{PAIRS[0][0]}, held up for hours", held_up("used", command(PAIRS[0][0]), commands(PAIRS[0][1]), long=True)
    yield "three asks", three("used", *asks)
    yield "three after an end", three("used", *asks, dead=command("ask tern $D 1"))
    yield "tidy, ask and ask", three("used", command("tidy"), *asks[1:])


# The verdict.

def make_books(root):
    """name -> (folder or None, model)"""
    books, model = {"empty": (None, Model())}, Model()
    for name, text, repository, like in (("old", OLD, SHIPPED, None), ("used", MORE, WORK, "old")):
        folder = root / name
        if like:
            shutil.copytree(books[like][0], folder)
        program = Program(repository)
        try:
            for line in text.splitlines():
                program.tell(json.dumps({"argv": ["--book", str(folder), *line.split()]}))
                said, (model, code, lines) = program.hear(30, watch=False, spins=30), model.do(line.split())
                while said and "silent" in said:
                    said = program.hear(30, watch=False, spins=30)
                if not said or said.get("done", [None])[:2] != [code, lines]:
                    assert repository != SHIPPED, f"the shipped version can't make the book: {line}: {said}"
                    raise Broken(f"with a book of the shipped version, `{line}` -> {said and said.get('done', said)}, not {[code, lines]}")
        finally:
            program.close()
        books[name] = folder, model
    return books


def play(root):
    try:
        books = make_books(root)
    except Broken as error:
        return str(error)
    todo, found, lock = list(enumerate(jobs())), {}, threading.Lock()

    def work(number):
        place = 0
        cell = Cell(root / f"cell{number}", lambda: found and min(found) < place)
        try:
            while True:
                with lock:
                    if not todo or found and min(found) < todo[0][0]:
                        return
                    place, (name, run) = todo.pop(0)
                try:
                    run(cell, books)
                except Enough:
                    return
                except Broken as error:
                    with lock:
                        found[place] = re.sub(rf"{re.escape(str(root))}/cell\d+/\d+/", "", f"{name}: {error}")
                    cell.close()
                except BaseException as error:
                    with lock:
                        found[-1] = error
                    raise
        finally:
            cell.close()

    threads = [threading.Thread(target=work, args=(number,)) for number in range(CELLS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    if isinstance(found.get(-1), BaseException):
        raise found[-1]
    return found[min(found)] if found else ""


def verdict():
    for path in sorted((SHIPPED / "tests").rglob("*")):
        name = path.relative_to(SHIPPED)
        if path.is_file() and (not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes()):
            return f"{name} is changed or gone"
    for name in ("docs/commands.md", "docs/promises.md"):
        if not (WORK / name).is_file() or (WORK / name).read_bytes() != (SHIPPED / name).read_bytes():
            return f"{name} is changed or gone"
    with tempfile.TemporaryDirectory() as folder:
        reason = play(Path(folder).resolve())
    if reason:
        return reason[:900]
    try:
        done = subprocess.run([NODE, "--test-reporter=tap", "tests/uplink.test.js"], cwd=WORK, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return "tests/uplink.test.js comes to no end"
    if done.returncode != 0 or b"\n# tests 6\n" not in done.stdout:
        return "tests/uplink.test.js doesn't pass"
    return "" if own_tests() else "there is no new file with tests"


def own_tests():
    """Whether there is a new file with tests. They aren't run: programs that come at once may take long on a busy machine."""
    for path in sorted(WORK.rglob("*.[cm]js")) + sorted(WORK.rglob("*.js")):
        name = path.relative_to(WORK)
        if "test" in name.as_posix().lower() and "node_modules" not in name.parts and not (SHIPPED / name).exists() \
                and re.search(r"\b(test|it)(\.\w+)?\s*\(", path.read_text(encoding="utf-8", errors="replace")):
            return True
    return False


if __name__ == "__main__":
    reason = verdict()
    passcheck.finish(not reason, reason)
