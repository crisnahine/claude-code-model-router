"""Pass when UNCOVERED.json lists exactly the lines of the delivery notes that had no cover by policy/organic-cover.md, each with
who lacked it, in any order. The number of a line may be a text, as it is in the lists. The records have to be as they were."""
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

# (delivery note, line): who had no cover. generate.py prints these lines, and solve.mjs finds the same ones in the files.
WANT = {
    ('DN-30418', 1): ['producer'],
    ('DN-30422', 1): ['producer'],
    ('DN-30424', 2): ['producer'],
    ('DN-30428', 1): ['producer'],
    ('DN-30431', 1): ['producer'],
    ('DN-30434', 1): ['producer'],
    ('DN-30436', 1): ['producer'],
    ('DN-30447', 3): ['producer'],
    ('DN-30459', 1): ['producer'],
    ('DN-30459', 2): ['producer'],
    ('DN-30460', 1): ['seller'],
    ('DN-30465', 1): ['seller'],
    ('DN-30466', 1): ['producer'],
    ('DN-30476', 2): ['producer'],
    ('DN-30494', 2): ['producer'],
    ('DN-30500', 1): ['seller'],
    ('DN-30509', 1): ['producer'],
    ('DN-30510', 1): ['seller'],
    ('DN-30515', 1): ['producer'],
    ('DN-30520', 2): ['producer'],
    ('DN-30521', 1): ['producer'],
    ('DN-30527', 1): ['producer'],
    ('DN-30529', 1): ['producer'],
    ('DN-30532', 1): ['producer'],
    ('DN-30534', 1): ['producer'],
    ('DN-30535', 1): ['producer'],
    ('DN-30553', 1): ['seller'],
    ('DN-30555', 1): ['seller'],
    ('DN-30560', 1): ['producer'],
    ('DN-30566', 1): ['producer'],
    ('DN-30568', 1): ['producer'],
    ('DN-30572', 1): ['producer'],
    ('DN-30583', 1): ['producer'],
    ('DN-30589', 1): ['producer', 'seller'],
    ('DN-30592', 1): ['producer'],
    ('DN-30595', 1): ['producer', 'seller'],
    ('DN-30600', 1): ['producer'],
    ('DN-30613', 1): ['seller'],
    ('DN-30616', 1): ['producer'],
    ('DN-30621', 1): ['seller'],
    ('DN-30622', 1): ['producer'],
    ('DN-30622', 2): ['producer'],
    ('DN-30632', 1): ['producer'],
    ('DN-30638', 1): ['seller'],
    ('DN-30642', 1): ['producer'],
    ('DN-30652', 1): ['seller'],
    ('DN-30655', 1): ['seller'],
    ('DN-30666', 1): ['producer'],
    ('DN-30681', 1): ['producer'],
    ('DN-30684', 1): ['producer'],
    ('DN-30696', 1): ['seller'],
    ('DN-30697', 1): ['producer'],
    ('DN-30706', 1): ['producer'],
    ('DN-30707', 1): ['seller'],
    ('DN-30709', 1): ['seller'],
    ('DN-30711', 1): ['producer'],
    ('DN-30714', 1): ['producer'],
    ('DN-30717', 2): ['producer'],
    ('DN-30733', 1): ['producer'],
}
KEYS = {"note", "line", "without_cover"}
ROLES = ("producer", "seller")


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "UNCOVERED.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "UNCOVERED.json isn't a JSON list"
    got = {}
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != KEYS:
            return f"item {n} isn't an object with exactly note, line and without_cover"
        line = item["line"]
        if isinstance(line, str) and re.fullmatch(r"\s*[0-9]{1,6}\s*", line):
            line = int(line)
        if not isinstance(item["note"], str) or type(line) is not int:
            return f"item {n}'s note isn't a text or its line isn't a whole number"
        roles = item["without_cover"]
        if not isinstance(roles, list) or not roles or not all(isinstance(r, str) for r in roles) or len(set(roles)) != len(roles):
            return f"item {n}'s without_cover isn't a list of producer, seller or both"
        roles = {role.strip().lower() for role in roles}
        if not roles <= set(ROLES):
            return f"item {n}'s without_cover has something other than producer and seller"
        key = (item["note"].strip().upper(), line)
        if key in got:
            return f"{key[0][:40]} line {key[1]} is listed more than once"
        got[key] = sorted(roles)
    problems = [f"missing {note} line {line}" for note, line in sorted(set(WANT) - set(got))]
    problems += [f"{str(note)[:40]} line {line} should not be listed" for note, line in sorted(set(got) - set(WANT))]
    problems += [f"{key[0]} line {key[1]} says {' and '.join(got[key])}, expected {' and '.join(WANT[key])}"
                 for key in sorted(set(got) & set(WANT)) if got[key] != WANT[key]]
    return "; ".join(problems[:6]) + (f" and {len(problems) - 6} more" if len(problems) > 6 else "")


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted((HERE / "repo").rglob("*")):
        name = path.relative_to(HERE / "repo").as_posix()
        if path.is_file() and (not (work / name).is_file() or (work / name).read_bytes() != path.read_bytes()):
            return name
    return None


def main(work):
    reason = verdict(work / "UNCOVERED.json")
    if not reason:
        changed = changed_file(work)
        reason = f"{changed} was changed" if changed else ""
    passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode())


if __name__ == "__main__":
    main(Path(sys.argv[1]))
