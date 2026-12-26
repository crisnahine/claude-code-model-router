#!/usr/bin/env python3
"""Print the jobs of a service in the order in which they start, and how long a run can take.

    python3 tools/plan.py checkout
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NO_LIMIT = 360  # The runner ends any job after six hours.


def stages(jobs):
    """[[names]]: the jobs that can start together, stage after stage."""
    done, order, left = set(), [], dict(jobs)
    while left:
        ready = sorted(name for name, job in left.items() if set(job.get("needs", [])) <= done)
        if not ready:
            raise ValueError(f"these jobs wait for each other: {', '.join(sorted(left))}")
        order.append(ready)
        done.update(ready)
        for name in ready:
            del left[name]
    return order


def longest(jobs):
    """The most minutes from the start of a run to its end, if no job waits for a runner."""
    ends = {}
    for stage in stages(jobs):
        for name in stage:
            start = max((ends[other] for other in jobs[name].get("needs", [])), default=0)
            ends[name] = start + jobs[name].get("timeout_minutes", NO_LIMIT)
    return max(ends.values())


def runs(job, versions):
    """What a job runs on: each version of the matrix, its one runtime, or nothing of ours."""
    if job.get("matrix"):
        return ", ".join(versions)
    return job.get("runtime", "-")


def lines(ci):
    language, versions = next(iter(ci["matrix"].items()))
    yield f"{ci['service']}: {language}, at most {longest(ci['jobs'])} minutes"
    for number, stage in enumerate(stages(ci["jobs"]), 1):
        for name in stage:
            job = ci["jobs"][name]
            limit = job.get("timeout_minutes")
            yield "  {:<2} {:<14} {:>5}  {:<20} {:<24} {}".format(
                number, name, f"{limit} m" if limit else "-", job["runner"], runs(job, versions),
                "required" if name in ci["required_checks"] else "").rstrip()


def main(argv):
    if len(argv) != 1:
        print(__doc__.strip())
        return 2
    path = ROOT / "services" / argv[0] / "ci.json"
    if not path.is_file():
        print(f"there is no service {argv[0]}")
        return 1
    print("\n".join(lines(json.loads(path.read_text(encoding="utf-8")))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
