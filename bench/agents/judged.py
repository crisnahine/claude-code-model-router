"""judged.py CLONE: for the day of the release. CLONE is a clone of the repository at the build that goes out. It says whether this round was won, whether the guide for agents
in CLONE still does what the measured build did, and what the round's own page needs, so that `python3 tools/won.py --renew` puts the guide on record. It writes nothing.
It needs Node.js 22.15 or later, as tools/won.py does. It can't see whether the live evals pass, which docs/STRATEGY.md asks for too."""
import sys
from pathlib import Path

import conf, read, rule, step

FOLDER = "bench/agents"


def main(clone: str) -> int:
    root = Path(clone).resolve()
    if not (root / "tools/won.py").is_file():
        sys.exit(f"{root} is no clone of the repository")
    if not step.closed("main") or not step.closed("again"):
        sys.exit("the round isn't over: " + read.SAY["waits"])
    got = read.verdict()
    print(f"What this round says, for the top of its page:\n  {read.result(got['why'])}")
    if got["why"]:
        print("So the guide isn't on record as won. docs/STRATEGY.md says what follows: undo the change together with its entry in bench/won.json, and add a line under \"Tried and dropped\".")
        return 1
    sys.path.insert(0, str(root / "tools"))
    import won
    now, then = won.fingerprints(root), won.measured(conf.COMMIT, root)
    parts = [name for name in now if name.startswith("guide ")]
    other = [name for name in parts if now[name] != then.get(name)]
    for name in parts:
        print(f"  {name}: " + (f"NOT the one that ran at {conf.COMMIT[:9]}, so this round says nothing about it" if name in other else f"as in the build that ran, {conf.COMMIT[:9]}"))
    ratio = {s: got["costs"][s]["ratio"] for s in conf.SESSIONS}
    print(f"""
`run.sh publish CLONE` writes the page and {FOLDER}/. The page is one of its own, docs/BENCHMARK_<name>.md, and has these lines:

**{read.result([])}**

- **What was measured:** Model Router at `{conf.COMMIT[:9]}`, with its options as they come, on Claude Code {conf.VERSION}.
- **What this round judged:** the guide for agents.
- **Where the rule, the records and the scripts are:** [`{FOLDER}/`](../{FOLDER}).

Beside the first of them stand all sentences of `run.sh read`, the Opus session's too ({ratio['opus'][0]:.2f} times, {ratio['opus'][1]:.2f} to {ratio['opus'][2]:.2f}). The page must not hold the sentence for a
round that wasn't won, also not as a quote of the rule. Then, in the clone, with {FOLDER}/FROZEN.json in it:

python3 tools/won.py --renew docs/BENCHMARK_<name>.md

Before that the live evals have to pass on this build (docs/TESTING.md). This script can't see that.""")
    return 1 if other else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
