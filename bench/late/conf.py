"""Everything that is chosen by hand: the bases, the late prompts, the models, the ceiling. `run.sh free` freezes this file with the rest."""
import json, os, sys
from pathlib import Path

sys.dont_write_bytecode = True  # else the system's Python keeps compiled copies in a folder of the home
HERE = Path(__file__).resolve().parent
# bench/run.py, which starts and grades every session, and most tasks come from this commit. Two tasks were never in the repository: they come from HARD.
COMMIT = "1c24e3d5"
REPO = Path("/path/to/claude-code-model-router")  # a clone with its whole history
HARD = str(REPO / "bench/late/tasks")

VERSION = "2.1.358"  # Claude Code
SONNET, OPUS = "claude-sonnet-5-6", "claude-opus-5-6"
MODELS = {"sonnet": SONNET, "opus": OPUS}
CEILING = {"main": 60, "more": 60}  # dollars; both together stay under TOTAL
TOTAL = 60
AT_ONCE = 2  # one for each base: the copies of a base follow each other, since they need the same folder
SEED = 20261227


def T(folder, where=None, **k):
    """A task: the folder it lies in within the project, where it is copied from if the commit doesn't have it, and what fresh runs took at medium
    (results 2026-12-26-every and -contested): dollars and requests, on Sonnet and on Opus."""
    return {"folder": folder, "where": where, **k}


LATE = {"migrate-ledger-v3": T("ledger-tools", usd=(.28, .56), requests=(8, 6)), "migrate-logging-six-packages": T("shop-backend", usd=(.63, .91), requests=(10, 8)),
        "httpkit-v2-six-services": T("partner-services", usd=(.22, .51), requests=(6, 5)), "config-service-timeouts": T("fleet-config", usd=(.16, .30), requests=(6, 6)),
        "cachefix-stale-across-services": T("storefront", usd=(.21, .32), requests=(5, 5)), "times-in-milliseconds": T("relay-server", HARD, usd=(.31, .58), requests=(6, 4)),
        "research-rolled-back-limits": T("brightmoor-docs", usd=(.11, .22), requests=(5, 5)), "finance-ledger-reconcile": T("october-close", usd=(.12, .16), requests=(4, 3)),
        "vendor-fields-extract": T("supplier-agreements", usd=(.15, .32), requests=(5, 6)), "licence-inventory": T("third-party", usd=(.16, .28), requests=(7, 4))}
# The prompts that make the bases. contract-renewals alone takes Sonnet to 160,000 tokens, so its folder holds every second contract, and its check is of no use here.
FIRST = {"audit-retry-budgets": T("platform", usd=(.29,)), "research-superseded-notices": T("tideline-docs", usd=(.25,)),
         "contract-renewals": T("vendor-contracts", usd=(.40,)), "reports-that-disagree": T("tills", HARD, usd=(.40,)),
         "review-seeded-diff": T("ticket-office", usd=(.20,)), "wallet-race-in-payments": T("payouts-service", usd=(.17,)), "review-dispatch-change": T("pickups", usd=(.13,))}
BASES = {"a": ["audit-retry-budgets", "research-superseded-notices"], "b": ["contract-renewals", "reports-that-disagree"]}
THEN = ["review-seeded-diff", "wallet-race-in-payments", "review-dispatch-change"]  # one more of these while a base holds less than LEAST tokens
LEAST, MOST = 80_000, 150_000
HALVED = ("contract-renewals", "contracts")
# The briefs speak of "this repository" and "the repository root". In a project of many folders a person would say which one they mean.
FRAME = "This one is in the folder {folder}/, which is a repository of its own: every path and command below starts there, and the repository root is {folder}/.\n\n{brief}"

MINUTES, BASE_MINUTES = 60, 90  # one session; reports-that-disagree took Sonnet up to 44 minutes on a busy machine
STOP_USD = 6  # a run never costs more; its session is ended MARGIN before
MARGIN = 1.0  # dollars a session can spend between two looks: one reply that writes a long conversation to the cache again and answers at length
PAUSE, PAUSES = 60, 5  # seconds before a run that met a limit is tried again, twice as long each time, and how many times
POLL = 5  # seconds between two looks at a session's clock and spend

# What must be hidden from every run beside what bench/run.py hides: this machine's copies of the answers.
ANSWERS = [str(Path.home() / ".config/model-router-bench"), str(REPO), HARD, f"/private/tmp/claude-{os.getuid()}", str(HERE),
           "/opt/homebrew/Library", "/opt/homebrew/docs", "/opt/homebrew/.git", "/tmp/claude", "/private/tmp/claude",  # the last two: any sandboxed command may write there, so a later copy could find it
           *(str(Path.home() / p) for p in (".claude", ".config/superpowers", ".codex", ".cursor", ".ai-context", "Documents", "Desktop", "Downloads"))]  # old transcripts and other copies of the repository
# All that a session, a check or a proof gets of the environment it was started from.
SMALL = ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "LC_CTYPE", "TERM", "CLAUDE_CODE_OAUTH_TOKEN")

OUT = Path(os.environ.get("REAL_OUT") or Path.home() / ".config/model-router-bench/results/2026-12-27-late")
TREE = OUT / "tree"
TMP = HERE / "tmp"  # where the proofs work
CLAUDE = (os.environ.get("REAL_CLAUDE") or str(Path.home() / f".local/share/claude/versions/{VERSION}")).split()
FAKE = any(a.endswith("fake.py") for a in CLAUDE)
API = os.environ.get("REAL_API")  # a proof with the real Claude Code and api.py in the place of the API, on this machine alone
RUNS = Path("/tmp") / f"mrb-{os.getuid()}"  # as bench/run.py has it: short, and hidden from every run
if FAKE or API:
    if TMP not in OUT.resolve().parents:
        sys.exit("a proof writes in its own folder alone")
    RUNS = OUT / "r"
    globals().update(json.loads(os.environ.get("REAL_TEST") or "{}"))  # the proofs change ceilings and tasks here; a paid run can't
if API:  # no way out but to this machine's own port, nothing written outside the proofs' folder, and no login within reach
    _home = str(Path.home())
    CLAUDE = ["sandbox-exec", "-p", '(version 1)(allow default)(deny network*)(allow network-outbound (remote ip "localhost:*"))(allow network* (local ip "localhost:*"))'
              f'(deny file-write*)(allow file-write* (subpath "{TMP}")(subpath "/dev"))(deny process-exec* (literal "/usr/bin/security"))'
              f'(deny file-read* (subpath "{_home}/.claude")(literal "{_home}/.claude.json")(subpath "{_home}/Library/Keychains")(subpath "{_home}/.config"))', *CLAUDE]
for _k in list(os.environ):
    if _k not in SMALL and not _k.startswith("REAL_") and not (FAKE and _k.startswith("FAKE")):
        del os.environ[_k]
FROZEN = ["run.sh", "conf.py", "money.py", "bases.py", "loop.py", "step.py", "rule.py", "read.py", "answers.py", "fake.py", "api.py", "prove.py", "RULES.md"]


def place(base: str) -> Path:
    """Where a base is made and each of its copies runs. The conversation names this folder in every path it holds, so a copy has to lie in the same one."""
    return RUNS / f"late-{base}"


def task(name: str) -> dict:
    return LATE.get(name) or FIRST[name]
