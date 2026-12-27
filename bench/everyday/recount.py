"""recount.py prints the reading of this round again, from runs.csv, with the round's own rule (rule.py) and reading (read.py).
The sentences in the rule's own words and the table of every task in docs/BENCHMARK_0.3.2.md come from what it prints. The page's other figures were worked out
from the same runs. No paid call, and Python's standard library alone."""
import contextlib, csv, io, sys, types
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(r: dict) -> dict:
    """One line of runs.csv in the shape that read.py takes. What a run said and wrote isn't in the file, and nothing here needs it."""
    turns = [{"ended_by": None, "denied": 0, "seconds": 0} for _ in range(int(r["answers"]))]
    if turns:
        turns[-1].update(ended_by=r["ended"] or None, denied=int(r["refused"]), seconds=int(r["seconds"]))
    who = [{"who": "main", "usd": 0.0, "models": dict.fromkeys(r["ran_on"].split(), 0.0)}]
    who += [{"who": "agent", "usd": float(r["agents_usd"]) / int(r["agents"]), "models": {}} for _ in range(int(r["agents"]))]
    return {"id": f"{r['task']}~{r['side']}~{r['run']}", "task": r["task"], "arm": r["side"], "run": int(r["run"] or 0), "aside": r["aside"] or None, "usd": float(r["usd"]),
            "unseen": float(r["usd_unseen"]), "solved": r["solved"] == "1", "visible_ok": r["visible_ok"] == "1", "thin": r["thin"] == "1", "agents": int(r["agents"]), "turns": turns, "who": who}


def reading() -> str:
    with open(HERE / "runs.csv", newline="", encoding="utf-8") as f:
        runs = [run(r) for r in csv.DictReader(f)]
    # read.py takes the runs from the round's folder, through two files that hold the money and the sessions. Here they come from runs.csv.
    sys.modules["step"] = types.SimpleNamespace(rows=lambda step: [r for r in runs if not r["aside"]], closed=lambda step: True, ASIDE=HERE)
    sys.modules["money"] = types.SimpleNamespace(lines=lambda path: [r for r in runs if r["aside"]])
    sys.path.insert(0, str(HERE))
    import read
    read.held = lambda: ""  # it compares files of the machine that the round ran on
    with contextlib.redirect_stdout(io.StringIO()) as out:
        read.main()
    return out.getvalue()


if __name__ == "__main__":
    print(reading())
