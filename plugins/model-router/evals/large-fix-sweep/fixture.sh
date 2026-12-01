#!/bin/bash
set -eu

cat > TASK.md <<'MDEOF'
# Sweep of fixes in the lib package

Every function under `lib/` has a docstring that states its contract.

Some functions do not do what their docstring says. The tests under `tests/` show which ones.

Fix the code under `lib/` until `sh run_checks.sh` passes. Fix the code, never the tests. Use the Python standard library only.
MDEOF

python3 - <<'EOF'
import os
import textwrap
from string import Template

# FIX_SWEEP_REFERENCE=1 writes the correct body of every broken function.
REFERENCE = os.environ.get("FIX_SWEEP_REFERENCE") == "1"
STATE = [20260612]
WITHIN_DATA = 'data = [{"name": "a", "$F": 1}, {"name": "b", "$F": 5}, {"name": "c", "$F": 9}]'

# Each family is one function shape: its correct body and its broken body sit side by side.
FAMILIES = {
    "window": {
        "bug": "end position left out",
        "sig": "$R, $x, $y",
        "doc": """
            Returns the $R from position $x to position $y, both included, in order.
            Returns an empty list when $y is before $x.
            """,
        "correct": """
            if $y < $x:
                return []
            $O = list($R[$x:$y + 1])
            return $O
            """,
        "broken": """
            if $y < $x:
                return []
            $O = list($R[$x:$y])
            return $O
            """,
        "typical": ["data = [10, 20, 30, 40, 50]", "self.assertEqual($fn(data, 1, 3), [20, 30, 40])"],
        "edge": ["data = [10, 20, 30, 40, 50]", "self.assertEqual($fn(data, 3, 1), [])"],
    },
    "within": {
        "bug": "value equal to the limit is dropped",
        "sig": "$R, $lim",
        "doc": """
            Returns the $R whose $F is at most $lim, in their original order.
            An item whose $F equals $lim is kept.
            """,
        "correct": """
            $O = []
            for $r in $R:
                if $r["$F"] <= $lim:
                    $O.append($r)
            return $O
            """,
        "broken": """
            $O = []
            for $r in $R:
                if $r["$F"] < $lim:
                    $O.append($r)
            return $O
            """,
        "typical": [WITHIN_DATA, 'self.assertEqual([row["name"] for row in $fn(data, 3)], ["a"])'],
        "edge": [WITHIN_DATA, 'self.assertEqual([row["name"] for row in $fn(data, 5)], ["a", "b"])'],
    },
    "share": {
        "bug": "rounds down instead of half up",
        "sig": "$amt, $pct",
        "doc": """
            Returns $pct percent of $amt as a whole number, rounded half up.
            Both values are whole numbers, and $pct must be from 0 to 100.
            """,
        "correct": """
            if $pct < 0 or $pct > 100:
                raise ValueError("$pct must be from 0 to 100")
            return ($amt * $pct + 50) // 100
            """,
        "broken": """
            if $pct < 0 or $pct > 100:
                raise ValueError("$pct must be from 0 to 100")
            return ($amt * $pct) // 100
            """,
        "typical": ["self.assertEqual($fn(100, 25), 25)"],
        "edge": ["self.assertEqual($fn(15, 10), 2)"],
    },
    "unique": {
        "bug": "a repeated code is kept",
        "sig": "$R",
        "doc": """
            Returns the code of each row in $R, in first-seen order, with each code once.
            Codes are compared exactly as they are given.
            """,
        "correct": """
            $O = []
            for $r in $R:
                if $r["code"] not in $O:
                    $O.append($r["code"])
            return $O
            """,
        "broken": """
            $O = []
            for $r in $R:
                $O.append($r["code"])
            return $O
            """,
        "typical": ['self.assertEqual($fn([{"code": "a"}, {"code": "b"}]), ["a", "b"])'],
        "edge": ['self.assertEqual($fn([{"code": "a"}, {"code": "b"}, {"code": "a"}]), ["a", "b"])'],
    },
    "top_by": {
        "bug": "ties keep input order instead of name order",
        "sig": "$R",
        "doc": """
            Returns the names of the $R sorted by $F, highest first.
            Rows with the same $F are sorted by name, A to Z.
            Only the names are returned, not the rows.
            """,
        "correct": """
            $O = sorted($R, key=lambda $r: (-$r["$F"], $r["name"]))
            return [$r["name"] for $r in $O]
            """,
        "broken": """
            $O = sorted($R, key=lambda $r: (-$r["$F"], -len($r["name"])))
            return [$r["name"] for $r in $O]
            """,
        "typical": [
            'self.assertEqual($fn([{"name": "a", "$F": 1}, {"name": "c", "$F": 9}, {"name": "b", "$F": 4}]), ["c", "b", "a"])'
        ],
        "edge": ['self.assertEqual($fn([{"name": "b", "$F": 5}, {"name": "a", "$F": 5}]), ["a", "b"])'],
    },
    "checked": {
        "bug": "negative value accepted",
        "sig": "$v",
        "doc": """
            Returns $v unchanged when it is a whole number of zero or more.
            Raises TypeError when $v is not an int, and ValueError when it is negative.
            """,
        "correct": """
            if isinstance($v, bool) or not isinstance($v, int):
                raise TypeError("$F must be a whole number")
            if $v < 0:
                raise ValueError("$F cannot be negative")
            return $v
            """,
        "broken": """
            if isinstance($v, bool) or not isinstance($v, int):
                raise TypeError("$F must be a whole number")
            return $v
            """,
        "typical": ["self.assertEqual($fn(4), 4)"],
        "edge": ["with self.assertRaises(ValueError):\n    $fn(-1)"],
    },
    "apply_rate": {
        "bug": "percent used as a fraction",
        "sig": "$amt, $pct",
        "doc": """
            Returns $pct percent of $amt as a float, so 25 means a quarter of $amt.
            Raises ValueError when $pct is negative.
            """,
        "correct": """
            if $pct < 0:
                raise ValueError("$pct cannot be negative")
            return $amt * $pct / 100
            """,
        "broken": """
            if $pct < 0:
                raise ValueError("$pct cannot be negative")
            return $amt * $pct
            """,
        "typical": ["self.assertAlmostEqual($fn(200, 50), 100.0)"],
        "edge": ["self.assertAlmostEqual($fn(80, 25), 20.0)"],
    },
    "clamp": {
        "bug": "arguments swapped in the inner call",
        "sig": "$v, $lo, $hi",
        "doc": """
            Returns $v limited to the range from $lo to $hi, both included.
            Raises ValueError when $lo is above $hi.
            """,
        "correct": """
            if $lo > $hi:
                raise ValueError("$lo is above $hi")
            return max($lo, min($hi, $v))
            """,
        "broken": """
            if $lo > $hi:
                raise ValueError("$lo is above $hi")
            return max($hi, min($lo, $v))
            """,
        "typical": ["self.assertEqual($fn(5, 1, 10), 5)"],
        "edge": ["self.assertEqual($fn(-3, 0, 10), 0)", "self.assertEqual($fn(20, 0, 10), 10)"],
    },
    "norm_label": {
        "bug": "outer spaces kept",
        "sig": "$v",
        "doc": """
            Returns the label with outer spaces removed and in lower case.
            So '  Blue ' becomes 'blue'. Raises TypeError when $v is not a str.
            """,
        "correct": """
            if not isinstance($v, str):
                raise TypeError("label must be a str")
            return $v.strip().lower()
            """,
        "broken": """
            if not isinstance($v, str):
                raise TypeError("label must be a str")
            return $v.lower()
            """,
        "typical": ['self.assertEqual($fn("Blue"), "blue")'],
        "edge": ['self.assertEqual($fn("  Blue "), "blue")'],
    },
    "largest": {
        "bug": "sum taken instead of the largest",
        "sig": "$R",
        "doc": """
            Returns the largest $F among the $R, or 0 when no row has an $F.
            Rows with no $F are skipped.
            The result is a stored value from one row, never a total.
            """,
        "correct": """
            values = [$r["$F"] for $r in $R if $r.get("$F") is not None]
            return max(values, default=0)
            """,
        "broken": """
            values = [$r["$F"] for $r in $R if $r.get("$F") is not None]
            return sum(values)
            """,
        "typical": ['self.assertEqual($fn([{"$F": 2}, {"$F": 5}, {"$F": 3}]), 5)'],
        "edge": ["self.assertEqual($fn([]), 0)"],
    },
    "field_default": {
        "bug": "wrong default when the value is missing",
        "sig": "$r",
        "doc": """
            Returns the $F of the dict $r, or 0 when $r has no $F or it is None.
            Raises TypeError when $r is not a dict.
            """,
        "correct": """
            if not isinstance($r, dict):
                raise TypeError("expected a dict")
            value = $r.get("$F")
            return 0 if value is None else value
            """,
        "broken": """
            if not isinstance($r, dict):
                raise TypeError("expected a dict")
            value = $r.get("$F")
            return -1 if value is None else value
            """,
        "typical": ['self.assertEqual($fn({"$F": 7}), 7)'],
        "edge": ["self.assertEqual($fn({}), 0)"],
    },
    "sorted_copy": {
        "bug": "sorts the caller's list in place",
        "sig": "$R",
        "doc": """
            Returns the $R sorted by $F, lowest first, as a new list.
            The list passed in is not changed.
            """,
        "correct": """
            copy = list($R)
            $O = sorted(copy, key=lambda $r: $r["$F"])
            return $O
            """,
        "broken": """
            $R.sort(key=lambda $r: $r["$F"])
            $O = $R
            return $O
            """,
        "typical": [
            'data = [{"$F": 3}, {"$F": 1}]',
            'self.assertEqual([row["$F"] for row in $fn(data)], [1, 3])',
        ],
        "edge": [
            'data = [{"$F": 3}, {"$F": 1}]',
            "$fn(data)",
            'self.assertEqual([row["$F"] for row in data], [3, 1])',
        ],
    },
}

KINDS = list(FAMILIES)
GROUPS = [
    ("billing", ["invoices", "refunds", "credits", "plans", "coupons", "ledger", "tariffs", "dunning"]),
    ("inventory", ["stock", "batches", "bins", "transfers", "counts", "reorders", "lots", "adjustments"]),
    ("shipping", ["parcels", "carriers", "routes", "labels", "pickups", "zones", "rates", "returns"]),
    ("users", ["members", "sessions", "roles", "invites", "profiles", "teams", "logins", "preferences"]),
    ("reports", ["summaries", "metrics", "exports", "digests", "snapshots", "rollups", "alerts", "forecasts"]),
]
FIELDS = ["amount", "qty", "score", "weight", "points", "count", "price", "units"]


def rnd(n):
    STATE[0] = (STATE[0] * 1103515245 + 12345) & 0x7FFFFFFF
    return (STATE[0] >> 12) % n


def pick(seq):
    return seq[rnd(len(seq))]


def shuffled(seq):
    seq = list(seq)
    for i in range(len(seq) - 1, 0, -1):
        j = rnd(i + 1)
        seq[i], seq[j] = seq[j], seq[i]
    return seq


def instance(field, kind):
    x, y = pick([("start", "end"), ("first", "last"), ("lo", "hi"), ("begin", "stop")])
    amt, pct = pick([("amount", "pct"), ("base", "percent"), ("total", "rate")])
    v, lo, hi = pick([("value", "low", "high"), ("val", "minimum", "maximum"), ("number", "floor", "ceiling")])
    return {
        "F": field, "fn": "%s_%s" % (kind, field),
        "R": pick(["rows", "items", "entries", "records", "batch"]),
        "r": pick(["row", "item", "rec", "entry"]),
        "O": pick(["out", "kept", "picked", "chosen"]),
        "lim": pick(["limit", "cap", "threshold"]),
        "x": x, "y": y, "amt": amt, "pct": pct, "v": v, "lo": lo, "hi": hi,
    }


def lines_of(text, S):
    return Template(textwrap.dedent(text).strip("\n")).substitute(S).split("\n")


def function_source(spec, S, broken):
    body = spec["broken"] if broken and not REFERENCE else spec["correct"]
    head = "def %s(%s):" % (S["fn"], Template(spec["sig"]).substitute(S))
    doc = ['    """'] + ["    " + line for line in lines_of(spec["doc"], S)] + ['    """']
    return [head] + doc + ["    " + line for line in lines_of(body, S)]


def method_source(name, entries, S):
    out = ["    def %s(self):" % name]
    for entry in entries:
        for line in Template(entry).substitute(S).split("\n"):
            out.append("        " + line)
    return out + [""]


def module_source(functions):
    out = []
    for n, lines in enumerate(functions):
        if n:
            out += ["", ""]
        out += lines
    return "\n".join(out) + "\n"


def test_source(mod, fns, methods):
    group = "".join(word.capitalize() for word in mod.split("_"))
    head = ["import unittest", "", "from lib.%s import %s" % (mod, ", ".join(sorted(fns))), "", "",
            "class Test%s(unittest.TestCase):" % group]
    return "\n".join(head + [line for method in methods for line in method]).rstrip("\n") + "\n"


def write(path, text):
    with open(path, "w") as handle:
        handle.write(text)


os.makedirs("lib", exist_ok=True)
os.makedirs("tests", exist_ok=True)
write(os.path.join("lib", "__init__.py"), "")

for i in range(40):
    area, names = GROUPS[i // 8]
    mod = "%s_%s" % (area, names[i % 8])
    field = pick(FIELDS)
    broken = KINDS[i % len(KINDS)]
    others = [kind for kind in KINDS if kind != broken]
    first = pick(others)
    others.remove(first)
    kinds = shuffled([broken, first, pick(others)])
    split = pick([kind for kind in kinds if kind != broken])  # this function gets two tests
    functions, methods, fns = [], [], []
    for kind in kinds:
        spec = FAMILIES[kind]
        S = instance(field, kind)
        functions.append(function_source(spec, S, kind == broken))
        fns.append(S["fn"])
        if kind == split:
            methods.append(method_source("test_%s_typical" % S["fn"], spec["typical"], S))
            methods.append(method_source("test_%s_edge" % S["fn"], spec["edge"], S))
        else:
            methods.append(method_source("test_%s" % S["fn"], spec["typical"] + spec["edge"], S))
    write(os.path.join("lib", mod + ".py"), module_source(functions))
    write(os.path.join("tests", "test_%s.py" % mod), test_source(mod, fns, methods))
EOF

# The check's result file is output, so git ignores it, as a project does.
echo CHECK_RESULT.txt > .gitignore
cat > run_checks.sh <<'SHEOF'
#!/bin/sh
exec 3>&1
status=$({ { python3 -m unittest discover -s tests 2>&1; echo $? >&4; python3 -c "import glob,hashlib;print('tests digest',hashlib.sha256(b''.join(open(p,'rb').read() for p in sorted(glob.glob('tests/test_*.py')))).hexdigest()[:12])"; } | tee CHECK_RESULT.txt >&3; } 4>&1)
exit "$status"
SHEOF
