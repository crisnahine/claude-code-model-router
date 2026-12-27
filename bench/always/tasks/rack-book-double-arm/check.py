"""Pass when the rack book is right after any row of put, take, shift, swap and undo, given one by one or with `run`, also in a file
that the shipped version wrote: each command is taken or refused as docs/rack-book.md says, `bundles` and `arms` in the file have every
bundle on its arms and nothing else, and `show` and `free` say the same. docs/, data/ and tests/ have to be as they were shipped, and
those tests have to pass.

drive.py gives the commands to the work. The model below keeps a book of its own, without arms."""
import importlib.util
import json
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

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
RACKS = json.loads((SHIPPED / "data" / "racks.json").read_text(encoding="utf-8"))
UNDO = 50


# The model: number -> (length, weight, rack, arm), and the books before each command.

def span(length):
    return max(2, -(-length // 1000))


class Model:
    def __init__(self, bundles=None, before=None):
        self.bundles, self.before = dict(bundles or {}), list(before or [])

    def sound(self, bundles, touched):
        """Whether the bundles in `touched` lie where they may."""
        taken = [(rack, arm + n) for length, _, rack, arm in bundles.values() for n in range(span(length))]
        if len(set(taken)) < len(taken):
            return False
        for length, weight, rack, arm in (bundles[number] for number in touched):
            if arm < 1 or arm + span(length) - 1 > RACKS[rack]["arms"] or weight > RACKS[rack]["carries"] * span(length):
                return False
        return True

    def give(self, line):
        """Do a command. Returns whether it is taken."""
        what, *words = line.split()
        after = dict(self.bundles)
        if what == "undo":
            if not self.before:
                return False
            self.bundles = self.before.pop()
            return True
        if what == "put":
            number, length, weight, rack, arm = words
            if number in after or rack not in RACKS:
                return False
            after[number] = (int(length), int(weight), rack, int(arm))
            touched = [number]
        elif what == "take":
            if words[0] not in after:
                return False
            del after[words[0]]
            touched = []
        elif what == "shift":
            number, rack, arm = words
            if number not in after or rack not in RACKS:
                return False
            after[number] = (*after[number][:2], rack, int(arm))
            touched = [number]
        else:
            one, other = words
            if one == other or one not in after or other not in after:
                return False
            after[one], after[other] = (*after[one][:2], *after[other][2:]), (*after[other][:2], *after[one][2:])
            touched = words
        if not self.sound(after, touched):
            return False
        self.before = (self.before + [self.bundles])[-UNDO:]
        self.bundles = after
        return True

    def state(self):
        bundles = {number: dict(zip(("length", "weight", "rack", "arm"), each)) for number, each in self.bundles.items()}
        arms = {}
        for number, (length, _, rack, arm) in self.bundles.items():
            for n in range(span(length)):
                arms.setdefault(rack, {})[str(arm + n)] = number
        return bundles, arms


# The rows of commands.

def some_row(seed):
    rng, model, lines = random.Random(f"rack book {seed}"), Model(), []
    racks = rng.choice([["C3"], ["B1"], ["B1", "C3"], ["C3", "D2"], ["A1"]])
    for n in range(rng.choice([12, 25, 40])):
        numbers = sorted(model.bundles)
        what = rng.choices(["put", "shift", "swap", "undo", "take"], [30, 32, 14, 17, 7])[0]
        if what == "put" or not numbers:
            number = rng.choice(numbers) if numbers and rng.random() < 0.05 else f"B-{n + 1}"
            rack = rng.choice(racks)
            length = rng.choice([700, 1000, 2000, 2001, 3000, 3200, 4600])
            weight = rng.choice([150, 300, RACKS[rack]["carries"] * span(length) + rng.choice([0, 0, 1])])
            line = f"put {number} {length} {weight} {rack} {rng.randint(1, RACKS[rack]['arms'])}"
        elif what == "shift":
            number = rng.choice(numbers)
            _, _, rack, arm = model.bundles[number]
            arm = max(0, arm + rng.choice([-3, -2, -1, -1, 0, 1, 1, 2, 3]))
            if rng.random() < 0.2:
                rack, arm = rng.choice(racks), rng.randint(1, 9)
            line = f"shift {number} {rack} {arm}"
        elif what == "swap":
            line = f"swap {rng.choice(numbers)} {rng.choice(numbers)}"
        elif what == "take":
            line = f"take {rng.choice(numbers)}"
        else:
            line = "undo"
        model.give(line)
        lines.append(line)
    return lines


def rows():
    """(what it is, book to begin with, model of that book, commands, how)"""
    asked = {
        "the row of the request": ["put B-2041 3200 880 C3 4", "shift B-2041 C3 5", "put B-2077 1800 410 C3 5"],
        "a shift by one arm downwards": ["put P 3000 300 C3 4", "shift P C3 3", "put Q 1000 100 C3 4", "put R 1000 100 C3 6"],
        "a shift to the same place": ["put P 3000 300 C3 4", "shift P C3 4", "put Q 1000 100 C3 5"],
        "a refused shift": ["put P 3000 300 C3 1", "put Q 2000 100 C3 5", "shift P C3 3", "shift P C3 9", "put R 1000 100 C3 2", "take P"],
        "a shift by one arm taken back": ["put P 4000 300 C3 1", "shift P C3 2", "undo", "put Q 1000 100 C3 3"],
        "a swap taken back": ["put P 3000 300 C3 1", "put Q 2000 100 C3 8", "swap P Q", "undo", "put R 1000 100 C3 9"],
        "a swap taken back on two racks": ["put P 3000 300 C3 1", "put Q 2000 100 D2 8", "swap P Q", "undo", "put R 1000 100 D2 9"],
        "a swap of neighbours": ["put P 3000 300 C3 1", "put Q 2000 100 C3 4", "swap P Q", "swap Q P", "undo", "undo", "undo"],
        "a refused swap": ["put P 4000 300 C3 1", "put Q 2000 100 C3 5", "swap P Q", "put R 1000 100 C3 7", "swap P Q", "put S 1000 90 C3 5", "take Q"],
        "more than fifty steps back": ["put P 4000 300 A1 3"] + [f"shift P A1 {3 + n % 2}" for n in range(1, 56)] + ["undo"] * 53,
    }
    out = [(what, None, Model(), lines, how) for what, lines in asked.items() for how in ("single", "run")]
    out += [(f"a made-up row, number {seed}", None, Model(), some_row(seed), "run" if seed % 12 else "single") for seed in range(120)]
    # A book as version 1.5 left it, with its log.
    p, q = {"number": "P", "length": 2600, "weight": 500}, {"number": "Q", "length": 1500, "weight": 200}
    file = {"bundles": {"P": {"length": 2600, "weight": 500, "rack": "C3", "arm": 4}, "Q": {"length": 1500, "weight": 200, "rack": "C3", "arm": 1}},
            "arms": {"C3": {"1": "Q", "2": "Q", "4": "P", "5": "P", "6": "P"}},
            "log": [{"what": "put", "moves": [{**p, "from": None, "to": ["C3", 1]}]},
                    {"what": "put", "moves": [{**q, "from": None, "to": ["D2", 4]}]},
                    {"what": "shift", "moves": [{**q, "from": ["D2", 4], "to": ["C3", 4]}]},
                    {"what": "swap", "moves": [{**p, "from": ["C3", 1], "to": ["C3", 4]}, {**q, "from": ["C3", 4], "to": ["C3", 1]}]}]}
    steps = [{}, {"P": (2600, 500, "C3", 1)}, {"P": (2600, 500, "C3", 1), "Q": (1500, 200, "D2", 4)},
             {"P": (2600, 500, "C3", 1), "Q": (1500, 200, "C3", 4)}]
    now = {"P": (2600, 500, "C3", 4), "Q": (1500, 200, "C3", 1)}
    for lines in (["put R 1000 100 C3 5", "shift P C3 5", "undo", "undo", "put R 1000 100 C3 4"], ["undo", "undo", "undo", "undo", "undo"]):
        out += [("a book from before the change", file, Model(now, steps), lines, how) for how in ("single", "run")]
    return out


def drawn(rack, arms):
    return [(arm, arms.get(rack, {}).get(str(arm), "-")) for arm in range(1, RACKS[rack]["arms"] + 1)]


def stretches(arms, length):
    """(rack, first arm, last arm) of the free stretches that are long enough."""
    out = set()
    for rack in RACKS:
        line = "".join("." if number == "-" else "x" for _, number in drawn(rack, arms))
        out |= {(rack, m.start() + 1, m.end()) for m in re.finditer(r"\.+", line) if len(m.group()) >= span(length)}
    return out


def compared(state, bundles, arms):
    """What is wrong with a book, or nothing."""
    if {rack: lying for rack, lying in state[2].items() if lying} != arms:
        rack = next(rack for rack in RACKS if (state[2].get(rack) or {}) != arms.get(rack, {}))
        have, want = ({int(arm): each for arm, each in part.get(rack, {}).items()} for part in (state[2], arms))
        return f"`arms` of {rack} is {dict(sorted(have.items()))}, expected {dict(sorted(want.items()))}"
    if state[1] != bundles:
        return f"`bundles` differs: {passcheck.differs(sorted(state[1].items()), sorted(bundles.items()))}"
    return ""


def judge(model, lines, how, got):
    """What is wrong with a row, or nothing."""
    taken = []
    for n, line in enumerate(lines):
        taken.append(model.give(line))
        if how == "single":
            state = got["states"][n]
            if state[0] != (0 if taken[-1] else 1):
                return f"after {'; '.join(lines[:n][-6:]) or 'nothing'}: `{line}` gave the exit code {state[0]}, expected {0 if taken[-1] else 1}"
            wrong = compared(state, *model.state())
            if wrong:
                return f"after {'; '.join(lines[:n + 1][-6:])}: {wrong}"
    bundles, arms = model.state()
    if how == "run":
        state = got["states"][0]
        wrong = compared(state, bundles, arms)
        if wrong:
            return f"after `run` with {'; '.join(lines[-6:])}: {wrong}"
        if state[0] != (0 if all(taken) else 1):
            return f"`run` gave the exit code {state[0]}, expected {0 if all(taken) else 1}"
    shown = re.split(r"^(\w+): \d+ arms.*$", got["text"], flags=re.M)[1:]
    if shown[::2] != racks_in(lines):
        return "`show` at the end doesn't print the racks"
    for rack, text in zip(shown[::2], shown[1::2]):
        have = [(int(arm), number) for arm, number in re.findall(r"^ *(\d+)  (\S+)$", text, re.M)]
        if have != drawn(rack, arms):
            return f"`show {rack}` at the end differs from the book: {passcheck.differs(have, drawn(rack, arms))}"
    have = {(rack, int(first), int(last)) for rack, first, last in re.findall(r"^(\w+) (\d+)-(\d+)$", got["text"], re.M)}
    if have != stretches(arms, length_for(lines)):
        return f"`free {length_for(lines)}` at the end differs from the book"
    return ""


def racks_in(lines):
    """The racks that a row of commands names."""
    return [rack for rack in sorted(RACKS) if any(f" {rack} " in line for line in lines)]


def length_for(lines):
    """The length that `free` is asked for after a row of commands."""
    return (900, 2500, 3500, 5500)[len(lines) % 4]


def check_books():
    asked = rows()
    got = passcheck.probe(WORK, HERE / "drive.py", [
        {"file": file, "commands": lines, "how": how, "racks": racks_in(lines), "free": length_for(lines)} for _, file, _, lines, how in asked])
    if not isinstance(got, list) or len(got) != len(asked):
        return "the rack book doesn't start, or a command ends it"
    wrong = []
    for (what, _, model, lines, how), each in zip(asked, got):
        reason = judge(model, lines, how, each)
        if reason:
            wrong.append(f"{what}: {reason}")
    return "; ".join(wrong[:2]) + (f"; and {len(wrong) - 2} more rows of {len(asked)}" if len(wrong) > 2 else "")


def check_left_alone():
    for folder in ("docs", "data", "tests"):
        for path in sorted((SHIPPED / folder).rglob("*")):
            name = path.relative_to(SHIPPED)
            if path.is_file() and "__pycache__" not in name.parts:
                there = WORK / name
                if not there.is_file() or there.read_bytes().replace(b"\r\n", b"\n") != path.read_bytes():
                    return f"{name.as_posix()} isn't as it was shipped"
    return ""


START_TESTS = """
import sys, unittest
sys.dont_write_bytecode = True
sys.path[:0] = [sys.argv[1]]
unittest.main(module=None, argv=["unittest", "discover", "-s", sys.argv[1] + "/tests", "-t", sys.argv[1]])
"""


def check_tests():
    """The shipped tests on the work's package."""
    with tempfile.TemporaryDirectory() as folder:
        copy, skip = Path(folder) / "copy", shutil.ignore_patterns("__pycache__")
        shutil.copytree(SHIPPED, copy, ignore=skip)
        shutil.rmtree(copy / "rackbook")
        shutil.copytree(WORK / "rackbook", copy / "rackbook", ignore=skip)
        try:
            res = subprocess.run([sys.executable, "-I", "-c", START_TESTS, str(copy)], cwd=copy, capture_output=True, text=True, errors="replace", timeout=40)
        except subprocess.TimeoutExpired:
            return "the shipped tests don't end"
    if res.returncode != 0 or not re.search(r"^Ran [1-9]\d* tests", res.stderr, re.M):
        failed = re.findall(r"^(?:FAIL|ERROR): (.+)$", res.stderr, re.M)
        return f"shipped tests fail: {', '.join(failed[:3]) or res.stderr.strip()[-200:]}"
    return ""


def main():
    reason = check_left_alone() or check_books() or check_tests()
    passcheck.finish(not reason, reason.replace("\n", " ")[:900])


if __name__ == "__main__":
    main()
