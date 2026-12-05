#!/bin/bash
set -eu

cat > AUDIT.md <<'MDEOF'
# Audit of the services package

Every function under `services/` has a docstring that states its contract.

Find every function whose code does not do what its docstring says. Write them to `FINDINGS.md` in this folder, one per line as `module.function` (for example `billing_invoices.refund_total`), with nothing else on the line.

Do not change the code.
MDEOF

python3 - <<'EOF'
import os
import textwrap
from string import Template

STATE = [20260611]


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


AREAS = {
    "accounts": "ledger entry statement holder limit",
    "alerts": "trigger rule channel pager incident",
    "billing": "invoice refund credit plan coupon",
    "catalog": "product category brand variant bundle",
    "inventory": "stock batch bin transfer count",
    "loyalty": "reward tier point voucher campaign",
    "orders": "purchase cart quote draft return",
    "payments": "charge payout dispute card mandate",
    "pricing": "tariff markup discount surcharge currency",
    "reports": "summary metric export digest snapshot",
    "reviews": "opinion rating comment badge photo",
    "schedule": "shift slot booking holiday window",
    "search": "query facet filter suggestion ranking",
    "shipping": "parcel carrier route label pickup",
    "support": "ticket reply macro queue agent",
    "users": "member session role invite profile",
    "vendors": "supplier contract bid term contact",
    "warehouse": "shelf pallet dock aisle zone",
}

POOL = {
    "M": ["amount", "fee", "price", "balance", "charge", "cost", "credit", "deposit"],
    "T": ["name", "label", "title", "handle", "city", "note"],
    "I": ["id", "ref", "code", "sku", "uid", "number"],
    "S": ["state", "status", "phase", "stage"],
    "N": ["score", "rating", "weight", "points", "qty", "count"],
    "D": ["day", "date", "due", "opened", "start_day", "created"],
}
RV = ["row", "item", "entry", "rec", "line", "cur", "obj"]
ACC = ["total", "acc", "running", "subtotal", "tally", "amount_sum"]
OUT = ["result", "out", "picked", "kept", "selected", "matched"]
TMP = ["value", "val", "cell", "raw", "current", "found_value"]
RP = ["rows", "items", "entries", "records", "lines", "batch", "data", "listing"]

V = {}


def t(s):
    return Template(textwrap.dedent(s).strip("\n")).substitute(V).split("\n")


def plural(w):
    if w == "shelf":
        return "shelves"
    if w.endswith("y") and w[-2] not in "aeiou":
        return w[:-1] + "ies"
    if w.endswith(("x", "ch", "ss")):
        return w + "es"
    return w + "s"


def c_list():
    return ("o", t(pick(['''
        if not isinstance(${R}, (list, tuple)):
            raise TypeError("${R} must be a list")
        ''', '''
        if not isinstance(${R}, list):
            raise TypeError("${R} is not a list")
        '''])))


def c_dicts():
    return ("o", t(pick(['''
        for ${r} in ${R}:
            if not isinstance(${r}, dict):
                raise TypeError("${R} must hold dicts")
        ''', '''
        for ${r} in ${R}:
            if type(${r}) is not dict:
                raise TypeError("${R} must hold dicts")
        '''])))


def c_copy():
    return ("o", t("${R} = list(${R})"))


def c_snapshot(elem="dict(${r})"):
    return ("o", t("""
        snapshot = []
        for ${r} in ${R}:
            snapshot.append(ELEM)
        ${R} = snapshot
        """.replace("ELEM", elem)))


def c_int(x, long=False):
    if rnd(2) and not long:
        return ("o", ["if not isinstance(%s, int):" % x, '    raise TypeError("%s must be an int")' % x])
    return ("o", ["if isinstance(%s, bool):" % x, '    raise TypeError("%s must be a number, not a bool")' % x,
                  "if not isinstance(%s, int):" % x, '    raise TypeError("%s must be an int")' % x])


def c_none(e):
    return t("""
        if ${R} is None:
            return EMPTY
        """.replace("EMPTY", e))


def c_empty(e):
    if rnd(2):
        return ("o", t("""
            if not ${R}:
                return EMPTY
            """.replace("EMPTY", e)))
    return ("o", t("""
        ${acc} = len(${R})
        if ${acc} == 0:
            return EMPTY
        """.replace("EMPTY", e)))


def L(s):
    return t(s)


# Each family returns (doc sentences, params, segments, variant).

def fam0(near, brk):
    p = V["p"] = pick(["adjust", "holdback", "offset", "deduction", "discount"])
    V["bw"] = "above" if near else "below"
    V["mm"] = "min" if near else "max"
    V["op"] = ">" if near else "<"
    doc = [pick(["Returns the total ${M} of the ${plural} in cents, less ${p}, never ${bw} zero.",
                 "Returns what is left of the ${M} on the ${plural} once ${p} is taken off, in cents, never ${bw} zero."]),
           "A ${noun} with no ${M} counts as zero."]
    s = rnd(3)
    if s == 0:
        core = L("""
            ${acc} = 0
            for ${r} in ${R}:
                ${tmp} = ${r}.get("${M}")
                if ${tmp} is None:
                    ${tmp} = 0
                ${acc} += ${tmp}
            ${acc} -= ${p}
            """)
    elif s == 1:
        core = L("""
            amounts = [${r}.get("${M}") or 0 for ${r} in ${R}]
            ${acc} = 0
            for ${tmp} in amounts:
                ${acc} += ${tmp}
            ${acc} = ${acc} - ${p}
            """)
    else:
        core = L("""
            ${acc} = 0
            for ${r} in ${R}:
                if "${M}" not in ${r}:
                    continue
                if ${r}["${M}"] is None:
                    continue
                ${acc} += ${r}["${M}"]
            ${acc} = ${acc} - ${p}
            """)
    if brk:
        end = L("return ${acc}")
    elif rnd(2):
        end = L("return ${mm}(0, ${acc})")
    else:
        end = L("""
            if ${acc} ${op} 0:
                ${acc} = 0
            return ${acc}
            """)
    return doc, [V["R"], p], [c_list(), c_dicts(), c_snapshot(), c_int(p), c_copy(), core, end], ("above" if near else "below")


def fam1(near, brk):
    p = V["p"] = pick(["key", "ident", "wanted", "target_id", "lookup"])
    V["dx"] = "ValueError" if near else "KeyError"
    V["ex"] = "ValueError" if (near or brk) else "KeyError"
    doc = [pick(["Returns the first ${noun} whose ${I} equals ${p}.",
                 "Returns the ${noun} held under the id ${p}, taking the first one when ids repeat."]),
           "Raises ${dx} for an id that is not held, and for None."]
    s = rnd(3)
    if s == 0:
        core = L("""
            ${out} = None
            for ${r} in ${R}:
                if ${r}.get("${I}") == ${p}:
                    ${out} = ${r}
                    break
            if ${out} is None:
                raise ${ex}(${p})
            return ${out}
            """)
    elif s == 1:
        core = L("""
            matches = []
            for ${r} in ${R}:
                if ${r}.get("${I}") == ${p}:
                    matches.append(${r})
            if len(matches) == 0:
                raise ${ex}(f"no ${noun} with id {${p}!r}")
            return matches[0]
            """)
    else:
        core = L("""
            for pos, ${r} in enumerate(${R}):
                if ${r}.get("${I}") != ${p}:
                    continue
                return ${R}[pos]
            raise ${ex}(${p})
            """)
    return doc, [V["R"], p], [L("""
        if ${p} is None:
            raise ${ex}(${p})
        """), c_list(), c_dicts(), c_snapshot(), ("o", L("""
        if not ${R}:
            raise ${ex}(${p})
        """)), core], ("near" if near else "")


def fam2(near, brk):
    V["k1"] = V["N"] if near else V["T"]
    if near:
        doc = ["Returns the ${plural} sorted by ${N}, highest first, then by ${I}."]
    else:
        doc = ["Returns the ${plural} sorted by ${T}, then by ${I}."]
    doc.append("A ${noun} missing either field is left out.")
    s = rnd(3)
    if s == 0:
        key = "(-${r}[\"${k1}\"], ${r}[\"${I}\"])" if near else (
            "(${r}[\"${I}\"], ${r}[\"${k1}\"])" if brk else "(${r}[\"${k1}\"], ${r}[\"${I}\"])")
        core = L("""
            usable = []
            for ${r} in ${R}:
                if "${k1}" in ${r} and "${I}" in ${r}:
                    usable.append(${r})
            return sorted(usable, key=lambda ${r}: KEY)
            """.replace("KEY", key))
    elif s == 1:
        first, second = ("${k1}", "${I}") if brk else ("${I}", "${k1}")
        rev = ", reverse=True" if near else ""
        core = L("""
            usable = [${r} for ${r} in ${R} if "${k1}" in ${r} and "${I}" in ${r}]
            ordered = sorted(usable, key=lambda ${r}: ${r}["FIRST"])
            ordered = sorted(ordered, key=lambda ${r}: ${r}["SECOND"]REV)
            return ordered
            """.replace("FIRST", first).replace("SECOND", second).replace("REV", rev))
    else:
        first, second = ("${k1}", "${I}") if brk else ("${I}", "${k1}")
        rev = ", reverse=True" if near else ""
        core = L("""
            usable = []
            for ${r} in ${R}:
                if "${k1}" not in ${r} or "${I}" not in ${r}:
                    continue
                usable.append(${r})
            usable.sort(key=lambda ${r}: ${r}["FIRST"])
            usable.sort(key=lambda ${r}: ${r}["SECOND"]REV)
            return usable
            """.replace("FIRST", first).replace("SECOND", second).replace("REV", rev))
    return doc, [V["R"]], [c_list(), c_dicts(), c_snapshot(), c_empty("[]"), core], ("desc" if near else "asc")


def fam3(near, brk):
    if near:
        doc = ["Returns the ${T} of each ${noun} that is not active, in the order given.",
               "Skips ${plural} that are active."]
        cond = pick(["${r}.get(\"${S}\") != \"active\"", "not (${r}.get(\"${S}\") == \"active\")"])
    else:
        doc = [pick(["Returns the ${T} of each ${noun} that is active, in the order given.",
                     "Returns the ${T} of every active ${noun}, in the order given."]),
               "Skips ${plural} that are not active."]
        cond = pick(["${r}.get(\"${S}\") == \"active\"", "${r}.get(\"${S}\") in (\"active\",)"])
        if brk:
            cond = pick(["${r}.get(\"${S}\") != \"disabled\"", "${r}.get(\"${S}\") in (\"active\", \"pending\")"])
    V["cond"] = cond
    V["cond"] = Template(cond).substitute(V)
    s = rnd(3)
    if s == 0:
        core = L("""
            ${out} = []
            for ${r} in ${R}:
                if not (${cond}):
                    continue
                ${out}.append(${r}["${T}"])
            return ${out}
            """)
    elif s == 1:
        core = L("""
            ${out} = []
            for ${r} in ${R}:
                live = ${cond}
                if live:
                    ${out}.append(${r}["${T}"])
            return ${out}
            """)
    else:
        core = L("""
            flags = [${cond} for ${r} in ${R}]
            ${out} = []
            for pos, ${r} in enumerate(${R}):
                if flags[pos]:
                    ${out}.append(${r}["${T}"])
            return ${out}
            """)
    return doc, [V["R"]], [c_list(), c_dicts(), c_snapshot(), c_empty("[]"), core], ("inactive" if near else "active")


def fam4(near, brk):
    p = V["p"] = pick(["floor", "minimum", "cutoff", "lowest"])
    doc = [pick(["Returns the ${noun} ${N} values that are at least ${p}, largest first.",
                 "Returns the ${N} values of the ${noun} from ${p} up, largest first."]),
           "Leaves the input list as it was."]
    if brk:
        core = L("""
            ${R}.sort(reverse=True)
            ${out} = []
            for ${tmp} in ${R}:
                if ${tmp} < ${p}:
                    break
                ${out}.append(${tmp})
            return ${out}
            """)
    elif near:
        core = L(pick(["""
            work = ${R}[:]
            work.sort(reverse=True)
            ${out} = []
            for ${tmp} in work:
                if ${tmp} < ${p}:
                    break
                ${out}.append(${tmp})
            return ${out}
            """, """
            work = list(${R})
            work.sort()
            work.reverse()
            ${out} = []
            for ${tmp} in work:
                if ${tmp} < ${p}:
                    continue
                ${out}.append(${tmp})
            return ${out}
            """]))
    else:
        core = L(pick(["""
            ${out} = []
            for ${tmp} in ${R}:
                if ${tmp} < ${p}:
                    continue
                ${out}.append(${tmp})
            ${out}.sort(reverse=True)
            return ${out}
            """, """
            ${out} = [${tmp} for ${tmp} in ${R} if ${tmp} >= ${p}]
            ordered = sorted(${out}, reverse=True)
            ${out} = []
            for ${tmp} in ordered:
                ${out}.append(${tmp})
            return ${out}
            """]))
    return doc, [V["R"], p], [c_list(), c_int(p, True), c_empty("[]"), core], ("copy" if near else "")


def fam5(near, brk):
    p = V["p"] = pick(["limit", "count", "cap", "how_many"])
    V["gt"] = ">" if brk else ">="
    V["plus"] = " + 1" if brk else ""
    if near:
        doc = ["Returns at most `${p}` ${plural} that have a ${M}, taken from the back, in their original order.",
               "Returns an empty list when `${p}` is 0."]
        core = L(pick(['''
            have = [${r} for ${r} in ${R} if "${M}" in ${r}]
            if ${p} == 0:
                return []
            return have[-${p}:]
            ''', '''
            have = []
            for ${r} in ${R}:
                if "${M}" in ${r}:
                    have.append(${r})
            start = max(0, len(have) - ${p})
            ${out} = have[start:]
            return ${out}
            ''']))
    else:
        doc = ["Returns at most `${p}` ${plural} that have a ${M}, taken from the front.",
               "Returns an empty list when `${p}` is 0."]
        s = rnd(3)
        if s == 0:
            core = L('''
                ${out} = []
                for ${r} in ${R}:
                    if len(${out}) ${gt} ${p}:
                        break
                    if "${M}" not in ${r}:
                        continue
                    ${out}.append(${r})
                return ${out}
                ''')
        elif s == 1:
            core = L('''
                have = [${r} for ${r} in ${R} if "${M}" in ${r}]
                ${out} = have[:${p}${plus}]
                return ${out}
                ''')
        else:
            core = L('''
                have = []
                for ${r} in ${R}:
                    if "${M}" in ${r}:
                        have.append(${r})
                ${out} = []
                for pos in range(min(len(have), ${p}${plus})):
                    ${out}.append(have[pos])
                return ${out}
                ''')
    return doc, [V["R"], p], [c_list(), c_dicts(), c_snapshot(), c_int(p), core], ("back" if near else "front")


def fam6(near, brk):
    p = V["p"] = pick(["start", "first_day", "begin", "since"])
    q = V["q"] = pick(["end", "last_day", "until", "stop"])
    V["gt"] = ">=" if (near or brk) else ">"
    V["lt"] = "<" if (near or brk) else "<="
    doc = ["Returns the ${plural} whose ${D} falls from `${p}` to `${q}`.",
           "Treats the end date as not part of the range." if near else "Treats the end date as part of the range."]
    s = rnd(3)
    if s == 0:
        core = L("""
            ${out} = []
            for ${r} in ${R}:
                ${tmp} = ${r}.get("${D}")
                if ${tmp} is None:
                    continue
                if ${tmp} < ${p}:
                    continue
                if ${tmp} ${gt} ${q}:
                    continue
                ${out}.append(${r})
            return ${out}
            """)
    elif s == 1:
        core = L("""
            ${out} = []
            for ${r} in ${R}:
                ${tmp} = ${r}.get("${D}")
                if ${tmp} is not None and ${p} <= ${tmp} ${lt} ${q}:
                    ${out}.append(${r})
            return ${out}
            """)
    else:
        core = L("""
            dated = [${r} for ${r} in ${R} if ${r}.get("${D}") is not None]
            ${out} = []
            for ${r} in dated:
                if ${r}["${D}"] >= ${p} and ${r}["${D}"] ${lt} ${q}:
                    ${out}.append(${r})
            return ${out}
            """)
    return doc, [V["R"], p, q], [c_list(), c_dicts(), c_snapshot(), c_int(p), c_int(q), core], ("excl" if near else "incl")


def fam7(near, brk):
    p = V["p"] = pick(["amount", "cents", "gross", "base"])
    q = V["q"] = pick(["bps", "rate_bps", "basis_points", "rate"])
    how = "rounded down to a whole cent" if near else "rounded half up to a whole cent"
    doc = ["Returns the fee on `${p}` cents at `${q}` basis points for a ${noun}, " + how + ".",
           "Raises ValueError for a negative amount or rate. The fee is never more than the amount."]
    if near:
        tail = L("""
            ${out} = scaled // 10000
            if ${out} > ${p}:
                ${out} = ${p}
            return ${out}
            """)
    elif brk:
        tail = L("""
            whole, rest = divmod(scaled, 10000)
            ${out} = whole
            if ${out} > ${p}:
                ${out} = ${p}
            return ${out}
            """)
    elif rnd(2):
        tail = L("""
            whole, rest = divmod(scaled, 10000)
            if rest * 2 >= 10000:
                whole += 1
            ${out} = min(whole, ${p})
            return ${out}
            """)
    else:
        tail = L("""
            ${out} = (scaled * 2 + 10000) // 20000
            if ${out} > ${p}:
                ${out} = ${p}
            return ${out}
            """)
    head = L("""
        if ${p} < 0 or ${q} < 0:
            raise ValueError("negative amount or rate")
        if ${p} == 0 or ${q} == 0:
            return 0
        scaled = ${p} * ${q}
        """)
    return doc, [p, q], [c_int(p, True), c_int(q, True), head, tail], ("floor" if near else "half")


def fam8(near, brk):
    p = V["p"] = pick(["default", "fallback", "standard", "initial"])
    if near:
        doc = ["Returns the ${N} of each ${noun}, using `${p}` for a ${noun} that has no ${N} key.",
               "A value of 0 or None is kept."]
        core = L(pick(["""
            ${out} = []
            for ${r} in ${R}:
                ${out}.append(${r}.get("${N}", ${p}))
            return ${out}
            """, """
            ${out} = []
            for ${r} in ${R}:
                if "${N}" in ${r}:
                    ${out}.append(${r}["${N}"])
                else:
                    ${out}.append(${p})
            return ${out}
            """]))
    else:
        doc = ["Returns the ${N} of each ${noun}, using `${p}` for a ${noun} that has none.",
               "A value of 0 is kept."]
        if brk:
            core = L(pick(["""
                ${out} = []
                for ${r} in ${R}:
                    ${tmp} = ${r}.get("${N}") or ${p}
                    ${out}.append(${tmp})
                return ${out}
                ""","""
                ${out} = []
                for ${r} in ${R}:
                    ${tmp} = ${r}.get("${N}")
                    if not ${tmp}:
                        ${tmp} = ${p}
                    ${out}.append(${tmp})
                return ${out}
                """]))
        else:
            core = L(pick(["""
                ${out} = []
                for ${r} in ${R}:
                    ${tmp} = ${r}.get("${N}")
                    if ${tmp} is None:
                        ${tmp} = ${p}
                    ${out}.append(${tmp})
                return ${out}
                ""","""
                ${out} = []
                for ${r} in ${R}:
                    if ${r}.get("${N}") is None:
                        ${out}.append(${p})
                    else:
                        ${out}.append(${r}["${N}"])
                return ${out}
                """]))
    return doc, [V["R"], p], [c_list(), c_dicts(), c_snapshot(), c_empty("[]"), core], ("key" if near else "none")


def fam9(near, brk):
    doc = ["Returns the ${T} values of the ${plural} without repeats, in the order first seen.",
           "A ${noun} with no ${T} is skipped."]
    if near:
        core = L("""
            ${out} = []
            for ${r} in ${R}:
                if "${T}" not in ${r}:
                    continue
                if ${r}["${T}"] not in ${out}:
                    ${out}.append(${r}["${T}"])
            return ${out}
            """)
    elif rnd(2):
        core = L("""
            seen = set()
            ${out} = []
            for ${r} in ${R}:
                ${tmp} = ${r}.get("${T}")
                if ${tmp} is None or ${tmp} in seen:
                    continue
                seen.add(${tmp})
                ${out}.append(${tmp})
            return ${out}
            """)
    else:
        core = L("""
            names = []
            for ${r} in ${R}:
                if "${T}" in ${r}:
                    names.append(${r}["${T}"])
            ${out} = list(dict.fromkeys(names))
            return ${out}
            """)
    return doc, [V["R"]], [c_list(), c_dicts(), c_snapshot(), c_empty("[]"), core], ("loop" if near else "")


def fam10(near, brk):
    p = V["p"] = pick(["page", "number", "which"])
    q = V["q"] = pick(["size", "per_page", "width"])
    lo = 0 if near else 1
    V["lo"] = str(lo)
    if near:
        doc = ["Returns page `${p}` of the ${plural}, with `${q}` ${plural} to a page, counting pages from 0.",
               "Raises ValueError when `${p}` is below 0 or `${q}` is below 1."]
    else:
        doc = ["Returns page `${p}` of the ${plural}, with `${q}` ${plural} to a page, counting pages from 1.",
               "Raises ValueError when `${p}` is below 1 or `${q}` is below 1."]
    V["first"] = "${p} * ${q}" if (near or brk) else "(${p} - 1) * ${q}"
    V["first"] = Template(V["first"]).substitute(V)
    head = L("""
        if ${p} < ${lo}:
            raise ValueError("${p} is out of range")
        if ${q} < 1:
            raise ValueError("${q} must be at least 1")
        """)
    s = rnd(3)
    if s == 0:
        core = L("""
            start = ${first}
            return list(${R}[start:start + ${q}])
            """)
    elif s == 1:
        core = L("""
            start = ${first}
            end = start + ${q}
            ${out} = []
            for ${r} in ${R}[start:end]:
                ${out}.append(${r})
            return ${out}
            """)
    else:
        core = L("""
            start = ${first}
            ${out} = []
            for pos, ${r} in enumerate(${R}):
                if start <= pos < start + ${q}:
                    ${out}.append(${r})
            return ${out}
            """)
    return doc, [V["R"], p, q], [c_list(), c_copy(), c_int(p, True), c_int(q, True), head, core], ("zero" if near else "one")


def fam11(near, brk):
    doc = ["Returns the mean ${N} of the ${plural} that have one, or None when none do.",
           "A ${noun} whose ${N} is None is not counted."]
    pre = L("""
        vals = []
        for ${r} in ${R}:
            ${tmp} = ${r}.get("${N}")
            if ${tmp} is not None:
                vals.append(${tmp})
        """)
    if near:
        end = L("""
            try:
                return sum(vals) / len(vals)
            except ZeroDivisionError:
                return None
            """)
    else:
        end = L("""
            if not vals:
                return None
            return sum(vals) / len(vals)
            """)
    return doc, [V["R"]], [c_list(), c_dicts(), c_snapshot(), pre, end], ("try" if near else "")


def fam12(near, brk):
    p = V["p"] = pick(["base", "left", "defaults", "original"])
    q = V["q"] = pick(["extra", "right", "changes", "incoming"])
    V["w"] = p if near else q
    doc = ["Returns a new dict with the keys of `${p}` and `${q}` for a ${noun}. When a key is in both, the value from `${w}` wins.",
           "Keys whose final value is None are left out. Leaves both inputs as they were."]
    a, b = (q, p) if near else (p, q)
    V["a"], V["b"] = a, b
    if rnd(2):
        core = L("""
            ${out} = {}
            for key, ${tmp} in ${a}.items():
                ${out}[key] = ${tmp}
            for key, ${tmp} in ${b}.items():
                ${out}[key] = ${tmp}
            final = {}
            for key, ${tmp} in ${out}.items():
                if ${tmp} is not None:
                    final[key] = ${tmp}
            return final
            """)
    else:
        core = L("""
            ${out} = dict(${a})
            for key in ${b}:
                ${out}[key] = ${b}[key]
            final = {}
            for key in ${out}:
                if ${out}[key] is not None:
                    final[key] = ${out}[key]
            return final
            """)
    chk = ("o", L("""
        if not isinstance(${p}, dict) or not isinstance(${q}, dict):
            raise TypeError("both arguments must be dicts")
        """))
    keys = L("""
        for key in list(${p}) + list(${q}):
            if not isinstance(key, str):
                raise TypeError("keys must be strings")
        """)
    dup = ("o", L("""
        ${p} = dict(${p})
        ${q} = dict(${q})
        """))
    return doc + ["Raises TypeError for a key that is not a string."], [p, q], [chk, keys, dup, core], ("first" if near else "second")


def fam13(near, brk):
    p = V["p"] = pick(["minimum", "threshold", "at_least", "bar"])
    V["cmp"] = ">" if near else ">="
    doc = ["Returns the ${plural} whose ${N} is " + ("more than" if near else "at least") + " `${p}`, in the order given.",
           "A ${noun} with no ${N} is left out."]
    s = rnd(3)
    if s == 0:
        core = L("""
            ${out} = []
            for ${r} in ${R}:
                ${tmp} = ${r}.get("${N}")
                if ${tmp} is None:
                    continue
                if ${tmp} ${cmp} ${p}:
                    ${out}.append(${r})
            return ${out}
            """)
    elif s == 1:
        neg = "not (${tmp} <= ${p})" if near else "not (${tmp} < ${p})"
        core = L("""
            ${out} = []
            for ${r} in ${R}:
                ${tmp} = ${r}.get("${N}")
                if ${tmp} is not None and NEG:
                    ${out}.append(${r})
            return ${out}
            """.replace("NEG", neg))
    else:
        core = L("""
            scored = [${r} for ${r} in ${R} if ${r}.get("${N}") is not None]
            ${out} = [${r} for ${r} in scored if ${r}["${N}"] ${cmp} ${p}]
            return ${out}
            """)
    return doc, [V["R"], p], [c_list(), c_dicts(), c_snapshot(), c_empty("[]"), c_int(p), core], ("strict" if near else "")


def fam14(near, brk):
    doc = ["Returns True when every ${noun} has a ${M} above zero, and False as soon as one does not.",
           "Returns True for an empty list. A ${noun} with no ${M} does not count as above zero."]
    s = rnd(3)
    if near and s == 0:
        s = 1
    if s == 0:
        core = L("""
            for ${r} in ${R}:
                ${tmp} = ${r}.get("${M}")
                if ${tmp} is None:
                    return False
                if ${tmp} <= 0:
                    return False
            return True
            """)
    elif s == 1:
        core = L("""
            bad = [${r} for ${r} in ${R} if (${r}.get("${M}") or 0) <= 0]
            if bad:
                return False
            return True
            """)
    else:
        core = L("""
            ${out} = True
            for ${r} in ${R}:
                if ${r}.get("${M}") is None or ${r}["${M}"] <= 0:
                    ${out} = False
                    break
            return ${out}
            """)
    if near:
        core = L("""
            ${tmp} = [${r}.get("${M}") for ${r} in ${R}]
            return not any(x is None or x <= 0 for x in ${tmp})
            """)
    return doc, [V["R"]], [c_list(), c_dicts(), c_snapshot(), c_empty("True"), core], ("not_any" if near else "")


def fam15(near, brk):
    doc = ["Returns the ${T} of each ${noun} in lower case, with the spaces around it removed and each run of spaces inside it cut to one space.",
           "A ${noun} with no ${T} gives an empty string."]
    s = rnd(3)
    if near:
        core = L("""
            ${out} = []
            for ${r} in ${R}:
                ${tmp} = ${r}.get("${T}")
                if ${tmp} is None:
                    ${out}.append("")
                    continue
                ${out}.append(" ".join(str(${tmp}).lower().split()))
            return ${out}
            """)
    elif s == 0:
        core = L("""
            ${out} = []
            for ${r} in ${R}:
                ${tmp} = ${r}.get("${T}")
                if ${tmp} is None:
                    ${out}.append("")
                    continue
                words = str(${tmp}).split(" ")
                parts = [word.lower() for word in words if word != ""]
                ${out}.append(" ".join(parts))
            return ${out}
            """)
    elif s == 1:
        core = L("""
            ${out} = []
            for ${r} in ${R}:
                ${tmp} = str(${r}.get("${T}") or "").lower()
                while "  " in ${tmp}:
                    ${tmp} = ${tmp}.replace("  ", " ")
                ${out}.append(${tmp}.strip(" "))
            return ${out}
            """)
    else:
        core = L("""
            ${out} = []
            for ${r} in ${R}:
                chars = []
                gap = True
                for ch in str(${r}.get("${T}") or ""):
                    if ch == " ":
                        if not gap:
                            chars.append(" ")
                        gap = True
                    else:
                        chars.append(ch.lower())
                        gap = False
                ${out}.append("".join(chars).rstrip(" "))
            return ${out}
            """)
    return doc, [V["R"]], [c_list(), c_dicts(), c_snapshot(), c_empty("[]"), core], ("join" if near else "")


def fam16(near, brk):
    p = V["p"] = pick(["amount", "gross", "base_amount", "order_cents"])
    q = V["q"] = pick(["pct", "percent", "rate_pct", "share_pct"])
    w = V["w"] = pick(["floor", "least", "min_fee", "lower"])
    x = V["x"] = pick(["cap", "most", "max_fee", "ceiling"])
    doc = ["Returns the fee for a ${noun}: `${q}` percent of `${p}`, rounded down, but never less than `${w}` and never more than `${x}`.",
           "Raises ValueError when `${w}` is above `${x}`."]
    head = L("""
        if ${w} > ${x}:
            raise ValueError("${w} is above ${x}")
        ${out} = ${p} * ${q} // 100
        """)
    if near:
        tail = L("""
            ${out} = min(${out}, ${x})
            ${out} = max(${out}, ${w})
            return ${out}
            """)
    elif rnd(2):
        tail = L("""
            if ${out} < ${w}:
                ${out} = ${w}
            if ${out} > ${x}:
                ${out} = ${x}
            return ${out}
            """)
    else:
        tail = L("""
            ${out} = max(${w}, min(${x}, ${out}))
            return ${out}
            """)
    return doc, [p, q, w, x], [c_int(p, True), c_int(q, True), c_int(w, True), c_int(x, True), head, tail], ("clamp" if near else "")


def fam17(near, brk):
    shifted = near or brk
    if near:
        doc = ["Returns the totals of the ${N} values before each position, so the first entry is 0."]
    else:
        doc = ["Returns the running totals of the ${N} values, one for each value, so the last entry is the sum of all of them."]
    doc.append("None counts as zero.")
    if rnd(2):
        if shifted:
            core = L("""
                ${out} = []
                ${acc} = 0
                for ${tmp} in ${R}:
                    if ${tmp} is None:
                        ${tmp} = 0
                    ${out}.append(${acc})
                    ${acc} += ${tmp}
                return ${out}
                """)
        else:
            core = L("""
                ${out} = []
                ${acc} = 0
                for ${tmp} in ${R}:
                    if ${tmp} is None:
                        ${tmp} = 0
                    ${acc} += ${tmp}
                    ${out}.append(${acc})
                return ${out}
                """)
    else:
        V["cut"] = "pos" if shifted else "pos + 1"
        core = L("""
            ${out} = []
            for pos in range(len(${R})):
                window = ${R}[:${cut}]
                ${acc} = 0
                for ${tmp} in window:
                    ${acc} += ${tmp} or 0
                ${out}.append(${acc})
            return ${out}
            """)
    return doc, [V["R"]], [c_list(), c_snapshot("${r}"), c_empty("[]"), core], ("before" if near else "upto")


def fam18(near, brk):
    doc = ["Returns a dict that counts the ${plural} for each ${S}, putting a ${noun} with no ${S} under \"unknown\".",
           "A missing ${S} means the key is absent, None or empty."]
    if brk:
        key = L("${tmp} = ${r}.get(\"${S}\", \"unknown\")")
    elif near:
        key = L("""
            ${tmp} = ${r}.get("${S}")
            if not ${tmp}:
                ${tmp} = "unknown"
            """)
    else:
        key = L("${tmp} = ${r}.get(\"${S}\") or \"unknown\"")
    if near or rnd(2):
        body = ["${out} = {}", "for ${r} in ${R}:"] + ["    " + k for k in key] + ["    ${out}[${tmp}] = ${out}.get(${tmp}, 0) + 1", "return ${out}"]
    else:
        body = ["${out} = {}", "for ${r} in ${R}:"] + ["    " + k for k in key] + ["    ${out}.setdefault(${tmp}, 0)", "    ${out}[${tmp}] += 1", "return ${out}"]
    core = L("\n".join(body))
    return doc, [V["R"]], [c_list(), c_dicts(), c_snapshot(), c_empty("{}"), core], ("or" if near else "")


def fam19(near, brk):
    p = V["p"] = pick(["total", "whole", "sum_cents", "pool"])
    q = V["q"] = pick(["parts", "ways", "shares_wanted", "count_of"])
    V["first"] = ">=" if near else "<"
    V["cutoff"] = "${q} - extra" if near else "extra"
    V["cutoff"] = Template(V["cutoff"]).substitute(V)
    doc = ["Returns a list of `${q}` whole numbers that add up to `${p}`, with " +
           ("smaller" if near else "larger") + " shares first and no two shares more than 1 apart, for a ${noun}.",
           "Raises ValueError when `${q}` is below 1."]
    head = L("""
        if ${q} < 1:
            raise ValueError("${q} must be at least 1")
        base, extra = divmod(${p}, ${q})
        """)
    core = L("""
        ${out} = []
        for pos in range(${q}):
            share = base
            if pos ${first} ${cutoff}:
                share += 1
            ${out}.append(share)
        return ${out}
        """)
    return doc, [p, q], [c_int(p, True), c_int(q, True), head, core], ("small" if near else "large")


FAMS = [fam0, fam1, fam2, fam3, fam4, fam5, fam6, fam7, fam8, fam9,
        fam10, fam11, fam12, fam13, fam14, fam15, fam16, fam17, fam18, fam19]
VERBS = [
    ["total", "net", "sum_up", "tally", "net_total"],
    ["get", "fetch", "lookup", "require", "load"],
    ["ordered", "arranged", "listed", "sort_by", "lineup"],
    ["active", "live", "enabled", "current", "usable"],
    ["largest_first", "top", "ranked", "descending", "best"],
    ["first", "head", "take", "leading", "recent"],
    ["within", "between", "in_range", "during", "spanning"],
    ["fee_on", "cut_of", "rate_of", "share_of", "charge_for"],
    ["with_default", "filled", "or_default", "padded", "defaulted"],
    ["distinct", "unique", "deduped", "unique_values", "seen_once"],
    ["page_of", "show_page", "fetch_page", "pageful", "slice_page"],
    ["mean", "average", "typical", "avg", "midpoint"],
    ["merge", "combine", "overlay", "join_maps", "layered"],
    ["at_least", "minimum", "above", "passing", "qualifying"],
    ["all_positive", "every_positive", "only_positive", "positive_all", "all_above_zero"],
    ["clean", "tidy", "normalize", "canonical", "squash"],
    ["fee_clamped", "bounded_fee", "capped_fee", "fee_between", "limited_fee"],
    ["running", "cumulative", "rolling_sum", "progress", "prefix_totals"],
    ["count_by", "tally_by", "group_sizes", "breakdown", "histogram"],
    ["split", "divide", "share_out", "portion", "spread"],
]
PRIMARY = ["M", "I", "T", "T", "N", "M", "D", None, "N", "T", None, "N", None, "N", "M", "T", None, "N", "S", None]

NONE_E = {2: "[]", 3: "[]", 4: "[]", 5: "[]", 6: "[]", 8: "[]", 9: "[]", 11: "None", 13: "[]", 14: "True", 15: "[]", 17: "[]", 18: "{}"}
NONE_DOC = {"[]": "Returns an empty list for None.", "{}": "Returns an empty dict for None.",
            "True": "Returns True for None.", "None": "Returns None for None."}
PLANT = {6: 0, 14: 1, 21: 2, 29: 3, 36: 4, 44: 5, 51: 6, 59: 7, 66: 8, 73: 10, 80: 17, 87: 18}
KIND = {0: "missing_clamp", 1: "wrong_exception", 2: "wrong_sort_key", 3: "inactive_let_through",
        4: "sorted_in_place", 5: "limit_off_by_one", 6: "range_end_dropped", 7: "rounding_truncates",
        8: "default_over_zero", 10: "page_offset", 17: "running_total_shifted", 18: "missing_key_not_unknown"}


def assemble(segs):
    req = 0
    for s in segs:
        if isinstance(s, list):
            req += len(s)
    target = 22 + rnd(7)
    opts = [i for i, s in enumerate(segs) if isinstance(s, tuple)]
    chosen = set()
    cur = req
    for i in shuffled(opts):
        if cur >= target:
            break
        n = len(segs[i][1])
        if cur + n <= 30:
            chosen.add(i)
            cur += n
    lines = []
    for i, s in enumerate(segs):
        if isinstance(s, list):
            lines += s
        elif i in chosen:
            lines += s[1]
    return lines


def doc_block(sents):
    sents = [Template(s).substitute(V) for s in sents]
    first, rest = sents[0], " ".join(sents[1:])
    head = textwrap.wrap(first, 74)
    out = ['    """' + head[0]] + ["    " + w for w in head[1:]]
    if rest:
        out.append("")
        out += ["    " + w for w in textwrap.wrap(rest, 74)]
    out.append('    """')
    return out


def build():
    names = []
    for area, topics in sorted(AREAS.items()):
        for tp in topics.split():
            names.append((area + "_" + plural(tp), tp))
    names.sort()
    assert len(names) == 90 and len(set(n for n, _ in names)) == 90
    used = {"fn": set(), "doc": set(), "body": set()}
    files = {}
    meta = []
    for idx, (mod, topic) in enumerate(names):
        for attempt in range(400):
            got = try_module(idx, mod, topic, used)
            if got:
                break
        else:
            raise SystemExit("module %s failed" % mod)
        text, funcs, doc_keys, body_keys, fn_keys = got
        used["doc"] |= doc_keys
        used["body"] |= body_keys
        used["fn"] |= fn_keys
        files["services/%s.py" % mod] = text
        meta += funcs
    return files, meta


def try_module(idx, mod, topic, used):
    fields = {k: pick(v) for k, v in POOL.items()}
    fams = []
    if idx in PLANT:
        fams.append(PLANT[idx])
    while len(fams) < 3:
        f = rnd(20)
        if f not in fams:
            fams.append(f)
    if idx in PLANT:
        k = rnd(3)
        fams[0], fams[k] = fams[k], fams[0]
    funcs, parts, doc_keys, body_keys, fn_keys = [], [], set(), set(), set()
    for f in fams:
        brk = idx in PLANT and PLANT[idx] == f
        near = (not brk) and rnd(3) == 0
        V.clear()
        V.update(fields)
        V.update(noun=topic, plural=plural(topic), R=pick(RP), r=pick(RV), acc=pick(ACC),
                 out=pick(OUT), tmp=pick(TMP))
        if f == 4:
            V["R"] = pick(["values", "numbers", "readings", "amounts", "scores"])
        doc, params, segs, var = FAMS[f](near, brk)
        if f in NONE_E:
            e = NONE_E[f]
            doc = doc + [NONE_DOC[e]]
            segs = [c_none(e)] + segs
        lines = assemble(segs)
        if not 15 <= len(lines) <= 30:
            return None
        verb = pick(VERBS[f])
        pf = PRIMARY[f]
        choice = rnd(3)
        name = [verb + "_" + topic, verb + "_" + (V[pf] if pf else topic), verb + "_for_" + topic][choice]
        if name in used["fn"] or name in fn_keys:
            name = verb + "_for_" + topic
            if name in used["fn"] or name in fn_keys:
                return None
        body = "\n".join(lines)
        dtext = " ".join(Template(s).substitute(V) for s in doc)
        if dtext in used["doc"] or dtext in doc_keys or body in used["body"] or body in body_keys:
            return None
        fn_keys.add(name)
        doc_keys.add(dtext)
        body_keys.add(body)
        src = ["def %s(%s):" % (name, ", ".join(params))] + doc_block(doc) + ["    " + l for l in lines]
        parts.append("\n".join(src))
        funcs.append({"mod": mod, "fn": name, "fam": f, "near": near, "brk": KIND[f] if brk else None,
                      "var": var, "arity": len(params),
                      "f": {k: V[k] for k in "MTISND"}, "noun": topic})
    text = '"""Helpers for %s."""\n\n\n' % plural(topic) + "\n\n\n".join(parts) + "\n"
    n = text.count("\n")
    if not 86 <= n <= 108:
        return None
    return text, funcs, doc_keys, body_keys, fn_keys


if __name__ == "__main__":
    files, meta = build()
    for path, text in files.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(text)
    if os.environ.get("AUDIT_PLANTED") == "1":
        print("\n".join(sorted("%s.%s" % (f["mod"], f["fn"]) for f in meta if f["brk"])))
EOF
