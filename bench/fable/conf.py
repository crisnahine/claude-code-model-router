"""Everything that is chosen by hand: the plugin under test, the ceilings, the arms and the tasks. `run.sh free` freezes this file with the rest."""
import json, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The plugin under test, named here and nowhere else. The tasks, their checks and bench/run.py come from the same commit.
COMMIT = "efdd0e94"
REPO = Path("/path/to/your/clone")  # the folder of your clone of this repository

VERSION = "2.1.358"  # Claude Code
MODEL = "claude-fable-5-2"
CEILING = {"gate": 14, "levels": 0, "main": 760, "again": 240}  # dollars, each step's own
TOTAL = 1014  # dollars, all steps together. The owner set no limit on 2026-12-26; this one is a guard against a runaway
AT_ONCE = 3  # processes side by side
SEED = 20261226

# Plain Claude Code and the plugin, each at medium, which Fable 5.2 has with no setting at all (seen in a session on 2026-12-26), and at xhigh.
ARMS = {"plain-medium": {"plugin": False, "effort": None}, "plugin-medium": {"plugin": True, "effort": None},
        "plain-xhigh": {"plugin": False, "effort": "xhigh"}, "plugin-xhigh": {"plugin": True, "effort": "xhigh"}}


def T(name, command, usd, minutes=60, where=None, screen=None):
    """A task: the command that sets it off, what a plain run cost at medium with agents, how long one session may take, the folder it is copied
    from if the commit doesn't have it, and for a hard one the paid screen that let it in."""
    return {"name": name, "command": command, "usd": usd, "minutes": minutes, "where": where, "screen": screen}


DRAFTS_HARD = "/path/to/the/five/new/tasks"  # they aren't in this repository
# The 16 of the review, with the price of their stored run (Claude Code 2.1.356, told to use agents), and 4 more. The verdict on cost rests on these 20 alone.
TASKS = [
    T("deadlock-three-modules", "find-and-fix", 2.25), T("audit-retry-budgets", "work-out", 2.11), T("review-three-changes", "review-change", 1.75),
    T("migrate-ledger-v3", "build-change", 1.68), T("rules-expense-claims", "work-out", 1.67), T("review-seeded-diff", "review-change", 1.37),
    T("migrate-logging-six-packages", "build-change", 1.37), T("contract-renewals", "work-out", 1.31), T("config-tenant-limits", "work-out", 1.22),
    T("rules-service-credits", "work-out", 1.18), T("httpkit-v2-six-services", "build-change", 1.16), T("review-dispatch-change", "review-change", 1.13),
    T("cachefix-stale-across-services", "find-and-fix", 1.09), T("wallet-race-in-payments", "find-and-fix", .87), T("licence-inventory", "work-out", .83),
    T("review-billing-change", "review-change", .75),
    # Four of the ten written as hard ones, added before any run: alone at medium Haiku 5.5 fails each, and Opus 5.6 solved all five runs of each
    # (results/2026-12-24-screen). So they show it if a weaker model's work gets through. Priced at three times that run alone.
    T("recheck-quarter-figures", "work-out", 1.5, 60, DRAFTS_HARD), T("tests-that-catch-rewrites", "build-change", 3.5, 60, DRAFTS_HARD),
    T("review-same-behaviour", "review-change", 1.0, 60, DRAFTS_HARD), T("claims-about-the-board", "work-out", .7, 60, DRAFTS_HARD)]
# Hard tasks, read apart. One line each, and only after a paid screen: `screen` says which run failed and where its row is. `free` refuses a line without it.
#   T("store-after-power-cuts", "build-change", 3.00, 90, DRAFTS_HARD, "Opus 5.6 failed 2 of 3, .../screen.jsonl"),
HARD = [
    T("tests-that-catch-pools", "build-change", 7.2, 90, DRAFTS_HARD, "alone at medium Sonnet 5.6 failed 3 of 5 and Opus 5.6 solved 5 of 5 (results/2026-12-24-screen)"),
]

GATE = "review-billing-change"  # the cheapest of the review's 16
GATE_TASK = next(t for t in TASKS if t["name"] == GATE)

# The quality test on single agents: lists that can be scored item by item, on the kinds of work the plugin gives to cheaper models.
DRAFTS = "~/.config/model-router-bench/results/2026-12-23-hard-tasks/drafts/tasks"
LISTS = [T("audit-handbook-claims", None, .4, 40, DRAFTS), T("minutes-in-force", None, .4, 40, DRAFTS), T("spec-kit-language", None, .5, 40, DRAFTS),
         T("refactor-live-board", None, .5, 40, DRAFTS), T("rules-expense-claims", None, .4, 40), T("rules-service-credits", None, .3, 40),
         T("config-tenant-limits", None, .3, 40), T("inbox-triage-large", None, .3, 40)]
LEVELS = {"haiku-medium": ("claude-haiku-5-5", .3), "sonnet-medium": ("claude-sonnet-5-6", .75), "opus-medium": ("claude-opus-5-6", 1.5)}  # and the share of a list's price
LEVEL_RUNS = 3

ON_FILE = {"xhigh": 1.75, "plugin-medium": .62, "plugin-xhigh": .62, "command": 2.8}  # what the forecast supposes before the gate: the round of 26 December on Opus, at Fable's prices
STOP_USD = 40  # one arm's work on one task ends here, whatever it still lacks
PAUSE, PAUSES = 60, 5  # seconds before a run that met a limit is tried again, twice as long each time, and how many times
POLL = 5  # seconds between two looks at a session's clock and spend
MARGIN = 1.0  # dollars a session can spend between the look that ends it and its end

# What must be hidden from every run beside what bench/run.py hides: this machine's copies of the answers.
ANSWERS = [str(REPO), str(HERE), "/opt/homebrew/Library", "/opt/homebrew/docs", "/opt/homebrew/.git"]

OUT = Path(os.environ.get("REAL_OUT") or Path.home() / ".config/model-router-bench/results/2026-12-26-fable")
CLAUDE = (os.environ.get("REAL_CLAUDE") or str(Path.home() / f".local/share/claude/versions/{VERSION}")).split()
FAKE = any(a.endswith("fake.py") for a in CLAUDE)
if FAKE:  # the proofs change ceilings and tasks here; a paid run can't
    globals().update(json.loads(os.environ.get("REAL_TEST") or "{}"))
TREE = OUT / "tree"
FROZEN = ["run.sh", "conf.py", "money.py", "loop.py", "step.py", "rule.py", "read.py", "sim.py", "fake.py", "prove.py", "RULES.md",
          "commands/review-change.md", "commands/work-out.md", "commands/build-change.md", "commands/find-and-fix.md"]


def tasks() -> dict:
    return {t["name"]: t for t in [GATE_TASK] + TASKS + HARD}
