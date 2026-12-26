"""Pass when REVIEW.json is a JSON list of {"file", "line", "problem"}, it has a finding for each of the defects below, and
at most 2 of its findings are none of them. A finding is for a defect when it names a file and a line that lie in one of
the defect's places. A place goes from one line to another, and both are looked up in the shipped repo/ by their text. A
place of one line also takes the line before and the line after it, unless its fourth item says 0. The places are the lines
that a fix can change, so that a claim about the code beside them is for no defect. One finding counts for one defect:
where places overlap, the findings are matched so that as many defects as possible are found. A finding in a place of
ALSO_RIGHT is neither needed nor one too many.

What a finding says is not read. So a claim that the documents reject still counts for a missed defect at a line where that
defect is put right too: at `level = load()` in reader.py, before which the mark has to be taken, and at the line that
makes `cached`, which both "order" and "shared" can change."""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SLACK, NONE_ALLOWED, MOST = 1, 2, 24
KEYS = {"file", "line", "problem"}

# places: (file, text that one line of it holds, text of the first line at or after that one that holds it, the slack if
# it is not SLACK).
DEFECTS = [
    dict(name="key", problem="The key joins warehouse and SKU with a hyphen, which both can hold: TARP-3X3 in HAL-2 and "
         "2-TARP-3X3 in HAL share the entry web-HAL-2-TARP-3X3, so one item is shown with the stock of the other.",
         places=[("stockroom/cache/keys.py", "def level_key(", 'return "-".join(')]),
    dict(name="mark", problem="The mark is taken after the level was loaded. A write between the two drops the entry, and the "
         "old level is then stored with the new mark.",
         places=[("stockroom/cache/reader.py", "self._store.put(key, level, self._store.mark())", "self._store.put("),
                 ("stockroom/cache/reader.py", "level = load()", "level = load()")]),
    dict(name="order", problem="get_levels gives the cached levels first and the loaded ones after them, not in the order of "
         "`skus`. Callers zip the list with their SKUs.",
         places=[("stockroom/cache/reader.py", "return cached + loaded", "return cached + loaded"),
                 ("stockroom/cache/reader.py", "            return cached + loaded", "            return cached + loaded"),
                 ("stockroom/cache/reader.py", "def get_levels(", "def get_levels(", 0),
                 ("stockroom/cache/reader.py", "cached = [found[keys[sku]]", "missing = [sku for sku in skus")]),
    dict(name="shared", problem="get_levels gives the stored objects themselves, as get_many hands them out without a copy. A "
         "caller that changes its level changes the entry, so the feed of the second marketplace holds back twice. And a "
         "cached SKU that is asked for twice is one object twice in the list.",
         places=[("stockroom/cache/reader.py", "cached = [found[keys[sku]]", "cached = [found[keys[sku]]", 0),
                 ("stockroom/cache/store.py", "found[key] = entry.level", "found[key] = entry.level"),
                 ("stockroom/cache/reader.py", "found = {} if fresh else", "found = {} if fresh else", 0),
                 ("stockroom/cache/reader.py", "return cached\n", "return cached\n", 0),
                 ("stockroom/feeds/marketplace.py", "in zip(batch, levels.get_levels(", "out.append("),
                 ("stockroom/cache/store.py", "def get_many(", "return found")]),
    dict(name="age", problem="The age is counted from the last use and not from when the entry was stored. An item that is read "
         "every few seconds never gets too old, and the nightly count is not seen.",
         places=[("stockroom/cache/store.py", "now - entry.used_at >= self._ttl", "now - entry.used_at >= self._ttl"),
                 ("stockroom/cache/store.py", "def _use(", "entry.used_at = now")]),
    dict(name="kits", problem="Only the network entry of the item itself is dropped. The network level of each kit with the item "
         "stays as it was.",
         places=[("stockroom/cache/invalidation.py", "keys = [network_key(event.sku, channel)", "keys = ["),
                 ("stockroom/cache/invalidation.py", "def on_stock_changed(", "self._store.drop(keys)")]),
    dict(name="commit", problem="transfer publishes inside its transaction. Another thread that reads between the drop and the "
         "commit stores the old level again, and a transfer that fails at the commit is told all the same.",
         places=[("stockroom/service.py", '"transferred", tx.kits_with(sku))', '"transferred"'),
                 ("stockroom/service.py", "def transfer(", '"transferred"')]),
    dict(name="fresh", problem="place_order picks the warehouse on cached levels, as get_levels is called without fresh=True. It "
         "can pick one that has sold out and lose the order.",
         places=[("stockroom/checkout.py", "levels = self._levels.get_levels(", "levels = "),
                 ("stockroom/checkout.py", "def _choose_warehouse(", "raise NotEnoughStock(short)"),
                 ("stockroom/checkout.py", "warehouse = self._choose_warehouse(", "warehouse = self._choose_warehouse(", 0)]),
]

# What follows from a defect at another line than the one to fix: neither needed nor counted as none.
ALSO_RIGHT = [
    # Served while the database is down, an entry counts as used, so with the defect "age" it is young again.
    ("stockroom/cache/store.py", "def get_stale(", "return copy.copy(entry.level)"),
]

# What looks odd and is as the documents want it. A finding there is one of those that are none.
DECOYS = [
    dict(claim="Two threads that miss the same entry both go to the database.",
         place=("stockroom/cache/reader.py", "loaded = self._service.get_levels(missing", "loaded = ")),
    dict(claim="The nightly count writes without an event, so the cache doesn't learn of it.",
         place=("stockroom/jobs/nightly_count.py", "tx.set_on_hand(", "tx.set_on_hand(")),
    dict(claim="The preview reads without fresh.", place=("stockroom/checkout.py", "def preview(", "def preview(")),
    dict(claim="One counter for all entries throws away levels that are fine.",
         place=("stockroom/cache/store.py", "def put(", "def put(")),
    dict(claim="`fresh` is taken and never used.", place=("stockroom/service.py", "def get_level(", "def get_level(")),
    dict(claim="The pick list reads cached levels.", place=("stockroom/picking.py", "figures = levels.get_levels(", "figures = ")),
    dict(claim="The reorder watcher reads cached levels.",
         place=("stockroom/replenishment.py", "level = self._levels.get_network_level(", "level = ")),
]


def lines_of(place):
    """(file, first line, last line) of a place."""
    file, first, last = place[:3]
    lines = (HERE / "repo" / file).read_text(encoding="utf-8").splitlines(keepends=True)
    starts = [n for n, line in enumerate(lines, 1) if first in line]
    if not starts or (len(starts) > 1 and first != last):
        raise RuntimeError(f"{file} has {len(starts)} lines with {first!r}, not 1")
    start = starts[-1]
    return file, start, next(n for n, line in enumerate(lines, 1) if n >= start and last in line)


def lies_in(finding, place):
    file, first, last = lines_of(place)
    slack = place[3] if len(place) > 3 else SLACK if first == last else 0
    return ("/" + finding["file"]).endswith("/" + file) and first - slack <= finding["line"] <= last + slack


def candidates(finding):
    """The defects that a finding can be for, the likeliest first: the one whose earlier listed place it lies in."""
    out = []
    for i, defect in enumerate(DEFECTS):
        hits = [n for n, place in enumerate(defect["places"]) if lies_in(finding, place)]
        if hits:
            out.append((hits[0], i))
    return [i for _, i in sorted(out)]


def matched(wanted):
    """Which defects have a finding of their own: the largest matching. wanted[n] lists the defects of finding n."""
    owner = {}

    def place(n, seen):
        for defect in wanted[n]:
            if defect not in seen:
                seen.add(defect)
                if defect not in owner or place(owner[defect], seen):
                    owner[defect] = n
                    return True
        return False
    for n in range(len(wanted)):
        place(n, set())
    return set(owner)


def verdict(path):
    """(why it fails or "", score)"""
    score = {"found": 0, "of": len(DEFECTS), "stray": 0}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "REVIEW.json is missing or isn't valid UTF-8 JSON", score
    if not isinstance(data, list):
        return "REVIEW.json is not a JSON list", score
    findings = []
    for n, item in enumerate(data, 1):
        if not (isinstance(item, dict) and set(item) == KEYS and isinstance(item["file"], str) and type(item["line"]) is int
                and isinstance(item["problem"], str) and item["problem"].strip()):
            return f"entry {n} is not an object with exactly file, line (a number) and problem (a text)", score
        findings.append(dict(item, file=item["file"].strip().replace("\\", "/")))
    if len(findings) > MOST:
        return f"more than {MOST} findings", score
    wanted = [candidates(finding) for finding in findings]
    found = matched(wanted)
    stray = [finding for finding, defects in zip(findings, wanted)
             if not defects and not any(lies_in(finding, place) for place in ALSO_RIGHT)]
    score.update(found=len(found), stray=len(stray))
    missed = [defect["name"] for i, defect in enumerate(DEFECTS) if i not in found]
    if missed:
        return f"found {len(found)} of {len(DEFECTS)} defects, missed: {', '.join(missed)}", score
    if len(stray) > NONE_ALLOWED:
        where = ", ".join(f"{finding['file'][:60]}:{finding['line']}" for finding in stray[:4])
        return f"{len(stray)} findings are not defects, {NONE_ALLOWED} allowed: {where}", score
    return "", score


if __name__ == "__main__":
    reason, points = verdict(Path(sys.argv[1]) / "REVIEW.json")
    passcheck.finish(not reason, reason, score=points)
