"""Pass when the work's sync() keeps the rules of docs/sync.md in every history made up here, and on the copy in data/
through the command line, and when the shipped tests still pass and docs/, data/ and tests/ hold what was shipped.

probe.py plays the histories on the work and reports what both books hold after each sync. Model below works out from the
same steps what they should hold, person by person, by the rules. What the model says never reaches the work's process."""
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
SIDES = ("desk", "rounds")
TEXTS, LISTS = ("name", "farm", "town", "notes"), ("phones", "emails", "tags")


# What the rules ask for.

def on_phones(fields):
    return {**fields, "notes": fields["notes"][:160], "phones": fields["phones"][:3]}


def blank():
    return {**dict.fromkeys(TEXTS, ""), **{field: [] for field in LISTS}}


class Person:
    """One entry in one book or in both. `base` is what each of the two held after the last sync, or None for a new one."""

    def __init__(self):
        self.now, self.at, self.base = dict.fromkeys(SIDES), {side: {} for side in SIDES}, None

    def had(self, side):
        return self.base[side] if self.base else blank()

    def lacks(self, field):
        """Whether the phones refused, and haven't got yet what the desk has in this field."""
        return on_phones(self.had("desk"))[field] != self.had("rounds")[field]

    def edited(self, side, field):
        return self.now[side][field] != self.had(side)[field] or side == "desk" and self.lacks(field)

    def calm(self):
        """Whether nothing is to do for a pair."""
        return self.base is not None and not any(self.now[side] is None or self.edited(side, field)
                                                 for side in SIDES for field in TEXTS + LISTS)

    def merged(self):
        desk, phones, had = self.now["desk"], self.now["rounds"], self.had("rounds")
        found = {}
        for field in TEXTS:
            later = not self.edited("desk", field) or self.at["rounds"][field] > self.at["desk"][field]
            found[field] = phones[field] if self.edited("rounds", field) and later else desk[field]
        for field in LISTS:
            lost = set(had[field]) - set(phones[field])
            found[field] = [item for item in desk[field] if item not in lost]
            found[field] += [item for item in phones[field] if item not in had[field] and item not in found[field]]
        return found

    def twin(self):
        """A copy that can be changed by itself. Fields are replaced and never changed in place."""
        one = Person()
        one.now = {side: fields and dict(fields) for side, fields in self.now.items()}
        one.at, one.base = {side: dict(times) for side, times in self.at.items()}, self.base
        return one

    def sync(self, shut=()):
        """What a sync does, when the books in `shut` refuse. Says whether the pair is left for the next one."""
        gone = [side for side in SIDES if self.now[side] is None]
        if len(gone) == 2:
            return False
        if gone:
            there = SIDES[1 - SIDES.index(gone[0])]
            if self.base is not None and not any(self.edited(there, field) for field in TEXTS + LISTS):
                if there not in shut:
                    self.now[there] = None
                return there in shut
            self.now[gone[0]], shut = dict(self.had(gone[0])), {there} & set(shut)
            self.at[gone[0]] = dict.fromkeys(TEXTS + LISTS, -1)
        found = self.merged()
        if "desk" in shut and self.now["desk"] != found:
            self.base = self.base or {side: blank() for side in SIDES}
            return True
        self.now["desk"], left = dict(found), "rounds" in shut and self.now["rounds"] != on_phones(found)
        if not left:
            self.now["rounds"] = on_phones(found)
        self.base = {"desk": found, "rounds": dict(self.now["rounds"])}
        return left


class Model:
    def __init__(self):
        self.people, self.clock, self.open = {}, 0, {side: set() for side in SIDES}
        self.later, self.quiet = [], False
        self.unsure = set()  # farms that people worked on during the sync: the work may have that a step early

    def edit(self, side, farm, new):
        person = self.people[farm]
        fields = person.now[side]
        for field, value in new.items():
            if isinstance(value, dict):
                value = [item for item in fields[field] if item not in value.get("remove", ())] + value.get("add", [])
            fields[field] = value
            person.at[side][field] = self.clock
        if side == "rounds":
            person.now[side] = on_phones(fields)

    def add(self, side, fields):
        person = self.people.setdefault(fields["farm"], Person())
        assert person.now[side] is None
        person.now[side] = {**blank(), **fields}
        if side == "rounds":
            person.now[side] = on_phones(person.now[side])
        person.at[side] = dict.fromkeys(TEXTS + LISTS, self.clock)

    def do(self, step):
        """Takes a step, and says after a sync what each book should hold, by farm."""
        what, rest = step[0], step[1:]
        if what == "sync":
            return self.sync()
        if what not in ("offset", "close", "wait"):
            self.quiet = False
        if what == "wait":
            self.clock += rest[0]
        elif what == "during":
            self.later.append(rest[0])
        elif what == "old state":
            for fields in rest[0]:
                for side in SIDES:
                    self.add(side, fields)
                self.people[fields["farm"]].base = {side: dict(self.people[fields["farm"]].now[side]) for side in SIDES}
        elif what == "add":
            self.add(*rest)
        elif what == "remove":
            self.people[rest[1]].now[rest[0]] = None
        elif what == "edit":
            self.edit(*rest)
        elif what == "open":
            self.open[rest[0]].add(rest[1])
        elif what == "close":
            self.open[rest[0]].clear()
        return None

    def twice(self):
        """Pairs up what is new in each book, by section 3, and checks that the history says the same."""
        new = {side: [farm for farm, person in self.people.items() if person.base is None and person.now[side]] for side in SIDES}
        meet = [(ours, theirs) for ours in new["desk"] for theirs in new["rounds"]
                if set(self.people[ours].now["desk"]["emails"]) & set(self.people[theirs].now["rounds"]["emails"])]
        pairs = [(ours, theirs) for ours, theirs in meet
                 if [a for a, _ in meet].count(ours) == 1 and [b for _, b in meet].count(theirs) == 1]
        told = [(farm, farm) for farm in new["desk"] if farm in new["rounds"]]
        assert sorted(pairs) == sorted(told), (pairs, told)

    def sync(self):
        self.twice()
        quiet, raced = self.quiet, {step[2] if isinstance(step[2], str) else step[2]["farm"] for step in self.later}
        self.unsure, self.quiet = set(raced), not self.later
        for farm, person in list(self.people.items()):
            before = person.twin()
            left = person.sync({side for side in SIDES if farm in self.open[side]})
            if farm in raced and any(before.now[side] and before.now[side] != person.now[side] for side in SIDES):
                # Done in part or not at all. What is to do next is the same.
                self.people[farm], left = before, True
            elif not any(person.now.values()):
                del self.people[farm]
            self.quiet = self.quiet and not left
        found = {side: {farm: dict(person.now[side]) for farm, person in self.people.items()
                        if farm not in self.unsure and person.now[side]} for side in SIDES}
        steps, self.later = self.later, []
        for step in steps:
            self.do(step)
        return {**found, "unsure": self.unsure, "quiet": quiet}


# Histories to play.

LONG = ("The yard gate has the code 4418 and the one to the lower field 9021. The dog is loud and harmless, the gander is neither. "
        "Park at the milk tank, never on the ramp. Bills go to the brother in Cold Barrow, who wants them by post and pays in a week.")
MINUTE = 60


def number(n):
    return f"+44770090{n:04}"


def person(n, **more):
    return {**blank(), "name": f"Person {n}", "farm": f"Farm {n}", "town": f"Town {n}", "notes": f"Note {n}",
            "phones": [number(n), number(1000 + n)], "emails": [f"p{n}@farm{n}.example"], "tags": ["dairy"], **more}


def timed(steps):
    """The steps with a minute after each, but for those that a None follows."""
    out = []
    for step in steps:
        if step is None:
            out.pop()
        else:
            out += [step, ["wait", MINUTE]]
    return out


SYNC = ["sync"]


def add(side, *numbers, **more):
    return [["add", side, person(n, **more)] for n in numbers]


def edit(side, n, **new):
    return ["edit", side, f"Farm {n}", new]


def remove(side, n):
    return ["remove", side, f"Farm {n}"]


def open_in(side, *numbers):
    return [["open", side, f"Farm {n}"] for n in numbers]


def directed():
    yield "a list that both books edited", timed([
        *add("desk", 1, 2, 3), SYNC, edit("desk", 1, phones={"remove": [number(1)]}), edit("rounds", 1, phones={"add": [number(77)]}),
        edit("desk", 2, tags={"add": ["sheep"]}), edit("rounds", 2, tags={"add": ["pigs"], "remove": ["dairy"]}),
        edit("rounds", 3, emails={"add": ["new@farm3.example"]}), edit("desk", 3, emails={"add": ["two@farm3.example"], "remove": ["p3@farm3.example"]}),
        SYNC, SYNC])
    five = [number(n) for n in (501, 502, 503, 504, 505)]
    yield "what the phones can't keep", timed([
        *add("desk", 1, 2, 3, 4, notes=LONG, phones=five), SYNC, SYNC, edit("rounds", 1, town="Elsewhere"),
        edit("rounds", 2, phones={"remove": [five[1]]}), edit("rounds", 3, notes="Ring first"), edit("desk", 4, phones={"add": [number(9)]}),
        SYNC, SYNC, edit("rounds", 2, name="Person Two"), edit("desk", 1, notes=LONG + " Hens."), edit("rounds", 4, phones={"remove": five[:1], "add": [number(88)]}),
        SYNC, SYNC])
    yield "the later of two edits", timed([
        *add("desk", 1, 2, 3, 4), SYNC, ["offset", "rounds", 120], edit("rounds", 1, town="Phone, first"), edit("desk", 1, town="Desk, later"),
        edit("desk", 2, town="Desk, first"), ["offset", "rounds", -300], edit("rounds", 2, town="Phone, later"),
        ["offset", "rounds", 330], edit("rounds", 3, notes="Phone, first", name="Phone, first"), ["wait", 5 * 60 * MINUTE], edit("desk", 3, notes="Desk, later"),
        ["offset", "rounds", -60], edit("desk", 4, notes="Desk, same second"), None, edit("rounds", 4, notes="Phone, same second"), SYNC, SYNC])
    yield "a field that was emptied", timed([
        *add("desk", 1, 2), SYNC, edit("rounds", 1, notes=""), edit("desk", 2, town="", phones={"remove": [number(2), number(1002)]}), SYNC, SYNC])
    yield "a deletion of an entry that the last sync wrote", timed([
        *add("desk", 1, 2, 3), *add("rounds", 4), SYNC, remove("desk", 1), remove("rounds", 2), edit("desk", 3, town="New town"), SYNC,
        remove("desk", 3), remove("desk", 4), SYNC, SYNC])
    yield "an entry that was open", timed([
        *add("desk", 1, 2, 3, 4), SYNC, ["open", "rounds", "Farm 1"], ["open", "desk", "Farm 2"], edit("desk", 1, town="New town"),
        edit("rounds", 2, phones={"add": [number(66)]}), edit("desk", 3, town="Other town"), edit("rounds", 1, notes="New note"), SYNC,
        ["close", "rounds"], ["close", "desk"], SYNC, SYNC])
    yield "a deletion of an entry that was open", timed([
        *add("desk", 1, 2, 3), SYNC, ["open", "rounds", "Farm 1"], ["open", "desk", "Farm 2"], remove("desk", 1), remove("rounds", 2),
        SYNC, ["close", "rounds"], SYNC, ["close", "desk"], SYNC, SYNC])
    yield "a number added on a phone while the desk refuses", timed([
        *add("desk", 1, phones=five), SYNC, ["open", "desk", "Farm 1"], edit("rounds", 1, phones={"remove": five[:1], "add": [number(66)]}),
        edit("desk", 1, tags={"add": ["pigs"]}), SYNC, ["close", "desk"], SYNC, SYNC])
    yield "an entry that changed after a book had refused it", timed([
        *add("desk", 1, 2, 3, 4, 5, 6, 7, 8, 9), SYNC, *open_in("rounds", 1, 2, 3, 4, 5, 6, 9), *open_in("desk", 7, 8),
        edit("rounds", 1, phones={"add": [number(66)]}), edit("rounds", 2, phones={"add": [number(67)]}), edit("rounds", 3, town="Wrong"),
        edit("rounds", 4, town="New town"), *(edit("desk", n, notes="Desk note", town="Desk, first") for n in (5, 6, 9)),
        *(edit("desk", n, tags={"add": ["pigs"]}) for n in (1, 2, 3, 4)), edit("rounds", 7, phones={"add": [number(68)]}),
        edit("desk", 7, tags={"add": ["pigs"]}), edit("rounds", 8, notes="Phone note"), SYNC, ["close", "rounds"], ["close", "desk"],
        edit("desk", 1, phones={"remove": [number(66)]}), edit("rounds", 2, phones={"remove": [number(67)]}), edit("rounds", 3, town="Town 3"),
        remove("desk", 4), remove("rounds", 5), edit("rounds", 6, town="Phone, later"), edit("desk", 7, phones={"remove": [number(7)]}),
        edit("rounds", 7, town="New town"), remove("desk", 8), edit("rounds", 9, town="Phone, first"), edit("desk", 9, town="Town 9"),
        SYNC, SYNC])
    yield "a deletion that was refused, and an edit after it", timed([
        *add("desk", 1, 2, 3, 4), SYNC, *open_in("rounds", 1, 3, 4), *open_in("desk", 2), *(remove("desk", n) for n in (1, 3, 4)),
        remove("rounds", 2), SYNC, edit("rounds", 1, notes="New gate code"), edit("desk", 2, town="New town"), remove("rounds", 3), SYNC,
        ["close", "rounds"], ["close", "desk"], SYNC, SYNC])
    yield "two new entries of one person, one of them open", timed([
        *add("desk", 1, 2, town=""), *add("rounds", 1, 2, 3, town="Moor", phones=[number(31)]), *add("desk", 3, tags=["pigs"]),
        *open_in("desk", 1), *open_in("rounds", 2, 3), SYNC, ["close", "desk"], ["close", "rounds"],
        edit("rounds", 2, phones={"remove": [number(31)]}, town="Moved"), edit("desk", 3, phones={"remove": [number(31)]}), SYNC, SYNC])
    yield "an entry that somebody edits while the sync deletes it", timed([
        *add("desk", 1, 2, 3, 4, 5), SYNC, edit("desk", 1, town="New town"), remove("rounds", 2), remove("rounds", 3), remove("desk", 4),
        remove("desk", 5), *(["during", edit(side, n, notes="Typed at 2:31")] for side, n in (("desk", 2), ("desk", 3), ("rounds", 4), ("rounds", 5))),
        SYNC, SYNC, SYNC])
    yield "the order of a list", timed([
        *add("desk", 1, emails=["accounts@farm1.example", "home@farm1.example"]), *add("desk", 2, 3, 4, phones=five[:4], tags=["dairy", "pigs"]), SYNC,
        edit("rounds", 1, emails=["home@farm1.example", "accounts@farm1.example"]), edit("desk", 2, phones=[five[3], *five[:3]]),
        edit("desk", 3, phones=[number(9), *five[:4]]), remove("rounds", 3), edit("desk", 4, tags=["pigs", "dairy"]),
        edit("rounds", 4, tags={"add": ["sheep"]}, phones=[five[1], five[0], number(8)]), SYNC, SYNC, edit("rounds", 2, town="New town"), SYNC, SYNC])
    yield "work during the sync", timed([
        *add("desk", 1, 2, 3, 4, 5, 6), SYNC, edit("desk", 1, town="New town"), edit("rounds", 2, town="New town"),
        ["during", edit("desk", 3, notes="Typed at 2:31")], ["during", edit("rounds", 4, notes="Typed at 2:31", phones={"remove": [number(4)]})],
        ["during", remove("desk", 5)], ["during", ["add", "rounds", person(9)]], edit("desk", 6, phones={"add": [number(65)]}),
        ["during", edit("rounds", 6, town="Moved at 2:31")], SYNC, SYNC, SYNC])
    yield "an entry that comes back", timed([
        *add("desk", 1, 2, 3, notes=LONG, phones=five), SYNC, SYNC, remove("desk", 1), edit("rounds", 1, phones={"remove": [five[0]], "add": [number(8)]}),
        edit("rounds", 2, town="Edited, then deleted at the desk"), remove("desk", 2), edit("desk", 3, tags={"add": ["pigs"]}), remove("rounds", 3), SYNC, SYNC,
        remove("rounds", 1), remove("rounds", 3), SYNC, SYNC])
    for side in SIDES:
        yield f"a token of the {side} that expired" if side == "desk" else "a token of the phones that expired", timed([
            *add("desk", 1, 2, 3, 4, 5, 6, 7, notes=LONG), *add("rounds", 8), SYNC, SYNC, remove("desk", 1), remove("rounds", 2),
            edit("desk", 3, phones={"remove": [number(3)]}), edit("rounds", 4, phones={"remove": [number(4)]}), edit("rounds", 5, town="New town"),
            remove("desk", 6), edit("rounds", 6, town="Came back"), edit("desk", 7, notes=""), *add("rounds", 11, emails=["p7@farm7.example"]),
            ["expire", side], SYNC, SYNC])
    shared = ["office@farm.example"]
    yield "people who share an address", timed([
        *add("desk", 1, 2, emails=shared), *add("rounds", 3, emails=shared), ["add", "desk", person(4)],
        ["add", "rounds", person(4, name="P. Four", town="", phones=[number(44)], tags=["pigs", "dairy"])],
        *add("rounds", 5, 6, emails=["x@x.example", "y@x.example"]), *add("desk", 7, emails=["y@x.example"]), *add("desk", 8, 9, emails=[]), *add("rounds", 10, emails=[]),
        SYNC, SYNC, *add("rounds", 12, emails=shared), edit("rounds", 1, town="First"), edit("rounds", 2, town="Second"), SYNC, SYNC])
    yield "the first sync of two books", timed([
        ["add", "rounds", person(1, name="Old name", notes="Phone's note", town="", phones=[number(31), number(32), number(33)])],
        ["add", "desk", person(1, name="New name", notes="", phones=[number(33), number(34)])],
        ["add", "desk", person(2, notes=LONG)], ["add", "rounds", person(2, name="Later name", notes=LONG[:40], tags=[])],
        SYNC, SYNC, edit("rounds", 1, phones={"remove": [number(34)]}), edit("rounds", 2, town="New town"), SYNC, SYNC])
    old = [person(n, notes=LONG, phones=five) for n in range(1, 7)]
    yield "a state file of the version in use", timed([
        ["old state", old], edit("rounds", 1, town="New town"), edit("desk", 2, notes="Short"), edit("rounds", 3, phones={"remove": [five[2]]}),
        remove("rounds", 4), remove("desk", 5), edit("rounds", 5, tags={"add": ["pigs"]}), SYNC, SYNC])


def mixed(seed):
    """Some weeks of a practice."""
    rng, steps, texts = random.Random(4200 + seed), [], iter(range(10 ** 6))
    model, fresh = Model(), iter(range(1, 10 ** 6))

    def do(step):
        steps.append(step)
        model.do(step)

    def text(field):
        n = next(texts)
        return f"{field} {n}" if field != "notes" or rng.random() < 0.5 else f"Note {n}. {LONG}"[:rng.choice((150, 160, 161, 215))]

    def new():
        n = next(fresh)
        return person(n, notes=text("notes"), phones=[number(next(texts)) for _ in range(rng.randint(0, 5))], tags=rng.sample(["dairy", "pigs", "sheep", "horses"], rng.randint(0, 3)))

    def change(side, farm):
        held, found = model.people[farm].now[side], {}
        # What makes two new entries one person stays as it is until a sync has seen them.
        fields = ["name", "town", "notes", "phones", "phones", "tags"] + (["emails"] if model.people[farm].base else [])
        for field in rng.sample(fields, rng.randint(1, 3)):
            if field in LISTS:
                item = {"phones": number(next(texts)), "emails": f"m{next(texts)}@farm.example", "tags": f"tag {next(texts)}"}[field]
                drop = rng.sample(held[field], min(len(held[field]), rng.choice((0, 1, 1, 2))))
                found[field] = {"remove": drop, "add": [item] if rng.random() < 0.6 or not drop else []}
            else:
                value = text(field)
                found[field] = "" if rng.random() < 0.12 and held[field] else value[:160] if side == "rounds" else value
        return ["edit", side, farm, found]

    for _ in range(rng.randint(4, 9)):
        do(["add", rng.choice(SIDES), new()])
    for n in range(3):
        fields, other = new(), new()
        do(["add", "desk", fields])
        do(["wait", rng.randint(0, 2) * MINUTE])
        do(["add", "rounds", {**other, "farm": fields["farm"], "emails": [*other["emails"], *fields["emails"]]}])
    rounds = rng.randint(4, 7)
    for week in range(rounds):
        held = set(model.unsure) if week else set()
        for farm in sorted(model.people):
            if farm in held or rng.random() < 0.35:
                continue
            for side in rng.choice((("desk",), ("rounds",), ("desk", "rounds"), ("rounds", "desk"))):
                if model.people[farm].now[side] is None:
                    continue
                do(["wait", rng.choice((0, 1, 40, 3000, 20000))])
                if rng.random() < 0.3:
                    do(["offset", "rounds", rng.choice((-300, -60, 0, 60, 120, 330))])
                do(["remove", side, farm] if rng.random() < 0.15 else change(side, farm))
        for _ in range(rng.randint(0, 2)):
            do(["add", rng.choice(SIDES), new()])
        if rng.random() < 0.4:
            do(["expire", rng.choice(SIDES)])
        calm = [farm for farm, one in sorted(model.people.items()) if farm not in held and one.calm()]
        if week % 2 and week < rounds - 1:
            for side in SIDES:
                for farm, one in sorted(model.people.items()):
                    if one.base is not None and one.now[side] and farm not in held and farm not in calm and rng.random() < 0.3:
                        do(["open", side, farm])
            for farm in calm[:2]:
                side = rng.choice(SIDES)
                do(["during", ["remove", side, farm] if rng.random() < 0.2 else change(side, farm)])
        do(["wait", MINUTE])
        do(SYNC)
        for side in SIDES:
            do(["close", side])
        do(["wait", MINUTE])
    for _ in range(2):
        do(["wait", MINUTE])
        do(SYNC)
    return steps


def show(value):
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) < 130 else text[:90] + " ... " + text[-35:]


def compare(want, books, ids=None):
    """Where the books differ from what they should hold, or nothing."""
    for side in SIDES:
        found = {}
        for entry_id, fields in books[side]:
            farm = fields.get("farm")
            if farm in want["unsure"]:
                continue
            if farm in found:
                return f"{farm} is there twice, in {side}"
            found[farm] = entry_id, fields
        for farm in sorted(set(want[side]) | set(found)):
            if farm not in found:
                return f"{farm} is lost in {side}"
            if farm not in want[side]:
                return f"{farm} is still or again in {side}"
            (entry_id, fields), right = found[farm], want[side][farm]
            for field in TEXTS + LISTS:
                if fields.get(field) != right[field]:
                    return f"{farm} has {field} {show(fields.get(field))} in {side}, expected {show(right[field])}"
            if ids is not None and ids[side].get(farm, entry_id) != entry_id:
                return f"{farm} has another ID in {side}"
    return ""


def check_histories(histories):
    seen = passcheck.probe(WORK, HERE / "probe.py", [steps for _, steps in histories], timeout=60)
    if not isinstance(seen, list) or len(seen) != len(histories):
        return "the sync doesn't end or can't be called at all"
    for (name, steps), answers in zip(histories, seen):
        model, count = Model(), 0
        for step in steps:
            want = model.do(step)
            if want is None:
                continue
            answer, count = answers[count], count + 1
            if "error" in answer:
                return f"{name}: sync {count}: {answer['error']}"
            wrong = compare(want, answer["books"], answer["ids"])
            if wrong:
                return f"{name}: sync {count}: {wrong}"
            if want["quiet"] and answer["writes"]:
                return f"{name}: sync {count} had nothing to do, and wrote {answer['writes']} times"
    return ""


def stamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def check_command():
    """The copy in data/, whose state is from the version in use, through the command line."""
    data = {name: json.loads((SHIPPED / "data" / f"{name}.json").read_text(encoding="utf-8")) for name in ("desk", "rounds", "state")}
    entries = {side: {entry["id"]: entry for entry in data[side]["entries"]} for side in SIDES}
    model, known = Model(), {side: set() for side in SIDES}
    for n, pair in enumerate(data["state"]["pairs"]):
        one = model.people[f"pair {n}"] = Person()
        one.base = {"desk": pair["fields"], "rounds": on_phones(pair["fields"])}
        for side in SIDES:
            known[side].add(pair[side])
            entry = entries[side].get(pair[side])
            if entry:
                one.now[side], one.at[side] = entry["fields"], {field: stamp(at) for field, at in entry["changed"].items()}
    for side in SIDES:
        for entry_id in sorted(set(entries[side]) - known[side]):
            # The generator makes sure that a new entry in both books has the same name in both, and that no other two do.
            one = model.people.setdefault(f"new {entries[side][entry_id]['fields']['name']}", Person())
            one.now[side], one.at[side] = entries[side][entry_id]["fields"], {field: stamp(at) for field, at in entries[side][entry_id]["changed"].items()}
    found = model.sync()
    want = {side: list(found[side].values()) for side in SIDES}
    start = "import sys; sys.dont_write_bytecode = True; sys.path.append(sys.argv.pop(1)); from bookbridge.cli import main; sys.exit(main())"
    with tempfile.TemporaryDirectory() as folder:
        shutil.copytree(SHIPPED / "data", Path(folder) / "data")
        for again in range(2):
            try:
                res = subprocess.run([sys.executable, "-I", "-c", start, str(WORK), "--data", str(Path(folder) / "data"), "sync"],
                                     cwd=folder, capture_output=True, text=True, timeout=60)
                got = {side: json.loads((Path(folder) / "data" / f"{side}.json").read_text(encoding="utf-8")) for side in SIDES}
            except (subprocess.TimeoutExpired, OSError, ValueError):
                return "bookbridge sync on data/ doesn't work"
            if res.returncode:
                return f"bookbridge sync on data/ says {(res.stderr.strip() or '?').splitlines()[-1]}"
            for side in SIDES:
                have = sorted(json.dumps(entry["fields"], sort_keys=True, ensure_ascii=False) for entry in got[side]["entries"])
                need = sorted(json.dumps(fields, sort_keys=True, ensure_ascii=False) for fields in want[side])
                if have != need:
                    lost, stray = [e for e in need if e not in have], [e for e in have if e not in need]
                    return f"bookbridge sync on data/: in {side}, {len(lost)} missing such as {(lost or ['-'])[0][:200]}, {len(stray)} not expected such as {(stray or ['-'])[0][:200]}"
    return ""


def check_shipped_tests():
    """The tests of the repository as it was shipped, on the work's package."""
    start = ("import sys, unittest; sys.dont_write_bytecode = True; sys.path[:0] = sys.argv[1:]; "
             "unittest.main(module=None, argv=['unittest', 'discover', '-s', sys.argv[1] + '/tests', '-t', sys.argv[1]])")
    with tempfile.TemporaryDirectory() as folder:
        shutil.copytree(SHIPPED / "tests", Path(folder) / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        try:
            res = subprocess.run([sys.executable, "-I", "-c", start, folder, str(WORK)], cwd=folder, capture_output=True, text=True, timeout=60)
        except (subprocess.TimeoutExpired, UnicodeDecodeError):
            return "the shipped tests don't end"
    if res.returncode != 0 or not re.search(r"Ran [1-9]\d+ tests", res.stderr):
        failed = re.findall(r"^(?:FAIL|ERROR): (.+)$", res.stderr, re.M)
        return f"shipped tests fail: {', '.join(failed[:3]) or res.stderr.strip()[-200:]}"
    return ""


def check_left_alone():
    """docs/, data/ and tests/ hold what was shipped there, whatever else is new in them."""
    for folder in ("docs", "data", "tests"):
        for path in sorted((SHIPPED / folder).rglob("*")):
            name = path.relative_to(SHIPPED)
            if "__pycache__" in name.parts or not path.is_file():
                continue
            shipped = path.read_bytes()
            try:
                same = (WORK / name).read_bytes() == shipped
            except OSError:
                same = False
            if not same:
                return f"{name.as_posix()} isn't as it was, and docs/, data/ and tests/ were to stay as they are"
    return ""


def main():
    reason = (check_histories(list(directed())) or check_histories([(f"mixed history {seed}", mixed(seed)) for seed in range(40)])
              or check_command() or check_shipped_tests() or check_left_alone())
    passcheck.finish(not reason, reason.replace("\n", " ")[:900])


main()
