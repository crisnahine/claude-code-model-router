"""Pass when the book answers after every night what it would have answered without one, on folders of its own and on
folders that the version of repo/ has left behind, data/ among them, and when the shipped tests still pass.

plan.mjs makes the runs, and lives each one on the shipped program without closing it, which is what the answers must be.
drive.mjs then plays them on the work with all the closings, power cuts and removed months. The answers never reach the
work's process."""
import importlib.util
import json
import resource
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
WEEKS = [1, 2, 3, 4, 5]
OLD_WEEKS = [31, 32]


def patient(command, seconds=40, **how):
    """Runs a command that takes about a second, or gives None when it doesn't come to an end. One that was stopped and
    had hardly computed was kept waiting by the machine, which says nothing of the work, so it gets another go."""
    def used():
        now = resource.getrusage(resource.RUSAGE_CHILDREN)
        return now.ru_utime + now.ru_stime

    for _ in range(3):
        before = used()
        try:
            return subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", timeout=seconds, **how)
        except subprocess.TimeoutExpired:
            if used() - before > 8:
                return None
    raise RuntimeError("the machine is too busy for this check")


def node(script, program, payload):
    """The JSON on the last line that the script prints, or None and what went wrong."""
    res = patient(["node", str(script), str(program)], input=json.dumps(payload), cwd=str(program))
    if res is None:
        return None, "doesn't come to an end"
    lines = res.stdout.strip().splitlines()
    try:
        return json.loads(lines[-1]), ""
    except (IndexError, ValueError, RecursionError):
        errors = [line for line in res.stderr.splitlines() if "Error" in line]
        return None, (errors or ["ends without an answer"])[0].strip()[:200]


def ours(script, payload):
    """The same with the shipped program, where nothing may go wrong."""
    got, problem = node(script, SHIPPED, payload)
    if got is None:
        raise RuntimeError(f"{script.name}: {problem}")
    return got


def shipped_tests():
    names = sorted(p.name for p in (SHIPPED / "test").glob("*.js"))
    for name in names:
        try:
            if (WORK / "test" / name).read_bytes() != (SHIPPED / "test" / name).read_bytes():
                return f"test/{name} was changed"
        except OSError:
            return f"test/{name} is gone"
    tests = [f"test/{name}" for name in names if name.endswith(".test.js")]
    res = patient(["node", "--test", "--test-reporter=tap", *tests], cwd=str(WORK))
    if res is None:
        return "the shipped tests don't come to an end"
    if res.returncode == 0 and "\n# fail 0" in res.stdout and "\n# pass 0" not in res.stdout:
        return ""
    failed = [line.strip()[7:].split(" - ", 1)[-1] for line in res.stdout.splitlines() if line.strip().startswith("not ok ")]
    return f"shipped tests fail: {', '.join(failed[:3])}"[:300]


def path_to(got, want, at=""):
    """Where two answers first differ, and how."""
    if isinstance(got, dict) and isinstance(want, dict):
        for key in list(want) + [k for k in got if k not in want]:
            if key not in got or key not in want:
                return f"{at}.{key} is {'missing' if key not in got else 'too much'}"
            if got[key] != want[key]:
                return path_to(got[key], want[key], f"{at}.{key}")
    if isinstance(got, list) and isinstance(want, list):
        for n, (a, b) in enumerate(zip(got, want)):
            if a != b and len(got) == len(want):
                return path_to(a, b, f"{at}[{n}]")
        lacks, extra = [w for w in want if w not in got], [g for g in got if g not in want]
        parts = [f"lacks {json.dumps(one)}" for one in lacks[:1]] + [f"has {json.dumps(one)}, which is wrong" for one in extra[:1]]
        if parts:
            return f"{at} {' and '.join(parts)}"
    return f"{at} is {json.dumps(got)}, expected {json.dumps(want)}"


def wrong(run, played):
    """What is wrong with a run as it was played on the work, or an empty string."""
    nights, n = 0, 0
    broke = played.get("broke")
    for step, (what, *rest) in enumerate(run["steps"]):
        if broke and broke["step"] == step:
            doing = {"open": "opening the book", "close": "closing the book"}.get(what) or f"{rest[0]}()"
            return f"{doing} breaks after {nights} openings: {broke['text']}"
        nights += what == "open"
        if what not in ("do", "ask"):
            continue
        got, want = played["came"][n], run["want"][n]
        n += 1
        asked = f"after {nights} openings, {rest[0]}({', '.join(json.dumps(a, ensure_ascii=False) for a in rest[1])})"
        if ("refused" in got) != ("refused" in want):
            return f"{asked} " + (f"is refused: {got['refused']}" if "refused" in got else "should be refused: " + want["refused"])
        if "refused" not in got and got != want:
            return f"{asked}{path_to(got.get('value'), want.get('value'))}"
    return ""


def verdict(tmp):
    problem = shipped_tests()
    if problem:
        return problem
    runs = ours(HERE / "plan.mjs", {"stories": True, "weeks": WEEKS})

    # Folders as the shipped version leaves them, with its snapshot: the shop's, and some that it makes here.
    old = [("the shop's folder in data/", SHIPPED / "data", 7, "2026-06-22T06:30:00Z")]
    lives = [dict(run, folder=str(tmp / f"old-{n}")) for n, run in enumerate(ours(HERE / "plan.mjs", {"weeks": OLD_WEEKS}))]
    for n, life in enumerate(lives):
        steps = [s for s in life["steps"] if s[0] != "months away"]
        life["steps"] = steps[:max(i for i, s in enumerate(steps) if s[0] == "close") + 1]
        old.append((f"a folder of the version before, no. {n + 1}", life["folder"], 40 + n, "2026-09-10T06:30:00Z"))
    ours(HERE / "drive.mjs", [{"folder": life["folder"], "steps": life["steps"]} for life in lives])
    runs += ours(HERE / "plan.mjs", {"from": [{"name": a, "folder": str(b), "seed": c, "day": d} for a, b, c, d in old]})

    for n, run in enumerate(runs):
        run["at"] = str(tmp / f"run-{n}")
    played, problem = node(HERE / "drive.mjs", WORK, [{"folder": run["at"], "from": run["folder"], "steps": run["steps"]} for run in runs])
    if played is None:
        return f"the program {problem}" if problem.startswith("doesn't") else f"the program breaks: {problem}"
    for run, one in zip(runs, played):
        problem = wrong(run, one)
        if problem:
            return f"{run['name']}: {problem}"
    return ""


with tempfile.TemporaryDirectory(prefix="hirebook-") as made:
    reason = verdict(Path(made))
passcheck.finish(not reason, reason.replace("\n", " ").encode("ascii", "backslashreplace").decode()[:500])
