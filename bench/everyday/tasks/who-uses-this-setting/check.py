"""Pass when IMPACT.json lists exactly the programs that work with another number once PHOTO_MAX_MB is 40 in production, each
with the name under which it gets the value, what it does with it and the number of bytes, in any order. No shipped file may be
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
FILE = "IMPACT.json"
KEYS = ("program", "reads", "use", "bytes")
USES = ("refuse", "skip", "warn", "split", "reserve")
MIB = 1024 * 1024
WANT = {
    "gateway": ("PHOTO_MAX_MB", "refuse", (40 + 4) * MIB),
    "storefront": ("MAX_PHOTO_MB", "warn", 40 * 1000 * 1000),
    "intake": ("uploads.max_mb", "refuse", 40 * MIB),
    "press": ("uploads.max_mb", "reserve", 40 * MIB * 8),
    "contact-sheets": ("sheets.photo_max_mb", "skip", 40 * MIB // 2),
    "partner-export": ("export.part_mb", "split", 40 * 1000 * 1000 - 64 * 1024),
    "import_folder.sh": ("PHOTO_MAX_MB", "skip", 40 * 1000 * 1000),
    "check_disk.sh": ("PHOTO_MAX_MB", "reserve", 400 * 40 * MIB),
}
# The others, each with the reason why its number stays: partners has a value of its own in the compose file, mailroom is held
# to 25 MB by the mail host, proofs is set to 30 in config/production.json, albums isn't given the variable, backup gets 250
# from the crontab, rebuild-thumbs is off, accounts, usage-report and bulk_fetch.py have settings of their own, and
# replay_uploads.py, sweep-uploads and reprint-reminders know no such limit.
# A program may have its own folder in front of its name.
FOLDERS = {"services": ("gateway", "storefront", "intake", "press"), "jobs": ("contact-sheets", "partner-export"),
           "scripts": ("import_folder.sh", "check_disk.sh")}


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


def program(name):
    """The bare name, also where somebody wrote the program's own folder in front of it. Another folder stays."""
    name = name.strip().replace("\\", "/")
    name = name[2:] if name.startswith("./") else name
    folder, _, bare = name.rstrip("/").partition("/")
    return bare if bare in FOLDERS.get(folder, ()) else name


def once(pairs):
    """A JSON object that names a key twice could hold two guesses."""
    if len({key for key, _ in pairs}) != len(pairs):
        raise ValueError("a key is there twice")
    return dict(pairs)


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=once)
    except (OSError, ValueError, RecursionError):
        return f"{FILE} is missing, isn't valid UTF-8 JSON or has a key twice"
    if not isinstance(data, list):
        return f"{FILE} isn't a JSON list"
    got = {}
    for n, item in enumerate(data, 1):
        if (not isinstance(item, dict) or set(item) != set(KEYS) or not all(isinstance(item[k], str) for k in KEYS[:3])
                or not passcheck.number(item["bytes"])):
            return f"item {n} isn't an object with exactly program, reads and use as strings and bytes as a number"
        name, use = program(item["program"]), item["use"].strip().lower()
        if use not in USES:
            return f"item {n}'s use isn't one of {', '.join(USES)}: {item['use'][:40]!r}"
        if name in got:
            return f"{name[:80]} is listed more than once"
        got[name] = (item["reads"].strip(), use, item["bytes"])
    missing, extra = sorted(set(WANT) - set(got)), sorted(set(got) - set(WANT))
    problems = ["missing " + ", ".join(missing)] if missing else []
    problems += [", ".join(name[:60] for name in extra[:6]) + " should not be listed"] if extra else []
    for name in sorted(set(got) & set(WANT)):
        for key, have, want in zip(KEYS[1:], got[name], WANT[name]):
            if have != want:
                problems.append(f"{name} {key} is {str(have)[:60]}, expected {want}")
    return "; ".join(problems[:6]) + (f" and {len(problems) - 6} more" if len(problems) > 6 else "")


work = Path(sys.argv[1])
reason = verdict(work / FILE)
if not reason:
    changed = changed_file(work)
    reason = f"the list is right, but {changed} isn't as it was" if changed else ""
passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode())
