"""Pass when the work opens and closes lifts and pistes as docs/opening.md says.

probe.py asks it for some thousand boards and for the changes of some days: on scenarios that each go for one rule, and on areas
and logs made up by chance. `Resort` below is the key, worked out from the same area and log. The commands have to print what the page
says, the new entries have to go through `add` and `log`, and tests/test_opening.py has to be there and pass. The shipped tests,
docs/ and data/ have to be as they were, and the tests have to pass."""
import functools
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
DAY = "2027-01-22"
WORDS = {"hours": "outside its hours", "fault": "fault", "check": "not checked yet", "wind": "wind", "gauge": "no wind reading",
         "cut-off": "can't be reached", "no-way-home": "no way home", "last-ride": "last ride is over", "patrol": "not opened by the patrol",
         "danger": "avalanche danger", "blasting": "blasting", "winch": "winch"}


def minute(text):
    return int(text[:2]) * 60 + int(text[3:5])


def clock(number):
    return f"{number // 60:02}:{number % 60:02}"


class Resort:
    """docs/opening.md on one area and the log of one day. An entry is (minute, kind, subject, value)."""

    def __init__(self, area, log):
        self.area, self.entries = area, []
        for line in log.splitlines():
            words = line.split(" # ")[0].split()
            if words:
                value = int(words[-1]) if words[1] in ("gust", "danger") else None
                self.entries.append((minute(words[0]), words[1], None if words[1] == "danger" else words[2], value))
        self.entries.sort(key=lambda entry: entry[0])
        self.connected = functools.lru_cache(None)(self._connected)
        self.last_rides = functools.lru_cache(None)(self._last_rides)

    def alone(self, one, known, now):
        about = [(at, kind, value) for at, kind, subject, value in known if subject == one["id"]]
        kinds = [kind for _, kind, _ in about]
        if "grade" in one:
            state = {}
            for _, kind, subject, value in known:
                state[{"opened": "patrol", "closed": "patrol", "winch-off": "winch", "safe": "blast"}.get(kind, kind), subject] = value or kind
            if state.get(("patrol", one["id"])) != "opened":
                return "patrol"
            if one["up_to"] is not None and state.get(("danger", None), 9) > one["up_to"]:
                return "danger"
            if any(state.get(("blast", zone)) == "blast" for zone in one["zones"]):
                return "blasting"
            return "winch" if state.get(("winch", one["id"])) == "winch" else None
        if now < minute(one["first"]) or now > minute(one["last"]):
            return "hours"
        if "fault" in kinds:
            kinds = kinds[len(kinds) - kinds[::-1].index("fault"):]
            if "repaired" not in kinds:
                return "fault"
            kinds = kinds[kinds.index("repaired"):]
        if "checked" not in kinds:
            return "check"
        if one["gauge"] is None:
            return None
        gusts = [(at, value) for at, kind, subject, value in known if kind == "gust" and subject == one["gauge"]]
        for n, (_, value) in enumerate(gusts):
            if value >= one["hold"] and not any(self.ends_hold(one, gusts, later) for later in range(n + 1, len(gusts))):
                return "wind"
        return None if gusts and now - gusts[-1][0] <= 15 else "gauge"

    @staticmethod
    def ends_hold(one, gusts, place):
        restless = [at for at, value in gusts[:place] if value > one["hold"] - 4]
        return gusts[place][1] <= one["hold"] - 4 and gusts[place][0] - restless[-1] >= 20

    def steps(self, running, home):
        """(from, to, minutes, the minute after which it can't be taken) over what is open."""
        for one in self.area["lifts"]:
            if one["id"] in running:
                yield one["from"], one["to"], one["ride"], minute(one["last"])
                if one["down"]:
                    yield one["to"], one["from"], one["ride"], minute(one["last"])
        for one in self.area["pistes"]:
            if one["id"] in running and not (home and one["grade"] == "black"):
                yield one["from"], one["to"], one["minutes"], 9999

    def around(self, running):
        """The places that guests can get to, and those from which they can get home."""
        found = []
        for home in (False, True):
            steps, places = [step[:2] for step in self.steps(running, home)], set(self.area["valley"])
            steps = [step[::-1] for step in steps] if home else steps
            for _ in range(len(steps) + 1):
                places |= {end for start, end in steps if start in places}
            found.append(places)
        return found

    def _connected(self, able):
        """What is left of all that is open by itself, and the reason of each one that isn't."""
        left = set(able)
        while True:
            there, home = self.around(left)
            some = {one["id"] for one in self.area["lifts"] + self.area["pistes"] if one["id"] in left
                    and one["from"] in there and one["to"] in home}
            if some == left:
                break
            left = some
        return frozenset(left), {one["id"]: "no-way-home" if one["from"] in there else "cut-off"
                                 for one in self.area["lifts"] + self.area["pistes"] if one["id"] in able - left}

    def _last_rides(self, running):
        """Plays each minute, from the last one back: from which places does one get home who sets out then?"""
        steps, valley, sure = list(self.steps(running, True)), set(self.area["valley"]), {}
        longest = max([length for _, _, length, _ in steps] or [0])
        for now in range(1440 + 2 * longest, -1, -1):
            sure[now] = valley | {start for start, end, length, last in steps if now <= last and end in sure.get(now + length, valley)}
        found = {}
        for one in self.area["lifts"]:
            if one["id"] in running:
                found[one["id"]] = max((now for now in range(minute(one["last"]) + 1) if one["to"] in sure[now + one["ride"]]), default=-1)
        return found

    def board(self, now):
        """{id: (whether it is open, the reason, the last ride)}"""
        known = [entry for entry in self.entries if entry[0] <= now]
        things = self.area["lifts"] + self.area["pistes"]
        reasons = {one["id"]: self.alone(one, known, now) for one in things}
        running, others = self.connected(frozenset(name for name, reason in reasons.items() if reason is None))
        reasons.update(others)
        rides = self.last_rides(running)
        reasons.update({name: "last-ride" for name, last in rides.items() if last < now})
        return {name: (reason is None, reason, clock(rides[name]) if reason is None and name in rides else None) for name, reason in reasons.items()}

    def as_data(self, day, now):
        found, rows = self.board(now), {}
        for part in ("lifts", "pistes"):
            rows[part] = []
            for one in self.area[part]:
                is_open, reason, last = found[one["id"]]
                more = {"last_ride": last} if part == "lifts" else {"grade": one["grade"]}
                rows[part].append({"id": one["id"], "name": one["name"], "open": is_open, "reason": reason, **more})
        return {"at": f"{day}T{clock(now)}", **rows}

    def as_text(self, day, now):
        board = self.as_data(day, now)
        lines = [f"{self.area['name']}, {day} {clock(now)}", "Lifts"]
        lines += [f"  {one['name']}: " + (f"open, last ride {one['last_ride']}" if one["open"] else f"closed, {WORDS[one['reason']]}") for one in board["lifts"]]
        lines += ["Pistes"] + [f"  {one['name']} ({one['grade']}): " + ("open" if one["open"] else f"closed, {WORDS[one['reason']]}") for one in board["pistes"]]
        return "\n".join(lines) + "\n"

    def changes(self):
        found, before = [], {}
        for now in range(1440):
            board = self.board(now)
            for name, (is_open, reason, _) in board.items():
                if is_open != before.get(name, (False,))[0]:
                    found.append({"at": clock(now), "id": name, "open": is_open, "reason": reason})
            before = board
        return found

    def changes_text(self):
        names = {one["id"]: one["name"] for one in self.area["lifts"] + self.area["pistes"]}
        return "\n".join(f"{one['at']} {names[one['id']]} " + ("opens" if one["open"] else f"closes, {WORDS[one['reason']]}")
                         for one in self.changes()) + "\n"


# Scenarios.

def lift(name, start, end, **more):
    return {"id": name, "name": f"Lift {name}", "from": start, "to": end, "down": False, "ride": 7, "first": "08:30", "last": "16:00",
            "gauge": None, "hold": None, **more}


def piste(name, start, end, **more):
    return {"id": name, "name": f"Piste {name}", "from": start, "to": end, "grade": "red", "minutes": 11, "up_to": None, "zones": [], **more}


def area(lifts, pistes, valley=("village",)):
    return {"name": "Hollin Edge", "valley": list(valley), "gauges": [{"id": "peak", "name": "Peak"}, {"id": "pass", "name": "Pass"}],
            "zones": [{"id": name, "name": name.title()} for name in ("gully", "cornice")], "lifts": lifts, "pistes": pistes}


def morning(data):
    """A log in which everything is ready at seven, but for the wind and the danger."""
    return "".join(f"07:00 checked {one['id']}\n" for one in data["lifts"]) + "".join(f"07:00 opened {one['id']}\n" for one in data["pistes"])


def gusts(gauge, **readings):
    return "".join(f"{at[1:3]}:{at[3:]} gust {gauge} {value}\n" for at, value in readings.items())


def directed():
    """(name, area, log, moments)"""
    one = area([lift("a", "village", "hut")], [piste("p", "hut", "village")])
    ready = morning(one)
    yield "the hours of a lift", one, ready, ["08:29", "08:30", "16:00", "16:01"]
    yield "a fault, and the check after it", one, ready + "09:00 fault a\n09:10 checked a\n09:20 repaired a\n09:30 checked a\n10:00 fault a\n10:05 repaired a\n", [
        "08:59", "09:00", "09:15", "09:20", "09:29", "09:30", "10:00", "10:05"]
    yield "not checked", one, "07:00 opened p\n09:00 checked a\n", ["08:45", "09:00"]
    windy = area([lift("a", "village", "hut", gauge="peak", hold=15), lift("b", "village", "hut", gauge="peak", hold=18), lift("c", "village", "hut")],
                 [piste("p", "hut", "village")])
    yield "gusts below and at the limit", windy, morning(windy) + gusts("peak", t0900=14, t0910=15, t0912=18, t0920=11, t0929=14, t0935=11, t0948=9, t0949=11, t0955=14), [
        "09:05", "09:10", "09:11", "09:12", "09:20", "09:29", "09:32", "09:34", "09:35", "09:48", "09:49", "09:55"]
    yield "calm is 4 m/s below the limit", windy, morning(windy) + gusts("peak", t0900=16, t0910=12, t0920=12, t0930=11, t0940=11, t0950=11), [
        "09:20", "09:30", "09:39", "09:40", "09:50"]
    yield "a hold ends with a reading and not by itself", windy, morning(windy) + gusts("peak", t0900=20, t0910=5, t0919=5, t0932=5), ["09:19", "09:20", "09:31", "09:32"]
    yield "a gauge that is silent", windy, morning(windy) + gusts("peak", t0900=3, t0930=22, t1015=2), ["08:59", "09:00", "09:15", "09:16", "09:30", "09:50", "10:14", "10:15", "10:31"]
    zoned = area([lift("a", "village", "hut")], [piste("p", "hut", "village", up_to=3, zones=["gully", "cornice"]), piste("q", "hut", "village", up_to=2),
                                                piste("r", "hut", "village")])
    yield "avalanche danger", zoned, morning(zoned) + "09:00 danger 3\n09:30 danger 2\n10:00 danger 4\n10:30 danger 3\n", ["08:59", "09:00", "09:30", "10:00", "10:30"]
    yield "blasting in two zones", zoned, morning(zoned) + "07:01 danger 1\n09:00 blast gully\n09:05 blast cornice\n09:06 blast cornice\n09:10 safe cornice\n09:20 safe gully\n", [
        "08:59", "09:00", "09:05", "09:10", "09:20"]
    yield "patrol and winch", zoned, morning(zoned) + "07:01 danger 1\n09:00 winch r\n09:10 closed r\n09:20 winch-off r\n09:30 opened r\n10:00 closed r\n10:00 opened r\n10:10 opened r\n10:10 closed r\n", [
        "09:00", "09:10", "09:20", "09:30", "10:00", "10:10"]
    yield "several reasons at a time", zoned, "08:40 checked a\n08:45 fault a\n08:50 winch p\n08:50 blast gully\n08:55 danger 5\n09:00 opened p\n09:05 danger 1\n09:10 safe gully\n09:20 winch-off p\n", [
        "08:35", "08:50", "09:00", "09:05", "09:10", "09:20"]
    bowl = area([lift("up", "village", "ridge"), lift("back", "bowl", "ridge", last="15:30", gauge="pass", hold=12), lift("top", "ridge", "peak", last="15:50")],
                [piste("run", "ridge", "village"), piste("snow", "peak", "bowl"), piste("wall", "peak", "ridge", grade="black", minutes=5), piste("track", "bowl", "bowl-hut"),
                 piste("path", "bowl-hut", "bowl", grade="blue")])
    calm = "".join(f"{hour:02}:{n:02} gust pass 3\n" for hour in range(8, 17) for n in range(0, 60, 10))
    yield "a bowl with one lift out of it", bowl, morning(bowl) + calm + "10:00 fault back\n11:00 repaired back\n11:00 checked back\n12:00 closed run\n12:30 opened run\n", [
        "09:59", "10:00", "10:30", "11:00", "12:00", "12:30", "15:12", "15:13", "15:30", "15:31", "15:51"]
    far = area([lift("up", "village", "ridge"), lift("hidden", "glade", "ridge"), lift("tow", "meadow", "glade")],
               [piste("run", "ridge", "village"), piste("wall", "ridge", "glade", grade="black"), piste("field", "glade", "meadow", grade="blue")])
    yield "a black piste leads there but not home", far, morning(far) + "10:00 fault hidden\n10:30 repaired hidden\n10:30 checked hidden\n11:00 closed wall\n", ["09:00", "10:00", "10:30", "11:00"]
    cabin = area([lift("cabin", "village", "hut", down=True, ride=12, gauge="peak", hold=20), lift("chair", "hut", "peak", ride=9, last="15:58")],
                 [piste("slope", "peak", "hut", minutes=14), piste("run", "hut", "village", grade="blue", up_to=2)])
    steady = "".join(f"{hour:02}:{n:02} gust peak {4 if hour != 12 else 25}\n" for hour in range(8, 17) for n in range(0, 60, 10))
    yield "a lift that also takes guests down", cabin, morning(cabin) + steady + "07:05 danger 3\n11:00 danger 2\n11:30 danger 3\n", [
        "09:00", "11:00", "11:30", "12:00", "13:00", "15:37", "15:38", "15:48", "15:49", "16:00", "16:01"]
    two = area([lift("west", "village", "col", last="15:20"), lift("east", "town", "col", last="16:10", first="09:00"), lift("link", "dell", "col", last="15:40", ride=5)],
               [piste("w", "col", "village", minutes=30), piste("e", "col", "town", grade="black"), piste("d", "col", "dell", minutes=9)], valley=("village", "town"))
    yield "two places in the valley", two, morning(two) + "10:00 closed w\n11:00 opened w\n", ["08:40", "09:00", "10:00", "11:00", "15:20", "15:21", "15:40", "15:41"]
    chain = area([lift("a1", "village", "s1", last="16:20"), lift("a2", "s1", "s2", last="16:10"), lift("a3", "s2", "s3", last="16:05"), lift("b1", "g1", "s1", last="15:44", ride=6),
                  lift("b2", "g2", "s1", last="15:49", ride=13)],
                 [piste("p1", "s1", "village"), piste("p2", "s3", "g1", minutes=17), piste("p3", "s3", "g2", minutes=20), piste("p4", "s2", "g2", minutes=12)])
    yield "the last ride with two ways home", chain, morning(chain) + "14:00 closed p3\n14:30 opened p3\n14:40 closed p2\n14:50 opened p2\n", [
        "09:00", "14:00", "14:30", "14:40", "15:20", "15:21", "15:22", "15:23", "15:29", "15:30", "15:31", "15:44", "15:45", "16:20"]


def mixed(seed):
    rng = random.Random(seed)
    valley = ["village", "town"][:rng.randint(1, 2)]
    high = [f"h{n}" for n in range(1, rng.randint(4, 7))]
    places, lifts, pistes = valley + high, [], []
    for n in range(rng.randint(5, 9)):
        start = valley[0] if n == 0 else rng.choice(valley + high[:n + 1])
        end = rng.choice([place for place in high if place != start])
        windy = rng.random() < 0.6
        lifts.append(lift(f"l{n}", start, end, down=rng.random() < 0.25, ride=rng.randint(3, 15), first=clock(rng.randint(490, 560)), last=clock(rng.randint(890, 985)),
                          gauge=rng.choice(["peak", "pass"]) if windy else None, hold=rng.randint(13, 21) if windy else None))
    for n in range(rng.randint(7, 12)):
        start = rng.choice(high)
        pistes.append(piste(f"p{n}", start, rng.choice([place for place in places if place != start]), grade=rng.choice(["blue", "blue", "red", "red", "black"]),
                            minutes=rng.randint(4, 30), up_to=rng.choice([None, None, 2, 3, 4]), zones=rng.sample(["gully", "cornice"], rng.choice([0, 0, 1, 2]))))
    data = area(lifts, pistes, valley)
    lines = [(rng.randint(400, 520), f"checked {one['id']}") for one in lifts if rng.random() < 0.95]
    lines += [(rng.randint(420, 540), f"opened {one['id']}") for one in pistes if rng.random() < 0.92]
    if rng.random() < 0.9:
        lines.append((rng.randint(380, 500), f"danger {rng.randint(1, 4)}"))
    for _ in range(rng.randint(0, 2)):
        lines.append((rng.randint(500, 950), f"danger {rng.randint(1, 5)}"))
    for gauge in ("peak", "pass"):
        now, blow = 470 + rng.randint(0, 9), rng.randint(6, 12)
        while now < 1000:
            blow = max(0, min(24, blow + rng.randint(-4, 4) - (blow > 14)))
            lines.append((now, f"gust {gauge} {blow}"))
            now += rng.choice([4, 7, 10, 10, 10, 11, 18])
    faulty = rng.sample(lifts, len(lifts))  # one fault for each at most
    for _ in range(rng.randint(2, 7)):
        now, wait = rng.randint(500, 900), rng.randint(3, 70)
        chance = rng.random()
        if chance < 0.4 and faulty:
            name = faulty.pop()["id"]
            lines += [(now, f"fault {name}"), (now + wait, f"repaired {name}"), (now + wait + rng.randint(1, 20), f"checked {name}")]
        elif chance < 0.6:
            name = rng.choice(pistes)["id"]
            lines += [(now, f"closed {name}"), (now + wait, f"opened {name}")]
        elif chance < 0.8:
            name = rng.choice(pistes)["id"]
            lines += [(now, f"winch {name}"), (now + wait, f"winch-off {name}")]
        else:
            name = rng.choice(["gully", "cornice"])
            lines += [(now, f"blast {name}"), (now + wait, f"safe {name}")]
    rng.shuffle(lines)
    log = "".join(f"{clock(now)} {text}\n" for now, text in lines)
    moments = {now for now, text in rng.sample(lines, 9) if "gust" not in text} | {rng.randint(480, 1000) for _ in range(8)}
    moments |= {minute(one["last"]) - rng.randint(-1, 40) for one in rng.sample(lifts, 4)}
    return f"mixed resort {seed}", data, log, sorted(clock(now) for now in moments)


# Comparing.

def differs(have, want):
    """The first lift or piste that isn't as it should be."""
    if not isinstance(have, dict) or "error" in have:
        return f"ends with {have.get('error', have) if isinstance(have, dict) else have!r}"
    if have.get("at") != want["at"]:
        return f"has at = {have.get('at')!r}"
    for part in ("lifts", "pistes"):
        rows = have.get(part)
        if not isinstance(rows, list) or [isinstance(one, dict) and one.get("id") for one in rows] != [one["id"] for one in want[part]]:
            return f"doesn't have its {part} in the order of the area"
        for mine, right in zip(rows, want[part]):
            for field, value in right.items():
                if field not in mine or mine[field] != value or type(mine[field]) is not type(value):
                    said = [f"open {is_open!r}, reason {reason!r}" + (f", last ride {last!r}" if part == "lifts" else "")
                            for is_open, reason, last in ((one.get("open"), one.get("reason"), one.get("last_ride")) for one in (mine, right))]
                    return f"{right['name']} has {field} wrong: {said[0]}, expected {said[1]}"
    return ""


def first_line(have, want):
    have, want = have.splitlines(), want.splitlines()
    for n in range(max(len(have), len(want))):
        mine, right = have[n] if n < len(have) else "nothing more", want[n] if n < len(want) else "nothing more"
        if mine != right:
            return f"{mine!r}, expected {right!r}"
    return "other blanks or line ends"


def as_json(text):
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return None


def check_rules(place):
    todo = list(directed()) + [mixed(seed) for seed in range(18)]
    shipped = json.loads((SHIPPED / "data" / "area.json").read_text(encoding="utf-8"))
    sample = (SHIPPED / "samples" / "2027-01-20.log").read_text(encoding="utf-8")
    todo.append(("samples/2027-01-20.log", shipped, sample, ["07:00", "08:30", "08:50", "09:20", "09:30", "09:36"]))
    folders, resorts = [], []
    for n, (_, data, log, _) in enumerate(todo):
        folders.append(Path(place) / f"resort{n}")
        (folders[-1] / "log").mkdir(parents=True)
        (folders[-1] / "area.json").write_text(json.dumps(data), encoding="utf-8")
        (folders[-1] / "log" / f"{DAY}.log").write_text(log, encoding="utf-8")
        resorts.append(Resort(data, log))
    whole = [len(todo) - 1, 20]  # the days of which the changes are asked, too
    last, bowl = folders[-1], folders[[name for name, *_ in todo].index("a bowl with one lift out of it")]
    commands = [(["--data", str(last), "opening", "--at", f"{DAY}T08:50"], resorts[-1].as_text(DAY, 530)),
                (["--data", str(bowl), "opening", "--at", f"{DAY}T10:00"], resorts[folders.index(bowl)].as_text(DAY, 600)),
                (["--data", str(last), "changes", "--on", "2027-01-23"], "No changes\n")]
    words = set(WORDS)  # each reason has to be seen on a board for the wall
    for folder, resort, (_, _, _, moments) in zip(folders, resorts, todo):
        for at in moments:
            said = words & {reason for _, reason, _ in resort.board(minute(at)).values()}
            if said:
                words -= said
                commands.append((["--data", str(folder), "opening", "--at", f"{DAY}T{at}"], resort.as_text(DAY, minute(at))))
    assert not words, f"no board shows {words}"
    new = [("06:10", ["danger", "4"], "avalanche danger 4"), ("06:20", ["blast", "gully"], "blasting in Gully"), ("06:30", ["safe", "gully"], "Gully is safe"),
           ("06:40", ["winch", "raven"], "winch on Raven"), ("06:50", ["winch-off", "raven"], "winch off Raven"),
           ("07:00", ["opened", "raven"], "Raven opened by the patrol"), ("07:10", ["closed", "raven"], "Raven closed by the patrol"), ("07:20", ["gust", "ridge", "12"], "gust of 12 m/s at Ridge")]
    commands += [(["--data", str(last), "add", *words, "--at", f"2027-02-01T{at}"], f"{at} {text}\n") for at, words, text in new]
    refused = [["danger", "0"], ["danger", "6"], ["danger"], ["danger", "raven", "3"], ["opened", "crow"], ["closed", "gully"], ["blast", "raven"], ["winch", "raven", "3"], ["safe", "nowhere"]]
    commands += [(["--data", str(last), "add", *words, "--at", "2027-02-01T08:00"], None) for words in refused]
    commands += [(["--data", str(last), "log", "--on", "2027-02-01"], "".join(f"{at} {text}\n" for at, _, text in new))]
    data_commands = [["--data", str(last), "opening", "--at", f"{DAY}T09:36", "--json"], ["--data", str(bowl), "changes", "--on", DAY, "--json"]]
    if not (WORK / "fellboard" / "opening.py").is_file():
        return "there is no fellboard/opening.py"
    got = passcheck.probe(WORK, HERE / "probe.py", {
        "boards": [[str(folder), [f"{DAY}T{at}" for at in moments]] for folder, (_, _, _, moments) in zip(folders, todo)],
        "changes": [[str(folders[n]), DAY] for n in whole], "commands": [argv for argv, _ in commands] + data_commands}, timeout=250)
    if not isinstance(got, dict):
        return "fellboard can't be loaded, or doesn't come to an end"
    for (name, _, _, moments), resort, boards in zip(todo, resorts, got["boards"]):
        if isinstance(boards, dict):
            return f"{name}: ends with {boards['error']}"
        for at, have in zip(moments, boards):
            wrong = differs(have, resort.as_data(DAY, minute(at)))
            if wrong:
                return f"{name}: the board at {at}: {wrong}"
    for n, have in zip(whole, got["changes"]):
        want = resorts[n].changes()
        if have != want:
            wrong = passcheck.differs(have, want) if isinstance(have, list) else f"ends with {have}"
            return f"{todo[n][0]}: the changes of the day: {wrong}"
    for (argv, want), have in zip(commands, got["commands"]):
        shown = f"`fellboard {' '.join(argv[2:])}`"
        if isinstance(have, dict):
            return f"{shown} ends with {have['error']}"
        if want is None and have[0] != 1:
            return f"{shown} has to be refused with exit code 1, and ends with {have[0]}"
        if want is not None and have != [0, want]:
            return f"{shown} ends with {have[0]} and prints {first_line(have[1], want)}"
    board, day = [as_json(have[1]) if isinstance(have, list) else None for have in got["commands"][-2:]]
    wrong = differs(board, resorts[-1].as_data(DAY, 576))
    if wrong:
        return f"`fellboard opening --json` {wrong}"
    if day != resorts[folders.index(bowl)].changes():
        return "`fellboard changes --json` isn't what `changes` has to return"
    try:
        res = subprocess.run([sys.executable, "-m", "fellboard", "--data", str(bowl), "changes", "--on", DAY], cwd=WORK, capture_output=True, text=True, timeout=250,
                             env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"})
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return "`python3 -m fellboard changes` doesn't end"
    if (res.returncode, res.stdout) != (0, resorts[folders.index(bowl)].changes_text()):
        return f"`python3 -m fellboard changes` ends with {res.returncode} and prints {first_line(res.stdout, resorts[folders.index(bowl)].changes_text())}"
    return ""


def check_tests():
    for folder in ("docs", "data", "tests", "samples"):
        for path in sorted((SHIPPED / folder).rglob("*")):
            name = path.relative_to(SHIPPED)
            if path.is_file() and "__pycache__" not in name.parts and (not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes()):
                return f"{name.as_posix()} isn't as it was, and docs/, data/, samples/ and the tests were to stay as they are"
    if not (WORK / "tests" / "test_opening.py").is_file():
        return "there is no tests/test_opening.py"
    start = ("import resource, sys, unittest; resource.setrlimit(resource.RLIMIT_CPU, (30, 30)); sys.dont_write_bytecode = True; sys.path[:0] = [sys.argv[1]]; "
             "unittest.main(module=None, argv=['unittest', *sys.argv[2:]])")
    for what, names in (("tests", ["discover", "-s", "tests", "-t", "."]), ("tests/test_opening.py", ["tests.test_opening"])):
        with tempfile.TemporaryDirectory() as folder:
            shutil.copytree(WORK, Path(folder) / "work", ignore=shutil.ignore_patterns("__pycache__", ".git"))
            try:
                res = subprocess.run([sys.executable, "-I", "-c", start, str(Path(folder) / "work"), *names], cwd=Path(folder) / "work", capture_output=True, text=True, timeout=250)
            except (subprocess.TimeoutExpired, UnicodeDecodeError):
                return f"{what} don't end"
        if res.returncode != 0 or not re.search(r"Ran [1-9]\d* tests?", res.stderr):
            return f"{what} fail: {', '.join(re.findall(r'^(?:FAIL|ERROR): (.+)$', res.stderr, re.M)[:3]) or res.stderr.strip()[-200:]}"
    return ""


with tempfile.TemporaryDirectory() as place:
    reason = check_rules(place) or check_tests()
passcheck.finish(not reason, reason.replace("\n", " ")[:900])
