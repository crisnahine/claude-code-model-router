"""Everything that is chosen by hand: the plugin under test, the ceilings, the arms and the tasks. `run.sh free` freezes this file with the rest."""
import json, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The plugin under test, named in these two lines and nowhere else. The tasks of the repository, their checks and bench/run.py come from the same commit.
REPO = Path("/path/to/your/clone")  # the folder of your clone of this repository
COMMIT = "246b21d868c5270cf77eada0d232907e3b56b39b"

PRICED = "5b851c76c"  # an earlier commit there, whose records and pages the prices below are from

VERSION = "2.1.358"  # Claude Code
FABLE, OPUS = "claude-fable-5-2", "claude-opus-5-6"
# Dollars, each step's own. At the prices below `main` costs $328.77 and the gate $6.45, and `again` would cost $657.54 if every task decided in both sessions. The owner
# set no limit: these are a guard against a runaway, about four times the first and more than all of the last. Each run has a limit of its own too, `most` below.
CEILING = {"gate": 30, "main": 1300, "again": 800}
TOTAL = 2130  # dollars, all steps together
AT_ONCE = 4  # processes side by side
SEED = 20261228

# Plain Claude Code and the plugin with its options as they come, each in a session on Fable 5.2 and in one on Opus 5.6, at medium, which both have with no setting at all.
ARMS = {"plain-fable": {"plugin": False, "effort": None, "model": FABLE}, "plugin-fable": {"plugin": True, "effort": None, "model": FABLE},
        "plain-opus": {"plugin": False, "effort": None, "model": OPUS}, "plugin-opus": {"plugin": True, "effort": None, "model": OPUS}}
SESSIONS = {"fable": "Fable 5.2", "opus": "Opus 5.6"}


def T(name, command, fable, opus, minutes=60, most=(40, 20), where=None):
    """A task: the command that sets it off; what it cost at medium in a round of 0.3.1, without the plugin and with it, in a Fable session (bench/fable/runs.csv) and in an
    Opus session (docs/BENCHMARK_0.3.1.md); how long one session may take; what a run may cost at all in each of the two, as there; and the folder it is copied from if the
    commit doesn't have it."""
    usd = {"plain-fable": fable[0], "plugin-fable": fable[1], "plain-opus": opus[0], "plugin-opus": opus[1]}
    return {"name": name, "command": command, "usd": usd, "minutes": minutes, "most": dict(zip(SESSIONS, most)), "where": where}


NEW = "/path/to/the/five/other/tasks"  # the five that aren't in the repository
# The 20 tasks of both rounds of 0.3.1. The verdict on cost rests on these alone.
TASKS = [
    T("deadlock-three-modules", "find-and-fix", (8.00, 6.26), (4.22, 4.23)), T("audit-retry-budgets", "work-out", (12.48, 3.62), (3.53, 2.38)),
    T("review-three-changes", "review-change", (5.48, 4.11), (3.08, 3.05)), T("migrate-ledger-v3", "build-change", (9.53, 3.35), (3.45, 2.23)),
    T("rules-expense-claims", "work-out", (4.52, 1.94), (2.05, 1.51)), T("review-seeded-diff", "review-change", (3.44, 1.81), (1.55, 1.72)),
    T("migrate-logging-six-packages", "build-change", (6.76, 3.09), (3.11, 2.73)), T("contract-renewals", "work-out", (5.80, 2.54), (2.74, 2.28)),
    T("config-tenant-limits", "work-out", (3.37, 2.05), (1.53, 1.22)), T("rules-service-credits", "work-out", (4.01, 1.68), (1.68, 1.13)),
    T("httpkit-v2-six-services", "build-change", (2.60, 1.96), (1.84, 1.59)), T("review-dispatch-change", "review-change", (2.07, 1.53), (1.17, 1.32)),
    T("cachefix-stale-across-services", "find-and-fix", (6.84, 6.99), (2.15, 2.77)), T("wallet-race-in-payments", "find-and-fix", (4.09, 3.06), (2.37, 3.17)),
    T("licence-inventory", "work-out", (2.77, 1.26), (1.25, 0.85)), T("review-billing-change", "review-change", (2.11, 1.46), (1.11, 1.77)),
    T("recheck-quarter-figures", "work-out", (4.50, 2.76), (2.17, 1.94), where=NEW), T("tests-that-catch-rewrites", "build-change", (22.56, 7.78), (6.14, 6.36), where=NEW),
    T("review-same-behaviour", "review-change", (4.01, 2.39), (1.62, 1.95), where=NEW), T("claims-about-the-board", "work-out", (2.30, 1.95), (1.17, 1.09), where=NEW)]
# The hard task of the round on Fable, read apart, with the time and the price limit that it had there at medium. No round had it in an Opus session, so that price is a
# guess: the $7.20 that the harness of that round had put down for it, and a little more. Its price limit is three times that, as the rule of the round on Opus would have it.
HARD = [T("tests-that-catch-pools", "build-change", (27.91, 12.81), (8.00, 8.00), 90, (63.89, 24), NEW)]
TASKS_HASH = "08c42ee9f6ae1a29"  # of the 21 folders as the round on Fable froze them (step.tasks_hash)

GATE = "review-billing-change"  # the cheapest
GATE_TASK = next(t for t in TASKS if t["name"] == GATE)
PAUSE, PAUSES = 60, 5  # seconds before a run that met a limit is tried again, twice as long each time, and how many times
POLL = 5  # seconds between two looks at a session's clock and spend
MARGIN = 1.0  # dollars a session can spend between the look that ends it and its end
# A fixed small job, about a second of pure CPU work: it prints how long it took in truth and how much CPU time it got. A run starts only when the first is at most OVER times the second.
GAUGE = [sys.executable, "-I", "-S", "-c", "import time\nt, c, x = time.perf_counter(), time.process_time(), 0\nfor i in range(13000000):\n    x += i * i\nprint(time.perf_counter() - t, time.process_time() - c)"]
OVER, AGAIN, EACH = 2.0, 10, 60  # seconds: from a first bad figure to the second, and then from one try to the next
BATTERY, DISK = 50, 5  # no run starts under this charge in % without mains, or with fewer GiB free
PATIENCE = 1800  # seconds that a step waits for mains or room before it ends; the same command then goes on
POWER = ["pmset", "-g", "batt"]

# What must be hidden from every run beside what bench/run.py hides: this machine's copies of the answers.
ANSWERS = [str(Path.home() / ".config/model-router-bench"), str(REPO), str(HERE),
           "/opt/homebrew/Library", "/opt/homebrew/docs", "/opt/homebrew/.git"]

# All that a session or a proof gets of the environment that it was started from. A task's check gets the same without the login.
LOGIN = "CLAUDE_CODE_OAUTH_TOKEN"
SMALL = ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "LC_CTYPE", "TERM", LOGIN)

_frozen = HERE.parent if HERE.name == "code" and (HERE.parent / "FROZEN.json").is_file() else None  # the copy that the free step froze belongs to the folder it lies in
OUT = Path(os.environ.get("REAL_OUT") or _frozen or Path.home() / f".config/model-router-bench/results/{time.strftime('%Y-%m-%d')}-agents")
CLAUDE = (os.environ.get("REAL_CLAUDE") or str(Path.home() / f".local/share/claude/versions/{VERSION}")).split()
FAKE = any(a.endswith("fake.py") for a in CLAUDE)  # a stand-in for claude
API = os.environ.get("REAL_API")  # the real Claude Code with api.py in the place of the API, on this machine alone
PROOF = bool(FAKE or API)  # nothing here is paid
if PROOF:  # the proofs change ceilings and tasks here; a paid run can't
    globals().update(json.loads(os.environ.get("REAL_TEST") or "{}"))
if API:  # no way out but to this machine's own ports, nothing written outside this proof's folder, and no login within reach
    _home = str(Path.home())
    CLAUDE = ["sandbox-exec", "-p", '(version 1)(allow default)(deny network*)(allow network-outbound (remote ip "localhost:*"))(allow network* (local ip "localhost:*"))'
              f'(deny file-write*)(allow file-write* (subpath "{OUT.resolve()}")(subpath "/dev"))(deny process-exec* (literal "/usr/bin/security"))'
              '(allow process-exec* (literal "/bin/ps") (with no-sandbox))'  # the plugin reads its own command line with it
              f'(deny file-read* (subpath "{_home}/.claude")(literal "{_home}/.claude.json")(subpath "{_home}/Library/Keychains")(subpath "{_home}/.config"))', *CLAUDE]
for _k in list(os.environ):  # every script here begins with this file, so nothing else gets any further
    if _k not in SMALL and not _k.startswith("REAL_") and not (FAKE and _k.startswith("FAKE")):
        del os.environ[_k]
TREE = OUT / "tree"
FROZEN = ["run.sh", "conf.py", "money.py", "loop.py", "step.py", "rule.py", "read.py", "sim.py", "judged.py", "recount.py", "pagewords.py", "publish.py", "test_bench_agents.py", "fake.py", "api.py", "prove.py", "RULES.md",
          "commands/review-change.md", "commands/work-out.md", "commands/build-change.md", "commands/find-and-fix.md"]


def tasks() -> dict:
    return {t["name"]: t for t in [GATE_TASK] + TASKS + HARD}


if __name__ == "__main__":  # run.sh asks for the folder once, so that a step that goes on past midnight stays in it
    print(OUT)
