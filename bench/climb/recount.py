"""recount.py counts the study of the two hardest tasks again, from runs.csv and the medium runs in ../everyday/runs.csv, and prints the table and the figures of
docs/BENCHMARK_OPUS_5.6_2026-12-26.md. RULES.md has the rule. No paid call, and Python's standard library alone."""
import csv
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent
NAMES = {"sonnet": "Sonnet 5.6", "opus": "Opus 5.6", "fable": "Fable 5.2"}
MEDIUM = {"plain": "opus-medium", "sonnet": "sonnet-medium"}  # the sides of the everyday round without the plugin
LINE = "csv-import-rules"  # its check has the line that can be read in two ways
THERE = {"opus-medium": 2, "sonnet-medium": 3}  # how many medium runs missed that line alone: looked up in what they wrote, which isn't published


def table(path: Path) -> list:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    rows = table(HERE / "runs.csv")
    runs, aside, by = [r for r in rows if not r["aside"]], [r for r in rows if r["aside"]], {}
    for r in runs + [{**r, "setting": MEDIUM[r["side"]]} for r in table(HERE.parent / "everyday/runs.csv") if r["side"] in MEDIUM and not r["aside"]]:
        by.setdefault(r["task"], {}).setdefault(r["setting"], []).append(r)
    print("| Task | Setting | Solved | Solved, or missed the disputed line alone | A run |\n| :- | :- | -: | -: | -: |")
    whole = {}
    for task in dict.fromkeys(sorted(r["task"] for r in runs)):
        for setting, mine in sorted(by[task].items(), key=lambda x: mean(float(r["usd"]) for r in x[1])):
            (model, effort), n, solved = setting.split("-"), len(mine), sum(r["solved"] == "1" for r in mine)
            but = solved + (THERE[setting] if setting in THERE else sum(r["disputed"] == "1" for r in mine)) if task == LINE else solved
            whole.setdefault(setting, []).append((solved == n, but == n))
            print(f"| `{task}` | {NAMES[model]}, {effort} | {solved} of {n} | {f'{but} of {n}' if task == LINE else '-'} | ${mean(float(r['usd']) for r in mine):.2f} |")
    least = min(len(mine) for task in by for setting, mine in by[task].items() if setting not in THERE and task in {r["task"] for r in runs})
    for at, words in enumerate(("solved both tasks every time", "the same with the disputed line left out")):
        print(f"{words}: {', '.join(s for s in whole if all(x[at] for x in whole[s])) or 'no setting'}")
    print(f"{least} of {least} still allows {100 * (1 - .05 ** (1 / least)):.0f} in 100 failures (one-sided 95% limit)")
    print(f"The {len(runs)} runs cost ${sum(float(r['usd']) for r in runs):.2f} at list price")
    print(f"set aside: {len(aside)} runs for ${sum(float(r['usd']) for r in aside):.2f}, " + ", ".join(f"{sum(r['setting'] == s for r in aside)} {s}" for s in sorted({r["setting"] for r in aside})))
    print("minutes a run, the middle one: " + ", ".join(f"{task} {s} {median(int(r['seconds']) for r in mine) / 60:.1f}" for task in dict.fromkeys(r["task"] for r in runs) for s, mine in by[task].items()))


if __name__ == "__main__":
    main()
