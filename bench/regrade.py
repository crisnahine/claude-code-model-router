"""Grade the rows of a task again with today's check, from the work each row kept, after a change to the check alone
or when the check broke for a cause that has passed, such as a full disk.
A task whose brief or repo/ changed needs new runs: its rows answered another question.

  python3 bench/regrade.py bench/results/*.jsonl --tasks review-three-changes,deadlock-three-modules
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

import rowfile
import run


def lay_out(row: dict, task: dict, scratch: Path) -> str | None:
    """Write the work and the reply the row kept into `scratch`, or say why the row can't give them back whole."""
    final = row.get("final_answer")
    if not isinstance(final, dict):
        return "it kept no work"
    if final.get("omitted"):
        return "it kept its work without " + ", ".join(final["omitted"])
    if len(final["reply"]) >= run.FINAL_ROW_CHARS:
        return "it kept only the start of its reply"
    work = scratch / "work"
    shutil.copytree(task["dir"] / "repo", work)
    for name in final["removed"]:
        (work / name).unlink()
    for name, text in final["files"].items():
        for above in (work / name).parents:  # a run can put a folder where the task ships a file
            if above.is_file():
                above.unlink()
        if (work / name).is_dir():  # or a file where it ships a folder
            shutil.rmtree(work / name)
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        (work / name).write_bytes(text.encode("utf-8"))
    (scratch / "answer.txt").write_text(final["reply"], encoding="utf-8")
    return None


def regrade(row: dict, task: dict) -> tuple[dict, str | None]:
    """The row with today's grade and its first one under `graded_before`, or the row as it was and why. A run the
    harness stopped stays failed, as run.py has it, and its reason then says when its files pass the check."""
    check = task["dir"] / "check.py"
    if row["grade"]["check_hash"] == run.check_hash(check) and row["grade"]["verdict"] != "broken":
        return row, None
    if row["grade"]["verdict"] == "stopped":
        return row, "the bench stopped the run before its check finished"
    with tempfile.TemporaryDirectory(prefix="mrbench-regrade-", dir=run.runs_folder()) as tmp:
        missing = lay_out(row, task, Path(tmp))
        if missing:
            return row, missing
        graded = run.grade(check, Path(tmp) / "work", Path(tmp) / "answer.txt")
    if graded.verdict == "broken":
        return row, f"the check broke on it: {graded.reason}"
    first = row.get("graded_before") or {key: row[key] for key in ("grade", "passed", "task_revision")}
    if row.get("stopped_by"):
        graded = run.Grade("fail", first["grade"]["reason"] + rowfile.STOPPED_PASSES * graded.passed, graded.check_hash)
    # A run that kept no result of the brief's tests, as a stopped one, stays unknown.
    silent = {"silent_wrong": not graded.passed and row["visible_pass"]} if isinstance(row.get("visible_pass"), bool) else {}
    return {**row, "grade": graded._asdict(), "passed": graded.passed, "task_revision": task["revision"], **silent,
            "graded_before": first}, None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("results", nargs="+", type=Path)
    parser.add_argument("--tasks", required=True, help="the tasks whose check changed, with commas between them; every "
                                                       "row of them is graded again, in every arm")
    args = parser.parse_args(argv)
    tasks = {t["id"]: t for t in run.load_tasks()}
    names = args.tasks.split(",")
    if unknown := [name for name in names if name not in tasks]:
        parser.error(f"no such task: {', '.join(unknown)}")
    with contextlib.ExitStack() as locks:  # held until the last file is written, else a row that a round adds meanwhile is lost
        paths = list(dict.fromkeys(path.resolve() for path in args.results))
        if missing := [str(path) for path in paths if not path.is_file()]:  # before a lock makes a file of its own
            parser.error(f"no such results file: {', '.join(missing)}")
        for path in paths:
            try:
                locks.enter_context(rowfile.lock(path))
            except BlockingIOError:
                parser.error(f"another process is writing {path}: grade its rows again once it has ended")
        try:
            files = {path: rowfile.read(path) for path in paths}
        except (OSError, ValueError) as exc:
            parser.error(f"can't read the results: {exc}")
        return grade_files(files, {name: tasks[name] for name in names})


def grade_files(files: dict[Path, list[dict]], tasks: dict[str, dict]) -> int:
    """Grades the rows of `tasks` in each file again and writes the file anew where one changed."""
    arms, left, current = Counter(), 0, 0
    for path, rows in files.items():
        after = []
        for row in rows:
            new, why = regrade(row, tasks[row["task"]]) if row["task"] in tasks else (row, None)
            after.append(new)
            where = f"{path.name}: {row['task']}, {row['config']}, run {row['run']}"
            if why:
                left += 1
                print(f"{where}: left as it was, since {why}")
            elif new is not row:
                arms[row["config"], "graded"] += 1
            elif row["task"] in tasks and row["grade"]["verdict"] != "stopped":
                current += 1
            if new["passed"] != row["passed"]:
                arms[row["config"], "solved" if new["passed"] else "failed"] += 1
                print(f"{where}: {'failed to solved' if new['passed'] else 'solved to failed'}; before: "
                      f"{row['grade']['reason']}; now: {new['grade']['reason']}")
        if after != rows:  # beside the file, then in its place, so a stop part-way leaves the paid rows whole
            fresh = path.with_suffix(".new")
            fresh.write_bytes("".join(json.dumps(rowfile.redact(r), sort_keys=True) + "\n" for r in after).encode("utf-8"))
            os.replace(fresh, path)
    for config in sorted({config for config, _ in arms}):
        print(f"{config}: {arms[config, 'graded']} graded again, {arms[config, 'solved']} failed to solved, "
              f"{arms[config, 'failed']} solved to failed")
    if current:
        print(f"rows that have today's grade already: {current}")
    print(f"rows left as they were: {left}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
