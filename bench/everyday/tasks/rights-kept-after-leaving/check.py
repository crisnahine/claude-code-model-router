"""Pass when the work's Gatehouse answers some 30,000 questions, put between changes of made-up directories, as
docs/access-rules.md says, reads the directory no more often than docs/caching.md allows, still passes the shipped tests,
and leaves the files alone that the brief says to leave. The key is `World`, which keeps no cache: it works each answer
out from what the changes have left."""
import copy
import importlib.util
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

KEPT = ("docs", "data", "support", "tests")  # what the brief says to leave as it is
START = 1_796_371_200
HOUR = 3600
ROLES = ("reader", "editor", "owner")
NEEDS = {"read": 0, "comment": 0, "write": 1, "delete": 1, "share": 2}


# The rules -----------------------------------------------------------------------------------------------------------

class World:
    """A directory as docs/service-api.md describes a snapshot, with every field there."""

    def __init__(self, data):
        self.data = data
        self.people, self.groups, self.folders = data["people"], data["groups"], data["folders"]
        self.reached = {}  # what `up` has found since the last change

    def up(self, group):
        """The group and all that it's nested in."""
        if group not in self.reached:
            found, ahead = set(), [group]
            while ahead:
                one = ahead.pop()
                if one not in found:
                    found.add(one)
                    ahead += [g for g, x in self.groups.items() if one in x["subgroups"]]
            self.reached[group] = found
        return self.reached[group]

    def counts_in(self, person, now):
        own = {g for g, x in self.groups.items()
               if person in x["members"] and (x["members"][person] is None or now < x["members"][person])}
        return own if self.people[person]["guest"] else {h for g in own for h in self.up(g)}

    def grants_on(self, folder):
        """[(principal, role)] on the folder and further up, as far as it takes them over."""
        f = self.folders[folder]
        return list(f["grants"].items()) + (self.grants_on(f["parent"]) if f["parent"] and not f["closed"] else [])

    def upwards(self, folder):
        """The folder and all that it's in, whether closed or not."""
        parent = self.folders[folder]["parent"]
        return {folder} | (self.upwards(parent) if parent else set())

    def role(self, now, person, folder):
        if self.people[person]["suspended"]:
            return None
        own = {f"person:{person}"} | {f"group:{g}" for g in self.counts_in(person, now)}
        return max((r for p, r in self.grants_on(folder) if p in own), key=ROLES.index, default=None)

    def may(self, now, person, action, folder):
        role = self.role(now, person, folder)
        return role is not None and ROLES.index(role) >= NEEDS[action]

    def groups_of(self, now, person):
        return sorted(self.counts_in(person, now))

    def people_in(self, now, group):
        return sorted(p for p in self.people if group in self.counts_in(p, now))

    def who_may_open(self, now, folder):
        found = {p: self.role(now, p, folder) for p in sorted(self.people)}
        return {p: r for p, r in found.items() if r}

    def change(self, method, arguments):
        self.reached = {}
        getattr(self, method)(*arguments)

    def join(self, person, group, until=None):
        self.groups[group]["members"][person] = until

    def leave(self, person, group):
        del self.groups[group]["members"][person]

    def create_group(self, group, title):
        self.groups[group] = {"title": title, "members": {}, "subgroups": []}

    def delete_group(self, group):
        del self.groups[group]
        for x in self.groups.values():
            x["subgroups"] = [g for g in x["subgroups"] if g != group]
        for f in self.folders.values():
            f["grants"].pop(f"group:{group}", None)

    def nest(self, child, parent):
        if child not in self.groups[parent]["subgroups"]:
            self.groups[parent]["subgroups"].append(child)

    def unnest(self, child, parent):
        self.groups[parent]["subgroups"].remove(child)

    def grant(self, principal, folder, role):
        self.folders[folder]["grants"][principal] = role

    def revoke(self, principal, folder):
        del self.folders[folder]["grants"][principal]

    def close(self, folder, closed=True):
        self.folders[folder]["closed"] = closed

    def suspend(self, person):
        self.people[person]["suspended"] = True

    def reinstate(self, person):
        self.people[person]["suspended"] = False

    def units(self):
        return sorted(g for g in self.groups if g.startswith("unit-"))

    def sync(self, export):
        units = {u["id"]: u for u in export["units"]}
        for gone in set(self.units()) - set(units):
            self.delete_group(gone)
        for unit in units.values():
            if unit["id"] not in self.groups:
                self.create_group(unit["id"], unit["title"])
        for unit in units.values():
            group = self.groups[unit["id"]]
            group["subgroups"] = [u for u in units if units[u]["parent"] == unit["id"]]
            guests = {p: end for p, end in group["members"].items() if self.people[p]["guest"]}
            group["members"] = {**guests, **{p: None for p in unit["staff"] if p in self.people}}
        for person, p in self.people.items():
            if not p["guest"]:
                p["suspended"] = not any(person in u["staff"] for u in units.values())


# The stories ---------------------------------------------------------------------------------------------------------

ANY = "any"  # stands for an answer that isn't graded
ON_THE_SERVER = {"join": "put_member", "leave": "remove_member", "nest": "put_subgroup", "unnest": "remove_subgroup",
                 "grant": "put_grant", "revoke": "remove_grant"}  # each takes the first two arguments the other way round
STAFF, GUESTS = [f"p{n}" for n in range(8)], ["g0", "g1", "g2"]
GROUPS, FOLDERS = ["crew", "dig", "east", "fell", "gate", "hill"], ["top", "plans", "photos", "permits", "safe"]


def made_up(rng, units=0, ends=False):
    """A small firm. A group is nested only in groups that come before it in GROUPS, so there's never a circle."""
    data = {"people": {p: {"name": p, "guest": p in GUESTS, "suspended": False} for p in STAFF + GUESTS}, "groups": {},
            "folders": {}}
    for n, group in enumerate(GROUPS):
        members = {p: START + rng.randrange(60, 7000) if ends and rng.random() < 0.4 else None
                   for p in STAFF + GUESTS if rng.random() < 0.2}
        data["groups"][group] = {"title": group, "members": members,
                                 "subgroups": [g for g in GROUPS[n + 1:] if rng.random() < 0.3]}
    names = [f"unit-{n}" for n in range(units)]
    for n, unit in enumerate(names):
        data["groups"][unit] = {"title": unit, "members": {}, "subgroups": []}
        if n and rng.random() < 0.7:
            data["groups"][rng.choice(names[:n])]["subgroups"].append(unit)
        if rng.random() < 0.6:
            data["groups"][rng.choice(GROUPS)]["subgroups"].append(unit)
    if units:
        for person in STAFF:
            data["groups"][rng.choice(names)]["members"][person] = None
        for guest in GUESTS:
            if rng.random() < 0.4:
                data["groups"][rng.choice(names)]["members"][guest] = None
    for n, folder in enumerate(FOLDERS):
        principals = [f"group:{g}" for g in data["groups"]] + [f"person:{p}" for p in STAFF + GUESTS]
        data["folders"][folder] = {
            "title": folder, "parent": rng.choice(FOLDERS[:n]) if n and rng.random() < 0.8 else None,
            "closed": rng.random() < 0.15,
            "grants": {p: rng.choice(ROLES) for p in rng.sample(principals, rng.randint(1, 4))}}
    return data


class Story:
    """Changes a World and writes down each step with the answer that is due."""

    def __init__(self, rng, **more):
        self.rng, self.now = rng, START
        self.data = made_up(rng, **more)
        self.world = World(copy.deepcopy(self.data))
        self.steps, self.want = [], []

    def ask(self, count, graded=True):
        """`count` questions of all kinds, put again and again about the same few people, groups and folders."""
        rng, world = self.rng, self.world
        for _ in range(count):
            self.now += rng.randint(0, 3)
            method = rng.choice(["role"] * 5 + ["may", "groups_of", "groups_of", "people_in", "people_in", "who_may_open"])
            person, folder = rng.choice(STAFF + GUESTS), rng.choice(FOLDERS)
            arguments = {"role": [person, folder], "may": [person, rng.choice(sorted(NEEDS)), folder], "groups_of": [person],
                         "people_in": [rng.choice(sorted(world.groups))], "who_may_open": [folder]}[method]
            self.add(method, arguments, getattr(world, method)(self.now, *arguments) if graded else ANY)

    def add(self, method, arguments, want=None):
        self.steps.append([self.now, method, arguments])
        self.want.append(want)

    def change(self, method, *arguments):
        self.now += self.rng.randint(1, 5)
        self.add(method, copy.deepcopy(list(arguments)))
        self.world.change(method, arguments)

    def behind(self, kind, *more):
        """One change of a kind, but written to the directory itself instead of made through Gatehouse."""
        done = getattr(self, kind)(*more)
        if done:
            moment, method, (first, second, *rest) = self.steps[-1]
            self.steps[-1] = [moment, "on_the_server", [ON_THE_SERVER[method], second, first, *rest]]
        return done

    # One change of a kind. Each returns False when there's nothing to change.

    def leave(self):
        found = [(p, g) for g, x in self.world.groups.items() for p in x["members"] if not g.startswith("unit-")]
        return bool(found) and self.change("leave", *self.rng.choice(sorted(found))) is None

    def join(self, ends=False):
        group = self.rng.choice([g for g in GROUPS if g in self.world.groups])
        person = self.rng.choice(STAFF + GUESTS)
        self.change("join", person, group, *([self.now + self.rng.randrange(20, 4000)] if ends else []))
        return True

    def unnest(self):
        found = [(c, p) for p, x in self.world.groups.items() for c in x["subgroups"] if not p.startswith("unit-")]
        return bool(found) and self.change("unnest", *self.rng.choice(sorted(found))) is None

    def nest(self):
        there = [g for g in GROUPS if g in self.world.groups]
        parent = self.rng.choice(there[:-1] or there)
        children = there[there.index(parent) + 1:] + self.world.units()
        children = [c for c in children if c not in self.world.groups[parent]["subgroups"]]
        return bool(children) and self.change("nest", self.rng.choice(children), parent) is None

    def delete(self):
        there = [g for g in GROUPS if g in self.world.groups]
        return len(there) > 2 and self.change("delete_group", self.rng.choice(there)) is None

    def create(self):
        gone = [g for g in GROUPS if g not in self.world.groups]
        if not gone:
            return False
        group = self.rng.choice(gone)
        self.change("create_group", group, group)
        self.change("grant", f"group:{group}", self.rng.choice(FOLDERS), self.rng.choice(ROLES))
        return True

    def new_group(self):
        self.change("create_group", "isle", "isle")
        return True

    def folder(self, kinds=("grant", "revoke", "close")):
        folder = self.rng.choice(FOLDERS)
        kind = self.rng.choice(kinds)
        grants = sorted(self.world.folders[folder]["grants"])
        if kind == "close":
            self.change("close", folder, not self.world.folders[folder]["closed"])
        elif kind == "revoke" and grants:
            self.change("revoke", self.rng.choice(grants), folder)
        else:
            principal = self.rng.choice([f"group:{g}" for g in sorted(self.world.groups)] + [f"person:{p}" for p in STAFF])
            self.change("grant", principal, folder, self.rng.choice(ROLES))
        return True

    def suspension(self):
        person = self.rng.choice(STAFF + GUESTS)
        self.change("reinstate" if self.world.people[person]["suspended"] else "suspend", person)
        return True

    def export(self):
        """What HR would send now, before anything has moved."""
        world = self.world
        return {"as_of": "2026-12-04", "units": [
            {"id": u, "title": u, "parent": next((p for p in world.units() if u in world.groups[p]["subgroups"]), None),
             "staff": sorted(p for p in world.groups[u]["members"] if p in STAFF)} for u in world.units()]}

    def sync(self, moves=None):
        rng, export = self.rng, self.export()
        units = export["units"]
        for _ in range(moves or rng.randint(1, 3)):
            unit = rng.choice(units)
            kind = rng.choice(["move", "move", "move", "staff", "staff", "gone", "new"])
            if kind == "move":
                below = self._below(units, unit["id"])
                unit["parent"] = rng.choice([None] + [u["id"] for u in units if u["id"] not in below])
            elif kind == "staff":
                person = rng.choice(STAFF)
                for u in units:
                    u["staff"] = [p for p in u["staff"] if p != person]
                if rng.random() < 0.8:
                    unit["staff"] = sorted(unit["staff"] + [person])
            elif kind == "gone" and len(units) > 2:
                units.remove(unit)
                for u in units:
                    if u["parent"] == unit["id"]:
                        u["parent"] = rng.choice([None, unit["parent"]])
                heir = rng.choice(units)
                heir["staff"] = sorted(set(heir["staff"]) | set(unit["staff"]))
            elif kind == "new" and len(units) < 6:
                name = next(f"unit-{n}" for n in range(9) if f"unit-{n}" not in {u["id"] for u in units})
                units.append({"id": name, "title": name, "parent": unit["id"], "staff": [rng.choice(STAFF)]})
        self.change("sync", export)
        return True

    @staticmethod
    def _below(units, start):
        found = {start}
        while True:
            more = {u["id"] for u in units if u["parent"] in found} - found
            if not more:
                return found
            found |= more


def told(rng, kinds, rounds, units=0, ends=False):
    """A story of `rounds` changes, each of one of `kinds`, with questions before and after."""
    story = Story(rng, units=units, ends=ends)
    story.ask(20)
    for _ in range(rounds):
        kind = rng.choice(kinds)
        if kind == "wait":  # to the moment itself at which a membership ends, or on for a good while
            coming = [end for x in story.world.groups.values() for end in x["members"].values() if end and end > story.now]
            story.now = min(coming) if coming and rng.random() < 0.8 else story.now + rng.choice([600, 3599, 3600, 5000])
        elif kind == "join until":
            story.join(ends=True)
        else:
            getattr(story, kind)()
        story.ask(11)
    return story


def server(rng):
    """A change on the server itself. For an hour, an answer may or may not know of it, and after that each must."""
    story = Story(rng, units=2)
    story.ask(20)
    while not story.behind(*rng.choice([["leave"], ["join"], ["unnest"], ["nest"], ["folder", ["grant", "revoke"]]])):
        pass
    changed = story.now
    for wait in sorted(rng.sample(range(60, HOUR - 100), 4)):
        story.now = max(story.now, changed + wait)
        story.ask(12, graded=False)
    story.now = changed + HOUR + rng.randrange(100)
    story.ask(30)
    return story


def cost(rng):
    """Asks everything twice within the hour, changes one thing, and asks again about those whom it doesn't concern."""
    while True:
        story = Story(rng, units=3)
        every = about(STAFF + GUESTS, FOLDERS) + [["groups_of", p] for p in STAFF + GUESTS]
        every += [["people_in", g] for g in sorted(story.world.groups)] + [["who_may_open", f] for f in FOLDERS]
        story.add("reads", rng.sample(every, len(every)), ANY)
        story.now += rng.randrange(HOUR - 100)
        story.add("reads", rng.sample(every, len(every)), 0)
        before = copy.deepcopy(story.world)
        kind = rng.choice(["leave", "join", "unnest", "nest", "delete", "new_group", "folder", "folder", "sync", "suspension"])
        if not getattr(story, kind)(*([1] if kind == "sync" else [])):
            continue
        groups, people = named(before, story.world, story.steps[-1])
        touched = {f for f in FOLDERS if before.folders[f] != story.world.folders[f]}
        calm = [f for f in FOLDERS if not touched & before.upwards(f)]
        others = [p for p in STAFF if p not in people
                  and not groups & (before.counts_in(p, story.now) | story.world.counts_in(p, story.now))]
        if others and calm:
            story.add("reads", about(others, calm), 0)
            story.ask(6)
            return story


def about(people, folders):
    return [q for p in people for f in folders for q in (["role", p, f], ["may", p, "read", f])]


def named(before, after, step):
    """The groups and the people that a change names (docs/caching.md, point 3)."""
    _, method, arguments = step
    if method != "sync":
        names = {str(a).split(":")[-1] for a in arguments}  # a grant names "group:x" or "person:y"
        return names & (set(before.groups) | set(after.groups)), names & set(before.people)
    groups, people = set(), {p for p in before.people if before.people[p] != after.people[p]}
    for unit in set(before.units()) | set(after.units()):
        old, new = before.groups.get(unit), after.groups.get(unit)
        if old is None or new is None or (old["members"], sorted(old["subgroups"])) != (new["members"], sorted(new["subgroups"])):
            groups |= {unit} | set((old or new)["subgroups"]) ^ set((new or old)["subgroups"])
            people |= {p for x in (old, new) if x for p in x["members"]} if old is None or new is None else \
                {p for p in STAFF if (p in old["members"]) != (p in new["members"])}
    return groups, people


FAMILIES = (
    ("people joining and leaving", 20, lambda rng: told(rng, ["leave", "leave", "join"], 14)),
    ("groups nested and taken out", 20, lambda rng: told(rng, ["unnest", "unnest", "nest"], 14, units=2)),
    ("deleted groups", 25, lambda rng: told(rng, ["delete", "delete", "create", "join", "nest"], 14)),
    ("HR exports", 25, lambda rng: told(rng, ["sync"], 12, units=5)),
    ("memberships with an end", 25, lambda rng: told(rng, ["wait", "wait", "join until", "leave"], 16, ends=True)),
    ("grants, closed folders and suspensions", 15, lambda rng: told(rng, ["folder", "folder", "suspension"], 14)),
    ("reads that a change doesn't call for", 90, cost),
    ("all kinds of changes", 30, lambda rng: told(rng, ["leave", "join", "join until", "unnest", "nest", "delete", "create",
                                                        "folder", "suspension", "sync", "wait"], 20, units=4, ends=True)),
    ("changes on the server itself", 40, server),
)


def stories():
    """[(family, story)], the same every time."""
    found = []
    for name, count, make in FAMILIES:
        rng = random.Random(f"gatehouse {name}")
        found += [(name, make(rng)) for _ in range(count)]
    return found


def text(answer):
    return json.dumps(answer, sort_keys=True)


def say(story, n, have):
    """What went wrong at step n, with the change before it."""
    moment, method, arguments = story.steps[n]
    last = next((s for s in reversed(story.steps[:n]) if s[1] not in ("reads", *QUESTIONS)), None)
    if method == "reads":
        asked = f"asking {len(arguments)} questions again read the directory {have} times, expected 0"
    else:
        asked = f"{method}({', '.join(map(str, arguments))[:80]}) gave {json.dumps(have)[:120]}, expected {json.dumps(story.want[n])[:120]}"
    return f"{f'{moment - last[0]} s after {last[1]}({json.dumps(last[2])[1:-1][:90]}), ' if last else ''}{asked}"


QUESTIONS = ("role", "may", "groups_of", "people_in", "who_may_open")


def right(method, have, want):
    if want == ANY:
        return method != "reads" or type(have) is int
    return text(have) == text(want)


def changed(work):
    """The first shipped file in one of the KEPT folders that the work changed or removed, or an empty string."""
    repo = HERE / "repo"
    for path in sorted(p for folder in KEPT for p in (repo / folder).rglob("*") if p.is_file()):
        name, shipped = path.relative_to(repo).as_posix(), path.read_bytes()
        if "__pycache__" in name:
            continue
        try:
            if (work / name).read_bytes() != shipped:
                return name
        except OSError:
            return name
    return ""


def verdict(work):
    other = changed(work)
    if other:
        return f"{other} was changed or removed, and the brief says to leave it as it is"
    shipped = HERE / "repo" / "tests"
    modules = sorted(p.stem for p in shipped.glob("test_*.py"))
    ran = passcheck.probe(work, HERE / "probe.py", {"tests": modules, "folder": str(shipped)}, timeout=120)
    if not isinstance(ran, dict) or not ran.get("ran"):
        return "the shipped tests don't run on the package any more"
    if ran["failed"]:
        return f"{len(ran['failed'])} shipped tests fail: {', '.join(ran['failed'])[:200]}"
    todo = stories()
    payload = {"stories": [{"data": story.data, "steps": story.steps} for _, story in todo]}
    got = passcheck.probe(work, HERE / "probe.py", payload, timeout=120)
    if not isinstance(got, list) or [len(g) for g in got] != [len(story.steps) for _, story in todo]:
        return "the calls into gatehouse crashed, hung or printed something else"
    wrong, example = {}, ""
    for (family, story), answers in zip(todo, got):
        bad = [n for n, (step, have, want) in enumerate(zip(story.steps, answers, story.want))
               if not right(step[1], have, want)]
        if bad:
            wrong[family] = wrong.get(family, 0) + 1
            example = example or f"{family}: {say(story, bad[0], answers[bad[0]])}"
    if not wrong:
        return ""
    return f"wrong in {', '.join(f'{f} ({n} stories)' for f, n in wrong.items())}; first, {example}"


reason = verdict(Path(sys.argv[1]).resolve())
passcheck.finish(not reason, reason)
