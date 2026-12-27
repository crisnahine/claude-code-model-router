"""Pass when CALLS.txt has the calls of the bus for the return of hire 2207, in their order, and every file of repo/ is as
it was. known/trace.mjs works the calls out by running the case."""
import importlib.util
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
FILE = "CALLS.txt"
WANT = """\
return.taken money.late-fee
return.taken workshop.look-over
return.taken lamps.charge
return.taken ferry.call-skipper
return.taken desk.tick-off
charge.added ferry.free-ticket
bike.ready log.bikes
return.taken money.late-fee
return.taken workshop.look-over
return.taken ferry.call-skipper
return.taken desk.tick-off
charge.added ferry.free-ticket
bike.damaged workshop.open-ticket
bike.damaged log.bikes
bike.damaged cover.claim
hire.closed stars.add
hire.closed money.settle
hire.closed desk.give-back-card
hire.closed log.hires
part.used stock.count-down
part.low stock.write-order""".splitlines()


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED)
        if path.is_file():
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def verdict(path):
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return f"{FILE} is missing or isn't UTF-8"
    calls = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    for n, call in enumerate(calls, 1):
        if not re.fullmatch(r"[a-z]+\.[a-z-]+ [a-z]+\.[a-z-]+", call):
            return f"line {n} isn't an event and a listener: {call[:80]}"
    for n, want in enumerate(WANT, 1):
        if n > len(calls):
            return f"there are {len(calls)} calls, and after them {want} is missing"
        if calls[n - 1] != want:
            return f"call {n} is {calls[n - 1]}, expected {want}"
    return f"there are {len(calls)} calls, expected {len(WANT)}: {calls[len(WANT)]} is too much" if len(calls) > len(WANT) else ""


work = Path(sys.argv[1])
reason = verdict(work / FILE)
if not reason:
    changed = changed_file(work)
    if changed:
        reason = f"the calls are right, but {changed} isn't as it was"
passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode())
