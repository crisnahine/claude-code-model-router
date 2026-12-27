"""Everything that is chosen by hand: the use, the sides, the tasks and the numbers of the rules. `run.sh free` freezes this file with the rest.
None is a BLANK. `run.sh free` names each blank and freezes nothing while one is left."""
import json, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEXT = BUILD = "/path/to/a/folder/of/yours"  # BUILD holds model-router/, the plugin that ran: bench/README.md says how to fill it
HAIKU, SONNET, OPUS, FABLE = "claude-haiku-5-5", "claude-sonnet-5-6", "claude-opus-5-6", "claude-fable-5-2"

# ==================================================================== TO BE FILLED IN

USE = "proof"

# Commit 53a7dc130 of branch build-032, exported with git archive. A model on the command line counts as the person's pick there, so no side gets one
BUILD_032 = f"{BUILD}/model-router"
# One line a side. `model` and `effort` are what its session starts on: they stand in the run's own settings.json, for every side alike, and never on the command line.
# A side with a plugin has the exported folder (the one with .claude-plugin in it) and its options in free text. Such a side may run on other models and efforts than its
# session's own. `share` is what a run costs of the same on Opus at medium, for the forecast alone.
SIDES = {
    "opus-medium": {"model": OPUS, "effort": "medium", "share": 1.0},
    "sonnet-medium": {"model": SONNET, "effort": "medium", "share": .46},
    "router": {"model": OPUS, "effort": "medium", "share": .8, "plugin": f"{BUILD}/model-router", "options": {"session_routing": "always"}},
}
BASE = "opus-medium"  # the side that the others are held against. It is never stopped, and an unsolved run is charged one more run of it


def T(name, where=None, usd=.6, minutes=60, most=None):
    """A task: the folder it is in (None: bench/tasks of COMMIT), about what one run costs on Opus at medium, how long one session may take, what one run may cost at most."""
    return {"name": name, "where": where, "usd": usd, "minutes": minutes, "most": most}


EVERYDAY, FRESH = str(HERE.parent / "everyday/tasks"), str(HERE / "tasks")
TASKS = [
    T("a-lane-for-each-buoy", FRESH),
    T("a-turn-at-the-hoists", FRESH),
    T("attendance-certificates-too-low", FRESH),
    T("commands-to-the-dock-stations", FRESH),
    T("creatinine-reagent-recall", FRESH),
    T("encoder-pool-under-licence", FRESH),
    T("files-that-open-in-january", FRESH),
    T("grips-overdue-unlisted", FRESH),
    T("hanging-plan-for-the-season", FRESH),
    T("hours-short-in-the-bulletin", FRESH),
    T("labels-from-recipes", FRESH),
    T("last-answers-not-saved", FRESH),
    T("last-ski-bus-marked", FRESH),
    T("lift-opening-board", FRESH),
    T("meter-numbers-run-together", FRESH),
    T("missed-connections", FRESH),
    T("organic-cover-before-the-audit", FRESH),
    T("pack-scan-wrong-lot", FRESH),
    T("park-deliveries-october", FRESH),
    T("rack-book-double-arm", FRESH),
    T("recorder-plans-for-winter", FRESH),
    T("returned-bikes-still-out", FRESH),
    T("review-auto-release", FRESH),
    T("review-lots-by-expiry", FRESH),
    T("review-night-checks-of-scans", FRESH),
    T("review-nightly-reorder", FRESH),
    T("review-returns-queue", FRESH),
    T("review-shared-grid-limits", FRESH),
    T("scripts-for-a-third-examiner", FRESH),
    T("seat-runs-on-the-door-list", FRESH),
    T("seats-behind-the-new-stage", FRESH),
    T("snow-guns-share-pumps", FRESH),
    T("statuses-that-lead-to-a-refund", FRESH),
    T("substitute-values-for-gaps", FRESH),
    T("tests-for-the-quota-book", FRESH),
    T("tests-for-the-shore-outbox", FRESH),
    T("tests-for-the-silence-alarm", FRESH),
    T("trays-on-packing-list", FRESH),
    T("uplink-seconds-overdrawn", FRESH),
    T("van-stops-in-the-loan-desk", FRESH),
    T("vault-loses-sound", FRESH),
    T("wagons-that-cannot-go", FRESH),
    T("ward-cassettes", FRESH),
    T("weeding-list-comes-out-empty", FRESH),
    T("what-a-late-return-sets-off", FRESH),
    T("what-rings-at-night", FRESH),
    T("which-tyre-punctures-most", FRESH),
    T("wrong-weight-on-the-invoice", FRESH),
]

NUMBERS = {
    "rounds": 4,
    "ceiling": 700,
    # a trial's rule for a stop
    "look_from": None,  # BLANK for a trial: the first complete round after which a side can be stopped
    "fewer": None,  # BLANK for a trial: it is stopped when it solved at least this many in 100 fewer than BASE
    "dearer": None,  # BLANK for a trial: or when its work cost at least this many times as much until it was solved
    # a proof's rule
    "least_tasks": 44,
    "margin": 10,
}
# BLANK for a proof: what is to be shown, each claim (side, against, words). The words are of "solves more", "solves as often", "costs less". A claim holds only if each of its words does.
CLAIMS = [("router", "opus-medium", ["solves as often", "costs less"])]

# ==================================================================== set, and good until told otherwise

AT_ONCE = 6  # runs side by side. One that waits for a cold cache isn't counted
SEED = 20261228
VERSION = "2.1.358"  # Claude Code
REPO, COMMIT = Path("/path/to/your/clone"), "246b21d868c5270cf77eada0d232907e3b56b39b"  # bench/run.py, its tools and the tasks without a folder of their own
STOP_USD = 20  # one run ends here, whatever it still lacks, unless its task says `most`
PAUSE, PAUSES = 60, 5  # seconds before a run that met a limit is tried again, twice as long each time, and how many times
POLL = 5  # seconds between two looks at a session's clock and spend
MARGIN = 0.5  # dollars a session can spend between the look that ends it and its end
BATTERY, DISK = 50, 5  # no run starts under this charge in % without mains, or with fewer GiB free
PATIENCE = 1800  # seconds that a step waits for mains or room before it ends; the same command then goes on
POWER = ["pmset", "-g", "batt"]
# A fixed small job, about a second of pure CPU work: it prints how long it took in truth and how much CPU time it got. A run starts only when the first is at most OVER times the second.
GAUGE = [sys.executable, "-I", "-S", "-c", "import time\nt, c, x = time.perf_counter(), time.process_time(), 0\nfor i in range(13000000):\n    x += i * i\nprint(time.perf_counter() - t, time.process_time() - c)"]
OVER, AGAIN, EACH = 2.0, 10, 60  # seconds: from a first bad figure to the second, and then from one try to the next

# What must be hidden from every run beside what bench/run.py hides: this machine's copies of the answers. The folders of the tasks and the builds are added below.
ANSWERS = [str(Path.home() / ".config/model-router-bench"), str(REPO), NEXT, str(HERE),
           "/opt/homebrew/Library", "/opt/homebrew/docs", "/opt/homebrew/.git"]
# All that a session, a check or a proof gets of the environment it was started from.
SMALL = ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "LC_CTYPE", "TERM", "CLAUDE_CODE_OAUTH_TOKEN")

TMP = HERE / "tmp"  # where the proofs work
CLAUDE = (os.environ.get("REAL_CLAUDE") or str(Path.home() / f".local/share/claude/versions/{VERSION}")).split()
FAKE = any(a.endswith("fake.py") for a in CLAUDE)  # a stand-in for claude
API = os.environ.get("REAL_API")  # the real Claude Code with api.py in the place of the API, on this machine alone
PROOF = bool(FAKE or API)  # nothing here is paid
if PROOF:  # the proofs change the use, the sides, the tasks and the numbers here; a paid run can't
    _set = json.loads(os.environ.get("REAL_TEST") or "{}")
    globals().update({**_set, "NUMBERS": {**NUMBERS, **_set.get("NUMBERS", {})}})
_frozen = HERE.parent if HERE.name == "code" and (HERE.parent / "FROZEN.json").is_file() else None  # the copy that the free step froze belongs to the folder it lies in
OUT = Path(os.environ.get("REAL_OUT") or _frozen or Path.home() / f".config/model-router-bench/results/2026-12-27-router-{USE or 'blank'}")
RUNS = Path("/tmp") / f"mrb-{os.getuid()}"  # as bench/run.py has it: short, and hidden from every run
if PROOF:
    if TMP not in OUT.resolve().parents:
        sys.exit("a proof writes in its own folder alone")
    RUNS = OUT / "r"
if API:  # no way out but to this machine's own ports, nothing written outside the proofs' folder, and no login within reach
    _home = str(Path.home())
    CLAUDE = ["sandbox-exec", "-p", '(version 1)(allow default)(deny network*)(allow network-outbound (remote ip "localhost:*"))(allow network* (local ip "localhost:*"))'
              f'(deny file-write*)(allow file-write* (subpath "{TMP}")(subpath "/dev"))(deny process-exec* (literal "/usr/bin/security"))'
              # The plugin reads its own command line with ps, which no sandbox lets run. Without it, it would take a model named there for none, and a proof would pass that a paid run fails.
              f'(allow process-exec* (literal "/bin/ps") (with no-sandbox))'
              f'(deny file-read* (subpath "{_home}/.claude")(literal "{_home}/.claude.json")(subpath "{_home}/Library/Keychains")(subpath "{_home}/.config"))', *CLAUDE]
for _k in list(os.environ):
    if _k not in SMALL and not _k.startswith("REAL_") and not (FAKE and _k.startswith("FAKE")):
        del os.environ[_k]

TREE = OUT / "tree"
CEILING, TOTAL = {"main": NUMBERS["ceiling"] or 0}, NUMBERS["ceiling"] or 0  # as money.py takes them
FROZEN = ["run.sh", "conf.py", "money.py", "loop.py", "step.py", "rule.py", "read.py", "fake.py", "api.py", "prove.py", "odds.py", "odds_seen.py", "RULES.md"]
ANSWERS += sorted({str(Path(p).expanduser()) for p in [t["where"] for t in TASKS or []] + [s.get("plugin") for s in SIDES.values()] if p})


def tasks() -> dict:
    return {t["name"]: t for t in TASKS or []}


def sorts(side: str) -> bool:
    """Whether the plugin of a side is meant to sort the prompts of its conversation. Where it then never does, the side isn't what its name says."""
    return bool(SIDES[side].get("plugin")) and str((SIDES[side].get("options") or {}).get("session_routing") or "off") != "off"


def stoppable() -> list:
    """The sides that a trial can stop: those with a plugin, unless the table says otherwise with `stop`."""
    return [s for s, x in SIDES.items() if s != BASE and x.get("stop", bool(x.get("plugin")))]


def blanks() -> list:
    """What is still to be filled in for this use, each in words."""
    out = [] if USE in ("trial", "proof") else ['USE: "trial" or "proof"']
    out += [f"SIDES, {s}: {k}" for s, x in SIDES.items() for k in ("model", "effort", *(("plugin", "options") if "plugin" in x or "options" in x else ())) if x.get(k) is None]
    out += [] if TASKS else ["TASKS"]
    need = ["rounds", "ceiling"] + (["look_from", "fewer", "dearer"] if USE != "proof" else []) + (["least_tasks", "margin"] if USE != "trial" else [])
    out += [f"NUMBERS: {k}" for k in need if NUMBERS.get(k) is None]
    return out + (["CLAIMS"] if USE != "trial" and not CLAIMS else [])


def page() -> str:
    """RULES.md with the numbers, the sides, the tasks and the claims of this file in their places. This text is what a study is frozen with."""
    text = (HERE / "RULES.md").read_text(encoding="utf-8")
    each = lambda values: " or ".join(f"{v:g}" for v in sorted(set(values))) or "____ (blank: TASKS)"  # noqa: E731
    if USE == "proof":  # what only a trial does has no numbers here and no place on the page
        text = re.sub(r"## A trial's rule\n.*?(?=## )", "", text, flags=re.S)
        text = "".join(line for line in text.splitlines(True) if not line.startswith(("| a side was stopped", "| in a trial")))
    for k, v in NUMBERS.items():
        text = text.replace(f"[[{k}]]", f"{v:g}" if v is not None else f"____ (blank: {k})")
    def side(s, x):
        with_ = f"with the plugin and {json.dumps(x['options'])}" if x.get("plugin") else "no plugin"
        return f"- **{s}**: {x['model']} at {x['effort']}, {with_}{', can be stopped' if USE == 'trial' and s in stoppable() else ''}"
    lists = {"most": each(t["most"] or STOP_USD for t in TASKS or []), "minutes": each(t["minutes"] for t in TASKS or []), "use": f"a {USE}" if USE else "____ (blank: USE)", "base": BASE, "sides": "\n".join(side(s, x) for s, x in SIDES.items()),
             "tasks": "\n".join(f"- {t['name']}" for t in TASKS or []) or "____ (blank: TASKS)",
             "claims": "\n".join(f"- {a} against {b}: {', '.join(w)}" for a, b, w in CLAIMS or []) or ("none: a trial has no verdict" if USE == "trial" else "____ (blank: CLAIMS)")}
    for k, v in lists.items():
        text = text.replace(f"[[{k}]]", v)
    return text


def full() -> bool:
    """Whether nothing is left to fill in; else it says what."""
    if blanks():
        print("NOT FROZEN: conf.py still has blanks. Fill in\n" + "\n".join(f"  {b}" for b in blanks()))
    return not blanks()


if __name__ == "__main__":
    if sys.argv[1:] == ["full"]:
        sys.exit(not full())
    print(OUT)
