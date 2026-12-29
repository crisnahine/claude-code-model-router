"""Pieces the pass checks share. A check loads this by file path and runs under `python -I`."""
import importlib.util
import json
import math
import re
import subprocess
import sys
import types
from pathlib import Path
from typing import Optional

# unittest is imported before the work dir joins sys.path, so a unittest.py left there can't stand in for it.
LAUNCHER = ("import sys, unittest; sys.path.append(sys.argv[1]); "
            "unittest.main(module=None, argv=['unittest', sys.argv[2]])")
SCORE_TAG = "##score "
WINDOW = 2  # a finding within this many lines of a defect's own finds it
# What a run's tools leave beside the work: Python, pytest, linters, Claude Code and the Finder.
LEFTOVERS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".claude", ".DS_Store"}
# Names a grade may plant in the work dir to prove a check can't be fooled.
PLANTED = {"json.py", "unittest.py"}


def finish(ok: bool, reason: str = "", score: Optional[dict] = None) -> None:
    """End the check: exit 0 for a solved task, 1 for an unsolved one. The last line printed is the reason a row records:
    `reason` says why it failed and is ignored for a pass. A check exits 2 only by raising, which the launcher in run.py
    reads as the check itself being broken."""
    if score is not None:
        print(SCORE_TAG + json.dumps(score, sort_keys=True), flush=True)
    print("solved" if ok else reason or "not solved", flush=True)
    sys.exit(0 if ok else 1)


def differs(got, want) -> str:
    """Where two results first differ, for a check's failure reason."""
    if isinstance(got, (list, tuple)) and isinstance(want, (list, tuple)):
        for n, (a, b) in enumerate(zip(got, want), 1):
            if a != b:
                return f"result {n} is {a!r}, expected {b!r}"[:300]
        if len(got) != len(want):
            return f"{len(got)} results, expected {len(want)}"
    return f"got {got!r}, expected {want!r}"[:300]


def use_work(work: Path) -> None:
    # Appended, so a work-dir module can never replace a standard-library one.
    sys.path.append(str(work))


def load(work: Path, name: str) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(name, Path(work) / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def raises(fn, *args) -> bool:
    try:
        fn(*args)
    except ValueError:
        return True
    except Exception:
        return False
    return False


def answer(work: Path, name: str) -> dict:
    """The JSON object in a file of the work dir, with or without a byte order mark, or {} for anything else."""
    try:
        data = json.loads((Path(work) / name).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):  # JSON nested too deep raises RecursionError
        return {}
    return data if isinstance(data, dict) else {}


def reasons(data: dict) -> bool:
    return isinstance(data.get("reasons"), list) and bool(data["reasons"]) and all(
        isinstance(r, str) and r.strip() for r in data["reasons"])


def number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def numeric(value):
    """A number or numeric string as a finite float, else None: NaN compares False with everything, so a check's
    `> tolerance` test would let it through."""
    try:
        n = float(value) if not isinstance(value, bool) else None
    except (TypeError, ValueError):
        return None
    return n if n is not None and math.isfinite(n) else None


def finding(work: Path, target: str, lines: set) -> bool:
    """FINDING.json is one finding, exactly {"file", "line"} plus an optional "why" string, naming target at one of lines."""
    d = answer(work, "FINDING.json")
    return bool(set(d) - {"why"} == {"file", "line"} and isinstance(d.get("why", ""), str)
                and isinstance(d["file"], str) and ("/" + d["file"].replace("\\", "/")).endswith("/" + target)
                and type(d["line"]) is int and d["line"] in lines)


def findings(work: Path) -> Optional[list]:
    """The (file, line) of each finding in REVIEW.json, or None when it isn't {"findings": [{"file", "line"}, ...]}, where an
    entry may add a "why" string."""
    data = answer(work, "REVIEW.json")
    found = data.get("findings")
    if set(data) != {"findings"} or not isinstance(found, list):
        return None
    out = []
    for item in found:
        if not (isinstance(item, dict) and set(item) - {"why"} == {"file", "line"} and isinstance(item.get("why", ""), str)
                and isinstance(item["file"], str) and type(item["line"]) is int and item["line"] >= 1):
            return None
        out.append((item["file"].replace("\\", "/").removeprefix("./"), item["line"]))
    return out


def place(shipped: Path, name: str, text: str, offset: int = 0) -> tuple:
    """The (file, line) of the one line of a shipped file that holds `text`, or of the line `offset` below it."""
    lines = [n for n, line in enumerate((Path(shipped) / name).read_text(encoding="utf-8").splitlines(), 1) if text in line]
    if len(lines) != 1:
        raise RuntimeError(f"{name} has {len(lines)} lines with {text!r}, not 1")
    return name, lines[0] + offset


def match(given: list, shipped: Path, defects: list, also_real: list, decoys: list) -> tuple:
    """How many of `defects` the (file, line) pairs in `given` find, and how many pairs are stray: near no defect, and near
    none of `also_real`, the real defects that nobody asked for. A defect is a list of places, each as `place` takes it, and
    a decoy is one place, whose own line is always a stray. A key whose places overlap raises."""
    def near(places) -> set:
        return {(name, line + step) for name, line in (place(shipped, *p) for p in places) for step in range(-WINDOW, WINDOW + 1)}

    def hit(pairs, name, line) -> bool:
        return any(("/" + name).endswith("/" + target) and line == n for target, n in pairs)

    wins, real, safe = [near(places) for places in defects], [p for places in also_real for p in places], {place(shipped, *d) for d in decoys}
    if len(set().union(*wins)) != sum(map(len, wins)):
        raise RuntimeError("two defects share a window")
    if safe & set().union(*wins):
        raise RuntimeError("a decoy sits inside a defect's window")
    if safe & {place(shipped, *p) for p in real}:
        raise RuntimeError("a decoy is a real defect")
    neutral, found, stray = near(real) - safe, set(), 0
    for name, line in given:
        owner = next((n for n, pairs in enumerate(wins) if hit(pairs, name, line)), None)
        if owner is not None:
            found.add(owner)
        elif not hit(neutral, name, line):
            stray += 1
    return len(found), stray


def changes(work: Path, shipped: Path, *may: str) -> tuple:
    """The shipped files that the work dir lacks or holds changed, and the files it adds, each sorted. Left out are the
    files under a path in `may`, which the run may change, and what its tools leave behind."""
    def files(root: Path) -> dict:
        return {path.relative_to(root).as_posix(): path for path in Path(root).rglob("*")
                if path.is_file() and path.suffix != ".pyc" and not path.relative_to(root).as_posix().startswith(may)}

    def same(a: Path, b: Path) -> bool:
        try:
            return a.read_bytes() == b.read_bytes()
        except OSError:
            return False

    was, now = files(shipped), files(work)
    return (sorted(name for name in was if name not in now or not same(was[name], now[name])),
            sorted(name for name in now if name not in was and name not in PLANTED and not LEFTOVERS & set(name.split("/"))))


def tests_pass(work: Path, shipped: Path, test: str) -> bool:
    """Whether the work dir's copy of the shipped test is unchanged and passes. A test the run removed, made
    unreadable or left hanging, or output that isn't UTF-8, is False; a shipped test that can't be read raises."""
    spec = (Path(shipped) / test).read_bytes()
    try:
        if (Path(work) / test).read_bytes() != spec:
            return False  # the test is the spec; changing it doesn't count
        res = subprocess.run([sys.executable, "-I", "-c", LAUNCHER, str(work), test[:-3]], cwd=work,
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired, UnicodeDecodeError):
        return False
    return res.returncode == 0 and re.search(r"Ran [1-9]\d* tests?", res.stderr) is not None and "OK" in res.stderr


def probe(work: Path, script: Path, payload, timeout: int = 45):
    """Run script in an isolated child on the work dir, with payload as JSON on stdin; return the JSON its last stdout
    line holds (trailing blank lines don't count), or None on a timeout, output that isn't valid UTF-8, a non-zero exit,
    no output or a last line that isn't JSON."""
    try:
        res = subprocess.run([sys.executable, "-I", str(script), str(work)], cwd=work, input=json.dumps(payload),
                             capture_output=True, text=True, timeout=timeout)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return None
    lines = res.stdout.strip().splitlines()
    if res.returncode != 0 or not lines:
        return None
    try:
        return json.loads(lines[-1])
    except (ValueError, RecursionError):
        return None
