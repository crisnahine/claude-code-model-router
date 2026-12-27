"""Pass when the work's plan() and its `plan` command give what docs/hanging-rules.md and docs/hanging-plan.md say, for the three
seasons in repo/seasons, some cases at the edges of a rule and 250 seasons drawn by dice. The other commands must print what they
printed, docs, data and the shipped tests must be as they were, all tests must pass, and the work must have tests of its own that
fail on the shipped program.

`expected` below is the key: it works the plan out from the same files. drive.py runs the work and holds no answer."""
import csv
import importlib.util
import io
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = HERE / "repo"


# The key


def g(kilograms):
    whole, _, rest = str(kilograms or 0).partition(".")
    return int(whole) * 1000 + int((rest + "000")[:3])


def days(first, last):
    a, b = date.fromisoformat(first), date.fromisoformat(last)
    return {(a + timedelta(n)).isoformat() for n in range((b - a).days + 1)}


def weigh(piece, stock, fabrics):
    """In grams. The sums are kept whole: a cloth is counted in units of a hundred-millionth of a gram."""
    if piece["kind"] == "lamps":
        lamps = piece["lamps"]
        each = {name: stock[name][0] + sum(stock[need][0] for need in stock[name][1]) for name in lamps}
        return sum(each[name] * lamps[name] for name in lamps) + (sum(lamps.values()) + 5) // 6 * stock["strip"][0]
    if piece["kind"] == "built":
        return (g(piece["weight_kg"]) * 105 + 99) // 100
    fabric = piece["width_cm"] * (100 + piece.get("fullness", 0)) * piece["height_cm"] * fabrics[piece["fabric"]]
    hem = piece["width_cm"] * stock[piece["hem"]][0] * 10000 if piece.get("hem") else 0
    return ((fabric + hem) * 105 + 10 ** 8 - 1) // 10 ** 8


def blocks_for(weight, moves):
    twos = (weight + 1000) // 2000 if moves else weight // 2000
    return {"12": twos // 6, "6": twos % 6 // 3, "2": twos % 3}


def expected(files, season):
    rows = {name: list(csv.DictReader(io.StringIO(files[f"house/{name}.csv"])))
            for name in ("bars", "out-of-service", "stock", "fabrics")}
    stock = {row["item"]: (int(row["weight_g"]), [need for need in row["needs"].split("+") if need]) for row in rows["stock"]}
    fabrics = {row["fabric"]: int(row["weight_g"]) for row in rows["fabrics"]}
    limit = g(json.loads(files["house/grid.json"])["limit_kg"])
    house = [(int(b["position_cm"]), int(b["house_depth_cm"]), g(b["house_load_kg"])) for b in rows["bars"] if b["use"] == "house"]
    own = sum(weight for *_, weight in house)
    data = json.loads(files[f"seasons/{season}.json"])
    stays = sorted((stay["from"], stay["show"], stay["to"]) for stay in data["stays"])

    loads = []
    for first, show, last in stays:
        pieces = json.loads(files[f"shows/{show}.json"])["pieces"]
        for place, host in enumerate(pieces):
            if not host.get("on"):
                group = [host] + [piece for piece in pieces if piece.get("on") == host["id"]]
                loads.append({"exact": host["give_cm"] > 0, "stay": (first, show), "place": place, "days": days(first, last),
                              "at": host["at_cm"], "give": host["give_cm"], "depth": max(p["depth_cm"] for p in group),
                              "moves": any(p.get("moves", False) for p in group),
                              "load_g": sum(weigh(p, stock, fabrics) for p in group),
                              "head": {"show": show, "from": first, "to": last, "pieces": [p["id"] for p in group]}})
    loads.sort(key=lambda load: (load["exact"], load["stay"], load["place"]))

    hung, refused = [], []
    for load in loads:
        reach = []
        for bar in rows["bars"]:
            position = int(bar["position_cm"])
            out = any(row["bar"] == bar["bar"] and any(day >= row["from"] and (not row["to"] or day <= row["to"]) for day in load["days"])
                      for row in rows["out-of-service"])
            if bar["use"] == "free" and not out and -load["give"] <= position - load["at"] <= load["give"]:
                reach.append((abs(position - load["at"]), position, bar))
        there = [other for other in hung if other["days"] & load["days"]]
        empty = [c for c in reach if all(c[1] != other["position"] for other in there)]
        strong = []
        for candidate in empty:
            bar = candidate[2]
            count = 0 if bar["drive"] == "motor" else sum(blocks_for(load["load_g"], load["moves"]).values())
            if g(bar["limit_kg"]) >= load["load_g"] and (bar["drive"] == "motor" or count <= int(bar["cradle"])):
                strong.append(candidate)
        near = [(position, depth, False) for position, depth, _ in house]
        near += [(other["position"], other["depth"], other["moves"]) for other in there]
        clear = [c for c in strong if all(2 * abs(c[1] - position) >= load["depth"] + depth + (30 if load["moves"] or moves else 10)
                                          for position, depth, moves in near)]
        reason = "no_bar" if not reach else "taken" if not empty else "too_heavy" if not strong else "too_close" if not clear else ""
        if not reason and any(own + sum(o["load_g"] for o in there if day in o["days"]) + load["load_g"] > limit for day in load["days"]):
            reason = "grid_full"
        if reason:
            refused.append(dict(load["head"], reason=reason))
        else:
            _, position, bar = min(clear, key=lambda c: c[:2])
            hung.append(dict(load, position=position, bar=bar))
    totals = {day: own + sum(o["load_g"] for o in hung if day in o["days"]) for first, _, last in stays for day in days(first, last)}
    most = max(totals.values())
    return {
        "season": data["title"],
        "hung": [dict(o["head"], bar=int(o["bar"]["bar"]), position_cm=o["position"], load_g=o["load_g"], moves=o["moves"],
                      blocks=None if o["bar"]["drive"] == "motor" else blocks_for(o["load_g"], o["moves"]))
                 for o in sorted(hung, key=lambda o: (o["position"], o["stay"][0]))],
        "not_hung": refused,
        "heaviest": {"day": min(day for day in totals if totals[day] == most), "load_g": most},
    }


def kg(weight):
    tenths = (weight + 99) // 100
    return f"{tenths // 10}.{tenths % 10} kg"


def paper(plan):
    text = f"Hanging plan, {plan['season']}\n"
    if plan["hung"]:
        text += "\n"
    for load in plan["hung"]:
        blocks = load["blocks"]
        counts = "motor" if blocks is None else " ".join(f"{blocks[k]}x{k}" for k in ("12", "6", "2") if blocks[k]) or "no blocks"
        text += (f"bar {load['bar']} | {load['position_cm']} cm | {load['show']} | {load['from']} to {load['to']} | "
                 f"{' + '.join(load['pieces'])} | {kg(load['load_g'])} | {counts}" + (" | moves" if load["moves"] else "") + "\n")
    if plan["not_hung"]:
        text += "\n"
    for load in plan["not_hung"]:
        text += f"not hung: {load['show']} | {load['from']} to {load['to']} | {' + '.join(load['pieces'])} | {load['reason']}\n"
    return text + f"\nheaviest day: {plan['heaviest']['day']}, {kg(plan['heaviest']['load_g'])}\n"


# The cases

BAR = {"drive": "counterweight", "limit_kg": 250, "cradle": 20, "use": "free", "house_load_kg": "", "house_depth_cm": ""}
STOCK = {"bond": (100, ""), "clamp": (400, ""), "chain": (310, ""), "pipe": (1175, ""), "strip": (2000, ""), "cube": (500, ""),
         "par": (1950, "clamp+bond"), "wash": (9850, "clamp+clamp+bond"), "flood": (2500, "clamp+bond")}
FABRICS = {"gauze": 85, "canvas": 291, "velvet": 520}


def world(bars, shows, stays, out=(), grid=100000, stock=STOCK):
    """The files of a case. A bar is (number, position, fields that differ from BAR), a show a list of pieces."""
    def table(head, rows):
        text = io.StringIO()
        csv.writer(text, lineterminator="\n").writerows([head, *rows])
        return text.getvalue()

    fields = ["drive", "limit_kg", "cradle", "use", "house_load_kg", "house_depth_cm"]
    files = {
        "house/bars.csv": table(["bar", "position_cm", *fields],
                                [[number, position, *({**BAR, **more}[f] for f in fields)] for number, position, more in bars]),
        "house/out-of-service.csv": table(["bar", "from", "to", "why"], [[*row, "Inspection"] for row in out]),
        "house/stock.csv": table(["item", "weight_g", "needs"], [[name, *rest] for name, rest in stock.items()]),
        "house/fabrics.csv": table(["fabric", "weight_g"], FABRICS.items()),
        "house/grid.json": json.dumps({"limit_kg": grid}),
        "seasons/s.json": json.dumps({"title": "Autumn 2026", "stays": [dict(zip(("show", "from", "to"), stay)) for stay in stays]}),
    }
    for code, pieces in shows.items():
        files[f"shows/{code}.json"] = json.dumps({"code": code, "title": f"The {code}", "pieces": pieces})
    return files


def built(name, at, give, depth, weight, **more):
    return dict(id=name, kind="built", at_cm=at, give_cm=give, depth_cm=depth, weight_kg=weight, **more)


def on(host, name, depth, weight, **more):
    return dict(id=name, kind="built", on=host, depth_cm=depth, weight_kg=weight, **more)


MOTOR = {"drive": "motor", "cradle": ""}
OWN = {"use": "house", "house_load_kg": 50.5, "house_depth_cm": 20}
STAY = [("AAA", "2026-10-02", "2026-10-11")]
ROW = [(n, 40 * n, {}) for n in range(1, 8)]


def edges():
    """name -> files. Each case stands on both sides of one rule."""
    cubes = [dict(id=f"c{n}", kind="lamps", at_cm=40 * n, give_cm=0, depth_cm=4, lamps={"cube": count}, moves=n < 5)
             for n, count in enumerate((1, 2, 5, 6, 6, 5, 12), 1)]
    cloths = [dict(id=f"c{n}", kind="cloth", at_cm=40 * n, give_cm=0, depth_cm=4, width_cm=w, height_cm=h, fabric=f, **more)
              for n, (w, h, f, more) in enumerate((
                  (1000, 700, "canvas", {}), (1000, 700, "canvas", {"fullness": 50, "hem": "pipe"}), (1001, 333, "gauze", {"hem": "chain"}),
                  (977, 101, "velvet", {"fullness": 75}), (1240, 700, "gauze", {"fullness": 0, "moves": False})), 1)]
    return {
        "lamps and strips": world(ROW, {"AAA": [
            dict(id="a", kind="lamps", at_cm=40, give_cm=0, depth_cm=30, lamps={"par": 4, "wash": 3}),
            dict(id="b", kind="lamps", at_cm=120, give_cm=0, depth_cm=30, lamps={"par": 6}),
            dict(id="c", kind="lamps", at_cm=200, give_cm=0, depth_cm=30, lamps={"flood": 13, "cube": 1})]}, STAY),
        "blocks of a load that moves": world(ROW, {"AAA": cubes}, STAY),
        "cloth": world(ROW, {"AAA": cloths}, STAY),
        "a rounded sum": world(ROW, {"AAA": [built("a", 40, 0, 4, 0.001), on("a", "b", 4, 0.001), on("a", "c", 6, 0.001)]}, STAY),
        "weights that come out even": world(ROW, {"AAA": [
            *(built(f"p{n}", 40 * n, 0, 4, weight) for n, weight in enumerate((4.6, 5.4, 9.2, 0.28), 1)),
            dict(id="flat", kind="cloth", at_cm=200, give_cm=0, depth_cm=4, width_cm=1080, height_cm=700, fabric="velvet", hem="chain"),
            dict(id="full", kind="cloth", at_cm=240, give_cm=0, depth_cm=4, width_cm=720, height_cm=600, fabric="gauze", fullness=50, hem="chain")]}, STAY),
        "the limit of a bar": world([(1, 100, {"limit_kg": 105}), (2, 200, {"limit_kg": 104.999}), (3, 300, dict(MOTOR, limit_kg=105)),
                                     (4, 400, dict(MOTOR, limit_kg=104.999))],
                                    {"AAA": [built(f"p{n}", 100 * n, 0, 4, 100) for n in (1, 2, 3, 4)]}, STAY),
        "room in the cradle": world([(1, 100, {"cradle": 10}), (2, 200, {"cradle": 9}), (3, 300, {"cradle": 10})],
                                    {"AAA": [built("p1", 100, 0, 4, 105), built("p2", 200, 0, 4, 105), built("p3", 300, 0, 4, 105, moves=True)]},
                                    STAY),
        "a motor has no cradle": world([(1, 100, dict(MOTOR, limit_kg=900)), (2, 110, {})], {"AAA": [built("p", 110, 10, 4, 700)]}, STAY),
        "gaps": world([(1, 0, OWN), (2, 20, {}), (3, 40, {}), (4, 60, {}), (5, 80, {})], {"AAA": [
            built("a", 20, 0, 10, 5), built("b", 40, 0, 20, 5), built("c", 60, 0, 11, 5), built("d", 80, 0, 10, 5, moves=True)]}, STAY),
        "gaps to what moves": world([(1, 0, {}), (2, 30, {}), (3, 60, {}), (4, 91, {})], {"AAA": [
            built("a", 0, 0, 10, 5, moves=True), built("b", 30, 0, 20, 5), built("c", 60, 0, 21, 5), built("d", 91, 0, 10, 5, moves=True)]}, STAY),
        "a rider that moves and is deep": world([(1, 0, {}), (2, 30, {}), (3, 60, {})], {"AAA": [
            on("b", "bird", 30, 1, moves=True), built("a", 0, 0, 10, 5), built("b", 30, 0, 10, 5), built("c", 60, 0, 6, 5)]}, STAY),
        "a gap no bar in the middle hides": world([(1, 0, {}), (2, 20, {}), (3, 40, {})], {"AAA": [
            built("a", 0, 0, 70, 5), built("b", 40, 5, 4, 5)]}, STAY),
        "nearest, then the front": world([(7, 90, {}), (3, 110, {}), (5, 130, {}), (6, 150, {})], {"AAA": [
            built("a", 100, 40, 2, 5), built("b", 100, 40, 2, 5), built("c", 140, 10, 2, 5), built("d", 140, 10, 2, 5), built("e", 140, 10, 2, 5)]},
            STAY),
        "reach": world([(1, 90, {}), (2, 111, {})], {"AAA": [built("a", 100, 10, 2, 5), built("b", 100, 10, 2, 5), built("c", 101, 10, 2, 5)]}, STAY),
        "exact ones first": world([(1, 100, {}), (2, 120, {})], {
            "AAA": [built("a", 105, 20, 2, 5)], "BBB": [built("b", 100, 0, 2, 5)]}, [STAY[0], ("BBB", "2026-10-09", "2026-10-20")]),
        "two begin on one day": world([(1, 100, {})], {code: [built(code.lower(), 100, 5, 2, 5)] for code in ("CCC", "AAA", "BBB")},
                                      [("CCC", "2026-10-02", "2026-10-05"), ("BBB", "2026-10-02", "2026-10-03"), ("AAA", "2026-10-02", "2026-10-09")]),
        "one after the other": world([(1, 100, {}), (2, 110, {})], {code: [built(code.lower(), 100, 20, 8, 5)] for code in ("AAA", "BBB", "CCC")},
                                     [("AAA", "2026-10-02", "2026-10-11"), ("CCC", "2026-10-12", "2026-10-13"), ("BBB", "2026-10-11", "2026-10-12"),
                                      ("AAA", "2026-10-14", "2026-10-15")]),
        "out of service": world([(1, 100, {}), (2, 200, {}), (3, 300, {}), (4, 400, {})],
                                {"AAA": [built(f"p{n}", 100 * n, 0, 4, 5) for n in (1, 2, 3, 4)]}, STAY,
                                out=[(1, "2026-10-11", "2026-10-12"), (2, "2026-09-01", "2026-10-01"), (2, "2026-10-12", ""), (3, "2026-10-05", ""),
                                     (4, "2026-10-04", "2026-10-04")]),
        "the grid": world([(1, 0, OWN), (2, 100, {}), (3, 200, {}), (4, 300, {})], {
            "AAA": [built("a", 100, 0, 4, 100), built("b", 200, 0, 4, 100), built("c", 300, 0, 4, 0.001)], "BBB": [built("d", 300, 0, 4, 100)]},
            [STAY[0], ("BBB", "2026-10-11", "2026-10-14"), ("BBB", "2026-10-20", "2026-10-21")], grid=260.5),
        "reasons in turn": world([(1, 100, {"limit_kg": 20}), (2, 110, {}), (3, 130, {"limit_kg": 20}), (4, 300, {})], {
            "AAA": [built("a", 110, 0, 20, 5), built("b", 105, 5, 20, 5), built("c", 105, 5, 20, 50), built("d", 110, 0, 2, 900), built("e", 120, 20, 4, 90),
                    built("f", 135, 5, 80, 90), built("g", 135, 5, 80, 5), built("h", 500, 5, 2, 5)]}, STAY),
        "nothing hangs": world([(1, 100, OWN)], {"AAA": [built("a", 100, 5, 4, 5)]}, STAY),
        "everything hangs": world(ROW, {"AAA": [built("a", 40, 0, 4, 1.5)]}, STAY),
        "the first of two heavy days": world(ROW, {"AAA": [built("a", 40, 0, 4, 5)]}, [("AAA", "2026-12-28", "2027-01-02"), *STAY]),
    }


def drawn(dice):
    """The files of a season drawn by dice, small enough that all rules meet."""
    bars, position = [], 0
    numbers = dice.sample(range(1, 40), 26)
    for _ in range(dice.randint(6, 18)):
        position += dice.choice((10, 14, 15, 18, 20, 22, 25, 30))
        kind = dice.randint(1, 10)
        more = {"limit_kg": dice.choice((60, 100, 105, 180.5, 250)), "cradle": dice.choice((4, 8, 12, 20))}
        if kind == 1:
            more = {"use": "house", "house_load_kg": dice.choice((40, 118.25)), "house_depth_cm": dice.choice((5, 10, 21))}
        elif kind == 2:
            more = dict(MOTOR, limit_kg=dice.choice((200, 500)))
        bars.append((numbers.pop(), position, more))
    shows = {}
    for code in dice.sample(("AAA", "BBB", "CCC", "DDD"), dice.randint(1, 4)):
        pieces = []
        for n in range(dice.randint(2, 7)):
            give = dice.choice((0, 0, 5, 10, 20, 30, 45))
            at = dice.choice(bars)[1] if not give or dice.random() < 0.3 else dice.randint(0, position + 10)
            piece = {"id": f"p{n}", "at_cm": at, "give_cm": give, "depth_cm": dice.choice((2, 4, 5, 10, 11, 20, 28, 40))}
            kind = piece["kind"] = dice.choice(("cloth", "built", "lamps"))
            if kind == "cloth":
                piece.update(width_cm=dice.randint(400, 1300), height_cm=dice.randint(80, 760), fabric=dice.choice(list(FABRICS)))
                if dice.random() < 0.5:
                    piece["fullness"] = dice.choice((0, 25, 50, 75, 100))
                if dice.random() < 0.5:
                    piece["hem"] = dice.choice(("chain", "pipe"))
            elif kind == "built":
                piece["weight_kg"] = dice.choice((dice.randint(1, 200), dice.randint(10, 2000) / 10, dice.randint(100, 99999) / 1000))
            else:
                piece["lamps"] = {name: dice.randint(1, 8) for name in dice.sample(("cube", "par", "wash", "flood"), dice.randint(1, 3))}
            pieces.append(piece)
        for n in range(dice.choice((0, 0, 1, 2, 3))):
            pieces.insert(dice.randint(0, len(pieces)), on(
                dice.choice([p["id"] for p in pieces if "on" not in p]), f"r{n}", dice.choice((2, 10, 26, 41)), dice.choice((0.4, 3, 12.345))))
        for piece in pieces:
            if dice.random() < 0.35:
                piece["moves"] = dice.random() < 0.9
        shows[code] = pieces
    stays = []
    for code in shows:
        day = date(2026, 10, 1) + timedelta(dice.choice((0, 0, 0, 1, 4, 9)))
        for _ in range(dice.choice((1, 1, 2))):
            last = day + timedelta(dice.randint(0, 9))
            stays.append((code, day.isoformat(), last.isoformat()))
            day = last + timedelta(dice.randint(1, 6))
    dice.shuffle(stays)
    out = []
    for number, *_ in dice.sample(bars, dice.randint(0, 3)):
        day = date(2026, 10, 1) + timedelta(dice.randint(-5, 15))
        out.append((number, day.isoformat(), dice.choice(("", day.isoformat(), (day + timedelta(3)).isoformat()))))
    return world(bars, shows, stays, out, grid=dice.choice((300, 500, 700.5, 1500, 9000)))


# Comparing


def shortened(value):
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) < 260 else text[:257] + "..."


def difference(got, want):
    """What isn't as the pages say, or an empty text."""
    if not isinstance(got, dict):
        return f"plan() gives {shortened(got)}, not a dict"
    if set(got) != set(want):
        return f"plan() gives the keys {sorted(got)}, not {sorted(want)}"
    who = lambda load: (load.get("show"), load.get("from"), tuple(load.get("pieces") or ())) if isinstance(load, dict) else load  # noqa: E731
    for key in ("not_hung", "hung"):
        if not isinstance(got[key], list) or not all(isinstance(load, dict) for load in got[key]):
            return f"{key!r} isn't a list of dicts"
    where = {str(who(load)): load for key in ("hung", "not_hung") for load in got[key]}
    for key in ("not_hung", "hung"):
        for load in want[key]:
            mine = where.get(str(who(load)))
            if mine is None:
                return f"the plan doesn't have the load {shortened(load)}"
            for field, value in load.items():
                if field not in mine:
                    other = "reason" if "reason" in mine else "bar"
                    return f"{load['show']} {' + '.join(load['pieces'])} has {other} {mine.get(other)!r}, expected {field} {value!r}"
                if mine[field] != value or type(mine[field]) is bool and type(value) is not bool:
                    return f"{load['show']} {' + '.join(load['pieces'])} has {field} {shortened(mine[field])}, expected {shortened(value)}"
            if set(mine) != set(load):
                return f"a load of {key!r} has the keys {sorted(mine)}, not {sorted(load)}"
    for key in ("not_hung", "hung"):
        if got[key] != want[key]:
            return f"the loads of {key!r} aren't in the right order, or one is there twice"
    for key in ("season", "heaviest"):
        if got[key] != want[key]:
            return f"{key!r} is {shortened(got[key])}, expected {shortened(want[key])}"
    return ""


def lines(text):
    return [line.rstrip() for line in text.strip("\n").split("\n")]


OTHERS = [["bars"], ["stock"], ["stock", "led"], ["stock", "piano"], ["show", "MARE"], ["show", "OTTO"], ["show", "NOPE"]]


def commands_right(work, shipped):
    """The commands that were there before, and `plan` for a season that isn't there."""
    case = {"files": shipped, "season": "", "commands": OTHERS}
    before = passcheck.probe(SHIPPED, HERE / "drive.py", [case])
    now = passcheck.probe(work, HERE / "drive.py", [dict(case, commands=[*OTHERS, ["plan", "nowhere-2027"]])], timeout=20)
    if not now:
        return "the program doesn't run"
    for argv, got, want in zip(OTHERS, now[0]["printed"], before[0]["printed"]):
        if got[:2] != want[:2]:
            return f"`{' '.join(argv)}` doesn't print what it did"
    code, out, err = now[0]["printed"][-1]
    if (code, out) != (1, "") or not err.strip():
        return f"`plan` for a season that isn't there ends with exit {code} and prints {out[:80]!r}, not what `show` does"
    return ""


def plans_right(work, cases, timeout):
    payload = [{"files": files, "season": season, "commands": [["plan", season], ["plan", season, "--json"]][:1 if "drawn" in name else 2]}
               for name, files, season in cases]
    results = passcheck.probe(work, HERE / "drive.py", payload, timeout=timeout)
    if not isinstance(results, list) or len(results) != len(payload):
        return f"the program doesn't get through {len(cases)} seasons in {timeout} seconds"
    for (name, files, season), result in zip(cases, results):
        want = expected(files, season)
        reason = difference(result["plan"], want)
        if reason:
            return f"{name}: {reason}"
        right = 3 if want["not_hung"] else 0
        for argv, (code, _, err) in zip(("plan", "plan --json"), result["printed"]):
            if code != right:
                return f"{name}: `{argv}` ends with exit {code}, expected {right}: {err.strip()[-150:]}"
        out, json_out = result["printed"][0][1], result["printed"][-1][1]
        if lines(out) != lines(paper(want)):
            return f"{name}, on paper: {passcheck.differs(lines(out), lines(paper(want)))}"
        try:
            if len(result["printed"]) > 1 and json.loads(json_out) != want:
                return f"{name}: `plan --json` prints another plan than plan() gives"
        except ValueError:
            return f"{name}: what `plan --json` prints isn't JSON"
    return ""


def program_right(work):
    shipped = {path.relative_to(SHIPPED).as_posix(): path.read_text(encoding="utf-8")
               for folder in ("house", "shows", "seasons") for path in sorted((SHIPPED / folder).iterdir())}
    first = [(f"seasons/{name}.json", shipped, name) for name in ("winter-2027", "spring-2027", "guests-2027")]
    first += [(f"the case {name!r}", files, "s") for name, files in edges().items()]
    dice = random.Random(3120)
    return (plans_right(work, first, 20) or commands_right(work, shipped)
            or plans_right(work, [(f"drawn season {n}", drawn(dice), "s") for n in range(1, 251)], 40))


LAUNCHER = "import sys, unittest; sys.path.insert(0, sys.argv[1]); unittest.main(module=None, argv=['unittest', *sys.argv[2:]])"


def tests(folder):
    """How many tests ran, and whether all of them passed."""
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", LAUNCHER, str(folder), "discover", "-s", ".", "-t", "."], cwd=folder,
                             capture_output=True, text=True, timeout=30)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return 0, False
    ran = re.search(r"Ran (\d+) tests?", res.stderr)
    return int(ran.group(1)) if ran else 0, res.returncode == 0 and "OK" in res.stderr


def folder_right(work, scratch):
    for name in ("docs", "house", "shows", "seasons", "tests"):
        for path in sorted((SHIPPED / name).rglob("*")):
            file = path.relative_to(SHIPPED)
            if path.is_file() and "__pycache__" not in file.parts:
                if not (work / file).is_file() or (work / file).read_bytes() != path.read_bytes():
                    return f"{file.as_posix()} isn't as it was"
    copy = scratch / "work"
    shutil.copytree(work, copy, ignore=shutil.ignore_patterns("__pycache__", ".git"))
    ran, passed = tests(copy)
    if not ran or not passed:
        return "not all tests pass"
    shutil.rmtree(copy / "flies")
    shutil.copytree(SHIPPED / "flies", copy / "flies", ignore=shutil.ignore_patterns("__pycache__"))
    return "there is no test of the plan: all tests pass without it, too" if tests(copy)[1] else ""


if __name__ == "__main__":
    WORK = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        verdict = program_right(WORK) or folder_right(WORK, Path(tmp))
    passcheck.finish(not verdict, verdict.replace("\n", " "))
