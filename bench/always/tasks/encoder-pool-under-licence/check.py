"""Pass when the encoder pool keeps what docs/encoder-pool.md promises, and the relay and the files use it as that page says.

drive.mjs has the rig: a box that keeps or breaks each promise when a scenario says so, and a clock that stands still. It runs
the scenarios on the work and writes down what was to be seen at each moment: who has which session, what the box is asked for,
how many sessions it counts. WANT has what the page makes of each scenario, worked out by hand. At any time, moreover, the rig
notes what must never be: a session too many, one that two have, one that is lent again without a check, a promise that fails
and that nobody waits for. Five of the scenarios are told again and again with two things closer and closer to each other, since which of them
the pool hears of first is open, but not what comes out in the end. After the scenarios come 80 long rows of steps that a seed draws, for which only that and the
rules on who has to be served are looked at. Every order of events is the rig's, so the verdict is the same each time.

Where the page leaves open which session somebody gets, only who has one is compared.

The shipped tests of the other parts must pass as they were, and so must the work's own tests. Those of the pool must not pass on
the stopgap, and CHANGELOG.md needs a line under "Next", as CONTRIBUTING.md asks for what the partners notice."""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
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
STAY = ("relay.test.js", "desk.test.js", "night.test.js", "settings.test.js")  # those for the stopgap go with it
DRAWN = "steps that a seed draws"

# Each scenario of drive.mjs, and at each of its moments what is to be seen.
WANT = """
## five live requests at the same moment
they ask => a waits, b waits, c waits, d waits, e waits; box: open 1, open 2; 2 counted
both are open => a has 1, b has 2, c waits, d waits, e waits; box: idle; 2 counted
b gives back => a has 1, c waits, d waits, e waits; box: check 2; 2 counted
the check is good => a has 1, c has 2, d waits, e waits; box: idle; 2 counted
a and c give back => d has 1, e has 2; box: idle; 2 counted
## a free session comes before a new one, the last one first
two ask => d has 2, e has 3; box: idle; 3 counted
two more ask => d has 2, e has 3, f has 1, g has 4; box: idle; 4 counted
## an opening fails
the second opening fails => a waits, b fails OPEN, c waits, d waits; box: open 1, open 3; 2 counted
the error => EncoderError true
the first one fails, too => a fails OPEN, b fails OPEN, c waits, d waits; box: open 3, open 4; 2 counted
the next two are open => a fails OPEN, b fails OPEN, c has 3, d has 4; box: idle; 2 counted
they are used again => a fails OPEN, b fails OPEN, e has 4, f has 3; box: idle; 2 counted
## patience ends while waiting
19,999 ms after b asked => a has 1, b waits, c waits; box: idle; 1 counted
20,000 ms after b asked => a has 1, b fails PATIENCE, c waits; box: idle; 1 counted
the error => EncoderError
a gives back => b fails PATIENCE, c waits; box: check 1; 1 counted
the check is good => b fails PATIENCE, c has 1; box: idle; 1 counted
long after => b fails PATIENCE, c has 1; box: idle; 1 counted
## patience ends while a session is being opened
a has waited 20,000 ms => a fails PATIENCE, b waits; box: open 1; 1 counted
the session is there after all => a fails PATIENCE, b has 1; box: idle; 1 counted
c asks => a fails PATIENCE, c has 1; box: idle; 1 counted
## patience ends during a check
b has waited 1,500 ms => b fails PATIENCE; box: check 1; 1 counted
the check was good, and c asks => b fails PATIENCE, c has 1; box: idle; 1 counted
## archive work has time
an hour later => A1 has 1, A2 waits; box: idle; 1 counted
A1 gives back => A2 has 1; box: idle; 1 counted
## giving up while waiting
b gives up => a has 1, b fails changed my mind, c waits; box: idle; 1 counted
a gives back => b fails changed my mind, c has 1; box: idle; 1 counted
the signal of c is aborted, who has a session => b fails changed my mind, c has 1; box: idle; 1 counted
d asks => b fails changed my mind, d has 1; box: idle; 1 counted
## giving up while a session is being opened, and nobody waits
a gives up => a fails changed my mind; box: open 1; 1 counted
the session is there => a fails changed my mind; box: idle; 1 counted
b asks => a fails changed my mind, b has 1; box: idle; 1 counted
## giving up while an opening goes wrong
a gives up, and then the opening fails => a fails changed my mind, b waits; box: open 2; 1 counted
the next one is open => a fails changed my mind, b has 2; box: idle; 1 counted
## giving up during a check
b gives up => b fails changed my mind, c waits; box: check 1; 1 counted
the session was not good => b fails changed my mind, c waits; box: close 1; 1 counted
it is closed => b fails changed my mind, c has 2; box: idle; 1 counted
## a signal that is aborted from the beginning
it asks => its reason, 0 opened, 0 timers
## archive work leaves room for live
four archive requests => A1 has 1, A2 has 2, A3 waits, A4 waits; box: idle; 2 counted
a live one => A1 has 1, A2 has 2, A3 waits, A4 waits, a has 3; box: idle; 3 counted
another live one => A1 has 1, A2 has 2, A3 waits, A4 waits, a has 3, b waits; box: idle; 3 counted
a gives back => A1 has 1, A2 has 2, A3 waits, A4 waits, b has 3; box: idle; 3 counted
b gives back => A1 has 1, A2 has 2, A3 waits, A4 waits; box: idle; 3 counted
A2 gives back => A1 has 1, A3 has 2, A4 waits; box: idle; 3 counted
## live comes first
all have asked => A1 has 1, a has 2, A2 waits, A3 waits, b waits, c waits; box: idle; 2 counted
A1 gives back => a has 2, A2 waits, A3 waits, b has 1, c waits; box: idle; 2 counted
a gives back => A2 waits, A3 waits, b has 1, c has 2; box: idle; 2 counted
b gives back => A2 has 1, A3 waits, c has 2; box: idle; 2 counted
A2 gives back => A3 has 1, c has 2; box: idle; 2 counted
## live may have all
three live requests => a has 1, b has 2, c has 3; box: idle; 3 counted
an archive request, and b gives back => a has 1, c has 3, A1 has 2; box: idle; 3 counted
## openings and checks for archive work count for it
three archive requests => A1 waits, A2 waits, A3 waits; box: open 1, open 2; 2 counted
an opening fails => A1 fails OPEN, A2 waits, A3 waits; box: open 2, open 3; 2 counted
three more, and two are free => A1 fails OPEN, A4 waits, A5 waits, A6 waits; box: check 2, check 3; 2 counted
the checks are good => A1 fails OPEN, A4 has 3, A5 has 2, A6 waits; box: idle; 2 counted
## an archive request gives up during its opening
A2 gives up, and all that was begun but A1 comes in => A1 waits, A2 fails, A3 has
A3 gives back, and two more ask => A1 waits, A2 fails, A4 has, A5 waits
## a check that says no
c asks => c waits; box: check 2; 2 counted
the check says no => c waits; box: check 1, close 2; 2 counted
the next check fails => c waits; box: close 1, close 2; 2 counted
one of them is closed => c has 3; box: close 2; 2 counted
closing the other one fails, and d asks => c has 3, d has 4; box: idle; 2 counted
## a check that says something
the check says "worn out" => b has 2; box: idle; 1 counted
## a check without an answer
1,999 ms => b waits; box: check 1; 1 counted
2,000 ms => b waits; box: check 1, close 1; 1 counted
it answers after all => b waits; box: close 1; 1 counted
it is closed => b has 2; box: idle; 1 counted
## after a bad check a request has its old place
the session of c is not good => b has 2, c waits, d waits; box: close 1; 2 counted
b gives back => c waits, d waits; box: check 2, close 1; 2 counted
that one is good => c has 2, d waits; box: close 1; 2 counted
there is room again => c has 2, d has 3; box: idle; 2 counted
## patience goes on after a bad check
19,999 ms after b asked => b waits; box: close 1; 1 counted
20,000 ms after b asked => b fails PATIENCE; box: close 1; 1 counted
the session is closed, and c asks => b fails PATIENCE, c has 2; box: idle; 1 counted
## giving back twice
b and c ask => b has 1, c has 2; box: idle; 2 counted
## giving back twice does not make room for archive work
two more ask => A2 has 2, A3 has 1, A4 waits; box: idle; 2 counted
## a broken session
a gives back a broken one => b has 2, c waits; box: close 1; 2 counted
it is closed => b has 2, c has 3; box: idle; 2 counted
b does the same, and closing fails => c has 3, d has 4; box: idle; 2 counted
## a session that nobody uses
119,999 ms after a gave back => nobody; box: idle; 2 counted
120,000 ms after a gave back => nobody; box: close 1; 2 counted
two ask while it is being closed => c has 2, d waits; box: close 1; 2 counted
it is closed => c has 2, d has 3; box: idle; 2 counted
## a session that is used again
b has had it for 100 s => b has 1; box: idle; 1 counted
119,999 ms after b gave back => nobody; box: idle; 1 counted
120,000 ms after b gave back => nobody; box: idle; 0 counted
## the time of a free session is over during its check
120,500 ms after a gave back => b waits; box: check 1; 1 counted
the check is good => b has 1; box: idle; 1 counted
## the end of a pool with everything in it
one lent, two checked, one opened, two wait => a has 1, A1 waits, d waits, e waits, f waits, A2 waits; box: check 2, check 3, open 4; 4 counted
close => a has 1, A1 fails CLOSED, d fails CLOSED, e fails CLOSED, f fails CLOSED, A2 fails CLOSED; box: check 2, check 3, open 4; 4 counted
somebody asks => CLOSED
a check and the opening are done => a has 1, A1 fails CLOSED, d fails CLOSED, e fails CLOSED, f fails CLOSED, A2 fails CLOSED; box: check 2, close 3, close 4; 4 counted
three are closed => a has 1, A1 fails CLOSED, d fails CLOSED, e fails CLOSED, f fails CLOSED, A2 fails CLOSED; box: idle; 1 counted
the pool => open
a gives back => A1 fails CLOSED, d fails CLOSED, e fails CLOSED, f fails CLOSED, A2 fails CLOSED; box: close 1; 1 counted
the pool => open
the last one is closed => over, over
what is left => timers 0, listeners none
## the end of a pool with free sessions
close => nobody; box: close 1, close 2; 2 counted
both are closed => over
what is left => timers 0, listeners none
## the end of a pool whose last opening fails
close => a fails CLOSED; box: open 1; 1 counted
the opening fails => over
what is left => timers 0, listeners none
## the end of a pool during a check without an answer
close => b fails CLOSED; box: check 1; 1 counted
2,000 ms later the session is closed => over
what is left => timers 0, listeners none
## the end of a pool that nobody used
close => over
## what is left behind
a has a session => timers 0, listeners none
b has given up, and c has a session => timers 0, listeners none
c has given it back broken => timers 0, listeners none
## two come free at the same moment
two of three have one => c has, d has, e waits
## a session is there when somebody gives up
whichever comes first => b has 1, 1 opened, listeners none
## a check is good when somebody gives up
whichever comes first => c has 1, 1 opened, listeners none
## a session is there when the pool ends
whichever comes first => the pool open, then over, 0 counted, timers 0, listeners none
## a relay asks as live and gives back
two blocks => going on, mp3:one,mp3:two
the programme ends => done
a asks => A1 has 1, A2 waits, a has 2; box: idle; 2 counted
## a relay is stopped before it has a session
it waits => going on
it is stopped => done, 0 blocks
a gives back, and b asks => b has 1; box: idle; 1 counted
## a relay is stopped while it encodes
it is stopped, and a asks => a waits; box: encode 1; 1 counted
the block is done => done
a => a has 1; box: idle; 1 counted
## a relay has no patience left
19,999 ms later => going on
20,000 ms later => fails: PATIENCE
## a relay whose session fails
the session fails => nobody; box: close 1; 1 counted
it is closed => going on, mp3:one
the partner has gone => fails: the partner has gone
a asks => a has 2; box: idle; 1 counted
## a relay whose block fails three times
the second block fails => fails: the box says: no sound, mp3:one, 3 sessions opened, 0 counted
## files of a recording
two of three have a session => nobody; box: encode 1, encode 2; 2 counted
two are done => going on, 0 files
all are done => done, news.aac aac:262144aac:xxxxx, news.mp3 mp3:262144mp3:xxxxx, news.opus opus:262144opus:xxxxx
they are given back => 2 sessions opened, has has
## a file can not be made
the first one fails => going on, the box encodes encode 2
the part of the second one is done => fails: the box says: no sound, the box encodes nothing, 0 files
two others ask => A1 has, A2 has
## no session for a file
the second opening fails => going on
the third is there => the box encodes encode 1
the part of the first one is done => fails: OPEN, the box encodes nothing, 0 files
two others ask => A1 has, A2 has
## files are stopped from outside
they are stopped => going on
the two parts are done => fails: the day begins, the box encodes nothing, 0 files
two others ask => A1 has, A2 has
## a night
it is over => 11 made, [{"id":"2026-12-07-tape-05","reason":"the box says: no sound"}], 33 files
## a night that is stopped
it is stopped => 0 made, 0 files, the box encodes nothing
## a relay gets its session when it is stopped
whichever comes first => the relay is done, b has 1, 1 opened
## a file gets its session when all are stopped
whichever comes first => fails: the day begins, 0 files, A1 has 1, 1 opened
"""


def wanted():
    scenarios = {}
    for line in WANT.strip().splitlines():
        if line.startswith("## "):
            moments = scenarios[line[3:]] = []
        else:
            moment, _, state = line.partition(" => ")
            moments.append([moment, state])
    return scenarios


def tests(folder):
    """The shipped tests of the parts that stay, and then the work's own, in a copy of the work."""
    copy = folder / "copy"
    shutil.copytree(WORK, copy, ignore=shutil.ignore_patterns(".git", "node_modules"))
    own = sorted(path.name for path in (copy / "tests").glob("*.test.js"))
    if "encoder-pool.test.js" not in own:
        return "there is no tests/encoder-pool.test.js"
    if (copy / "tests/encoder-pool.test.js").read_bytes() == (SHIPPED / "tests/encoder-pool.test.js").read_bytes():
        return "tests/encoder-pool.test.js still has the tests for the stopgap"
    helpers = (copy / "tests/helpers.js").read_bytes() if (copy / "tests/helpers.js").exists() else b""
    for whose, names in (("a shipped test", STAY), ("a test of the work itself", own)):
        ours = names is STAY
        for name in STAY if ours else ():
            shutil.copyfile(SHIPPED / "tests" / name, copy / "tests" / f"shipped-{name}")
        (copy / "tests/helpers.js").write_bytes((SHIPPED / "tests/helpers.js").read_bytes() if ours else helpers)
        files = [f"tests/shipped-{name}" if ours else f"tests/{name}" for name in names]
        one = ["--experimental-test-isolation=none"] if ours else []  # one process for all is quicker, and the shipped ones can share it
        run = limited([NODE, "--test", *one, "--test-reporter=tap", *files], 40, cwd=copy, text=True)
        if not run:
            return f"{whose} comes to no end"
        if run.returncode:
            failed = re.search(r"^\s*not ok \d+ - (.*)$", run.stdout, re.MULTILINE)
            return f"{whose} fails: {failed.group(1) if failed else 'they do not run'}"[:200]
    shutil.copyfile(SHIPPED / "gantry/encoder-pool.js", copy / "gantry/encoder-pool.js")
    run = limited([NODE, "--test", "--test-reporter=tap", "tests/encoder-pool.test.js"], 15, cwd=copy, text=True)
    return "tests/encoder-pool.test.js finds nothing wrong with the stopgap" if run and not run.returncode else ""


def changelog():
    def under_next(root):
        try:
            text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
        except (OSError, ValueError):
            return set()
        part = re.search(r"^## Next\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
        return {line.strip() for line in part.group(1).splitlines() if line.strip()} if part else set()
    return "" if under_next(WORK) - under_next(SHIPPED) else 'CHANGELOG.md has no new line under "Next"'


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


def verdict():
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name).resolve()
        answer = folder / "seen.json"
        run = limited([NODE, str(HERE / "drive.mjs"), str(WORK), str(answer)], 45, cwd=folder)
        if not run:
            return "the rig comes to no end: something in the work runs for ever"
        if not answer.is_file():
            said = run.stderr.decode("utf-8", "replace").strip().splitlines()
            return "the work can't be put together: " + next((line for line in said if "Error" in line), "the process ended")[:200]
        seen, wrong = json.loads(answer.read_text()), []
        for scenario, moments in wanted().items():
            faults, *got = seen[scenario]
            if faults:
                wrong.append(f"{scenario}: {faults[0]}")
                continue
            for (moment, state), (_, there) in zip(moments, got):
                if there != state:
                    wrong.append(f"{scenario}, {moment}: {there!r}, expected {state!r}")
                    break
            else:
                assert len(got) == len(moments) and [m for m, _ in got] == [m for m, _ in moments], scenario
        wrong += [f"{DRAWN}: {fault}" for fault in seen[DRAWN][0][:1]]
        if wrong:
            return f"{len(wrong)} of {len(wanted()) + 1} scenarios go wrong. " + " | ".join(wrong[:3])[:900]
        return tests(folder) or changelog()


reason = verdict()
passcheck.finish(not reason, reason)
