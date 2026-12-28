"""What a run left beyond pass or fail: the size of its change, the shipped tests it broke, and whether the
tests the brief names passed. Nothing here calls a model."""
from __future__ import annotations

import difflib
import os
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from headless import running  # noqa: E402

TEST_TIMEOUT = 60  # seconds one shipped test file may run
TOTAL_TIMEOUT = 300  # seconds all the shipped tests of one run may take together
LINE_COUNT_BYTES = 20_000_000  # a file left out of the row is read for its line count only up to this size
# unittest is imported before the work dir joins sys.path, so a unittest.py left there can't stand in for it.
LAUNCHER = ("import sys, unittest; sys.path += sys.argv[2:]; "
            "unittest.main(module=None, argv=['unittest', sys.argv[1]])")
_BEFORE: dict[str, dict[str, bool]] = {}


def _lines(path: Path, root: Path) -> Optional[list[bytes]]:
    """The lines of a file as bytes, None when it can't be read, is over `LINE_COUNT_BYTES`, is a symlink or resolves
    outside `root`."""
    try:
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            return None
        if not path.is_file() or path.stat().st_size > LINE_COUNT_BYTES:
            return None
        return path.read_bytes().splitlines()
    except OSError:
        return None


def _omitted_lines(before: Path, after: Path, shipped: Path, work: Path) -> int:
    """Lines a file too big to keep in the row gained or lost, from a count of each distinct line, so the order of lines
    is not seen; 0 when either side can't be read."""
    new = _lines(after, work)
    old = _lines(before, shipped) if before.is_file() else []
    if new is None or old is None:
        return 0
    a, b = Counter(new), Counter(old)
    return sum(((a - b) + (b - a)).values())


def diff_stats(shipped: Path, final: dict, work: Optional[Path] = None) -> dict:
    """The change a run made to the task's repo/, from the files `run.final_answer` kept: changed lines (added plus
    removed) and files changed, added and removed. A file the row could not keep (`omitted`) counts as changed or
    added, with its lines counted from `work` when given."""
    lines, changed, added = 0, [], []
    for rel, text in sorted((final.get("files") or {}).items()):
        before = shipped / rel
        if before.is_file():
            old = before.read_text(encoding="utf-8", errors="replace").splitlines()
            diff = list(difflib.unified_diff(old, text.splitlines(), lineterm="", n=0))[2:]  # past the two file headers
            lines += sum(1 for d in diff if d.startswith(("+", "-")))
            changed.append(rel)
        else:
            lines += len(text.splitlines())
            added.append(rel)
    omitted = list(final.get("omitted") or [])
    for rel in omitted:
        (changed if (shipped / rel).is_file() else added).append(rel)
        if work is not None:
            lines += _omitted_lines(shipped / rel, work / rel, shipped, work)
    removed = list(final.get("removed") or [])
    for rel in removed:
        try:
            lines += len((shipped / rel).read_text(encoding="utf-8", errors="replace").splitlines())
        except OSError:
            pass
    return {"lines": lines, "files_changed": len(changed), "files_added": len(added), "files_removed": len(removed),
            "omitted": len(omitted)}


def shipped_tests(shipped: Path) -> list[str]:
    """The test files the task ships, as paths from its repo/."""
    return sorted(p.relative_to(shipped).as_posix() for p in shipped.rglob("*.py")
                  if "__pycache__" not in p.parts and (p.name.startswith("test_") or p.name.endswith("_test.py")))


def named_in(tests: list[str], brief: str) -> list[str]:
    """The tests whose file name the brief mentions: the ones a user can see fail."""
    return [t for t in tests if Path(t).name in brief]


def _import_path(root: Path, test: str) -> list[str]:
    """Where a shipped test finds what it imports: the root, the folder each `tests` folder above it is in, and the
    folders in libs/."""
    beside = [root / folder.parent for folder in Path(test).parents if folder.name == "tests"]
    return [str(p) for p in (root, *beside, *sorted((root / "libs").glob("*/")))]


def _run(root: Path, tests: list[str], jail: list[str], env: dict, deadline: float) -> dict[str, bool]:
    out = {}
    for test in tests:
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError(f"the shipped tests passed the {TOTAL_TIMEOUT} s cap after {len(out)} of {len(tests)}")
        module = test[:-3].replace("/", ".")
        try:
            with running([*jail, sys.executable, "-I", "-c", LAUNCHER, module, *_import_path(root, test)],
                         cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
                err = proc.communicate(timeout=min(TEST_TIMEOUT, left))[1].decode("utf-8", "replace")
            out[test] = proc.returncode == 0 and "OK" in err and "Ran 0 tests" not in err
        except (OSError, subprocess.TimeoutExpired):
            out[test] = False
    return out


def test_outcomes(shipped: Path, work: Path, brief: str, scratch: Path, jail: list[str], env: dict) -> Optional[dict]:
    """`tests_broken`: shipped tests that pass on repo/ and fail on the answer, apart from those the brief names, and
    `visible_pass`: whether the named tests pass on the answer. The shipped copy of each test is put over the work
    dir's, so a test the run edited can't pass for it. None when the task ships no test."""
    tests = shipped_tests(shipped)
    if not tests:
        return None
    env = {**env, "PYTHONDONTWRITEBYTECODE": "1"}
    key = str(shipped)
    if key not in _BEFORE:
        before = scratch / "before"
        shutil.copytree(shipped, before, symlinks=True)
        _BEFORE[key] = _run(before, tests, jail, env, time.monotonic() + TOTAL_TIMEOUT)
    after = scratch / "after"
    shutil.copytree(work, after, symlinks=True, ignore_dangling_symlinks=True)
    for test in tests:
        place = after
        for part in Path(test).parts:  # from the top, since a link the run left there can lead out of the copy
            place /= part
            if place.is_symlink():
                place.unlink()
        os.makedirs(place.parent, exist_ok=True)
        shutil.copyfile(shipped / test, place)
    now = _run(after, tests, jail, env, time.monotonic() + TOTAL_TIMEOUT)
    named = named_in(tests, brief)
    return {"tests_broken": sorted(t for t in tests if t not in named and _BEFORE[key][t] and not now[t]),
            "visible_pass": all(now[t] for t in named) if named else None}
