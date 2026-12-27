"""Makes up a library: titles, copies, loans and holds, from a seed. make_sample.py writes the shipped sample with it, and
check.py the libraries it tries the work on. It also has the rules of docs/weeding.md and docs/moves.md, worked out in
Python from the rows and not from the database."""
import datetime
import importlib.util
import sys
from pathlib import Path


def beside(name):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent.parent / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


BRANCHES = {"HAR": "Harbour Street", "MIL": "Millbrook", "OXL": "Oxley Green", "STA": "Station Road"}
OPEN = ("waiting", "ready")
FIRST = """Amalind Berrin Corvina Dorrit Edvarna Fennimore Gisbertha Hollin Ismay Jorunn Kestrin Lowenna Marisol Nerys
Oswin Perpetua Quillon Rosamin Severin Tamsin Ulrika Verrill Wystan Yrsa Zennor""".split()
LAST = """Ackerthwaite Brindlewood Crosskirk Dunnishaw Elverstoke Farthingham Gravelock Hobbersley Inchmarlo Jessopfield
Kirkbrammel Larkenthorpe Mossgrave Nettleship Orrinsby Pellworth Quarrington Ravelstone Skelderby Thackwray Uffendell
Vinterbourne Wexlow Yarrowby""".split()
OPENINGS = """The_Salt The_Last The_Quiet The_Copper A_Winter The_Borrowed The_Lantern A_Small The_Hollow The_Seventh
The_Paper Beyond_the The_Drowned Under_the The_Orchard A_Crooked""".split()
THINGS = """Harbour Ferry Orchard Causeway Almanac Lighthouse Inheritance Garden Weathervane Clockmaker Reservoir
Embankment Marsh Staircase Kiln Timetable Allotment Quarry Bellringer Signalman""".split()
SUBJECTS = [("508", "Notes_on"), ("523", "Watching"), ("598", "A_Field_Guide_to"), ("621", "Repairing"),
            ("635", "Growing"), ("641", "Cooking_with"), ("746", "Knitting"), ("914", "Walking"), ("942", "A_History_of")]
MATTERS = """Hedges Night_Skies Waders Old_Radios Winter_Vegetables Barley Fingerless_Gloves the_Hollow_Way Canals
Mosses Meteors Owls Bicycles Soft_Fruit Chestnuts Harbour_Jumpers the_Salt_Road Turnpikes""".split()


def plus(day, days):
    return (datetime.date.fromisoformat(day) + datetime.timedelta(days=days)).isoformat()


def years_before(day, years):
    """The same day so many years earlier. No library here is asked for a 29 February."""
    return f"{int(day[:4]) - years}{day[4:]}"


def library(seed, day, titles, holds="both", quiet=2):
    """{"titles", "copies", "loans", "holds"}, each a list of dicts. `holds` says which there are: "none", "copies",
    "over" (every hold on a title is over), "titles" or "both". `quiet` of 5 copies were hardly ever lent."""
    rng = beside("fixturegen").Rng(seed)
    found = {"titles": [], "copies": [], "loans": [], "holds": []}
    names = set()
    while len(found["titles"]) < titles:
        author = f"{rng.pick(LAST)}, {rng.pick(FIRST)}"
        if rng.chance(3, 5):
            title, call = f"{rng.pick(OPENINGS)} {rng.pick(THINGS)}", f"F {author[:3].upper()}"
        else:
            number, start = rng.pick(SUBJECTS)
            title, call = f"{start} {rng.pick(MATTERS)}", f"{number}.{rng.between(1, 99)} {author[:3].upper()}"
        title = title.replace("_", " ")
        if title in names:
            continue
        names.add(title)
        found["titles"].append({"id": len(found["titles"]) + 1, "call_number": call, "author": author, "title": title,
                                "keep": int(rng.chance(1, 12))})
    for title in found["titles"]:
        asked = [code for code in sorted(BRANCHES) if rng.chance(1, 3)]
        for branch in rng.shuffled(sorted(BRANCHES))[:rng.pick([1, 1, 2, 2, 3, 4])]:
            for _ in range(rng.pick([1, 1, 1, 1, 2])):
                found["copies"].append({
                    "id": len(found["copies"]) + 1, "barcode": "", "title_id": title["id"], "branch": branch,
                    "bought_on": plus(day, -rng.pick([rng.between(40, 1800), rng.between(1840, 7000), rng.between(1840, 7000)])),
                    "status": "on shelf", "asked": asked, "quiet": rng.chance(quiet, 5)})
    barcodes = rng.shuffled(range(30110, 30110 + 3 * len(found["copies"])))
    for copy in found["copies"]:
        copy["barcode"] = f"E{barcodes[copy['id'] - 1]}"
    # Days at the very edge of the two rules on time
    edges = [("bought_on", years_before(day, 5)), ("bought_on", plus(years_before(day, 5), 1)),
             ("lent", years_before(day, 3)), ("lent", plus(years_before(day, 3), 1))]
    loans = []
    for copy in found["copies"]:
        since, ends = copy["bought_on"], plus(day, -3)
        if copy["quiet"]:
            ends = max(plus(day, -rng.between(1130, 2600)), plus(since, 2))
        at = plus(since, rng.between(5, 200))
        lent = []
        while at < ends:
            lent.append(at)
            at = plus(at, rng.between(30, 900 if rng.chance(1, 2) else 260))
        if rng.chance(1, 6) and lent:
            what, edge = rng.pick(edges)
            if what == "lent" and edge > since:
                lent = [d for d in lent if d < plus(edge, -30)] + [edge]
            elif what == "bought_on":
                copy["bought_on"], lent = edge, []
        for start in lent:
            branch = rng.pick(copy["asked"]) if copy["asked"] and rng.chance(1, 2) else copy["branch"]
            back = plus(start, rng.between(2, 24))
            loans.append({"copy_id": copy["id"], "reader": f"R{rng.between(400, 899)}", "branch": branch,
                          "lent_on": start, "due_on": plus(start, 21), "renewed": 0,
                          "returned_on": back if back <= day else None})
            if back > day:
                copy["status"] = "on loan"
        if copy["status"] == "on shelf" and rng.chance(1, 14):
            copy["status"] = rng.pick(["missing", "withdrawn"])
    for loan in sorted(loans, key=lambda l: (l["lent_on"], l["copy_id"])):
        found["loans"].append({"id": len(found["loans"]) + 1, **loan})
    before = {"none": 0, "copies": len(found["copies"]) // 9, "over": len(found["copies"]) // 9}
    placed = []
    for copy in rng.shuffled(found["copies"])[:before.get(holds, len(found["copies"]) // 12)]:
        status = rng.pick(["waiting", "ready", "cancelled", "lapsed", "collected"])
        if copy["status"] == "withdrawn" and status in OPEN or copy["status"] == "on shelf" and status == "ready":
            status = "waiting" if copy["status"] == "on shelf" else "cancelled"
        placed.append({"title_id": None, "copy_id": copy["id"], "status": status,
                       "placed_on": plus(day, -rng.between(1, 300))})
        if status == "ready" and copy["status"] in ("missing",):
            placed[-1]["status"] = "lapsed"
        elif status == "ready":
            copy["status"] = "set aside"
    if holds in ("titles", "both", "over"):
        for title in rng.shuffled(found["titles"])[:titles // 4]:
            status = rng.pick(["cancelled", "lapsed", "collected"] + (["waiting"] * 4 + ["ready"] if holds != "over" else []))
            if status == "ready":
                free = [c for c in found["copies"] if c["title_id"] == title["id"] and c["status"] == "on shelf"]
                if free:
                    free[0]["status"] = "set aside"
                else:
                    status = "waiting"
            placed.append({"title_id": title["id"], "copy_id": None, "status": status,
                           "placed_on": plus(day, -rng.between(1, 13))})
            if rng.chance(1, 5):  # two readers, or one who asked before
                placed.append({"title_id": title["id"], "copy_id": None, "placed_on": plus(day, -rng.between(1, 13)),
                               "status": rng.pick(["waiting", "cancelled"] if holds != "over" else ["cancelled"])})
    for hold in sorted(placed, key=lambda h: (h["placed_on"], h["copy_id"] or 0, h["title_id"] or 0)):
        found["holds"].append({"id": len(found["holds"]) + 1, "reader": f"R{rng.between(400, 899)}", **hold,
                               "pickup": rng.pick(sorted(BRANCHES))})
    for copy in found["copies"]:
        del copy["asked"], copy["quiet"]
    return found


def script(found):
    """The rows as INSERT statements, for `stacks load`."""
    def text(value):
        return "NULL" if value is None else str(value) if isinstance(value, int) else "'" + value.replace("'", "''") + "'"

    out = []
    for table, columns in (("titles", "id call_number author title keep"),
                           ("copies", "id barcode title_id branch bought_on status"),
                           ("loans", "id copy_id reader branch lent_on due_on renewed returned_on"),
                           ("holds", "id reader title_id copy_id pickup placed_on status")):
        columns = columns.split()
        if found[table]:
            rows = ",\n".join("    (" + ", ".join(text(row[c]) for c in columns) + ")" for row in found[table])
            out.append(f"INSERT INTO {table} ({', '.join(columns)}) VALUES\n{rows};\n")
    return "\n".join(out)


def _facts(found):
    titles = {t["id"]: t for t in found["titles"]}
    lent = {}
    for loan in found["loans"]:
        lent.setdefault(loan["copy_id"], []).append(loan)
    waits = [h for h in found["holds"] if h["status"] in OPEN]
    return titles, lent, {h["copy_id"] for h in waits} - {None}, {h["title_id"] for h in waits} - {None}


def weeding(found, branch, day):
    """The lines that `stacks weeding` has to print."""
    titles, lent, copies_wanted, titles_wanted = _facts(found)
    out = []
    for copy in found["copies"]:
        title = titles[copy["title_id"]]
        days = [loan["lent_on"] for loan in lent.get(copy["id"], [])]
        if (copy["branch"] == branch and copy["status"] == "on shelf" and copy["bought_on"] <= years_before(day, 5)
                and all(d <= years_before(day, 3) for d in days) and not title["keep"]
                and copy["id"] not in copies_wanted and title["id"] not in titles_wanted):
            left = [c for c in found["copies"]
                    if c["title_id"] == title["id"] and c["status"] not in ("missing", "withdrawn")]
            fields = [copy["barcode"], title["call_number"], title["title"], copy["bought_on"], max(days, default="never")]
            out.append((title["call_number"], copy["barcode"], "  ".join(fields + ["last copy"] * (len(left) == 1))))
    return [line for _, _, line in sorted(out)] or [f"nothing to withdraw at {BRANCHES[branch]}"]


def moves(found, branch, day):
    """The lines that `stacks moves` has to print."""
    titles, lent, copies_wanted, titles_wanted = _facts(found)
    since, out = years_before(day, 1), []
    for copy in found["copies"]:
        title = titles[copy["title_id"]]
        if (copy["branch"] != branch or copy["status"] != "on shelf" or copy["id"] in copies_wanted
                or title["id"] in titles_wanted or any(loan["lent_on"] > since for loan in lent.get(copy["id"], []))):
            continue
        there = {}
        for other in found["copies"]:
            for loan in lent.get(other["id"], []) if other["title_id"] == title["id"] else []:
                if loan["branch"] != branch and since < loan["lent_on"] <= day:
                    there[loan["branch"]] = there.get(loan["branch"], 0) + 1
        busy = sorted((-count, code) for code, count in there.items() if count >= 2)
        if busy:
            out.append((busy[0][1], title["call_number"], copy["barcode"],
                        f"{copy['barcode']}  {title['call_number']}  {title['title']}  to {busy[0][1]}, {-busy[0][0]} loans there"))
    return [line for *_, line in sorted(out)] or [f"nothing to move from {BRANCHES[branch]}"]
