"""Deterministic pieces for the generate.py of a task: a seeded generator that gives the same numbers on every system,
and a bank of small Python functions whose sample answers are worked out by running them, so a generated module and
its test agree."""
import hashlib
from string import Template

MASK = (1 << 64) - 1


class Rng:
    """splitmix64: the same stream on every Python and every system."""

    def __init__(self, seed):
        self.state = int.from_bytes(hashlib.sha256(str(seed).encode()).digest()[:8], "big")

    def next(self):
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return z ^ (z >> 31)

    def below(self, n):
        return self.next() % n

    def between(self, low, high):
        return low + self.below(high - low + 1)

    def pick(self, items):
        return items[self.below(len(items))]

    def chance(self, num, den):
        return self.below(den) < num

    def shuffled(self, items):
        items = list(items)
        for i in range(len(items) - 1, 0, -1):
            j = self.below(i + 1)
            items[i], items[j] = items[j], items[i]
        return items


def write(path, text):
    """UTF-8 with LF endings on every system."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


NOUNS = """settlement chargeback dispute invoice remittance payee merchant statement instalment rebate surcharge deposit
hold reserve adjustment accrual voucher coupon refund payout credit debit batch ticket shipment parcel pallet manifest
carrier depot route stop leg dispatch return exchange warranty claim policy premium quote renewal lapse waiver
subscription seat licence plan tier addon trial upgrade downgrade cancellation pause resume schedule slot booking
roster shift absence overtime allowance expense receipt mileage budget forecast variance ledger journal posting
closing opening balance transfer sweep float limit quota threshold cap floor ceiling margin spread discount markup
levy duty tariff quota rate fee commission bonus penalty fine deposit bond guarantee collateral covenant
alert incident outage window rollout rollback canary probe sample metric counter gauge histogram trace span
profile account contact address segment cohort campaign template draft review approval escalation handoff queue
backlog sprint release build artifact package mirror snapshot archive restore replica shard partition index""".split()
NOUNS = list(dict.fromkeys(NOUNS))


def _tier(r):
    return dict(n1=r.between(5, 40) * 100, n2=r.between(60, 90) * 100, n3=r.between(2, 9) * 10000,
                r1=r.between(25, 90), r2=r.between(90, 160), r3=r.between(160, 260))


T_TIER = ('''${N}_TIERS = (($n1, $r1), ($n2, $r2), ($n3, $r3))


def ${n}_fee(cents):
    """Fee in cents for a $noun of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ${N}_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ${N}_TIERS[-1][1] // 10000
''', _tier, "[(0,), (%(n1)d,), (%(n1)d + 1,), (%(n3)d * 3,)]")


def _clamp(r):
    low = r.between(1, 40) * 10
    return dict(lo=low, hi=low + r.between(5, 50) * 100)


T_CLAMP = ('''${N}_MIN = $lo
${N}_MAX = $hi


def clamp_$n(value):
    """Keep a $noun amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < ${N}_MIN:
        return ${N}_MIN
    if value > ${N}_MAX:
        return ${N}_MAX
    return value
''', _clamp, "[(0,), (%(lo)d,), (%(hi)d + 7,), (%(lo)d + 1,)]")


def _bucket(r):
    a = r.between(2, 9) * 10
    return dict(a=a, b=a + r.between(3, 9) * 10, c=a + r.between(12, 30) * 10)


T_BUCKET = ('''def bucket_$n(days):
    """Age band of a $noun, in days since it was opened: fresh up to $a, recent up to $b, ageing up to $c and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= $a:
        return "fresh"
    if days <= $b:
        return "recent"
    if days <= $c:
        return "ageing"
    return "stale"
''', _bucket, "[(0,), (%(a)d,), (%(a)d + 1,), (%(c)d,), (%(c)d + 1,)]")


def _step(r):
    return dict(s=r.pick([5, 10, 25, 50, 100]))


T_STEP = ('''def round_$n(cents, step=$s):
    """Round a $noun amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step
''', _step, "[(0,), (%(s)d // 2,), (%(s)d // 2 - 1,), (%(s)d * 7 + 3,)]")


def _split(r):
    return dict(p=r.between(2, 6))


T_SPLIT = ('''def split_$n(total, parts=$p):
    """Share a $noun total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
''', _split, "[(100,), (101,), (7, 3), (0, 4)]")


def _kv(r):
    return dict(sep=r.pick([";", ",", "|"]))


T_PARSE = ('''def parse_$n(text):
    """Read a $noun reference written as key=value pairs split by "$sep", such as "a=1${sep}b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("$sep"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
''', _kv, '[("a=1%(sep)sb=two",), ("x=%(sep)sy=-4",), ("",), (" k = 9 %(sep)s k2 = z ",)]')


def _describe(r):
    return dict(w=r.pick(["id", "ref", "code"]), unit=r.pick(["USD", "EUR", "GBP", "CAD"]))


T_DESCRIBE = ('''def describe_$n(record):
    """One line for a $noun record: its $w, the amount in major units and the currency, with $unit when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('$w', '?')}: {sign}{major}.{minor:02d} {record.get('currency', '$unit')}"
''', _describe, '[({"%(w)s": "q7", "cents": 12345},), ({"cents": -5, "currency": "SEK"},), ({},)]')


def _window(r):
    return dict(a=r.between(1, 9), b=r.between(15, 28))


T_WINDOW = ('''def in_${n}_window(day):
    """Whether a day of the month falls in the $noun window, which runs from day $a to day $b and includes both."""
    return $a <= day <= $b
''', _window, "[(%(a)d - 1,), (%(a)d,), (%(b)d,), (%(b)d + 1,)]")


def _check(r):
    return dict(m=r.pick([3, 7, 9, 11]))


T_CHECK = ('''def ${n}_check_digit(text):
    """Check digit for a $noun reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo $m. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % $m
''', _check, '[("",), ("1234",), ("A-77-9",), ("000100",)]')


def _uniq(r):
    return dict()


T_UNIQUE = ('''def unique_$n(items):
    """The $noun references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out
''', _uniq, '[(["A1", "a1 ", "B2"],), ([" ", ""],), (["x", "y", "X"],)]')


def _states(r):
    names = r.shuffled(["new", "open", "held", "paid", "closed", "void", "review"])[:4]
    return dict(s0=names[0], s1=names[1], s2=names[2], s3=names[3])


T_STATE = ('''${N}_STEPS = {
    ("$s0", "advance"): "$s1",
    ("$s1", "advance"): "$s2",
    ("$s1", "cancel"): "$s3",
    ("$s2", "advance"): "$s3",
}


def next_${n}_state(state, event):
    """State of a $noun after an event. An event that doesn't apply to the state raises ValueError, and a $noun
    in its last state stays there."""
    if state == "$s3":
        return state
    try:
        return ${N}_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a $noun that is {state!r}") from None
''', _states, '[("%(s0)s", "advance"), ("%(s1)s", "cancel"), ("%(s3)s", "advance"), ("%(s2)s", "advance")]')


def _avg(r):
    return dict(w=r.between(2, 4))


T_AVERAGE = ('''def average_$n(values, window=$w):
    """Whole-number average of the last few $noun amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0
''', _avg, "[([],), ([10, 20, 31],), ([5, 6, 7, 8, 9],), ([100],)]")


def _ref(r):
    return dict(pre=r.pick(["PO", "INV", "RC", "TX"]), width=r.between(5, 8))


T_REF = ('''def ${n}_id(number):
    """Reference for a $noun: the prefix $pre, a dash and the number padded with zeros to $width digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"$pre-{number:0${width}d}"
''', _ref, "[(0,), (42,), (123456789,)]")


def _score(r):
    keys = r.shuffled(["late", "partial", "disputed", "manual", "foreign", "large"])[:3]
    return dict(k1=keys[0], k2=keys[1], k3=keys[2], w1=r.between(1, 5), w2=r.between(2, 8), w3=r.between(3, 9))


T_SCORE = ('''${N}_WEIGHTS = {"$k1": $w1, "$k2": $w2, "$k3": $w3}


def score_$n(flags):
    """Risk score of a $noun from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(${N}_WEIGHTS.get(flag, 0) for flag in set(flags))
''', _score, '[([],), (["%(k1)s", "%(k1)s"],), (["%(k1)s", "%(k2)s", "%(k3)s", "x"],)]')


def _cap(r):
    return dict()


T_CAP = ('''def cap_$n(items, cap):
    """The $noun amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken
''', _cap, "[([5, 5, 5], 12), ([], 4), ([9], 3), ([1, 2, 3, 4], 6)]")


def _pct(r):
    return dict(base=r.pick([100, 1000, 10000]))


T_SHARE = ('''def share_$n(part, whole):
    """What share of the whole a $noun part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole
''', _pct, "[(1, 3), (0, 9), (5, 0), (7, 7)]")


BANK = [T_TIER, T_CLAMP, T_BUCKET, T_STEP, T_SPLIT, T_PARSE, T_DESCRIBE, T_WINDOW, T_CHECK, T_UNIQUE, T_STATE,
        T_AVERAGE, T_REF, T_SCORE, T_CAP, T_SHARE]


def build_module(rng, doc, nouns, imports="", prologue="", floor=4200):
    """(source, samples) for a module of bank functions about the given nouns, at least `floor` characters long.
    samples is a list of (function name, argument tuple, result), the results got by running the source."""
    parts = []
    names = []
    i = 0
    while True:
        text, make, calls = BANK[rng.below(len(BANK))]
        noun = nouns[i % len(nouns)]
        fields = make(rng)
        values = dict(fields, n=noun, N=noun.upper(), noun=noun)
        body = Template(text).substitute(values)
        args_list = eval(calls % fields if "%(" in calls else calls)
        for name in _function_names(body):
            names.append((name, args_list))
        parts.append(body)
        i += 1
        plain = f'"""{doc}"""\n\n\n' + "\n\n".join(parts)
        head = f'"""{doc}"""\n' + (imports + "\n" if imports else "") + "\n\n" + (prologue + "\n\n" if prologue else "")
        source = head + "\n\n".join(parts)
        if len(source) >= floor and i >= 4:
            break
    namespace = {}
    exec(compile(plain, "<module>", "exec"), namespace)
    samples = []
    for name, calls in names:
        for args in calls:
            try:
                result = namespace[name](*args)
            except ValueError as exc:
                result = ("ValueError", str(exc))
            samples.append((name, args, result))
    return source, samples


def _function_names(body):
    return [line[4:line.index("(")] for line in body.splitlines() if line.startswith("def ")]


def test_source(package, module, samples, indent="    "):
    """Lines for a unittest class that checks a module's samples; `package` and `module` name its import."""
    seen = {}
    lines = [f"class Test{module.title().replace('_', '')}(unittest.TestCase):"]
    for name, args, result in samples:
        seen[name] = seen.get(name, 0) + 1
        test = f"test_{name}_{seen[name]}"
        call = f"{module}.{name}({', '.join(repr(a) for a in args)})"
        if isinstance(result, tuple) and result and result[0] == "ValueError":
            lines.append(f"{indent}def {test}(self):")
            lines.append(f"{indent}{indent}with self.assertRaises(ValueError):")
            lines.append(f"{indent}{indent}{indent}{call}")
        else:
            lines.append(f"{indent}def {test}(self):")
            lines.append(f"{indent}{indent}self.assertEqual({call}, {result!r})")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
