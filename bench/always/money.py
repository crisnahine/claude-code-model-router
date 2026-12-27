"""The money. Two records: money.jsonl has one line for each run that ended, however it ended, and holds/ has one file for each process at work, with
what it may still spend. A line is written before the hold is given back, and a hold whose run already has a line counts for nothing, so a kill at
any point leaves each dollar on record once. Every change happens under one lock."""
import contextlib, fcntl, json, os, subprocess, time
from pathlib import Path

import conf

BOOK, HOLDS = conf.OUT / "money.jsonl", conf.OUT / "holds"


@contextlib.contextmanager
def locked():
    conf.OUT.mkdir(parents=True, exist_ok=True)
    with open(conf.OUT / "money.lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def lines(path: Path) -> list:
    """The whole lines of a file; one that a kill cut short is left out, since its hold is still there."""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines() if path.is_file() else []:
        with contextlib.suppress(ValueError):
            out.append(json.loads(line))
    return out


def add(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torn = path.is_file() and path.stat().st_size and path.read_bytes()[-1:] != b"\n"
    with open(path, "a", encoding="utf-8") as f:
        f.write("\n" * bool(torn) + json.dumps(row, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())


def book() -> dict:
    return {r["id"]: r for r in lines(BOOK)}


def holds() -> dict:
    out = {}
    for p in HOLDS.glob("*.json"):
        with contextlib.suppress(ValueError, OSError):
            out[p] = json.loads(p.read_text())
    return out


def held(h: dict, paid: dict) -> float:
    return h["rest"] + (0 if h.get("id") in paid else h["run"])


def left(step: str) -> float:
    """What the step may still hold: the smaller of its own ceiling's rest and the total's."""
    paid, all_ = book(), list(holds().values())
    own = conf.CEILING[step] - sum(r["usd"] for r in paid.values() if r["step"] == step) - sum(held(h, paid) for h in all_ if h["step"] == step)
    return min(own, conf.TOTAL - sum(r["usd"] for r in paid.values()) - sum(held(h, paid) for h in all_))


def write(path: Path, h: dict) -> None:
    HOLDS.mkdir(parents=True, exist_ok=True)
    new = path.with_suffix(".new")
    new.write_text(json.dumps(h))
    os.replace(new, path)


def born(pid: int) -> str:
    """When a process began, so a number that the system gave to another one isn't taken for it."""
    return subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()


def alive(h: dict) -> bool:
    return bool(h.get("pid")) and born(h["pid"]) == h.get("born") != ""


class Hold:
    """What one process has set aside: `run` for the run under way and `rest` for the others of its task."""

    def __init__(self, step: str, task: str, run: float, rest: float):
        """Call it under the lock."""
        self.path = HOLDS / f"{step}~{task}~{os.getpid()}.json"
        self.h = {"step": step, "task": task, "run": run, "rest": rest, "pid": os.getpid(), "born": born(os.getpid()), "id": None}
        write(self.path, self.h)

    def set(self, **k) -> None:
        self.h.update(k)
        write(self.path, self.h)

    def enough(self, spent: float) -> bool:
        """Whether the run may go on after `spent`; it takes more from the ceiling when its share runs out, and then from the rest of its task."""
        want = spent + 2 * conf.MARGIN
        if want <= self.h["run"]:
            return True
        with locked():
            more = want + 1 - self.h["run"]
            free = max(0.0, left(self.h["step"]))
            if free >= more:
                self.set(run=self.h["run"] + more)
            elif free + self.h["rest"] >= more:
                self.set(run=self.h["run"] + more, rest=self.h["rest"] - (more - free))
            else:
                return False
        return True

    def pay(self, id_: str, usd: float, **k) -> None:
        with locked():
            add(BOOK, {"id": id_, "step": self.h["step"], "usd": round(usd, 6), "at": time.strftime("%Y-%m-%dT%H:%M:%S"), **k})

    def drop(self) -> None:
        self.path.unlink(missing_ok=True)


def awake(step: str) -> int:
    """How many runs are at work, without those that wait for a cold cache and those of a killed process. Call it under the lock."""
    return sum(not h.get("asleep") for h in living(step))


def living(step: str) -> list:
    """The holds of a step whose processes still run, asked for all at once, since every process that waits asks again and again."""
    mine = [h for h in holds().values() if h["step"] == step and h.get("pid")]
    said = subprocess.run(["ps", "-o", "pid=,lstart=", "-p", ",".join(str(h["pid"]) for h in mine)], capture_output=True, text=True).stdout if mine else ""
    when = dict(x.strip().split(None, 1) for x in said.splitlines())
    return [h for h in mine if when.get(str(h["pid"]), "").strip() == h.get("born")]
