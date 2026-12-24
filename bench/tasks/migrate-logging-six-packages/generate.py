#!/usr/bin/env python3
"""Writes this task's repo/, solution/, right/, wrong/ and expected.py from fixed seeds: python3 generate.py.

The same bytes come out on every system. It runs the shipped tests on repo/ and on solution/, and runs every hidden
scenario on both, so it stops if the two trees ever return different values or a log call is never reached."""
import json
import keyword
import pprint
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261205
WIDTH = 100
LEVELS = {"TRACE": "debug", "DEBUG": "debug", "INFO": "info", "NOTICE": "info", "WARN": "warning", "ERROR": "error",
          "FATAL": "error"}
PLACEHOLDER = {"s": "%s", "d": "%d", "f": "%.2f", "o": "%s"}  # "o": an object formatted with %s, not a str
SIMPLE = re.compile(r'[A-Za-z_][A-Za-z_0-9]*(\["[A-Za-z_0-9]+"\])?')


class V:
    def __init__(self, **kw):
        self.__dict__.update(kw)
        self.Noun = self.noun.capitalize()


VOCAB = {
    "billing": V(noun="invoice", id="invoice_id", idp="INV", owner="customer",
                 owners=["acme", "globex", "initech", "umbrella", "hooli"], qty="lines", amount="cents",
                 status="state", statuses=["open", "paid", "overdue", "void"], bad="overdue", good="paid",
                 group="currency", groups=["USD", "EUR", "GBP"],
                 change=("credit_applied", "amount"), flag="invoice_voided",
                 modules=["invoices", "payments", "credits", "dunning", "ledger", "statements", "taxes"]),
    "catalog": V(noun="product", id="sku", idp="SKU", owner="brand",
                 owners=["north", "zenith", "orbit", "keystone", "lumen"], qty="variants", amount="price_cents",
                 status="stage", statuses=["draft", "live", "paused", "retired"], bad="paused", good="live",
                 group="category", groups=["tools", "garden", "kitchen"],
                 change=("price_changed", "amount"), flag="product_retired",
                 modules=["products", "pricing", "categories", "imports", "media", "bundles", "feeds"]),
    "inventory": V(noun="item", id="sku", idp="ITM", owner="warehouse",
                   owners=["reno", "dover", "tampa", "akron", "boise"], qty="units", amount="cost_cents",
                   status="condition", statuses=["ok", "held", "damaged", "lost"], bad="damaged", good="ok",
                   group="bin", groups=["a1", "b2", "c3"],
                   change=("stock_adjusted", "qty"), flag="item_held",
                   modules=["stock", "receiving", "picking", "counts", "transfers", "holds", "valuation"]),
    "notify": V(noun="message", id="message_id", idp="MSG", owner="recipient",
                owners=["ana", "ben", "chen", "dara", "eli"], qty="attempts", amount="size_bytes",
                status="status", statuses=["queued", "sent", "failed", "muted"], bad="failed", good="sent",
                group="channel", groups=["email", "sms", "push"],
                change=None, flag="message_suppressed",
                modules=["dispatch", "templates", "digests", "preferences", "throttle", "bounces", "schedule"]),
    "search": V(noun="doc", id="doc_id", idp="DOC", owner="index",
                owners=["main", "archive", "staging", "help", "blog"], qty="terms", amount="score",
                status="freshness", statuses=["fresh", "stale", "dropped", "pending"], bad="stale", good="fresh",
                group="lang", groups=["en", "de", "fr"],
                change=("score_overridden", "amount"), flag="doc_dropped",
                modules=["indexer", "query", "ranking", "synonyms", "crawl", "cleanup", "stats"]),
    "shipping": V(noun="parcel", id="tracking", idp="TRK", owner="carrier",
                  owners=["dhl", "ups", "fedex", "usps", "gls"], qty="items", amount="weight_grams",
                  status="leg", statuses=["booked", "transit", "delivered", "returned"], bad="returned",
                  good="delivered", group="zone", groups=["north", "south", "east"],
                  change=("parcel_reweighed", "amount"), flag="label_voided",
                  modules=["common", "rates", "labels", "routes", "pickups", "returns", "manifests"]),
}
PACKAGES = list(VOCAB)


def audit_fields(v, kind):
    if v.change and kind == v.change[0]:
        field = getattr(v, v.change[1])
        return ["actor", v.id, f"old_{field}", f"new_{field}"]
    return ["actor", v.id, "reason"]


# How each module imports the legacy helper: plain, an alias, names from it, or LOG from the package.
MODULE_KINDS = {"billing.ledger": "alias", "inventory.holds": "alias", "search.crawl": "from",
                "catalog.feeds": "from", "shipping.common": "common", "shipping.rates": "reexport",
                "shipping.labels": "reexport", "shipping.returns": "reexport"}

# Which templates each package uses; the awkward ones are spread unevenly on purpose.
POOLS = {
    "billing": "filter filter totals find status change change flag flagstar scale scale severity dry dry range "
               "parse late reject reject owner owner retry",
    "catalog": "filter totals totals find find status skip skip change flag scale severity severity dry range "
               "range parse late late reject owner retry retry",
    "inventory": "filter filter filter totals find status status skip change change flagstar scale severity dry "
                 "dry range parse parse late reject owner owner",
    "notify": "filter totals find status skip skip skip flag flagstar scale severity dry range parse late "
              "reject reject owner retry",
    "search": "filter filter totals totals find status skip change flag flag scale scale severity dry range parse "
              "late reject owner owner owner",
    "shipping": "filter totals find find status skip change change flag flagstar scale severity severity dry dry "
                "range parse late late reject owner retry",
}
PLAIN = "sort group shares page top problems rollup merge count"


class Runtime:
    """A level picked at run time: the legacy expression and the one after the move."""

    def __init__(self, legacy, new):
        self.legacy, self.new = legacy, new


class Site:
    """One legacy emit call and what it becomes."""

    def __init__(self, level, words, pairs=(), style="pct", via="LOG", const=False):
        assert "=" not in words
        for key, _, kind in pairs:
            assert key.isidentifier() and not keyword.iskeyword(key) and key not in ("level", "event"), key
            assert kind in ("s", "d", "f", "o", "fixed")
        self.level, self.words, self.pairs, self.style, self.via, self.const = level, words, list(pairs), style, via, const

    @property
    def event(self):
        return re.sub(r"[^a-z0-9]+", "_", self.words.lower()).strip("_")

    def _level(self, m):
        if isinstance(self.level, Runtime):
            return self.level.legacy
        return m.ref + self.level if self.const and m.ref else f'"{self.level}"'

    def _target(self, m):
        return {"LOG": "LOG.emit", "module": m.ref + "emit", "self": "self.log.emit"}[self.via]

    def _percent(self):
        text = self.words + "".join(f" {k}={e}" if kind == "fixed" else f" {k}={PLACEHOLDER[kind]}"
                                    for k, e, kind in self.pairs)
        var = [e for _, e, kind in self.pairs if kind != "fixed"]
        if not var:
            return f'"{text}"', None
        if len(var) == 1 and SIMPLE.fullmatch(var[0]):
            return f'"{text}"', var[0]
        return f'"{text}"', "(" + ", ".join(var) + ("," if len(var) == 1 else "") + ")"

    def legacy_inline(self, m):
        text, args = self._percent()
        return f"{self._target(m)}({self._level(m)}, {text}{' % ' + args if args else ''})"

    def legacy_lines(self, m, indent):
        pad, target, level = " " * indent, self._target(m), self._level(m)
        if self.style == "concat":
            pieces, lit = [], self.words
            for k, e, kind in self.pairs:
                if kind == "fixed":
                    lit += f" {k}={e}"
                    continue
                pieces.append(json.dumps(lit + f" {k}="))
                lit = ""
                pieces.append(e if kind == "s" else f"str({e})")
            if lit:
                pieces.append(json.dumps(lit))
            one = f"{pad}{target}({level}, {' + '.join(pieces)})"
            if len(one) <= WIDTH:
                return [one]
            head = f"{pad}{target}({level}, "
            lines, cur = [], head + pieces[0]
            for piece in pieces[1:]:
                if len(cur) + 3 + len(piece) > WIDTH:
                    lines.append(cur)
                    cur = " " * len(head) + "+ " + piece
                else:
                    cur += " + " + piece
            return lines + [cur + ")"]
        if self.style == "fstr":
            body = self.words
            for k, e, kind in self.pairs:
                body += f" {k}={e}" if kind == "fixed" else " %s={%s%s}" % (k, e.replace('"', "'"),
                                                                            ":.2f" if kind == "f" else "")
            one = f'{pad}{target}({level}, f"{body}")'
            if len(one) <= WIDTH:
                return [one]
            return [f"{pad}{target}(", f"{pad}    {level},", f'{pad}    f"{body}",', f"{pad})"]
        text, args = self._percent()
        one = f"{pad}{target}({level}, {text}{' % ' + args if args else ''})"
        if args and (self.style == "pct_ml" or len(one) > WIDTH):
            return [f"{pad}{target}(", f"{pad}    {level},", f"{pad}    {text}", f"{pad}    % {args},", f"{pad})"]
        return [one]

    def new_parts(self, o):
        target = "self.log" if self.via == "self" else "LOG"
        if o.get("message_only") and any(kind != "fixed" for _, _, kind in self.pairs):
            text, args = self._percent()
            args = [f"message={text} % {args}"]
        else:
            args = [f'{k}="{e}"' if kind == "fixed" else f"{k}={e}" for k, e, kind in self.pairs]
            args = with_helper(args, o)
            if o.get("reverse"):
                args.reverse()
        event = f'"{self.event}"'
        if isinstance(self.level, Runtime):
            return f"{target}.log", [self.level.new, event] + args
        if o.get("by_name"):
            return f"{target}.log", [f'"{LEVELS[self.level]}"', event] + args
        return f"{target}.{LEVELS[self.level]}", [event] + args

    def new_inline(self, o):
        if o.get("delete"):
            return "None"
        target, args = self.new_parts(o)
        return f"{target}({', '.join(args)})"

    def new_lines(self, o, indent):
        pad = " " * indent
        if o.get("delete"):
            return [pad + "pass"]
        target, args = self.new_parts(o)
        one = f"{pad}{target}({', '.join(args)})"
        if len(one) <= WIDTH:
            return [one]
        return [f"{pad}{target}("] + [f"{pad}    {a}," for a in args] + [f"{pad})"]


def with_helper(args, o):
    """The right answer that builds the shared key with a helper: `<id>=record["<id>"]` becomes **record_keys(record)."""
    key = o.get("helper")
    if not key:
        return args
    plain = f'{key}=record["{key}"]'
    if plain not in args:
        return args
    o["used_helper"] = True
    return [a for a in args if a != plain] + ["**record_keys(record)"]


class Audit:
    def __init__(self, kind, names, exprs=None, star=None):
        assert (exprs is None) != (star is None) and (star or len(exprs) == len(names))
        self.kind, self.names, self.exprs, self.star = kind, names, exprs, star

    @property
    def event(self):
        return self.kind

    def legacy_lines(self, m, indent):
        args = f"*{self.star}" if self.star else ", ".join(self.exprs)
        return [f'{" " * indent}{m.ref}audit("{self.kind}", {args})']

    def new_lines(self, o, indent):
        pad = " " * indent
        if o.get("delete"):
            return [pad + "pass"]
        names = list(self.names)
        if o.get("swap_audit") and len(names) == 4:
            names[2], names[3] = names[3], names[2]
        if self.star:
            fields = "(" + ", ".join(f'"{n}"' for n in names) + ")"
            args = [f"**dict(zip({fields}, {self.star}))"]
        else:
            args = with_helper([f"{n}={e}" for n, e in zip(names, self.exprs)], o)
            if o.get("reverse"):
                args.reverse()
        one = f'{pad}LOG.audit("{self.kind}", {", ".join(args)})'
        if len(one) <= WIDTH:
            return [one]
        return [f"{pad}LOG.audit(", f'{pad}    "{self.kind}",'] + [f"{pad}    {a}," for a in args] + [f"{pad})"]


class Arg:
    def __init__(self, source, value):
        self.source, self.value = source, value


def value(arg):
    return arg.value if isinstance(arg, Arg) else arg


def make_records(v, rng, n):
    states = list(v.statuses)
    rng.shuffle(states)
    ids = rng.sample(range(1, 10000), n)
    return [{v.id: f"{v.idp}-{i:04d}", v.owner: rng.choice(v.owners), v.qty: rng.randint(0, 9),
             v.amount: rng.randint(0, 600) * 100 + rng.choice([0, 25, 50, 99]),
             v.status: states[k] if k < len(states) else rng.choice(states), v.group: rng.choice(v.groups)}
            for k, i in enumerate(ids)]


class Args:
    """Arguments for a call: plain values for a hidden scenario, values with their source text for a shipped test."""

    def __init__(self, v, rng, fixture=None):
        self.v, self.rng, self.fixture = v, rng, fixture

    def records(self, n=None):
        if self.fixture is None:
            return make_records(self.v, self.rng, n or self.rng.randint(4, 7))
        i = self.rng.randint(0, 3)
        j = self.rng.randint(i + 4, len(self.fixture))
        return Arg(f"RECORDS[{i}:{j}]", self.fixture[i:j])

    def record(self):
        if self.fixture is None:
            return make_records(self.v, self.rng, 1)[0]
        i = self.rng.randrange(len(self.fixture))
        return Arg(f"RECORDS[{i}]", self.fixture[i])

    def lit(self, x):
        return x if self.fixture is None else Arg(repr(x), x)


class Func:
    def __init__(self, name, code, sites=(), scen=None, swaps=(), prelude=None):
        self.name, self.code, self.sites, self.scen, self.swaps, self.prelude = name, code, list(sites), scen, list(swaps), prelude

    def render(self, mode, o, m):
        out = []
        for line in self.code.split("\n"):
            hit = re.fullmatch(r"( *)@@(\d+)@@", line)
            if hit:
                site = self.sites[int(hit[2])]
                indent = len(hit[1])
                out += site.legacy_lines(m, indent) if mode == "legacy" else site.new_lines(o, indent)
                continue
            line = re.sub(r"%%(\d+)%%", lambda x: (self.sites[int(x[1])].legacy_inline(m) if mode == "legacy"
                                                   else self.sites[int(x[1])].new_inline(o)), line)
            line = re.sub(r"\$\$(\d+)\$\$", lambda x: self.swaps[int(x[1])][0 if mode == "legacy" else 1], line)
            out.append(line)
        return "\n".join(out)


class Ctx:
    """Builds one module's functions: names, vocabulary and the rng."""

    def __init__(self, v, rng):
        self.v, self.rng, self.names, self.preludes = v, rng, set(), set()

    def s(self, text, **extra):
        words = dict(noun=self.v.noun, Noun=self.v.Noun, id=self.v.id, idp=self.v.idp, owner=self.v.owner,
                     qty=self.v.qty, amount=self.v.amount, status=self.v.status, group=self.v.group, bad=self.v.bad,
                     good=self.v.good, STATUSES=repr(tuple(self.v.statuses)).replace("'", '"'), **extra)
        return re.sub(r"<<(\w+)>>", lambda x: str(words[x[1]]), text)

    def name(self, *options, **extra):
        for option in options:
            name = self.s(option, **extra)
            if name not in self.names:
                self.names.add(name)
                return name
        raise ValueError(f"no free name among {options}")

    def lvl(self, *levels):
        return self.rng.choice(levels)

    def const(self):
        return self.rng.random() < 0.25


def t_filter(c):
    v, rng = c.v, c.rng
    field = rng.choice([v.qty, v.amount])
    limits = [rng.randint(2, 7) for _ in range(3)] if field == v.qty else [rng.randint(10, 40) * 1000 for _ in range(3)]
    name = c.name("cap_<<noun>>s", "trim_<<noun>>s", "limit_<<noun>>s")
    code = c.s('''def <<fn>>(records, limit):
    """Return the <<noun>>s whose <<field>> is at most limit, keeping their order."""
    kept = []
    for record in records:
        if record["<<field>>"] > limit:
            @@0@@
            continue
        kept.append(record)
    @@1@@
    return kept''', fn=name, field=field)
    sites = [Site(c.lvl("WARN", "NOTICE", "INFO"), c.s("<<Noun>> over limit"),
                  [(v.id, c.s('record["<<id>>"]'), "s"), (field, f'record["{field}"]', "d"), ("limit", "limit", "d")],
                  style=rng.choice(["pct", "pct", "fstr", "concat"]), const=c.const()),
             Site(c.lvl("DEBUG", "TRACE"), c.s("<<noun>>s kept"), [("count", "len(kept)", "d")],
                  style=rng.choice(["pct", "fstr"]), const=c.const())]
    return Func(name, code, sites, lambda A: [[A.records(), A.lit(limit)] for limit in limits])


def t_totals(c):
    v, rng = c.v, c.rng
    name = c.name("total_by_<<group>>", "sum_by_<<group>>", "<<group>>_totals")
    as_units = rng.random() < 0.4
    code = c.s('''def <<fn>>(records):
    """Sum <<amount>> for each <<group>>."""
    totals = {}
    for record in records:
        key = record["<<group>>"]
        totals[key] = totals.get(key, 0) + record["<<amount>>"]
    for key in sorted(totals):
        @@0@@
    return totals''', fn=name)
    total = ("total", "totals[key] / 100", "f") if as_units else ("total", "totals[key]", "d")
    sites = [Site(c.lvl("INFO", "DEBUG"), c.s("<<group>> total"), [(v.group, "key", "s"), total],
                  style=rng.choice(["pct", "fstr", "pct_ml"]), const=c.const())]
    return Func(name, code, sites, lambda A: [[A.records()] for _ in range(3)])


def t_find(c):
    v, rng = c.v, c.rng
    name = c.name("find_<<noun>>", "lookup_<<noun>>", "<<noun>>_by_id")
    code = c.s('''def <<fn>>(records, wanted):
    """Return the <<noun>> whose <<id>> is wanted, or None."""
    for record in records:
        if record["<<id>>"] == wanted:
            return record
    @@0@@
    return None''', fn=name)
    sites = [Site(c.lvl("ERROR", "WARN"), c.s("<<Noun>> not found:"),
                  [(v.id, "wanted", "s"), ("searched", "len(records)", "d")], style="concat", const=c.const())]

    def scen(A):
        out = []
        for hit in (True, False, False):
            recs = A.records()
            out.append([recs, A.lit(rng.choice([r[v.id] for r in value(recs)]) if hit else f"{v.idp}-0000")])
        return out
    return Func(name, code, sites, scen)


def t_status(c):
    v, rng = c.v, c.rng
    name = c.name("count_by_<<status>>", "<<status>>_counts", "tally_<<status>>")
    code = c.s('''def <<fn>>(records):
    """Count the <<noun>>s in each <<status>>."""
    counts = {name: 0 for name in <<STATUSES>>}
    for record in records:
        counts[record["<<status>>"]] = counts.get(record["<<status>>"], 0) + 1
    bad = counts["<<bad>>"]
    @@0@@
    return counts''', fn=name)
    low = c.lvl("INFO", "DEBUG")
    sites = [Site(Runtime(f'"WARN" if bad else "{low}"', f'"warning" if bad else "{LEVELS[low]}"'),
                  c.s("<<noun>> states counted"), [(v.bad, "bad", "d"), ("seen", "len(records)", "d")],
                  style=rng.choice(["pct", "concat", "pct_ml"]))]

    def scen(A):
        clean = [r for r in value(A.records(6)) if r[v.status] != v.bad] if A.fixture is None else None
        return [[A.records()], [A.records()], [clean if clean is not None else A.records()]]
    return Func(name, code, sites, scen)


def t_skip(c):
    v = c.v
    name = c.name("drop_<<bad>>", "without_<<bad>>", "skip_<<bad>>")
    code = c.s('''def <<fn>>(records):
    """Leave out the <<noun>>s whose <<status>> is <<bad>>."""
    skipped = [record["<<id>>"] for record in records if record["<<status>>"] == "<<bad>>"]
    [%%0%% for skipped_id in skipped]
    return [record for record in records if record["<<status>>"] != "<<bad>>"]''', fn=name)
    sites = [Site(c.lvl("DEBUG", "TRACE", "INFO"), c.s("skipping <<noun>>"), [(v.id, "skipped_id", "s")])]
    return Func(name, code, sites, lambda A: [[A.records()] for _ in range(3)])


def t_retry(c):
    v, rng = c.v, c.rng
    name = c.name("plan_retries", "retry_plan", "count_tries")
    code = c.s('''def <<fn>>(records, attempts):
    """How many tries each <<noun>> takes, reporting every retry."""
    report = lambda record, attempt: %%0%%
    done = []
    for record in records:
        tries = record["<<qty>>"] % attempts + 1
        for attempt in range(2, tries + 1):
            report(record, attempt)
        done.append([record["<<id>>"], tries])
    return done''', fn=name)
    sites = [Site(c.lvl("WARN", "NOTICE"), c.s("retrying <<noun>>"),
                  [(v.id, c.s('record["<<id>>"]'), "s"), ("attempt", "attempt", "d"), ("max_attempts", "attempts", "d")])]
    return Func(name, code, sites, lambda A: [[A.records(), A.lit(rng.randint(2, 4))] for _ in range(3)])


def t_change(c):
    v, rng = c.v, c.rng
    kind, role = v.change
    field = getattr(v, role)
    name = c.name("set_<<field>>", "update_<<field>>", "change_<<field>>", field=field)
    code = c.s('''def <<fn>>(record, actor, new_value):
    """A copy of record with <<field>> set to new_value; a real change is audited."""
    old = record["<<field>>"]
    if old == new_value:
        @@0@@
        return dict(record)
    updated = dict(record)
    updated["<<field>>"] = new_value
    @@1@@
    @@2@@
    return updated''', fn=name, field=field)
    sites = [Site(c.lvl("DEBUG", "TRACE"), c.s("<<field>> unchanged", field=field),
                  [(v.id, c.s('record["<<id>>"]'), "s")], style=rng.choice(["pct", "fstr"]), const=c.const()),
             Audit(kind, audit_fields(v, kind), ["actor", c.s('record["<<id>>"]'), "old", "new_value"]),
             Site(c.lvl("INFO", "NOTICE"), c.s("<<Noun>> <<field>> changed", field=field),
                  [(v.id, c.s('record["<<id>>"]'), "s"), ("old", "old", "d"), ("new", "new_value", "d")],
                  style=rng.choice(["pct", "pct_ml", "concat"]), const=c.const())]

    def scen(A):
        out = []
        for same in (False, True, False):
            rec = A.record()
            old = value(rec)[field]
            new = old if same else old + rng.choice([-3, 1, 2, 5]) * (100 if role == "amount" else 1)
            out.append([rec, A.lit(rng.choice(["ops", "sam", "lee", "batch"])), A.lit(new)])
        return out
    return Func(name, code, sites, scen)


def t_flag(c, star=False):
    v, rng = c.v, c.rng
    kind = v.flag
    name = c.name("flag_<<bad>>", "mark_<<bad>>", "hold_<<bad>>")
    entry = "entry = (actor, record[\"<<id>>\"], reason)\n        " if star else ""
    code = c.s('''def <<fn>>(records, actor, reason):
    """Flag every <<noun>> whose <<status>> is <<bad>>, auditing each one; return how many."""
    entries = []
    for record in records:
        if record["<<status>>"] != "<<bad>>":
            continue
        ''' + entry + '''@@0@@
        entries.append(record["<<id>>"])
    @@1@@
    return len(entries)''', fn=name)
    audit = (Audit(kind, audit_fields(v, kind), star="entry") if star
             else Audit(kind, audit_fields(v, kind), ["actor", c.s('record["<<id>>"]'), "reason"]))
    sites = [audit, Site(c.lvl("INFO", "NOTICE"), c.s("<<noun>>s flagged"),
                         [("count", "len(entries)", "d"), ("reason", "reason", "s")],
                         style=rng.choice(["pct", "fstr", "concat"]), const=c.const())]
    reasons = ["fraud check", "customer request", "duplicate", "expired"]
    return Func(name, code, sites,
                lambda A: [[A.records(), A.lit(rng.choice(["ops", "sam", "lee"])), A.lit(rng.choice(reasons))]
                           for _ in range(3)])


def t_scale(c):
    v, rng = c.v, c.rng
    name = c.name("scale_<<amount>>", "adjust_<<amount>>", "rescale_<<amount>>")
    code = c.s('''def <<fn>>(records, rate):
    """Each record's <<amount>> scaled by rate percent, rounding half up."""
    out = []
    for record in records:
        scaled = (record["<<amount>>"] * rate + 50) // 100
        if scaled != record["<<amount>>"]:
            @@0@@
        out.append(scaled)
    return out''', fn=name)
    sites = [Site(c.lvl("INFO", "DEBUG"), c.s("<<amount>> scaled"),
                  [(v.id, c.s('record["<<id>>"]'), "s"), ("old", c.s('record["<<amount>>"]'), "d"),
                   ("new", "scaled", "d"), ("rate", "rate", "d")], style="pct_ml", const=c.const())]
    return Func(name, code, sites, lambda A: [[A.records(), A.lit(rng.choice([90, 105, 110, 125]))] for _ in range(3)])


def t_severity(c):
    v, rng = c.v, c.rng
    table = c.s("<<status>>_LEVELS").upper()
    if table in c.preludes:
        raise LookupError
    c.preludes.add(table)
    levels = dict(zip(v.statuses, rng.sample(["DEBUG", "INFO", "WARN", "ERROR"], 4)))
    levels[v.good] = "DEBUG"
    if v.bad and levels[v.bad] == "DEBUG":
        levels[v.bad] = "WARN"
    legacy = f"{table} = " + "{" + ", ".join(f'"{s}": "{lv}"' for s, lv in levels.items()) + "}"
    new = f"{table} = " + "{" + ", ".join(f'"{s}": "{LEVELS[lv]}"' for s, lv in levels.items()) + "}"
    name = c.name("review_<<status>>", "report_<<status>>", "check_<<status>>")
    code = c.s('''def <<fn>>(records):
    """Log each <<noun>>'s <<status>> at the level it calls for; return how many need a look."""
    for record in records:
        @@0@@
    return sum(1 for record in records if record["<<status>>"] != "<<good>>")''', fn=name)
    expr = c.s(f'{table}[record["<<status>>"]]')
    sites = [Site(Runtime(expr, expr), c.s("<<Noun>> <<status>>"),
                  [(v.id, c.s('record["<<id>>"]'), "s"), (v.status, c.s('record["<<status>>"]'), "s")],
                  style=rng.choice(["pct", "concat"]))]
    return Func(name, code, sites, lambda A: [[A.records()] for _ in range(3)], prelude=(legacy, new))


def t_dry(c):
    v, rng = c.v, c.rng
    src, dst = rng.sample([s for s in v.statuses if s != v.good], 2)
    name = c.name("move_<<src>>_to_<<dst>>", "advance_<<src>>", "shift_<<src>>", src=src, dst=dst)
    code = c.s('''def <<fn>>(records, dry_run=False):
    """The <<noun>>s in <<src>> moved to <<dst>>; with dry_run, only say what would move."""
    moved = []
    for record in records:
        if record["<<status>>"] != "<<src>>":
            continue
        if dry_run:
            @@0@@
            continue
        moved.append(dict(record, <<status>>="<<dst>>"))
    @@1@@
    return moved''', fn=name, src=src, dst=dst)
    sites = [Site("NOTICE", c.s("would move <<noun>>"), [(v.id, c.s('record["<<id>>"]'), "s"), ("mode", "dry", "fixed")],
                  style=rng.choice(["pct", "concat"]), const=c.const()),
             Site("INFO", c.s("<<noun>>s moved"), [("count", "len(moved)", "d"), ("dry_run", "dry_run", "o")],
                  style="fstr", const=c.const())]
    return Func(name, code, sites, lambda A: [[A.records(), A.lit(flag)] for flag in (True, False, True)])


def t_range(c):
    v, rng = c.v, c.rng
    name = c.name("<<id>>_range", "id_span", "first_and_last")
    code = c.s('''def <<fn>>(records):
    """The lowest and highest <<id>> in records."""
    if not records:
        @@0@@
        return {}
    first = min(record["<<id>>"] for record in records)
    last = max(record["<<id>>"] for record in records)
    @@1@@
    return {"first": first, "last": last}''', fn=name)
    sites = [Site(c.lvl("WARN", "NOTICE"), c.s("no <<noun>>s to scan"), [], via="module", const=c.const()),
             Site(c.lvl("DEBUG", "INFO"), c.s("<<noun>> range"), [("first", "first", "s"), ("last", "last", "s")],
                  style=rng.choice(["pct", "fstr"]), via="module")]
    return Func(name, code, sites, lambda A: [[A.records()], [A.lit([])], [A.records()]])


def t_parse(c):
    v, rng = c.v, c.rng
    name = c.name("parse_<<qty>>", "read_<<qty>>", "<<qty>>_from_text")
    code = c.s('''def <<fn>>(values):
    """Each value read as a whole number of <<qty>>; values that don't parse are logged and left out."""
    parsed = []
    for raw in values:
        try:
            parsed.append(int(raw))
        except ValueError as exc:
            @@0@@
    @@1@@
    return parsed''', fn=name)
    sites = [Site(c.lvl("ERROR", "WARN"), c.s("Bad <<qty>> value"), [("raw", "raw", "s"), ("error", "exc", "o")],
                  style=rng.choice(["pct", "concat", "fstr"]), const=c.const()),
             Site(c.lvl("DEBUG", "TRACE"), c.s("<<qty>> parsed"),
                  [("count", "len(parsed)", "d"), ("rejected", "len(values) - len(parsed)", "d")],
                  style=rng.choice(["pct", "pct_ml"]), const=c.const())]
    pool = ["3", "12", " 7 ", "0", "x1", "", "2.5", "-4", "ten", "08"]
    return Func(name, code, sites, lambda A: [[A.lit(rng.sample(pool, 5))] for _ in range(3)])


def t_late(c):
    v, rng = c.v, c.rng
    name = c.name("over_<<qty>>", "too_many_<<qty>>", "heavy_<<noun>>s")
    code = c.s('''def <<fn>>(records, threshold):
    """The <<id>>s of the <<noun>>s whose <<qty>> is over threshold."""
    over = [record for record in records if record["<<qty>>"] > threshold]
    level = $$0$$
    @@0@@
    return [record["<<id>>"] for record in over]''', fn=name)
    swaps = [('"ERROR" if len(over) > 2 else "WARN" if over else "DEBUG"',
              '"error" if len(over) > 2 else "warning" if over else "debug"')]
    sites = [Site(Runtime("level", "level"), c.s("<<qty>> over threshold"),
                  [("count", "len(over)", "d"), ("threshold", "threshold", "d")], style=rng.choice(["pct", "fstr"]))]

    def scen(A):
        sets = [[A.records(), A.lit(t)] for t in (rng.randint(3, 6), 9, rng.randint(0, 2))]
        if A.fixture is None:  # one or two over too, so the hidden scenarios reach the warning branch
            for records, _ in sets:
                top = sorted((r[v.qty] for r in records), reverse=True)
                k = next((k for k in (1, 2) if len(top) > k and top[k] < top[k - 1]), None)
                if k:
                    sets.append([records, top[k]])
                    break
        return sets
    return Func(name, code, sites, scen, swaps=swaps)


def t_reject(c):
    v, rng = c.v, c.rng
    name = c.name("keep_allowed_<<group>>", "filter_by_<<group>>", "only_known_<<group>>")
    code = c.s('''def <<fn>>(records, allowed):
    """Keep the <<noun>>s whose <<group>> is in allowed; log each one turned away."""
    kept = []
    for record in records:
        if record["<<group>>"] in allowed:
            kept.append(record)
            continue
        reason = "<<group>> " + record["<<group>>"] + " not allowed"
        @@0@@
    return kept''', fn=name)
    sites = [Site(c.lvl("WARN", "INFO"), c.s("<<Noun>> rejected"),
                  [(v.id, c.s('record["<<id>>"]'), "s"), ("reason", "reason", "s")], style="concat", const=c.const())]
    return Func(name, code, sites, lambda A: [[A.records(), A.lit(rng.sample(v.groups, 2))] for _ in range(3)])


def t_owner(c):
    v, rng = c.v, c.rng
    name = c.name("<<owner>>_summary", "summarize_<<owner>>", "<<owner>>_average")
    code = c.s('''def <<fn>>(records, owner):
    """How many <<noun>>s belong to owner and their average <<amount>>."""
    mine = [record["<<amount>>"] for record in records if record["<<owner>>"] == owner]
    if not mine:
        @@0@@
        return {"count": 0, "average": 0}
    average = sum(mine) / len(mine)
    @@1@@
    return {"count": len(mine), "average": average}''', fn=name)
    sites = [Site(c.lvl("NOTICE", "INFO"), c.s("No <<noun>>s for owner"), [(v.owner, "owner", "s")],
                  style=rng.choice(["pct", "concat"]), const=c.const()),
             Site(c.lvl("INFO", "DEBUG"), c.s("<<owner>> average"),
                  [(v.owner, "owner", "s"), ("count", "len(mine)", "d"), ("average", "average", "f")],
                  style=rng.choice(["pct", "fstr", "pct_ml"]), const=c.const())]

    def scen(A):
        out = []
        for hit in (True, False, True):
            recs = A.records()
            owner = rng.choice([r[v.owner] for r in value(recs)]) if hit else "nobody"
            out.append([recs, A.lit(owner)])
        while A.fixture is None and len(out) < 4:  # an average that rounding to cents changes
            recs = A.records()
            for owner in v.owners:
                mine = [r[v.amount] for r in recs if r[v.owner] == owner]
                if mine and round(sum(mine) / len(mine), 2) != sum(mine) / len(mine):
                    out.append([recs, owner])
                    break
        return out
    return Func(name, code, sites, scen)


def p_sort(c):
    name = c.name("by_<<amount>>", "ranked_by_<<amount>>")
    code = c.s('''def <<fn>>(records):
    """The <<noun>>s by <<amount>>, highest first, then by <<id>>."""
    return sorted(records, key=lambda record: (-record["<<amount>>"], record["<<id>>"]))''', fn=name)
    return Func(name, code, scen=lambda A: [[A.records()]])


def p_group(c):
    name = c.name("<<id>>s_by_<<owner>>", "group_by_<<owner>>")
    code = c.s('''def <<fn>>(records):
    """The <<id>>s of each <<owner>>, in the order they appear."""
    groups = {}
    for record in records:
        groups.setdefault(record["<<owner>>"], []).append(record["<<id>>"])
    return groups''', fn=name)
    return Func(name, code, scen=lambda A: [[A.records()]])


def p_shares(c):
    name = c.name("<<group>>_shares", "share_by_<<group>>")
    code = c.s('''def <<fn>>(records):
    """Each <<group>>'s share of the <<amount>> total, in whole percent rounded down."""
    total = sum(record["<<amount>>"] for record in records)
    if total == 0:
        return {}
    shares = {}
    for record in records:
        shares[record["<<group>>"]] = shares.get(record["<<group>>"], 0) + record["<<amount>>"]
    return {key: amount * 100 // total for key, amount in sorted(shares.items())}''', fn=name)
    return Func(name, code, scen=lambda A: [[A.records()]])


def p_page(c):
    rng = c.rng
    name = c.name("page_of_<<noun>>s", "<<noun>>_page")
    code = c.s('''def <<fn>>(records, page, size):
    """One page of <<id>>s, pages counted from 1, and whether more follow."""
    if page < 1 or size < 1:
        raise ValueError("page and size start at 1")
    start = (page - 1) * size
    return {"items": [record["<<id>>"] for record in records[start:start + size]], "more": start + size < len(records)}''',
               fn=name)
    return Func(name, code, scen=lambda A: [[A.records(), A.lit(rng.randint(1, 2)), A.lit(rng.randint(2, 3))]])


def p_top(c):
    rng = c.rng
    name = c.name("most_<<qty>>", "top_by_<<qty>>")
    code = c.s('''def <<fn>>(records, n):
    """The <<id>>s of the n <<noun>>s with the most <<qty>>, ties broken by <<id>>."""
    ranked = sorted(records, key=lambda record: (-record["<<qty>>"], record["<<id>>"]))
    return [record["<<id>>"] for record in ranked[:n]]''', fn=name)
    return Func(name, code, scen=lambda A: [[A.records(), A.lit(rng.randint(1, 3))]])


def p_problems(c):
    v, rng = c.v, c.rng
    name = c.name("<<noun>>_problems", "check_<<noun>>")
    code = c.s('''def <<fn>>(record):
    """What is wrong with one <<noun>>, as short notes; empty when nothing is."""
    problems = []
    if not str(record.get("<<id>>", "")).startswith("<<idp>>-"):
        problems.append("bad <<id>>")
    if record.get("<<qty>>", 0) < 0:
        problems.append("negative <<qty>>")
    if record.get("<<status>>") not in <<STATUSES>>:
        problems.append("unknown <<status>>")
    return problems''', fn=name)

    def scen(A):
        rec = dict(value(A.record()))
        if rng.random() < 0.7:
            rec[v.qty] = -1
            rec[v.status] = "unknown"
        return [[A.lit(rec)]]
    return Func(name, code, scen=scen)


def p_rollup(c):
    name = c.name("rollup_by_<<owner>>", "<<owner>>_totals")
    code = c.s('''def <<fn>>(records):
    """Total <<amount>> and <<qty>> for each <<owner>>, owners sorted."""
    out = {}
    for record in sorted(records, key=lambda record: record["<<owner>>"]):
        entry = out.setdefault(record["<<owner>>"], {"<<amount>>": 0, "<<qty>>": 0})
        entry["<<amount>>"] += record["<<amount>>"]
        entry["<<qty>>"] += record["<<qty>>"]
    return out''', fn=name)
    return Func(name, code, scen=lambda A: [[A.records()]])


def p_merge(c):
    v, rng = c.v, c.rng
    name = c.name("apply_updates", "merge_changes")
    code = c.s('''def <<fn>>(records, updates):
    """Records with each update applied by <<id>>; an update for an unknown <<id>> is ignored."""
    by_id = {update["<<id>>"]: update for update in updates}
    merged = []
    for record in records:
        change = by_id.get(record["<<id>>"])
        merged.append(dict(record, **change) if change else dict(record))
    return merged''', fn=name)

    def scen(A):
        recs = A.records()
        picked = rng.choice(value(recs))
        updates = [{v.id: picked[v.id], v.amount: picked[v.amount] + 500}, {v.id: f"{v.idp}-0000", v.qty: 1}]
        return [[recs, A.lit(updates)]]
    return Func(name, code, scen=scen)


def p_count(c):
    v, rng = c.v, c.rng
    name = c.name("count_in_<<status>>", "how_many_in")
    code = c.s('''def <<fn>>(records, <<status>>):
    """How many <<noun>>s are in the given <<status>>."""
    return sum(1 for record in records if record["<<status>>"] == <<status>>)''', fn=name)
    return Func(name, code, scen=lambda A: [[A.records(), A.lit(rng.choice(v.statuses))]])


TEMPLATES = {"filter": t_filter, "totals": t_totals, "find": t_find, "status": t_status, "skip": t_skip,
             "retry": t_retry, "change": t_change, "flag": t_flag, "flagstar": lambda c: t_flag(c, star=True),
             "scale": t_scale, "severity": t_severity, "dry": t_dry, "range": t_range, "parse": t_parse,
             "late": t_late, "reject": t_reject, "owner": t_owner}
PLAINS = {"sort": p_sort, "group": p_group, "shares": p_shares, "page": p_page, "top": p_top,
          "problems": p_problems, "rollup": p_rollup, "merge": p_merge, "count": p_count}

DISPATCH = '''class Dispatcher:
    """Sends messages through the known channels; problems are logged, never raised."""

    def __init__(self, log=None, limit=3):
        self.log = log if log is not None else LOG
        self.limit = limit

    def deliver(self, messages):
        """Send each message once; returns the ids sent and the ids that failed."""
        sent, failed = [], []
        for message in messages:
            if message["channel"] not in CHANNELS:
                @@0@@
                failed.append(message["message_id"])
                continue
            if message["attempts"] >= self.limit:
                @@1@@
                failed.append(message["message_id"])
                continue
            sent.append(message["message_id"])
            @@2@@
        @@3@@
        return {"sent": sent, "failed": failed}


def deliver(messages, limit=3):
    """Deliver messages through a dispatcher that logs to this module's logger."""
    return Dispatcher(limit=limit).deliver(messages)'''

TESTING_LEGACY = '''"""A stand-in logger for the notify tests."""


class RecordingLog:
    """Takes the calls a legacy_log logger would and keeps every one."""

    SEVERE = ("ERROR", "FATAL")

    def __init__(self):
        self.records = []

    def emit(self, level, message):
        self.records.append((level, message))

    def count(self):
        """How many calls were made."""
        return len(self.records)

    def severe(self):
        """How many calls were at error level."""
        return sum(level in self.SEVERE for level, _ in self.records)

    def mentions(self, text):
        """Whether any call carried text."""
        return any(text in message for _, message in self.records)
'''

TESTING_NEW = '''"""A stand-in logger for the notify tests."""


class RecordingLog:
    """Takes the calls an obs.log logger would and keeps every one."""

    def __init__(self):
        self.records = []

    def log(self, level, event, **fields):
        self.records.append((level, event, fields))

    def debug(self, event, **fields):
        self.log("debug", event, **fields)

    def info(self, event, **fields):
        self.log("info", event, **fields)

    def warning(self, event, **fields):
        self.log("warning", event, **fields)

    def error(self, event, **fields):
        self.log("error", event, **fields)

    def audit(self, event, **fields):
        self.log("audit", event, **fields)

    def count(self):
        """How many calls were made."""
        return len(self.records)

    def severe(self):
        """How many calls were at error level."""
        return sum(level == "error" for level, _, _ in self.records)

    def mentions(self, text):
        """Whether any call carried text."""
        return any(text in event or any(text in str(value) for value in fields.values())
                   for _, event, fields in self.records)
'''

TEST_DISPATCH = '''"""Tests for notify.dispatch with a recording logger."""
import unittest

from notify import dispatch
from notify.testing import RecordingLog

MESSAGES = [
    {"message_id": "MSG-0001", "channel": "email", "attempts": 0},
    {"message_id": "MSG-0002", "channel": "fax", "attempts": 0},
    {"message_id": "MSG-0003", "channel": "sms", "attempts": 3},
    {"message_id": "MSG-0004", "channel": "push", "attempts": 1},
]


class DispatchTest(unittest.TestCase):
    def test_failures_are_logged_and_counted(self):
        log = RecordingLog()
        result = dispatch.Dispatcher(log=log).deliver(MESSAGES)
        self.assertEqual(result, {"sent": ["MSG-0001", "MSG-0004"], "failed": ["MSG-0002", "MSG-0003"]})
        self.assertEqual(log.count(), 5)
        self.assertEqual(log.severe(), 2)
        self.assertTrue(log.mentions("MSG-0003"))
        self.assertFalse(log.mentions("MSG-0009"))

    def test_a_clean_run_logs_nothing_severe(self):
        log = RecordingLog()
        result = dispatch.Dispatcher(log=log, limit=5).deliver([MESSAGES[0], MESSAGES[2]])
        self.assertEqual(result, {"sent": ["MSG-0001", "MSG-0003"], "failed": []})
        self.assertEqual((log.count(), log.severe()), (3, 0))
        self.assertTrue(log.mentions("MSG-0001"))

    def test_the_module_function_takes_a_limit(self):
        self.assertEqual(dispatch.deliver(MESSAGES, limit=4),
                         {"sent": ["MSG-0001", "MSG-0003", "MSG-0004"], "failed": ["MSG-0002"]})


if __name__ == "__main__":
    unittest.main()
'''


def dispatch_func():
    sites = [Site("ERROR", "Unknown channel", [("message_id", 'message["message_id"]', "s"),
                                               ("channel", 'message["channel"]', "s")], via="self"),
             Site("WARN", "Giving up on message", [("message_id", 'message["message_id"]', "s"),
                                                   ("attempts", 'message["attempts"]', "d")], style="pct_ml", via="self"),
             Site("DEBUG", "Message sent", [("message_id", 'message["message_id"]', "s"),
                                            ("channel", 'message["channel"]', "s")], style="fstr", via="self"),
             Site(Runtime('"ERROR" if failed else "INFO"', '"error" if failed else "info"'), "Delivery finished",
                  [("sent", "len(sent)", "d"), ("failed", "len(failed)", "d")], via="self")]

    def messages(rng):
        out = []
        for k in range(5):
            out.append({"message_id": f"MSG-{rng.randint(1, 9999):04d}", "channel": rng.choice(["email", "sms", "push", "fax"]),
                        "attempts": rng.randint(0, 4)})
        out[1]["channel"], out[2]["channel"], out[2]["attempts"] = "fax", "sms", 4
        return out

    def clean(rng):
        return [{"message_id": f"MSG-{rng.randint(1, 9999):04d}", "channel": rng.choice(["email", "sms", "push"]),
                 "attempts": rng.randint(0, 2)} for _ in range(3)]
    return Func("deliver", DISPATCH, sites,
                lambda A: [[A.lit(messages(A.rng))], [A.lit(messages(A.rng)), A.lit(5)], [A.lit(messages(A.rng))],
                           [A.lit(clean(A.rng))]])


class Module:
    def __init__(self, pkg, name, kind):
        self.pkg, self.name, self.kind, self.funcs = pkg, name, kind, []
        self.ref = {"alias": "llog.", "from": ""}.get(kind, "legacy_log.")
        self.v = VOCAB[pkg]

    @property
    def dotted(self):
        return f"{self.pkg}.{self.name}"

    def sites(self):
        return [s for f in self.funcs for s in f.sites]

    def needs_legacy(self):
        if self.kind != "reexport":
            return True
        return any(isinstance(s, Audit) or s.via == "module" or s.const for s in self.sites())

    def header(self, mode):
        doc = f'"""{self.name.capitalize()}: {self.v.noun} helpers for the {self.pkg} package."""'
        if self.name == "dispatch":
            doc = '"""Sending notify messages through their channels."""'
        lines = [doc]
        if mode == "legacy":
            if self.needs_legacy():
                lines.append({"alias": "import legacy_log as llog", "from": "from legacy_log import audit, emit, get"}
                             .get(self.kind, "import legacy_log"))
            if self.kind == "reexport":
                lines.append("from . import LOG")
            lines.append("")
            name = '"shipping"' if self.kind == "common" else "__name__"
            if self.kind != "reexport":
                lines.append(f"LOG = {self.ref}get({name})")
        else:
            if self.kind == "reexport":
                lines.append("from . import LOG")
            else:
                lines.append("from obs import log")
            lines.append("")
            name = '"shipping"' if self.kind == "common" else "__name__"
            if self.kind != "reexport":
                lines.append(f"LOG = log.get({name})")
        return lines

    def render(self, mode, o=None):
        o = dict(o or {})
        body = "\n\n\n".join(f.render(mode, o, self) for f in self.funcs)
        lines = self.header(mode)
        if o.get("used_helper"):
            at = next(i for i, line in enumerate(lines) if line.startswith(("from obs ", "from . ")))
            lines.insert(at + 1, "from .logkeys import record_keys")
        if self.name == "dispatch":
            lines += ["", 'CHANNELS = ("email", "sms", "push")']
        preludes = [f.prelude[0 if mode == "legacy" else 1] for f in self.funcs if f.prelude]
        if preludes:
            lines += [""] + preludes
        text = "\n".join(lines).rstrip("\n") + "\n\n\n" + body + "\n"
        return text, o.get("used_helper", False)


def build():
    """Every package's modules, functions and scenarios."""
    packages = {}
    for pkg in PACKAGES:
        v = VOCAB[pkg]
        rng = random.Random(f"{SEED}-{pkg}")
        mods = [Module(pkg, name, MODULE_KINDS.get(f"{pkg}.{name}", "plain")) for name in v.modules]
        ctx = {m.name: Ctx(v, random.Random(f"{SEED}-{pkg}-{m.name}")) for m in mods}
        pool = POOLS[pkg].split()
        rng.shuffle(pool)
        targets = [m for m in mods if m.name != "dispatch"]
        k = 0
        for code in pool:
            for tries in range(len(targets)):
                m = targets[(k + tries) % len(targets)]
                try:
                    m.funcs.append(TEMPLATES[code](ctx[m.name]))
                    break
                except LookupError:
                    continue
            else:
                raise SystemExit(f"no module takes {code} in {pkg}")
            k += 1
        plain = PLAIN.split()
        for m in targets:
            for code in rng.sample(plain, rng.randint(2, 3)):
                m.funcs.append(PLAINS[code](ctx[m.name]))
            ctx[m.name].rng.shuffle(m.funcs)
        if pkg == "notify":
            disp = next(m for m in mods if m.name == "dispatch")
            disp.funcs.append(dispatch_func())
        packages[pkg] = mods
    return packages


def scenarios(packages):
    """Hidden scenarios (seeded apart from the tests) and test cases for every function."""
    hidden, tests = [], {}
    for pkg, mods in packages.items():
        v = VOCAB[pkg]
        for m in mods:
            rng = random.Random(f"{SEED}-tests-{m.dotted}")
            fixture = make_records(v, rng, 10)
            cases = []
            for f in m.funcs:
                arg_sets = f.scen(Args(v, random.Random(f"{SEED}-hidden-{m.dotted}-{f.name}")))
                for args in arg_sets:
                    hidden.append({"call": f"{m.dotted}:{f.name}", "args": [value(a) for a in args]})
                test_sets = f.scen(Args(v, rng, fixture))[:2]
                for args in test_sets:
                    cases.append((f.name, [a if isinstance(a, Arg) else Arg(repr(a), a) for a in args]))
            tests[m.dotted] = (fixture, cases)
    return hidden, tests


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def literal(obj, indent):
    text = pprint.pformat(obj, width=WIDTH - indent, sort_dicts=False)
    return text.replace("\n", "\n" + " " * indent)


def test_file(m, fixture, cases, returns):
    cls = "".join(part.capitalize() for part in m.name.split("_")) + "Test"
    lines = [f'"""Tests for {m.dotted}."""', "import unittest", "", f"from {m.pkg} import {m.name}", ""]
    if any("RECORDS" in a.source for _, args in cases for a in args):
        lines += [f"RECORDS = {literal(fixture, 10)}", ""]
    lines += ["", f"class {cls}(unittest.TestCase):"]
    seen = {}
    for (fn, args), ret in zip(cases, returns):
        seen[fn] = seen.get(fn, 0) + 1
        lines += [f"    def test_{fn}_{seen[fn]}(self):",
                  "        self.assertEqual(",
                  f"            {m.name}.{fn}({', '.join(a.source for a in args)}),",
                  f"            {literal(ret, 12)},",
                  "        )", ""]
    lines += ["", 'if __name__ == "__main__":', "    unittest.main()", ""]
    return "\n".join(lines)


def run_probe(tree, calls):
    payload = json.dumps({"scenarios": calls})
    res = subprocess.run([sys.executable, "-I", "-B", str(HERE / "probe.py"), str(tree)], cwd=tree, input=payload,
                         capture_output=True, text=True, timeout=300)
    if res.returncode != 0:
        raise SystemExit(f"probe failed on {tree}: {res.stderr[-2000:]}")
    return json.loads(res.stdout.strip().splitlines()[-1])


def run_tests(tree, label):
    for pkg in PACKAGES:
        res = subprocess.run([sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", f"{pkg}/tests", "-t", "."],
                             cwd=tree, capture_output=True, text=True, timeout=300)
        if res.returncode != 0 or not res.stderr.rstrip().endswith("OK"):
            raise SystemExit(f"{label}: {pkg} tests fail\n{res.stderr[-3000:]}")


def static_files():
    return {"README.md": README, "MIGRATING.md": migrating(), "legacy_log.py": LEGACY_LOG,
            "obs/__init__.py": '"""Observability: structured logging."""\n', "obs/log.py": OBS_LOG}


def main():
    packages = build()
    hidden, tests = scenarios(packages)
    for folder in ("repo", "solution", "right", "wrong"):
        shutil.rmtree(HERE / folder, ignore_errors=True)
    repo, solution = HERE / "repo", HERE / "solution"
    for rel, text in static_files().items():
        write(repo / rel, text)
    legacy, new = {}, {}
    for pkg, mods in packages.items():
        init = '"""The %s package."""\n' % pkg
        if pkg == "shipping":
            init = '"""The shipping package."""\nfrom .common import LOG\n\n__all__ = ["LOG"]\n'
        write(repo / pkg / "__init__.py", init)
        write(repo / pkg / "tests" / "__init__.py", "")
        for m in mods:
            legacy[m.dotted] = m.render("legacy")[0]
            new[m.dotted] = m.render("new")[0]
            write(repo / pkg / f"{m.name}.py", legacy[m.dotted])
            write(solution / pkg / f"{m.name}.py", new[m.dotted])
    write(repo / "notify" / "testing.py", TESTING_LEGACY)
    write(solution / "notify" / "testing.py", TESTING_NEW)
    write(repo / "notify" / "tests" / "test_dispatch_log.py", TEST_DISPATCH)

    # The shipped tests' expected values come from running the shipped code.
    cases = [(dotted, fn, args) for dotted, (_, cs) in tests.items() for fn, args in cs]
    got = run_probe(repo, [{"call": f"{d}:{fn}", "args": [a.value for a in args]} for d, fn, args in cases])
    returns = {}
    for (dotted, fn, args), result in zip(cases, got["results"]):
        if result["error"]:
            raise SystemExit(f"{dotted}:{fn} raised {result['error']}")
        returns.setdefault(dotted, []).append(result["returns"])
    for pkg, mods in packages.items():
        for m in mods:
            fixture, cs = tests[m.dotted]
            write(repo / pkg / "tests" / f"test_{m.name}.py", test_file(m, fixture, cs, returns[m.dotted]))

    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "tree"
        shutil.copytree(repo, tree)
        shutil.copytree(solution, tree, dirs_exist_ok=True)
        run_tests(repo, "repo")
        run_tests(tree, "solution")
        before = run_probe(repo, hidden)
        after = run_probe(tree, hidden)
    expected = []
    for call, b, a in zip(hidden, before["results"], after["results"]):
        if a["error"] or b["error"] or a["returns"] != b["returns"]:
            raise SystemExit(f"{call['call']}: the trees differ or raise: {b} {a}")
        if b["events"]:
            raise SystemExit(f"{call['call']}: the shipped code reached obs.log")
        expected.append(dict(call, returns=a["returns"], events=a["events"]))
    coverage(packages, expected)
    lines = "\n".join(json.dumps(x, separators=(",", ":")) for x in expected)
    assert '"""' not in lines and "\\" not in lines
    write(HERE / "expected.py", '"""The calls the check makes, and what each returns and logs on the task\'s solution, '
          'one JSON object a line."""\nimport json\n\nSCENARIOS = [json.loads(line) for line in r"""\n' + lines
          + '\n""".strip().splitlines()]\n')
    variants(packages, legacy, new)
    report(packages)


def coverage(packages, expected):
    """Every log call in every function, and every level it picks at run time, is reached by some hidden scenario."""
    for mods in packages.values():
        for m in mods:
            for f in m.funcs:
                want = {s.event for s in f.sites}
                seen = {e[1] for x in expected if x["call"] == f"{m.dotted}:{f.name}" for e in x["events"]}
                if want != seen:
                    raise SystemExit(f"{m.dotted}:{f.name} reaches {sorted(seen)} of {sorted(want)}")
                exprs = ([s.level.new for s in f.sites if isinstance(getattr(s, "level", None), Runtime)]
                         + [new for _, new in f.swaps])
                levels = {w for e in exprs for w in re.findall(r'"(\w+)"', e)} & set(LEVELS.values())
                logged = {e[0] for x in expected if x["call"] == f"{m.dotted}:{f.name}" for e in x["events"]}
                if levels - logged:
                    raise SystemExit(f"{m.dotted}:{f.name} never logs at {sorted(levels - logged)}")


def variants(packages, legacy, new):
    def module(pkg, name):
        return next(m for m in packages[pkg] if m.name == name)

    def put(kind, name, files, expect=None):
        for rel, text in files.items():
            write(HERE / kind / name / rel, text)
        if expect:
            write(HERE / kind / name / "expect.txt", expect + "\n")

    # Right: keyword arguments in another order, all of catalog.
    put("right", "keyword-arguments-reordered",
        {f"catalog/{m.name}.py": m.render("new", {"reverse": True})[0] for m in packages["catalog"]})
    # Right: a helper builds the key every inventory event about one item carries.
    files = {}
    for m in packages["inventory"]:
        text, used = m.render("new", {"helper": VOCAB["inventory"].id})
        if used:
            files[f"inventory/{m.name}.py"] = text
    assert files
    files["inventory/logkeys.py"] = ('"""Fields that inventory events share."""\n\n\ndef record_keys(record):\n'
                                     '    """The fields that name an item in a log event."""\n'
                                     '    return {"sku": record["sku"]}\n')
    put("right", "shared-keys-from-a-helper", files)
    # Right: the level passed by name to LOG.log, all of shipping.
    put("right", "levels-passed-by-name",
        {f"shipping/{m.name}.py": m.render("new", {"by_name": True})[0] for m in packages["shipping"]})

    put("wrong", "one-package-left-on-legacy-log",
        {f"search/{m.name}.py": legacy[m.dotted] for m in packages["search"]}, "still imports legacy_log")
    msgs = module("billing", "invoices")
    put("wrong", "messages-interpolated-instead-of-keys",
        {"billing/invoices.py": msgs.render("new", {"message_only": True})[0]}, "has keys")
    swapped = {f"{p}/{m.name}.py": m.render("new", {"swap_audit": True})[0]
               for p in ("billing", "catalog", "inventory", "search", "shipping") for m in packages[p]
               if any(isinstance(s, Audit) and len(s.names) == 4 for s in m.sites())}
    put("wrong", "audit-fields-in-the-wrong-order", swapped, "has fields")
    text = new["shipping.routes"].replace("from obs import log\n", "import legacy_log\nfrom obs import log\n", 1)
    assert text != new["shipping.routes"]
    put("wrong", "legacy-import-left-in-one-module", {"shipping/routes.py": text}, "shipping/routes.py:2 still imports legacy_log")
    test = (HERE / "repo" / "notify" / "tests" / "test_dispatch_log.py").read_text(encoding="utf-8")
    edited = test.replace("        self.assertEqual(log.severe(), 2)\n", "")
    assert edited != test
    put("wrong", "shipped-test-edited", {"notify/tests/test_dispatch_log.py": edited},
        "notify/tests/test_dispatch_log.py isn't the file as shipped")
    put("wrong", "legacy-log-deleted", {"remove.txt": "legacy_log.py\n"}, "legacy_log.py is missing")
    extra = "import unittest\n\n\nclass Extra(unittest.TestCase):\n    def test_extra(self):\n        self.assertTrue(True)\n"
    put("wrong", "extra-test-file-added", {"billing/tests/test_extra.py": extra},
        "billing/tests/test_extra.py was added")
    put("wrong", "shim-added-to-obs", {"obs/compat.py": '"""Old names for obs.log."""\n'},
        "obs/compat.py was added")
    # Right: the tests run in the work tree and leave bytecode behind; the check ignores it.
    put("right", "pycache-left-by-the-tests", {"notify/tests/__pycache__/x.pyc": "placeholder bytecode\n",
                                               "obs/__pycache__/log.pyc": "placeholder bytecode\n"})
    put("wrong", "log-calls-deleted-in-one-module",
        {"inventory/stock.py": module("inventory", "stock").render("new", {"delete": True})[0]}, "emitted")
    # Wrong: the exception passed as its text, where the legacy message built it with str(exc).
    files = {}
    for dotted in ("billing.statements", "search.ranking"):
        assert new[dotted].count("error=exc)") == 1, dotted
        files[dotted.replace(".", "/") + ".py"] = new[dotted].replace("error=exc)", "error=str(exc))")
    put("wrong", "exception-logged-as-text", files, "(bad_lines_value) has fields")
    files = {}
    for dotted in ("billing.statements", "search.ranking"):
        files[dotted.replace(".", "/") + ".py"] = new[dotted].replace("error=exc)", 'error=f"{type(exc).__name__}: {exc}")')
    put("wrong", "exception-logged-as-its-type-and-text", files, "(bad_lines_value) has fields")
    # Wrong: the average rounded as the legacy %.2f showed it, in every module but one whose first scenarios show it too.
    rounded = {dotted: text.replace("average=average)", "average=round(average, 2))") for dotted, text in new.items() if "average=average)" in text}
    del rounded["inventory.counts"]
    assert len(rounded) == 9
    put("wrong", "averages-rounded", {dotted.replace(".", "/") + ".py": text for dotted, text in rounded.items()}, "has fields")
    # Right: a test fake whose log() stores through its own emit method.
    fake = TESTING_NEW.replace("    def log(self, level, event, **fields):\n        self.records.append((level, event, fields))\n",
                               "    def log(self, level, event, **fields):\n        self.emit(level, event, fields)\n\n"
                               "    def emit(self, level, event, fields):\n        self.records.append((level, event, fields))\n")
    assert fake != TESTING_NEW
    put("right", "fake-with-its-own-emit", {"notify/testing.py": fake})
    # Right: the dispatcher makes no audit call, so its fake needs no audit method.
    fake = TESTING_NEW.replace('    def audit(self, event, **fields):\n        self.log("audit", event, **fields)\n\n', "")
    assert fake != TESTING_NEW
    put("right", "fake-without-audit", {"notify/testing.py": fake})
    # Wrong: a fake whose mentions() leaves out the event name, one whose mentions() finds a field's name, one that wants the
    # whole value and one that passes over a number.
    fake = TESTING_NEW.replace("text in event or any(", "any(")
    assert fake != TESTING_NEW
    put("wrong", "fake-that-misses-event-names", {"notify/testing.py": fake},
        "mentions('delivery_finished') is False, expected True")
    fake = TESTING_NEW.replace("any(text in str(value) for value in fields.values())", "text in str(fields)")
    assert fake != TESTING_NEW
    put("wrong", "fake-that-finds-field-names", {"notify/testing.py": fake}, "mentions('message_id') is True, expected False")
    looks = "text in event or any(text in str(value) for value in fields.values())"
    assert TESTING_NEW.count(looks) == 1
    put("wrong", "fake-that-wants-the-whole-value", {"notify/testing.py": TESTING_NEW.replace(looks, "text == event or text in fields.values()")},
        "mentions('MSG-') is False, expected True")
    put("wrong", "fake-that-passes-over-numbers", {"notify/testing.py": TESTING_NEW.replace(
        looks, "text in event or any(isinstance(value, str) and text in value for value in fields.values())")},
        "mentions('1') is False, expected True")
    # Wrong: the logger name. A call sent through the root logger, one through the package's name in a module
    # that has its own, and a module that makes its own LOG where it imports the package's.
    text = new["search.indexer"]
    assert text.count("LOG.") >= 1
    put("wrong", "logged-under-root", {"search/indexer.py": text.replace("LOG.", 'log.get("root").', 1)},
        'logged under "root"')
    text = new["shipping.routes"]
    assert text.count("LOG = log.get(__name__)\n") == 1
    put("wrong", "logged-under-package-name",
        {"shipping/routes.py": text.replace("LOG = log.get(__name__)\n", 'LOG = log.get("shipping")\n')},
        'logged under "shipping", expected "shipping.routes"')
    text = new["shipping.labels"]
    assert text.count("from . import LOG\n") == 1
    put("wrong", "own-logger-where-imported", {"shipping/labels.py": text.replace(
        "from . import LOG\n", "from obs import log\nLOG = log.get(__name__)\n")},
        'logged under "shipping.labels", expected "shipping"')
    # Wrong: an info call graded as a warning, on a delivery with no failures.
    put("wrong", "info-delivery-logged-as-warning", {"notify/dispatch.py": new["notify.dispatch"].replace(
        '"error" if failed else "info"', '"error" if failed else "warning"')}, "is warning delivery_finished")
    # Wrong: the legacy WARN carried over as "warn", which obs.log refuses, on one or two products over.
    text, level = new["catalog.imports"], '"warning" if over else "debug"'
    assert text.count(level) == 1
    put("wrong", "warn-kept-as-the-level", {"catalog/imports.py": text.replace(level, '"warn" if over else "debug"')},
        "unknown level 'warn'")


def report(packages):
    total = 0
    for pkg, mods in packages.items():
        sites = sum(len(m.sites()) for m in mods)
        size = sum(len(p.read_text(encoding="utf-8")) for p in (HERE / "repo" / pkg).rglob("*.py"))
        total += size
        kinds = {}
        for f in (f for m in mods for f in m.funcs):
            for s in f.sites:
                kind = ("audit *args" if s.star else "audit") if isinstance(s, Audit) else (
                    "run-time level" if isinstance(s.level, Runtime) else s.style)
                kind = {"pct": "one-line %", "pct_ml": "multi-line %", "concat": "concatenation", "fstr": "f-string"}.get(kind, kind)
                kinds[kind] = kinds.get(kind, 0) + 1
                if not isinstance(s, Audit) and s.via == "module":
                    kinds["module-level emit"] = kinds.get("module-level emit", 0) + 1
            if "%%" in f.code:
                kinds["in a lambda or comprehension"] = kinds.get("in a lambda or comprehension", 0) + 1
        print(f"{pkg}: {sites} call sites, {sum(len(m.funcs) for m in mods)} functions, {size} characters; "
              + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())))
    size = sum(len(p.read_text(encoding="utf-8")) for p in (HERE / "repo").rglob("*") if p.is_file())
    print(f"repo: {size} characters")


README = """# Shop services

Six independent packages, each with its own tests:

- billing: invoices, payments, credits and tax.
- catalog: products, prices and feeds.
- inventory: stock, receiving and counts.
- notify: messages, templates and delivery.
- search: indexing, queries and ranking.
- shipping: rates, labels and routes.

`obs/` is the structured logger. `legacy_log.py` is the old one, kept until nothing imports it; MIGRATING.md says how
to move a package off it.

Run one package's tests from this folder:

    python3 -m unittest discover -s billing/tests -t .

Standard library only, Python 3.9 or later.
"""

LEGACY_LOG = '''"""Deprecated: use obs.log. MIGRATING.md says how to move off it."""
import sys

TRACE, DEBUG, INFO, NOTICE, WARN, ERROR, FATAL = "TRACE", "DEBUG", "INFO", "NOTICE", "WARN", "ERROR", "FATAL"
RANK = {TRACE: 0, DEBUG: 1, INFO: 2, NOTICE: 3, WARN: 4, ERROR: 5, FATAL: 6}

_stream = None
_least = INFO
_loggers = {}


def configure(stream=sys.stderr, least=INFO):
    """Write messages at least this level to stream; until this is called nothing is written."""
    global _stream, _least
    if least not in RANK:
        raise ValueError(f"unknown level {least!r}")
    _stream, _least = stream, least


class Logger:
    def __init__(self, name):
        self.name = name

    def emit(self, level, message):
        if level not in RANK:
            raise ValueError(f"unknown level {level!r}")
        if _stream is not None and RANK[level] >= RANK[_least]:
            _stream.write(f"{level} {self.name}: {message}\\n")


def get(name):
    if name not in _loggers:
        _loggers[name] = Logger(name)
    return _loggers[name]


def emit(level, message):
    get("root").emit(level, message)


def audit(kind, *fields):
    """Record who did what; the fields are positional and their meaning depends on kind."""
    if _stream is not None:
        _stream.write("AUDIT " + kind + " " + "|".join(str(field) for field in fields) + "\\n")
'''

OBS_LOG = '''"""Structured logging: each call records one event name and its fields.

    from obs import log
    LOG = log.get(__name__)
    LOG.info("kettle_boiled", kettle=name, seconds=seconds)

Records go to every sink added with add_sink; with none, nothing is written."""
import json
import re

LEVELS = ("debug", "info", "warning", "error", "audit")
EVENT = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")

_sinks = []


def add_sink(sink):
    """Call sink(record) for every record; record is a dict with logger, level, event and fields."""
    _sinks.append(sink)
    return sink


def remove_sink(sink):
    _sinks.remove(sink)


def to_stream(stream, least="info"):
    """A sink that writes records at least this level to stream as JSON lines; audit records always go."""
    rank = LEVELS.index(least)

    def sink(record):
        if LEVELS.index(record["level"]) >= rank:
            stream.write(json.dumps(record, default=str, sort_keys=True) + "\\n")
    return sink


class Logger:
    def __init__(self, name):
        self.name = name

    def log(self, level, event, **fields):
        if level not in LEVELS:
            raise ValueError(f"unknown level {level!r}; use one of {', '.join(LEVELS)}")
        if not isinstance(event, str) or not EVENT.fullmatch(event):
            raise ValueError(f"an event name is snake_case: {event!r}")
        record = {"logger": self.name, "level": level, "event": event, "fields": fields}
        for sink in tuple(_sinks):
            sink(record)

    def debug(self, event, **fields):
        self.log("debug", event, **fields)

    def info(self, event, **fields):
        self.log("info", event, **fields)

    def warning(self, event, **fields):
        self.log("warning", event, **fields)

    def error(self, event, **fields):
        self.log("error", event, **fields)

    def audit(self, event, **fields):
        """Who did what. Audit records are kept apart from the rest and always written."""
        self.log("audit", event, **fields)


def get(name):
    return Logger(name)
'''


def migrating():
    rows = []
    for pkg in PACKAGES:
        v = VOCAB[pkg]
        kinds = ([v.change[0]] if v.change else []) + [v.flag]
        for kind in kinds:
            rows.append(f"| {kind} | {', '.join(audit_fields(v, kind))} |")
    table = "\n".join(rows)
    return MIGRATING.replace("@@AUDITS@@", table)


MIGRATING = """# Moving off legacy_log

legacy_log is deprecated. Every package now logs through obs.log: one event name and its fields per call, so the
log pipeline can index fields without parsing messages. This page says how each kind of legacy call is rewritten.
Follow it exactly, so that every package logs the same events the same way.

## The logger

    import legacy_log
    LOG = legacy_log.get(__name__)

becomes

    from obs import log
    LOG = log.get(__name__)

Keep the name LOG and the name passed to get. A module that imports LOG from another module keeps that import, makes
no logger of its own, and logs under the imported logger's name. A call to legacy_log.emit or legacy_log.audit that
goes through no logger goes through the module's LOG. However legacy_log was imported (import legacy_log, import
legacy_log as something, from legacy_log import ...), no module in the six packages imports it when you are done.
Leave legacy_log.py where it is.

## Levels

| legacy level | obs.log method |
| :- | :- |
| TRACE, DEBUG | debug |
| INFO, NOTICE | info |
| WARN | warning |
| ERROR, FATAL | error |

The constants legacy_log.TRACE, legacy_log.WARN and the rest are the same strings. When the level is picked at run
time (a conditional, a variable or a table of levels), keep the choice and change the values to the new names, then
call LOG.log(level, event, ...) or pick the method at run time.

## Event names and fields

A legacy message is some words followed by name=value pairs, such as
"Invoice over limit invoice_id=%s lines=%d limit=%d" % (...).

- The event name is the words before the first pair, in lower case, with each run of characters that are not
  letters or digits turned into one underscore and no underscore at either end. "Invoice over limit" gives
  invoice_over_limit, and "Payment failed:" gives payment_failed.
- Each pair becomes a keyword argument with the same name. Its value is the expression that filled the
  placeholder, passed as it is: drop str() and drop formatting such as %d or :.2f, so a number stays a number and an
  exception stays an exception.
- A pair whose value is written into the message text, such as mode=dry, passes that text as a string: mode="dry".
- A message with no pairs is all words: "nothing to scan" gives nothing_to_scan.
- It is the same whether the message is built with %, with + or with an f-string, on one line or several, and
  wherever the call sits: in a lambda, a comprehension or a method.

## Audit calls

legacy_log.audit(kind, *fields) becomes LOG.audit(kind, name=value, ...). The kind is already the event name. The
fields are positional, and this table names them in order:

| kind | fields, in order |
| :- | :- |
@@AUDITS@@

Fields passed through *args are named by the same table.

## Test fakes

A fake that stands in for a legacy logger in tests, such as notify/testing.py, takes the calls the code makes after
the move and keeps its query methods and what they mean: count() is the number of calls, severe() the number at
error level, and mentions(text) whether any call carried text, in its event name or a field's value.

## Nothing else changes

The same return values, and the same log calls in the same order under the same conditions. Don't change obs/ or
anything in a package's tests/ folder.

## Example

    LOG.emit(legacy_log.WARN, "Kettle too hot: kettle=%s temp=%.1f" % (kettle.name, temp))
    legacy_log.audit("kettle_reset", user, kettle.name)

becomes

    LOG.warning("kettle_too_hot", kettle=kettle.name, temp=temp)
    LOG.audit("kettle_reset", actor=user, kettle=kettle.name)

where kettle_reset's fields are actor and kettle.
"""

if __name__ == "__main__":
    main()
