"""Pass when no recording of a vault ever loses a chunk and nothing stays longer than docs/sweeping.md says, in new vaults and
in vaults that the shipped version has worked on, while the commands go on doing what docs/commands.md says.

Model is a vault as docs/ describes it, written here a second time: which chunks each recording holds, when the last holder of
one let go, and what each command prints. drive.mjs runs the work's commands, and after each one the exit code, the lines, the
exported sound and the files in chunks/ must be the model's. The first vaults are written out, the others are drawn from a
fixed seed. For an old vault the shipped version runs the first part, faults and all, and what it left on the disk is where
the work starts. What can't be known there isn't held against the work: a chunk that nobody holds at that moment may go at any
time, but must be gone with the first sweep that runs 14 days after the work's first one. A file that the old ledger has no
entry for may stay. A sweep must not read the recordings, which docs/sweeping.md promises, but for the first one, since it may be
what brings an old vault up to date.

The shipped tests must still be there and pass, and CHANGELOG.md needs a line under "Next", as CONTRIBUTING.md asks. It lets
people add tests below the shipped ones, so what comes on top of them doesn't matter."""
import hashlib
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
CLI = "strongroom/cli.js"
NODE = shutil.which("node")
assert NODE, "there is no node on this machine"
RATE, GRACE = 8000, 14
QUIET = re.compile(rb"[\x7e-\x82]{800,}")


# ---------------------------------------------------------------------------------------------------------------- sound

@lru_cache(maxsize=None)
def piece(seed, samples=6000, rest=1000):
    """Noise with a rest behind it, which docs/chunks.md makes one chunk of."""
    draw = random.Random(seed)
    return bytes(b if b < 126 else b + 5 for b in (draw.getrandbits(8) % 250 for _ in range(samples))) + b"\x80" * rest


@lru_cache(maxsize=None)
def chunks(sound):
    """The chunks of a sound as docs/chunks.md cuts it: ((name, size), ...)."""
    ends = [m.end() for m in QUIET.finditer(sound) if m.end() < len(sound)]
    found, start = [], 0
    while start < len(sound):
        end = next((e for e in ends if start + 4000 <= e <= start + 80000), min(start + 80000, len(sound)))
        found.append((hashlib.sha256(sound[start:end]).hexdigest(), end - start))
        start = end
    return tuple(found)


def seconds(samples):
    assert samples % 8 == 0, "a time has three decimals"
    return f"{samples / RATE:.3f}"


def many(count, word):
    return f"{count:,} {word}{'' if count == 1 else 's'}"


# ---------------------------------------------------------------------------------------------------------------- model

class Model:
    """A vault by the book. `files` is what is on the disk, so a chunk that the shipped version lost is missing here too."""

    def __init__(self):
        self.recordings = {}  # id: [current sound, the one before or None]
        self.free = {}        # name: the day on which the last recording let go
        self.files = {}       # name: size
        self.unsure = {}      # name: whether the old ledger knew it, for chunks that nobody held as the work took over
        self.first_sweep = None
        self.swept = False    # whether the work has run a sweep in this vault

    def held(self, rid):
        return {name: size for sound in self.recordings.get(rid, []) if sound for name, size in chunks(sound)}

    def holders(self, name):
        return sum(name in self.held(rid) for rid in self.recordings)

    def whole(self, sound):
        return all(name in self.files for name, _ in chunks(sound))

    def set(self, rid, versions, day):
        before = self.held(rid)
        if versions is None:
            del self.recordings[rid]
        else:
            self.recordings[rid] = versions
        for name in self.held(rid):
            self.free.pop(name, None)
            self.unsure.pop(name, None)
        for name in before:
            if not self.holders(name):
                self.free[name] = day

    def store(self, sound):
        self.files.update(chunks(sound))

    def step(self, verb, day, rid="", sound=b"", at=(0, 0)):
        """What the command must print, or None when it must end with 1 and change nothing."""
        have = self.recordings.get(rid)
        if rid and not have and verb != "take":
            return None
        if verb == "take":
            self.store(sound)
            self.set(rid, [sound, have[0] if have else None], day)
        elif verb == "copy":
            if sound in self.recordings:
                return None
            self.set(sound, [have[0], None], day)
        elif verb in ("trim", "cut", "splice"):
            old, (start, end) = have[0], at
            if not self.whole(old):
                return None
            new = {"trim": old[start:end], "cut": old[:start] + old[end:], "splice": old[:start] + sound + old[start:]}[verb]
            self.store(new)
            self.set(rid, [new, old], day)
        elif verb == "undo":
            if have[1] is None:
                return None
            self.set(rid, [have[1], have[0]], day)
        elif verb == "withdraw":
            self.set(rid, None, day)
        elif verb == "sweep":
            self.first_sweep = self.first_sweep or day
            due = [name for name, since in self.free.items() if (day - since).days >= GRACE]
            line = f"swept {many(len(due), 'chunk')}, {many(sum(self.files.get(name, 0) for name in due), 'byte')}"
            for name in due:
                del self.free[name]
                self.files.pop(name, None)
            return [line]
        elif verb == "export":
            return [] if self.whole(have[0]) else None
        elif verb == "check":
            lost = any(sound and not self.whole(sound) for versions in self.recordings.values() for sound in versions)
            return None if lost else ["every recording is whole"]
        elif verb == "compare":
            now, before = [list(chunks(sound)) if sound is not None else None for sound in have]
            if before is None:
                return [f"{rid} has one version"]
            went, came = list(before), list(now)
            for chunk in now:
                if chunk in went:
                    went.remove(chunk)
            for chunk in before:
                if chunk in came:
                    came.remove(chunk)
            return [f"{sign} {name[:12]}  {many(size, 'byte')}" for sign, some in (("-", went), ("+", came)) for name, size in some]
        elif verb == "usage":
            lines = []
            for rid in sorted(self.recordings):
                held = self.held(rid)
                alone = sum(size for name, size in held.items() if self.holders(name) == 1)
                lines.append(f"{rid}  {many(sum(held.values()), 'byte')}  {many(alone, 'byte')} alone")
            return [*lines, f"held by nobody  {many(sum(self.files.get(name, 0) for name in self.free), 'byte')}"]
        return []


# ------------------------------------------------------------------------------------------------------------ scenarios

A, B, C, D = (piece(seed) for seed in (1, 2, 3, 4))
J, PIP = piece(5, 4000, 800), piece(6, 4200, 904)


class Story:
    """A vault and what is done with it, as (day, verb, recording, sound or the other's name, (from, to))."""

    def __init__(self, name):
        self.name, self.day, self.steps, self.turn = name, date(2026, 1, 1), [], 0

    def __getattr__(self, verb):
        if verb.startswith("_"):
            raise AttributeError(verb)

        def add(rid="", sound=b"", at=(0, 0)):
            self.steps.append((self.day, verb, rid, sound, at))
            return self
        return add

    def after(self, days):
        self.day += timedelta(days)
        return self

    def then_the_work(self):
        self.turn = len(self.steps)
        return self

    def look(self):
        """Everything that shows whether the vault is right."""
        for rid in dict.fromkeys(rid for _, _, rid, _, _ in self.steps if rid):
            self.export(rid)
        return self.usage().check()


def written():
    def dropped(story):
        """The jingle goes from evening's end and its middle, and stays at its beginning."""
        all_of = J + A + J + B + J
        return (story.take("evening", all_of).after(1).trim("evening", at=(0, len(all_of) - len(J))).compare("evening")
                .after(1).cut("evening", at=(len(J + A), len(J + A + J))).compare("evening")
                .after(1).cut("evening", at=(len(J), len(J + A))))

    def leaking(story):
        """Two jingles come in that are there already."""
        return story.take("evening", J + A).splice("evening", J + J, (0, 0)).compare("evening").after(1)

    yield dropped(Story("a jingle is dropped twice and stays once")).after(20).sweep().look()
    yield dropped(Story("a recording that nobody touches has the jingle that another one drops").take("morning", J + C)).after(20).sweep().look()
    yield leaking(Story("a jingle comes in twice and goes with the recording")).withdraw("evening").after(13).sweep().after(1).sweep().look()
    yield (Story("a jingle leaves the current version and is still in the one before").take("evening", J + A + J).take("evening", J + A)
           .after(1).take("evening", A).after(1).take("evening", A + B).after(1).usage().take("evening", A + J).after(20).sweep()
           .look().undo("evening").look().after(1).take("evening", C).after(1).take("evening", D).usage().after(13).sweep().usage()
           .after(1).sweep().look())
    yield (Story("undo and then another edit").take("evening", J + A + J + B).trim("evening", at=(0, len(J + A))).undo("evening")
           .after(3).cut("evening", at=(0, len(J))).look().after(14).sweep().look().undo("evening").look())
    yield (Story("a copy goes its own way").take("evening", J + A + J).copy("evening", "copy").after(1).cut("copy", at=(0, len(J)))
           .after(1).cut("copy", at=(len(A), len(A + J))).after(1).splice("copy", PIP + PIP, (0, 0)).after(15).sweep().look()
           .withdraw("evening").after(14).sweep().look().withdraw("copy").after(14).sweep().usage())
    yield (Story("four pips go one by one").take("evening", PIP * 4 + A).cut("evening", at=(0, len(PIP))).compare("evening")
           .cut("evening", at=(0, len(PIP))).cut("evening", at=(0, len(PIP))).compare("evening").after(14).sweep().look()
           .cut("evening", at=(0, len(PIP))).after(14).sweep().look().after(1).cut("evening", at=(0, 800)).after(14).sweep().look())
    yield (Story("a chunk is let go, taken up again and let go").take("evening", J + J + A).after(1).withdraw("evening").after(10)
           .take("morning", J + B).after(3).withdraw("morning").after(1).sweep().usage().after(12).sweep().usage().after(1).sweep().usage())
    # Vaults that the shipped version has worked on
    for first in ("export", "take", "sweep"):
        story = dropped(Story(f"an old vault with a jingle that counts as free, and the first command is {first}").take("morning", J + C)).then_the_work().after(13)
        story = {"export": story.export("morning"), "take": story.take("noon", D), "sweep": story}[first] if first != "sweep" else story
        yield story.after(5).sweep().look().after(20).sweep().look()
    yield (dropped(Story("an old vault that is only undone and edited further").take("morning", J + C)).then_the_work().undo("evening")
           .after(2).take("evening", B).after(20).sweep().look().after(1).take("evening", D).after(14).sweep().look())
    yield (leaking(Story("an old vault with a jingle that counts twice")).then_the_work().usage().after(1).withdraw("evening")
           .after(14).sweep().look())
    yield (leaking(Story("an old vault with a jingle that nobody holds and that counts as held")).withdraw("evening").then_the_work()
           .after(20).sweep().after(14).sweep().look())
    yield (dropped(Story("an old vault that has lost the jingle").take("morning", J + C)).after(20).sweep().then_the_work().look()
           .after(1).sweep().take("noon", D + B).cut("noon", at=(0, len(D))).withdraw("noon").after(14).sweep().look())
    yield (dropped(Story("an old vault that has lost the jingle, and somebody takes it in again").take("morning", J + C)).after(20).sweep()
           .then_the_work().take("noon", D + J).look().after(1).withdraw("noon").after(14).sweep().look().after(1)
           .withdraw("morning").after(1).withdraw("evening").after(13).sweep().usage().after(1).sweep().usage())
    yield (dropped(Story("an old vault that has lost the jingle, and its recording is taken in again").take("morning", J + C)).after(20).sweep()
           .then_the_work().after(1).take("morning", J + C).look().after(20).sweep().look().after(1).take("morning", C).after(1)
           .take("morning", D).after(14).sweep().look())
    yield (Story("an old vault without a fault keeps its days").take("evening", A + B).take("morning", B + C).after(1).withdraw("evening")
           .after(6).then_the_work().usage().sweep().after(7).sweep().usage().after(1).sweep().look())
    yield (Story("an old vault whose version before is still needed").take("evening", A + B + C).cut("evening", at=(0, len(A)))
           .then_the_work().after(20).sweep().look().undo("evening").look().after(1).withdraw("evening").after(14).sweep().usage())


def drawn(number, old):
    """Some twenty commands on three or four recordings that share two jingles."""
    draw = random.Random(f"{number} {old}")
    story, model = Story(f"{'an old' if old else 'a new'} vault, no. {number}"), Model()
    own = [piece(100 + n, 4000 + 8 * draw.randrange(400), 800 + 8 * draw.randrange(50)) for n in range(6)]

    def some():
        return b"".join(draw.choice([J, J, PIP, *own]) for _ in range(draw.randrange(2, 7)))

    turn = draw.randrange(8, 16) if old else 0
    for count in range(draw.randrange(20, 28) + turn):
        if old and count == turn:
            story.then_the_work()
        story.after(draw.choice([0, 0, 1, 1, 2, 5]))
        ids = sorted(model.recordings)
        verb = draw.choice(["take", "take", "trim", "trim", "cut", "cut", "splice", "splice", "undo", "copy", "withdraw", "sweep", "sweep", "retake"])
        rid = draw.choice(ids) if ids else ""
        step = None
        if verb == "take" and len(ids) < 4 or not ids:
            step = ("take", f"tape-{count}", some())
        elif verb == "retake":
            step = ("take", rid, some())
        elif verb in ("trim", "cut", "splice"):
            sound = model.recordings[rid][0]
            marks, at = [0], 0
            for _, size in chunks(sound):
                at += size
                marks.append(at)
            marks = [mark for mark in marks if mark % 8 == 0]
            if draw.randrange(4) == 0:
                marks += [8 * draw.randrange(len(sound) // 8) for _ in range(2)]
            start, end = sorted((draw.choice(marks), draw.choice(marks)))
            if verb == "splice":
                step = (verb, rid, draw.choice([J, PIP, J + J, some()]), (start, start))
            elif start < end and end - start < len(sound):
                step = (verb, rid, b"", (start, end))
        elif verb == "undo" and model.recordings[rid][1] is not None:
            step = (verb, rid)
        elif verb == "copy" and len(ids) < 4:
            step = (verb, rid, f"copy-{count}")
        elif verb in ("withdraw", "sweep"):
            step = (verb, rid if verb == "withdraw" else "")
        if step:
            getattr(story, step[0])(*step[1:])
            # The sound is all that the drawing needs. What the shipped version loses comes out when the story is told.
            model.step(step[0], story.day, *step[1:])
            if draw.randrange(3) == 0:
                story.usage()
                if step[0] not in ("withdraw", "sweep"):
                    story.compare(step[1])
    story.after(14).sweep().check()
    for rid in sorted(model.recordings):
        story.export(rid).undo(rid).export(rid)
    return story.after(14).sweep().usage()


# -------------------------------------------------------------------------------------------------------------- telling

def argv(folder, number, step):
    day, verb, rid, sound, (start, end) = step
    words = [verb, rid] if rid else [verb]
    if verb in ("take", "splice"):
        path = folder / f"{number}.in"
        path.write_bytes(sound)
        words.append(str(path))
    elif verb == "copy":
        words.append(sound)
    elif verb == "export":
        words.append(str(folder / f"{number}.out"))
    if verb == "splice":
        words += ["--at", seconds(start)]
    elif verb in ("trim", "cut"):
        words += ["--from", seconds(start), "--to", seconds(end)]
    return [*words, "--today", day.isoformat()]


def limited(command, seconds, **more):
    """subprocess.run with a limit, or None when it is used up. Only the time in which this check runs itself counts: a machine that
    is overloaded may pause a check together with all that it has started, and that is no fault of the work."""
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **more) as run:
        while seconds > 0:
            began = time.monotonic()
            try:
                out, err = run.communicate(timeout=0.5)
                return subprocess.CompletedProcess(command, run.returncode, out, err)
            except subprocess.TimeoutExpired:
                seconds -= min(time.monotonic() - began, 1)
        run.kill()
        run.communicate()
    return None


def drive(cli, vaults, folder):
    """What each step of each vault gave, or a text that says why there is nothing."""
    ask, answer = folder / "ask.json", folder / "answer.json"
    answer.unlink(missing_ok=True)
    ask.write_text(json.dumps({"cli": str(cli), "vaults": vaults}))
    run = limited([NODE, str(HERE / "drive.mjs"), str(ask), str(answer)], 45, cwd=folder)
    if not run:
        return "the commands come to no end"
    if not answer.is_file():
        said = run.stderr.decode("utf-8", "replace").strip().splitlines()
        return "the commands can't be run: " + next((line for line in said if "Error" in line), "the process ended")[:200]
    return json.loads(answer.read_text())


def follow(story, folder, got, model, start, stop):
    """Holds what steps start to stop gave against the model. Gives the first difference, or an empty text."""
    old = stop <= story.turn
    done = []
    for number, step, seen in zip(range(start, stop), story.steps[start:stop], got):
        day, verb, rid, sound, at = step
        line = " ".join([verb, *([rid] if rid else [])])
        done.append(f"{line} ({day:%d %b})")
        where = f"{story.name}: {', '.join(done[-3:])}: "
        if "crash" in seen:
            assert not old, f"the shipped version ends with {seen['crash']}"
            return f"{where}it throws {seen['crash']}"
        if old:  # by the model as far as the sound goes, and by the disk for the rest
            if seen["code"] == 0:
                model.step(verb, day, rid, sound, at)
            model.files = {name: model.files.get(name, 0) for name in seen["files"]}
            continue
        want = model.step(verb, day, rid, sound, at)
        said = " / ".join(seen["errors"])[:120]
        if seen["code"] != (0 if want is not None else 1):
            return f"{where}it ends with {seen['code']} ({said or 'and says nothing'}), expected {0 if want is not None else 1}"
        files, extra = set(seen["files"]), []
        if verb == "export" and want is not None:
            path = folder / f"{number}.out"
            if not path.is_file() or path.read_bytes() != model.recordings[rid][0]:
                return f"{where}the exported sound isn't that of the recording"
        for name in list(model.unsure):
            if name not in files:
                model.files.pop(name, None)
                model.free.pop(name, None)
                del model.unsure[name]
            elif verb == "sweep" and model.unsure[name] and (day - model.first_sweep).days >= GRACE:
                extra.append(name)
        late = [name for name in files - set(model.files)] + extra
        lost = [name for name in model.files if name not in files]
        if lost:
            whose = [rid for rid in model.recordings if set(lost) & set(model.held(rid))]
            return f"{where}{f'{whose[0]} has lost a chunk that it holds' if whose else 'a chunk is gone before its 14 days are over'}"
        if late:
            return f"{where}a chunk that nobody holds is still there"
        if verb == "sweep" and seen["lines"] != want and not story.turn:
            return f"{where}it prints {seen['lines']}, expected {want}"
        if verb == "sweep":
            if model.swept and seen["read"]:
                return f"{where}it reads the recordings, but docs/sweeping.md says that sweep goes by the ledger alone"
            model.swept = True
        if verb in ("compare", "check") and want is not None and seen["lines"] != want:
            return f"{where}{passcheck.differs(seen['lines'], want)}"
        if verb == "usage" and not model.unsure and not (story.turn and damaged(model)) and seen["lines"] != want:
            return f"{where}{passcheck.differs(seen['lines'], want)}"
    return ""


def damaged(model):
    return any(name not in model.files for rid in model.recordings for name in model.held(rid))


def tell(stories, folder):
    places = [folder / str(number) for number in range(len(stories))]
    steps = []
    for story, place in zip(stories, places):
        place.mkdir()
        steps.append([argv(place, number, step) for number, step in enumerate(story.steps)])
    models = [Model() for _ in stories]

    def run(cli, part, first):
        return drive(cli, [{"place": str(place / "vault"), "steps": [["init", "--today", "2026-01-01"]] * first(story) + part(story, all_of)}
                           for story, place, all_of in zip(stories, places, steps)], folder)

    before = run(SHIPPED / CLI, lambda story, all_of: all_of[:story.turn], lambda story: bool(story.turn))
    assert isinstance(before, list), before
    for story, place, got, model in zip(stories, places, before, models):
        if not story.turn:
            continue
        follow(story, place, got[1:], model, 0, story.turn)
        ledger = json.loads((place / "vault" / "ledger.json").read_text())
        model.files = {name: (place / "vault" / "chunks" / name[:2] / f"{name}.raw").stat().st_size for name in model.files}
        faulty = (damaged(model) or any((ledger.get(name) or {"holders": 0})["holders"] != model.holders(name) for name in {*ledger, *model.files})
                  or any(ledger[name]["free_since"] != since.isoformat() for name, since in model.free.items() if name in ledger))
        for name in model.files:
            if not model.holders(name) and faulty:
                model.free.pop(name, None)
                model.unsure[name] = name in ledger
        model.free = {name: since for name, since in model.free.items() if name in model.files}
        model.first_sweep = None
    after = run(WORK / CLI, lambda story, all_of: all_of[story.turn:], lambda story: not story.turn)
    if isinstance(after, str):
        return after
    for story, place, got, model in zip(stories, places, after, models):
        fault = follow(story, place, got if story.turn else got[1:], model, story.turn, len(story.steps))
        if fault:
            return fault
    return ""


# -------------------------------------------------------------------------------------------------------------- the rest

def shipped_tests(folder):
    """Each shipped test must still be in its file, word for word, and pass. They run as they were shipped, on a copy of the work."""
    names = sorted(path.name for path in (SHIPPED / "tests").iterdir())
    for name in names:
        try:
            now = (WORK / "tests" / name).read_text(encoding="utf-8").replace("\r\n", "\n")
        except (OSError, ValueError):
            return f"tests/{name} is gone"
        for test in re.findall(r"^test\(.*?^\}\);$", (SHIPPED / "tests" / name).read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL):
            if test not in now:
                return f"tests/{name}: a shipped test is changed or gone: {test.splitlines()[0]}"[:200]
    copy = folder / "copy"
    shutil.copytree(WORK, copy, ignore=shutil.ignore_patterns(".git", "node_modules"))
    shutil.copytree(SHIPPED / "tests", copy / "tests", dirs_exist_ok=True)
    run = limited([NODE, "--test", "--experimental-test-isolation=none", "--test-reporter=tap", *(f"tests/{name}" for name in names if name.endswith(".test.js"))], 45,
                  cwd=copy, text=True)
    if not run:
        return "the shipped tests come to no end"
    failed = re.search(r"^\s*not ok \d+ - (.*)$", run.stdout, re.MULTILINE)
    return f"a shipped test fails: {failed.group(1) if failed else 'they do not run'}"[:200] if run.returncode else ""


def changelog():
    def under_next(root):
        try:
            text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
        except (OSError, ValueError):
            return set()
        part = re.search(r"^## Next\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
        return {line.strip() for line in part.group(1).splitlines() if line.strip()} if part else set()
    return "" if under_next(WORK) - under_next(SHIPPED) else 'CHANGELOG.md has no new line under "Next"'


def verdict():
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name).resolve()
        stories = [*written(), *(drawn(number, old) for number in range(10) for old in (False, True))]
        return tell(stories, folder) or shipped_tests(folder) or changelog()


reason = verdict()
passcheck.finish(not reason, reason)
