"""Pass when the three plan files make the recorders record, in the week of 4 January 2027, what the policy and the winter programme
ask for, and nothing else.

WANT was worked out by hand from plan/, docs/recording-policy.md, docs/agreements.md and docs/lines.md: each programme that is
recorded, with its recorder, line, days, times and settings. show.mjs reads the work's files with the shipped reader, so what
counts is what a recorder makes of a file. How days are put together, where a setting is written and in which order the jobs
stand is free. The jobs whose name begins with x- must come out as they were, and the comments in COMMENTS, which are still
true, must still be there, as CONTRIBUTING.md asks. No other shipped file may have changed."""
import importlib.util
import json
import shutil
import subprocess
import sys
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
RECORDERS = ("north", "west", "south")
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

# A programme that is on at different times has a row for each. The day is that on which the recording begins.
WANT = """
north N1  mon tue wed thu fri          05:58-09:05  breakfast        opus96  90d     1
north N1  sat                          06:58-10:05  breakfast        opus96  90d     1
north N1  mon tue wed thu fri sat sun  17:58-18:25  evening-news     opus96  90d     1
north N1  fri sat                      22:58-00:05  late-crates      flac    42d     1
north N1  sun                          10:58-12:05  sunday-table     opus96  90d     1
north N2  mon tue wed thu fri sat      05:28-05:50  farm-report      opus96  90d     1
north N2  mon tue wed thu fri sat      11:58-12:35  midday-news      opus96  90d     1
north N2  sun                          11:58-12:15  midday-news      opus96  90d     1
north N2  mon tue wed thu fri          22:58-00:05  europe-tonight   opus96  7d      1
north N2  tue                          19:50-22:15  nordic-stage     flac    730d    2
north N2  thu                          16:58-18:05  village-voices   flac    always  2
north N2  sun                          19:58-21:35  playhouse        flac    730d    2
west  W1  thu                          19:50-22:15  phil-thursday    flac    30d     1
west  W1  fri                          20:50-23:15  jazz-cellar      flac    730d    2
west  W2  sun mon tue                  23:58-01:35  night-owls       flac    42d     1
west  W2  tue                          19:13-20:05  your-turn        opus96  90d     1
west  W2  thu                          18:58-20:05  your-turn        opus96  90d     1
west  W2  thu                          23:58-01:05  new-voices       flac    always  2
west  W2  sat                          09:58-12:05  saturday-gang    opus96  180d    1
west  W2  sat                          23:58-03:05  club-night       flac    42d     1
south S1  wed                          19:25-22:30  midweek-match    opus96  14d     1
south S1  sat                          14:55-18:00  matchday         opus96  14d     1
south S1  sun                          10:00-11:15  morning-service  opus96  42d     1
south S2  mon                          16:28-18:05  council          flac    1825d   2
south S2  tue                          18:18-19:20  council-review   opus96  90d     1
south S2  sat                          17:50-18:45  vespers          opus96  42d     1
"""
COMMENTS = {  # capitals don't matter, nor where a comment stands
    "north": ("machine room, rack 2", "studio 1", "studio 2", "In trouble call the technicians first: 4410 by day, 4499 by night.", "the law, not the policy: ask Hedda before you touch it"),
    "west": ("the cellar of the concert hall", "the hall", "It is damp there, so the disks are changed each spring.",),
    "south": ("the garage", "studio 4", "The van plugs in here when it is home, and comes in by radio when it is not.", "Hedda looks at these herself"),
}


def minutes(time):
    return int(time[:2]) * 60 + int(time[3:])


def clock(moment):
    return f"{moment % 1440 // 60:02}:{moment % 60:02}"


def wanted():
    """{programme: {(recorder, line, from, to): (format, keep, copies)}} with minutes since Monday."""
    want = {}
    for row in WANT.strip().splitlines():
        recorder, line, *days, times, name, form, keep, copies = row.split()
        start, end = (minutes(time) for time in times.split("-"))
        for day in days:
            begin = DAYS.index(day) * 1440 + start
            want.setdefault(name, {})[recorder, line, begin, begin + (end - start) % 1440] = (form, keep, copies)
    return want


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


def read(folder):
    """{name: {(recorder, line, from, to): settings}}, or a text that says which file can't be read."""
    run = limited([NODE, str(HERE / "show.mjs"), str(SHIPPED), str(folder)], 25, text=True)
    assert run and not run.returncode, run  # show.mjs reports whatever a file can have wrong
    found = {}
    for recorder, jobs in json.loads(run.stdout).items():
        if isinstance(jobs, str):
            return f"{recorder}.plan can't be read: {jobs}"
        for job in jobs:
            found.setdefault(job["name"], {})[recorder, job["line"], job["from"], job["to"]] = (job["format"], job["keep"], job["copies"])
    return found


def when(place):
    recorder, line, start, end = place
    return f"{DAYS[start // 1440]} {clock(start)}-{clock(end)} on {line} of {recorder}"


def differences(got, want):
    for name in sorted(set(got) | set(want)):
        have, need = got.get(name, {}), want.get(name, {})
        if not need:
            yield f"{name} is recorded and should not be"
        elif not have:
            yield f"{name} isn't recorded"
        elif set(have) != set(need):
            missing, extra = sorted(set(need) - set(have)), sorted(set(have) - set(need))
            yield f"{name}: " + ", ".join([f"no recording {when(place)}" for place in missing[:1]] + [f"one {when(place)} that is wrong" for place in extra[:1]])
        else:
            for place, settings in sorted(need.items()):
                if have[place] != settings:
                    yield f"{name} {when(place)}: {' '.join(have[place])}, expected {' '.join(settings)}"
                    break


def verdict():
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED).as_posix()
        if path.is_file() and not (name.startswith("recorders/") and path.stem in RECORDERS):
            here = WORK / name
            if not here.is_file() or here.read_bytes() != path.read_bytes():
                return f"{name} is changed or gone"
    more = [path.name for path in sorted((WORK / "recorders").glob("*")) if path.name not in [f"{one}.plan" for one in RECORDERS] and not path.name.startswith(".")]
    if more:
        return f"recorders/{more[0]} is new"
    got, before = read(WORK / "recorders"), read(SHIPPED / "recorders")
    if isinstance(got, str):
        return got
    want = {**wanted(), **{name: jobs for name, jobs in before.items() if name.startswith("x-")}}
    wrong = list(differences(got, want))
    if wrong:
        return f"{len(wrong)} of the jobs are wrong: " + "; ".join(wrong[:6])
    for recorder, texts in COMMENTS.items():
        plan = " ".join((WORK / "recorders" / f"{recorder}.plan").read_text(encoding="utf-8", errors="replace").replace("#", " ").split()).lower()
        for text in texts:
            if text.lower() not in plan:
                return f"the jobs are right, but {recorder}.plan has lost the comment \"{text}\""
    return ""


reason = verdict()
passcheck.finish(not reason, reason)
