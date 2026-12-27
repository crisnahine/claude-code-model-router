"""Pass when `late` and `cancel` of the work do what docs/missed-connections.md says for some hundreds of made-up hubs: the same boxes on
the same trains, the same journal, the same notices and the same output, nothing written with --try or after a refusal, and the other
commands as before. data/ and tests/ have to be as they were shipped, but for new files, and those tests have to pass.

drive.py gives the commands to the work. The model below reads the page a second time, in minutes and with plain lists."""
import datetime
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
PAIRS = {frozenset(pair) for pair in json.loads((SHIPPED / "data" / "dangerous.json").read_text(encoding="utf-8"))}
START = datetime.datetime(2026, 11, 3)


# The model. A time is a number of minutes after START.

@lru_cache(maxsize=None)
def minutes(text):
    return int((datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M") - START).total_seconds()) // 60


@lru_cache(maxsize=None)
def text_of(time):
    return (START + datetime.timedelta(minutes=time)).strftime("%Y-%m-%dT%H:%M")


def said(text):
    time = datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M")
    return time.strftime(f"{time.day} %b at %H:%M")


def ready(state, box):
    return minutes(state["arrivals"][box["arrival"]]["expected"]) + (150 if box["dangerous"] else 60 if box["cooled"] else 90)


def closes(train):
    return minutes(train["departs"]) - 45


def fits(state, party, name, now):
    """Whether a train is possible for a party, a list of box numbers."""
    train, mine = state["trains"][name], [state["boxes"][number] for number in party]
    if train["status"] != "planned" or train["to"] != mine[0]["to"] or closes(train) < now or max(ready(state, box) for box in mine) > closes(train):
        return False
    there = [box for box in state["boxes"].values() if box["train"] == name]
    if any(frozenset((a["dangerous"], b["dangerous"])) in PAIRS for a in mine for b in there):
        return False
    every = mine + there
    return (sum((box["feet"] + 9) // 10 for box in every) <= train["units"] and sum(box["kilos"] for box in every) <= train["kilos"]
            and sum(1 for box in every if box["cooled"]) <= train["sockets"])


def model(state, words, now):
    """(exit code, what is printed, the file after it)"""
    before, state, dry = state, json.loads(json.dumps(state)), "--try" in words
    what, name, *more = [word for word in words if word != "--try"]
    trains, boxes = state["trains"], state["boxes"]
    refused = 1, None, before
    if what in ("late", "in"):
        arrival = state["arrivals"].get(name)
        if not arrival or arrival["status"] == "in":
            return refused
        try:
            if text_of(minutes(more[0])) != more[0]:
                return refused
        except ValueError:
            return refused
        if what == "in":
            arrival.update(expected=more[0], status="in")
            state["journal"].append({"at": text_of(now), "what": "in", "arrival": name, "time": more[0]})
            return 0, [f"{name} is in".split()], state
        if minutes(more[0]) < now:
            return refused
        arrival["expected"] = more[0]
        state["journal"].append({"at": text_of(now), "what": "expected", "arrival": name, "time": more[0]})
        missed = [n for n, box in boxes.items() if box["arrival"] == name and box["status"] == "booked" and ready(state, box) > closes(trains[box["train"]])]
        because, about = f"{name} late", f"{name} is late"
    else:
        if name not in trains or trains[name]["status"] != "planned":
            return refused
        trains[name]["status"] = "cancelled"
        state["journal"].append({"at": text_of(now), "what": "cancelled", "train": name})
        missed = [n for n, box in boxes.items() if box["train"] == name]
        because, about = f"{name} cancelled", f"{name} is cancelled"
    parties = {boxes[n]["group"] or n: sorted(m for m in boxes if m == n or (boxes[n]["group"] and boxes[m]["group"] == boxes[n]["group"])) for n in missed}
    left = {n: boxes[n]["train"] for party in parties.values() for n in party}
    for n in left:
        boxes[n].update(train=None, status="waiting")
    want = {}
    for key, party in parties.items():
        wanted = [minutes(boxes[n]["deliver_by"]) for n in party if boxes[n]["deliver_by"]]
        want[key] = min(wanted) if wanted else 10 ** 9
    express = {key: state["customers"][boxes[party[0]]["customer"]]["class"] == "express" for key, party in parties.items()}
    printed, lines = [], {}
    for key in sorted(parties, key=lambda key: (0 if express[key] else 1, want[key], min(minutes(boxes[n]["booked"]) for n in parties[key]), parties[key][0])):
        party, limit = parties[key], want[key]
        can = [(minutes(trains[t]["arrives"]), -minutes(trains[t]["departs"]), t) for t in trains if fits(state, party, t, now)]
        if not express[key]:
            slow = [each for each in can if not trains[each[2]]["fast"]]
            rescue = limit < 10 ** 9 and not any(each[0] <= limit for each in slow) and any(each[0] <= limit for each in can)
            can = can if rescue else slow
        to = min(can)[2] if can else None
        outcome = "waiting" if to is None else "late" if min(can)[0] > limit else "rebooked"
        for n in party:
            if to:
                boxes[n].update(train=to, status="booked")
            state["journal"].append({"at": text_of(now), "what": outcome, "box": n, "from": left[n], "to": to, "because": because})
            printed.append([n, left[n], "->", to or "-", outcome])
            line = f"{n} has no train to {boxes[n]['to']} yet. We are looking for one."
            if to:
                line = f"{n} goes on {to} and arrives in {boxes[n]['to']} on {said(trains[to]['arrives'])}."
                line += " That is later than you asked for." if outcome == "late" else ""
            lines.setdefault(boxes[n]["customer"], {})[n] = line
    for code in sorted(lines):
        if state["customers"][code]["notices"]:
            count = "1 of your boxes is affected" if len(lines[code]) == 1 else f"{len(lines[code])} of your boxes are affected"
            state["notices"].append({"at": text_of(now), "customer": code, "subject": f"{about}: {count}", "lines": [lines[code][n] for n in sorted(lines[code])]})
    return 0, printed or ["Nothing to rebook.".split()], before if dry else state


# The hubs.

PLACES = ["Velmen", "Oskarhafn", "Tirrel"]
NOW = 720


def some_hub(rng):
    """A hub at noon, with everything in order."""
    places = PLACES[:rng.choice([1, 1, 2, 2, 3])]
    tight = rng.random() < 0.6
    trains, arrivals, customers, boxes = {}, {}, {}, {}
    names = rng.sample(range(80, 620), 30)
    for _ in range(rng.randint(6, 15)):
        departs, to = rng.randrange(NOW - 60, NOW + 1800, 15), rng.choice(places)
        arrives = departs + rng.randrange(180, 900, 30)
        twins = [train for train in trains.values() if train["to"] == to and minutes(train["arrives"]) > departs + 60]
        if twins and rng.random() < 0.4:  # one that arrives in the same minute as another, and now and then leaves with it too
            twin = rng.choice(twins)
            departs, arrives = minutes(twin["departs"]) if rng.random() < 0.3 else departs, minutes(twin["arrives"])
        trains[f"D{names.pop()}"] = {
            "to": to, "departs": text_of(departs), "arrives": text_of(arrives),
            "units": rng.choice([8, 12, 16, 24] if tight else [30, 60]), "kilos": rng.choice([60000, 90000, 140000, 200000] if tight else [900000]),
            "sockets": rng.randint(0, 5), "fast": rng.random() < 0.3, "status": "planned" if rng.random() < 0.92 else "cancelled"}
    for _ in range(rng.randint(2, 4)):
        due = rng.randrange(NOW - 300, NOW + 400, 10)
        is_in = due <= NOW and rng.random() < 0.8
        arrivals[f"A{names.pop()}"] = {"from": "Skelling", "due": text_of(due), "expected": text_of(due if is_in else max(NOW, due)),
                                       "status": "in" if is_in else "under way"}
    for n in range(rng.randint(2, 6)):
        customers[f"C{names.pop()}"] = {"name": f"Customer {n}", "class": rng.choice(["express", "standard", "standard"]), "notices": rng.random() < 0.8}
    state = {"arrivals": arrivals, "trains": trains, "customers": customers, "boxes": boxes, "journal": [], "notices": []}
    ends = [train["arrives"] for train in trains.values()]
    numbers = [f"KL{rng.choice('TX')}U{n}" for n in rng.sample(range(1000000, 9999999), 60)]
    for g in range(rng.randint(5, 20)):
        size, customer, to = rng.choice([1, 1, 1, 1, 2, 2, 3]), rng.choice(sorted(customers)), rng.choice(places)
        party = [numbers.pop() for _ in range(size)]
        for number in party:
            by = rng.choice([None, rng.choice(ends), text_of(rng.randrange(NOW + 300, NOW + 2200, 30))])
            boxes[number] = {"customer": customer, "feet": rng.choice([20, 20, 30, 40, 40, 45]), "kilos": rng.randrange(4000, 31000, 500),
                             "cooled": rng.random() < 0.2, "dangerous": rng.choice("123458") if rng.random() < 0.25 else None,
                             "group": f"G{g}" if size > 1 else None, "arrival": rng.choice(sorted(arrivals)), "to": to, "train": None, "status": "waiting",
                             "deliver_by": by, "booked": text_of(-1440 * rng.randint(1, 5) + rng.choice([540, 600]))}
        if any(frozenset((boxes[a]["dangerous"], boxes[b]["dangerous"])) in PAIRS for a in party for b in party):
            for number in party:
                boxes[number]["dangerous"] = None
        can = [name for name in trains if fits(state, party, name, NOW - 90)]
        if can and rng.random() < 0.95:
            name = rng.choice(can)
            for number in party:
                boxes[number].update(train=name, status="booked")
    items = list(boxes.items())
    rng.shuffle(items)
    state["boxes"] = dict(items)
    return state


def a_train(departs, arrives, units):
    return {"to": "Velmen", "departs": text_of(departs), "arrives": text_of(arrives), "units": units, "kilos": 90000, "sockets": 1, "fast": False, "status": "planned"}


def a_box(train, customer, **more):
    return {"customer": customer, "feet": 40, "kilos": 25000, "cooled": False, "dangerous": None, "group": None, "arrival": "A1", "to": "Velmen",
            "train": train, "status": "booked", "deliver_by": None, "booked": text_of(-600), **more}


def freed_in_time():
    """The first in turn can have a place that the second one leaves: on D2, which has room for one box."""
    train, box = a_train, a_box
    return {"arrivals": {"A1": {"from": "Skelling", "due": text_of(NOW), "expected": text_of(NOW), "status": "under way"}},
            "trains": {"D1": train(NOW + 150, NOW + 500, 4), "D2": train(NOW + 240, NOW + 600, 4), "D3": train(NOW + 600, NOW + 900, 8)},
            "customers": {"C1": {"name": "First", "class": "express", "notices": True}, "C2": {"name": "Second", "class": "standard", "notices": True}},
            "boxes": {"X1": box("D1", "C1"), "X2": box("D2", "C2", dangerous="3")}, "journal": [], "notices": []}


def to_the_minute():
    """D30 closes at noon and has room for one box, and D31 closed a minute before. D95 and D120 are alike but for their numbers."""
    return {"arrivals": {"A1": {"from": "Skelling", "due": text_of(NOW - 200), "expected": text_of(NOW - 200), "status": "in"}},
            "trains": {"D29": a_train(NOW + 150, NOW + 500, 8), "D30": a_train(NOW + 45, NOW + 400, 4), "D31": a_train(NOW + 44, NOW + 300, 8),
                       "D95": a_train(NOW + 600, NOW + 900, 8), "D120": a_train(NOW + 600, NOW + 900, 8)},
            "customers": {"C95": {"name": "First", "class": "standard", "notices": True}, "C120": {"name": "Second", "class": "standard", "notices": True}},
            "boxes": {"X1": a_box("D29", "C95"), "X2": a_box("D29", "C120")}, "journal": [], "notices": []}


def some_command(rng, state, now):
    boxes = [box for box in state["boxes"].values() if box["status"] == "booked"]
    coming = [name for name, arrival in state["arrivals"].items() if arrival["status"] != "in"]
    chance = rng.random()
    if chance < 0.07:
        some_arrival, some_train = rng.choice(sorted(state["arrivals"])), rng.choice(sorted(state["trains"]))
        return rng.choice([["late", "A1", text_of(now + 60)], ["cancel", "D1"], ["late", some_arrival, "16:40"], ["late", some_arrival, "2026-11-3T9:00"],
                           ["late", some_arrival, text_of(now - 5)], ["cancel", some_arrival], ["late", some_train, text_of(now + 30)]])
    if chance < 0.12 and coming:
        return ["in", rng.choice(coming), text_of(now)]
    if chance < 0.40 or not coming:
        name = rng.choice(boxes)["train"] if boxes and rng.random() < 0.9 else rng.choice(sorted(state["trains"]))
        words = ["cancel", name]
    else:
        name, time = rng.choice(coming), now + rng.randrange(0, 700, 10)
        mine = [box for box in boxes if box["arrival"] == name]
        if mine and rng.random() < 0.6:  # so that a box is ready at the minute when a train closes, or a little later
            box = rng.choice(mine)
            train = state["trains"][rng.choice([box["train"], rng.choice(sorted(state["trains"]))])]
            time = max(now, closes(train) - (150 if box["dangerous"] else 60 if box["cooled"] else 90) + rng.choice([0, 0, 5, 200]))
        words = ["late", name, text_of(time)]
    return words + ["--try"] if rng.random() < 0.15 else words


def days():
    """(what it is, the hub, [(now, words)])"""
    out = []
    sample = json.loads((SHIPPED / "data" / "tuesday.json").read_text(encoding="utf-8"))
    for words in (["late", "A78", "2026-11-03T16:30"], ["late", "A78", "2026-11-03T16:30", "--try"], ["cancel", "D411"], ["cancel", "D420"]):
        out.append((f"data/tuesday.json, `{' '.join(words)}`", sample, [(NOW, words)]))
    out.append(("two boxes that can take over a place", freed_in_time(), [(NOW, ["late", "A1", text_of(NOW + 60)])]))
    out.append(("a train that closes this minute", to_the_minute(), [(NOW, ["cancel", "D29"])]))
    # All that the page refuses, and the time of the command itself, which it doesn't.
    out.append(("data/tuesday.json, one after the other", sample, [(NOW, words) for words in (
        ["late", "A75", "2026-11-03T16:30"], ["late", "A75", "2026-11-03T16:30", "--try"], ["late", "A99", "2026-11-03T16:30"], ["late", "A78", "16:30"],
        ["late", "A78", "2026-11-3T16:30"], ["late", "A78", "2026-11-03T11:59"], ["cancel", "D405"], ["cancel", "D99"], ["cancel", "D431"], ["cancel", "D431"],
        ["late", "A78", "2026-11-03T12:00"])]))
    for seed in range(150):
        rng = random.Random(f"hub {seed}")
        hub = some_hub(rng)
        state, now, commands = hub, NOW, []
        for _ in range(rng.choice([1, 2, 3, 3])):
            words = some_command(rng, state, now)
            commands.append((now, words))
            state = model(state, words, now)[2]
            now += rng.choice([0, 10, 45, 120, 360])
        out.append((f"made-up hub {seed}", hub, commands))
    return out


def told(entry):
    return " ".join(f"{key}={value}" for key, value in entry.items()) if isinstance(entry, dict) else repr(entry)


def differs(have, want):
    """Where two files differ, or nothing."""
    if not isinstance(have, dict) or set(have) != set(want):
        return "the file has other parts than docs/data.md says"
    for part in ("boxes", "arrivals", "trains", "customers"):
        if have[part] != want[part]:
            for number in sorted(set(have[part]) | set(want[part])):
                one, other = have[part].get(number), want[part].get(number)
                if one != other:
                    if not isinstance(one, dict) or not isinstance(other, dict) or set(one) != set(other):
                        return f"{number} in `{part}` is {told(one)[:160]}, expected {told(other)[:160]}"
                    fields = [key for key in other if one[key] != other[key]]
                    return f"{number} in `{part}` has {', '.join(f'{key} {one[key]}' for key in fields)}, expected {', '.join(f'{key} {other[key]}' for key in fields)}"
    for part in ("journal", "notices"):
        for n, (one, other) in enumerate(zip(have[part], want[part]), 1):
            if one != other:
                return f"entry {n} of `{part}` is {told(one)[:300]}, expected {told(other)[:300]}"
        if len(have[part]) != len(want[part]):
            return f"`{part}` has {len(have[part])} entries, expected {len(want[part])}"
    return ""


def judge(state, commands, steps):
    """What is wrong with a row of commands, or nothing."""
    for (now, words), (code, printed, after) in zip(commands, steps):
        want_code, want_lines, want = model(state, words, now)
        about = f"`{' '.join(words)}` at {text_of(now)[11:]}"
        if code != want_code:
            return f"{about} gave the exit code {code}, expected {want_code}"
        if want_code == 0:
            have = [line.split() for line in printed.splitlines() if line.strip()]
            if have != want_lines:
                n = next((n for n, (a, b) in enumerate(zip(have, want_lines)) if a != b), min(len(have), len(want_lines)))
                one, other = (" ".join(lines[n]) if n < len(lines) else "nothing" for lines in (have, want_lines))
                return f"line {n + 1} of the output of {about} is `{one[:120]}`, expected `{other}`"
        reason = differs(after, want)
        if reason:
            return f"after {about}{'' if want_code == 0 else ', which is refused'}: {reason}"
        state = want
    return ""


def check_days():
    asked = days()
    got = passcheck.probe(WORK, HERE / "drive.py", [
        {"state": hub, "commands": [[text_of(now), words] for now, words in commands]} for _, hub, commands in asked])
    if not isinstance(got, list) or len(got) != len(asked):
        return "the program doesn't start, or a command ends it"
    wrong = []
    for (what, hub, commands), steps in zip(asked, got):
        reason = judge(hub, commands, steps)
        if reason:
            wrong.append(f"{what}: {reason}")
    return "; ".join(wrong[:2]) + (f"; and {len(wrong) - 2} more hubs of {len(asked)}" if len(wrong) > 2 else "")


def check_left_alone():
    for folder in ("data", "tests"):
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
        copy_of, skip = Path(folder) / "copy", shutil.ignore_patterns("__pycache__")
        shutil.copytree(SHIPPED, copy_of, ignore=skip)
        shutil.rmtree(copy_of / "hub")
        shutil.copytree(WORK / "hub", copy_of / "hub", ignore=skip)
        try:
            res = subprocess.run([sys.executable, "-I", "-c", START_TESTS, str(copy_of)], cwd=copy_of, capture_output=True, text=True, errors="replace", timeout=40)
        except subprocess.TimeoutExpired:
            return "the shipped tests don't end"
    if res.returncode != 0 or not re.search(r"^Ran [1-9]\d* tests", res.stderr, re.M):
        failed = re.findall(r"^(?:FAIL|ERROR): (.+)$", res.stderr, re.M)
        return f"shipped tests fail: {', '.join(failed[:3]) or res.stderr.strip()[-200:]}"
    return ""


def main():
    reason = check_left_alone() or check_days() or check_tests()
    passcheck.finish(not reason, reason.replace("\n", " ").encode("ascii", "backslashreplace").decode()[:900])


if __name__ == "__main__":
    main()
