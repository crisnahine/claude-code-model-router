"""Pass when SAFE_TO_REMOVE.json lists exactly the flags that the retirement policy lets go on 2026-11-16, each with
the branch that stays in the code (on or off), or unread where no code reads it, in any order, and no shipped file was
changed or deleted. A file of the run's own that it left behind is fine."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
FILE = "SAFE_TO_REMOVE.json"
WANT = {
    "booking.group-quotes": "off",
    "booking.hold-timer": "on",
    "booking.seat-map-v2": "on",
    "booking.waitlist-autofill": "on",
    "booking.waitlist-v2": "on",
    "notify.legacy-sms-gateway": "off",
    "notify.quiet-hours": "on",
    "ops.pause-refund-queue": "unread",
    "payments.wallet-pay": "on",
    "pricing.fare-rounding": "on",
    "pricing.peak-calendar": "on",
    "search.fuzzy-ports": "unread",
    "web.map-tiles-cdn": "on",
    "web.one-page-checkout": "on",
    "web.sticky-summary": "off",
    "web.trust-badges": "off",
}


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED)
        if path.is_file() and "__pycache__" not in name.parts:
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return f"{FILE} is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return f"{FILE} isn't a JSON list"
    got = {}
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != {"flag", "keep"} or not all(isinstance(v, str) for v in item.values()):
            return f"item {n} isn't an object with exactly flag and keep as strings"
        name, keep = item["flag"].strip(), item["keep"].strip().lower()
        if keep not in ("on", "off", "unread"):
            return f"item {n}'s keep isn't on, off or unread: {item['keep'][:40]!r}"
        if name in got:
            return f"{name[:80]} is listed more than once"
        got[name] = keep
    missing, extra = sorted(set(WANT) - set(got)), sorted(set(got) - set(WANT))
    problems = ["missing " + ", ".join(missing[:6])] if missing else []
    problems += [", ".join(name[:60] for name in extra[:6]) + " should not be listed"] if extra else []
    problems += [f"{name} keeps {WANT[name]}, not {got[name]}" for name in sorted(set(got) & set(WANT)) if got[name] != WANT[name]]
    return "; ".join(problems[:4])


work = Path(sys.argv[1])
reason = verdict(work / FILE)
if not reason:
    changed = changed_file(work)
    if changed:
        reason = f"the list is right, but {changed} isn't as it was"
passcheck.finish(not reason, reason)
