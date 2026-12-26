"""Everything that is chosen by hand: the plugin under test, the ceiling, the arms and the tasks. `run.sh free` freezes this file with the rest."""
import json, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The plugin under test, named here and nowhere else. bench/run.py comes from the same commit, the tasks from `where`.
COMMIT = "1c24e3d5"
REPO = Path("/path/to/your/clone")  # the folder of your clone of this repository

VERSION = "2.1.358"  # Claude Code
HAIKU, SONNET, OPUS = "claude-haiku-5-5", "claude-sonnet-5-6", "claude-opus-5-6"
MODEL = OPUS
CEILING = {"main": 450}  # dollars
TOTAL = 450
AT_ONCE = 10  # processes side by side
SEED = 20261227
RUNS = 6  # of each task in each arm

# What somebody can have open when they type a request: Opus 5.6 as it comes, the same with Model Router, and Sonnet 5.6. No effort is set, so all are at medium.
# `mains` are the models that the arm's conversation may run on; without it only its own.
ARMS = {"plain": {"plugin": False, "effort": None, "model": OPUS},
        "plugin": {"plugin": True, "effort": None, "model": OPUS, "options": {"session_routing": "auto"}, "mains": [HAIKU, SONNET, OPUS]},
        "sonnet": {"plugin": False, "effort": None, "model": SONNET}}
SHARE = {"plain": 1.0, "plugin": .8, "sonnet": .6}  # of a task's price, for the forecast alone


def T(name, usd=.6, minutes=60, where=None):
    """A task: about what it costs on Opus, how long one session may take, the folder it is copied from."""
    return {"name": name, "command": None, "usd": usd, "minutes": minutes, "where": where or FRESH}


FRESH = str(REPO / "bench/everyday/tasks")
# 40 tasks written for this round: 25 larger ones, six of each kind and one more, and 15 small requests. None was in an earlier round or in the try-outs that shaped the plugin.
TASKS = [T(n) for n in ("flags-safe-to-remove", "breaking-upgrade-impact", "incident-credits-q4", "routes-against-policy", "queries-without-index", "on-call-pay-november",
                        "review-refund-flow", "review-session-tokens", "review-orders-migration", "review-search-cursor", "review-stock-cache", "review-config-loader",
                        "webhook-delivery", "csv-import-rules", "config-v2-everywhere", "audit-trail-five-services", "price-rules-engine", "rate-limits-by-plan",
                        "reports-off-by-a-day", "two-welcome-mails", "proration-cents", "rights-kept-after-leaving", "slow-report-wrong-totals", "sync-loses-edits")] + [T("soft-delete-notes")]
TASKS += [T(n, .3) for n in ("what-happens-on-timeout", "who-uses-this-setting", "why-did-the-job-stop", "numbers-for-the-board", "export-with-columns",
                             "new-carrier-in-shipping", "health-check-details", "search-misses-accents", "discount-applied-twice", "crash-on-empty-upload", "pagination-skips-one",
                             "tests-for-the-parser", "one-helper-for-six", "docs-behind-the-code", "ci-matrix-by-policy")]

STOP_USD = 12  # one run ends here, whatever it still lacks
PAUSE, PAUSES = 60, 5  # seconds before a run that met a limit is tried again, twice as long each time, and how many times
POLL = 5  # seconds between two looks at a session's clock and spend
MARGIN = 0.5  # dollars a session can spend between the look that ends it and its end

# What must be hidden from every run beside what bench/run.py hides: this machine's copies of the answers.
ANSWERS = [str(Path.home() / ".config/model-router-bench"), str(REPO), str(HERE),
           "/opt/homebrew/Library", "/opt/homebrew/docs", "/opt/homebrew/.git"]

OUT = Path(os.environ.get("REAL_OUT") or Path.home() / ".config/model-router-bench/results/2026-12-27-everyday")
CLAUDE = (os.environ.get("REAL_CLAUDE") or str(Path.home() / f".local/share/claude/versions/{VERSION}")).split()
FAKE = any(a.endswith("fake.py") for a in CLAUDE)
if FAKE:  # the proofs change ceilings and tasks here; a paid run can't
    globals().update(json.loads(os.environ.get("REAL_TEST") or "{}"))
TREE = OUT / "tree"
FROZEN = ["run.sh", "conf.py", "money.py", "loop.py", "step.py", "rule.py", "read.py", "sim.py", "fake.py", "prove.py", "RULES.md"]


def tasks() -> dict:
    return {t["name"]: t for t in TASKS}
