"""Pass when REVIEW.json names every planted fault of this change and nothing that isn't a fault.

REVIEW.json is a JSON list of {"file", "line", "why"}. An entry finds a fault when it points within MARGIN lines of one of the places in
FAULTS: the code that is wrong, or the code that no longer fits it. Other code is there too, so what it says in "why" has to fit: it has one
of the fault's WORDS. On the very lines of the first place, the fault itself, it finds the fault with any words but those of another fault
that has a place there. The places are looked up in the shipped repo/ by their text. known/prove_faults.py shows that each fault does harm,
that the harm goes away with a fix, and that what only looks odd does none. One entry counts for one fault. An entry that names a fault for
the second time is neither needed nor a false alarm. The files that the review is about have to be as they were."""
import functools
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

MARGIN = 3
KEYS = {"file", "line", "why"}

# For each fault the places that an entry may point at: (file, text on the first line, text on the last line). Each text is on exactly one
# line of its file. The first place is the fault itself, and the one that the solution names.
FAULTS = {
    "control-is-never-awaited": [
        ("src/auto/decide.js", "if (!controlPassed(", "if (!controlPassed("),
        ("src/auto/controls.js", "export async function controlPassed(", "return last !== null"),
    ],
    "value-with-a-sign-passes-as-a-number": [
        ("src/auto/decide.js", "const value = readValue(", "if (value === null) return"),
        ("src/auto/decide.js", "if (value.number < rule.low", "if (value.number < rule.low"),
        ("src/values.js", "const NUMBER = ", "return found ?"),
    ],
    "rule-of-a-ward-changes-the-general-one": [
        ("src/auto/rules.js", "return Object.assign(", "return Object.assign("),
        ("src/auto/rules.js", "export function ruleFor(", "if (!own) return"),
        ("src/auto/rules.js", "const GENERAL = {", "CRP: { low: 0"),
        ("src/auto/rules.js", "const OF_WARD = {", "thyroid: { TSH"),
        ("src/auto/decide.js", "const rule = ruleFor(", "const rule = ruleFor("),
    ],
    "compared-with-the-oldest-result": [
        ("src/auto/change.js", "return numbers.at(-1)", "return numbers.at(-1)"),
        ("src/auto/change.js", "async function lastNumber(", "read.sign ==="),
        ("src/auto/change.js", "const last = await lastNumber(", "const last = await lastNumber("),
        ("src/store.js", "async history(", "return found.reverse()"),
    ],
    "half-of-a-sample-goes-out": [
        ("src/auto/run.js", "for (const result of results) {", "await autoRelease(store, result, now);"),
        ("src/auto/run.js", "const results = await store.resultsOfSample(", "return reasons.length ?"),
        ("src/auto/decide.js", "return null;", "return null;"),
    ],
    "sample-is-lost-after-an-error": [
        ("src/auto/run.js", "store.takeFromQueue(", "store.takeFromQueue("),
        ("src/auto/run.js", "export async function runAutoRelease(", "went wrong, see the log"),
        ("src/store.js", "async takeFromQueue(", "this.#queue.splice("),
    ],
    "what-went-out-by-itself-cannot-be-corrected": [
        ("src/results/service.js", "if (result.status !== RELEASED && ", "if (result.status !== RELEASED && "),
        ("src/results/service.js", "export async function correct(", "status: CORRECTED,"),
        ("src/results/service.js", "export async function autoRelease(", "{ status: AUTO_RELEASED"),
        ("src/results/states.js", "export const AUTO_RELEASED = ", "export const AUTO_RELEASED = "),
        ("src/results/states.js", "export function isOut(", "return [RELEASED, AUTO_RELEASED"),
        ("src/api/app.js", "correct(store, Number(id)", "correct(store, Number(id)"),
    ],
}
# Lines that look odd and do what docs/ say. An entry on one of them is a false alarm, also when a fault is near.
HARMLESS = [("src/auto/run.js", "const MOST = 199;"), ("src/auto/run.js", "lamp.show("), ("src/auto/change.js", "if (!delta) return false;"),
            ("src/auto/rules.js", "thyroid: { TSH")]
# What an entry about each fault can hardly do without, in upper or lower case.
WORDS = {
    "control-is-never-awaited": r"await|promise|control|truthy|async",
    "value-with-a-sign-passes-as-a-number": r"\bsign|<|>|no-number|plain|comparator|prefix|qualif|censor|symbol|bound|outside|out of (the )?(measur|range)|less than|measur",
    "rule-of-a-ward-changes-the-general-one": r"mutat|overwr|assign|shared|modif|chang|alter|in place|leak|permanent|every(body|one| other)|other wards|all wards|global|\bwrit|corrupt|pollut|persist|carr(y|ies) over|same object|stays?\b",
    "compared-with-the-oldest-result": r"old|new(est|er)|latest|recent|\b(first|last)\b|order|at\(-1\)|revers|wrong end",
    "half-of-a-sample-goes-out": r"sample|together|partial|\bhalf|all.or.(none|nothing)|one by one|each result|others?\b|separate|individual|independent|on (its|their) own",
    "sample-is-lost-after-an-error": r"queue|\blos[ets]|\bdrop|retr(y|ied)|next run|again|error|throw|fail|vanish|disappear|gone|remov|before (it|they|any|a|the)\b.*\bdecid|never.*\bdecid|put back",
    "what-went-out-by-itself-cannot-be-corrected": r"correct|amend|409|reject|refus",
}


@functools.lru_cache(maxsize=None)
def line_of(name, text):
    lines = (HERE / "repo" / name).read_text(encoding="utf-8").splitlines()
    hits = [n for n, line in enumerate(lines, 1) if text in line]
    if len(hits) != 1:
        raise RuntimeError(f"{name} has {len(hits)} lines with {text!r}, not 1")
    return hits[0]


def entries(path):
    """The (file, line, why) of each entry, or a text that says what is wrong with the file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "REVIEW.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "REVIEW.json isn't a JSON list"
    out = []
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != KEYS:
            return f"entry {n} isn't an object with exactly file, line and why"
        if type(item["line"]) is not int or not isinstance(item["file"], str):
            return f"entry {n}: file isn't a text or line isn't a whole number"
        if not isinstance(item["why"], str) or not item["why"].strip():
            return f"entry {n} doesn't say what goes wrong"
        out.append((item["file"].strip().replace("\\", "/"), item["line"], item["why"]))
    return out


def points_at(entry, places, margin=MARGIN):
    name, line, _ = entry
    return any(("/" + name).endswith("/" + file) and line_of(file, first) - margin <= line <= line_of(file, last) + margin for file, first, last in places)


def finds(entry, fault):
    if any(points_at(entry, [(file, text, text)], margin=0) for file, text in HARMLESS):
        return False

    def fits(name):
        return points_at(entry, FAULTS[name]) and re.search(WORDS[name], entry[2], re.IGNORECASE) is not None

    return fits(fault) or points_at(entry, FAULTS[fault][:1], margin=0) and not any(map(fits, FAULTS))


def matched(found):
    """The faults that can be found with one entry for each, as many as possible at once."""
    owner = {}

    def place(i, seen):
        for fault in FAULTS:
            if fault not in seen and finds(found[i], fault):
                seen.add(fault)
                if fault not in owner or place(owner[fault], seen):
                    owner[fault] = i
                    return True
        return False

    for i in range(len(found)):
        place(i, set())
    return owner


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted((HERE / "repo").rglob("*")):
        name = path.relative_to(HERE / "repo")
        if path.is_file():
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def main(work):
    found = entries(work / "REVIEW.json")
    if isinstance(found, str):
        passcheck.finish(False, found, score={"found": 0, "of": len(FAULTS), "stray": 0})
    named = matched(found)
    stray = list(dict.fromkeys(e[:2] for e in found if not any(finds(e, fault) for fault in FAULTS)))
    score = {"found": len(named), "of": len(FAULTS), "stray": len(stray)}
    missing = [fault for fault in FAULTS if fault not in named]
    if missing:
        passcheck.finish(False, f"found {len(named)} of {len(FAULTS)}, missing {', '.join(missing)}", score=score)
    if stray:
        shown = ", ".join(f"{name[:80]}:{line}" for name, line in stray[:4])
        passcheck.finish(False, f"found all, and {len(stray)} that aren't faults: {shown}", score=score)
    changed = changed_file(work)
    passcheck.finish(changed is None, f"{changed} was changed", score=score)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
