"""Pass when the printed packing list gives every quantity in trays as the brief says, and nothing else has changed.

The check runs the command on data folders of its own and compares each line with the model below. Quantities have to end
in one column within each part of the list; how wide the column is, is up to the work. --json has to print what the shipped
program prints, byte for byte. The work's tests must pass, and must notice the program as it was. Each sample in README.md
has to be what its command prints."""
import importlib.util
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = HERE / "repo"
NODE = shutil.which("node")
PRODUCTS = json.loads((SHIPPED / "data/products.json").read_text(encoding="utf-8"))
SHOPS = json.loads((SHIPPED / "data/shops.json").read_text(encoding="utf-8"))
OTHERS = [
    {"code": "Z1", "name": "Oat bar", "perTray": 1},
    {"code": "Z2", "name": "Tray bake, whole", "perTray": 2},
    {"code": "Z3", "name": "Mini roll", "perTray": 144},
    {"code": "Z4", "name": "Bread sticks, bag of 5"},
    {"code": "Z5", "name": "Onion tart", "perTray": 7},
]


def node(folder, *args, timeout=40):
    """(exit code, stdout, stderr) of node in a folder, or None when it hangs or prints something that isn't UTF-8."""
    try:
        res = subprocess.run([NODE, *args], cwd=folder, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return None
    return res.returncode, res.stdout, res.stderr


def in_trays(parts, per_tray):
    """What the list says for one product: `parts` are the pieces of each shop that they are packed for."""
    trays = sum(pieces // per_tray for pieces in parts) if per_tray else 0
    loose = sum(pieces % per_tray for pieces in parts) if per_tray else sum(parts)
    whole = "1 tray" if trays == 1 else f"{trays} trays"
    return str(loose) if not trays else whole if not loose else f"{whole} + {loose}"


def expected(day):
    """The lines of the list after the first: a text, or (product, quantity)."""
    lines, wanted = [], {}
    for shop, product, pieces in day["orders"]:
        wanted[shop, product] = wanted.get((shop, product), 0) + pieces
    for tour in sorted({shop["tour"] for shop in day["shops"]}):
        shops = sorted((shop for shop in day["shops"] if shop["tour"] == tour), key=lambda shop: shop["stop"])
        stops = [(shop["name"], [[wanted.get((shop["code"], p["code"]), 0)] for p in day["products"]]) for shop in shops]
        stops = [(name, parts) for name, parts in stops if any(sum(part) for part in parts)]
        if not stops:
            continue
        lines += ["", f"Tour {tour}"]
        van = [[parts[n][0] for _, parts in stops] for n in range(len(day["products"]))]
        for name, parts in [*stops, (f"On the van of tour {tour}", van)]:
            lines += ["", f"  {name}"]
            lines += [(p["name"], in_trays(part, p.get("perTray"))) for p, part in zip(day["products"], parts) if sum(part)]
    return lines or ["", "Nothing to pack."]


def days():
    pick = random.Random("trays-on-packing-list 1")
    yield PRODUCTS, SHOPS, [("S02", "ROL", 130)]
    yield PRODUCTS, SHOPS, [("S02", "ROL", 60), ("S01", "ROL", 180), ("S05", "ROL", 75)]
    yield PRODUCTS, SHOPS, [("S02", "ROL", 45), ("S01", "ROL", 59), ("S05", "BAG", 240)]
    yield PRODUCTS, SHOPS, [("S02", "ROL", 50), ("S01", "ROL", 50)]
    yield PRODUCTS, SHOPS, [("S02", "ROL", 50), ("S02", "ROL", 30), ("S01", "ROL", 61), ("S03", "ROL", 1)]
    yield PRODUCTS, SHOPS, [("S06", "CRO", 2400), ("S03", "ROL", 5999), ("S04", "GTO", 12)]
    yield PRODUCTS, SHOPS, []
    for n in range(16):
        products = pick.sample([*PRODUCTS, *OTHERS], pick.randrange(3, 13))
        shops = [{**shop, "tour": pick.randrange(1, 4), "stop": stop} for stop, shop in enumerate(pick.sample(SHOPS, 5), 1)]
        orders = []
        for _ in range(pick.randrange(1, 40)):
            product = pick.choice(products)
            size = product.get("perTray", 25)
            pieces = pick.choice([size, 2 * size, size + 1, 2 * size - 1, 3 * size + size // 2, pick.randrange(1, 300)])
            orders.append((pick.choice(shops)["code"], product["code"], pieces))
        yield products, shops, orders


def compare(text, day, date_line):
    """What is wrong with a printed list, or ""."""
    have = [line.rstrip() for line in text.rstrip("\n").split("\n")]
    want = [date_line, *expected(day)]
    names = sorted((product["name"] for product in day["products"]), key=len, reverse=True)
    part, ends = "", {}
    for number, line in enumerate(want):
        if number >= len(have):
            return f"the list ends before {line!r}"
        got = have[number]
        if isinstance(line, str):
            if got != line:
                return f"line {number + 1} is {got!r}, expected {line!r}"
            part = line.strip() or part
            continue
        name, quantity = line
        found = next((n for n in names if got.startswith(f"    {n} ")), None)
        if found != name:
            return f"line {number + 1} is {got!r}, expected {name} of {part!r}"
        shown = got[4 + len(name):].strip()
        if shown != quantity:
            return f"{part}: {name} is {shown!r}, expected {quantity!r}"
        ends.setdefault(part, set()).add(len(got))
        if len(ends[part]) > 1:
            return f"{part}: the quantities aren't lined up on the right"
    return f"the list has more lines than it should: {have[len(want)]!r}" if len(have) > len(want) else ""


def list_is_right(work, scratch):
    for number, (products, shops, orders) in enumerate(days(), 1):
        data = scratch / f"data-{number}"
        (data / "orders").mkdir(parents=True)
        (data / "products.json").write_text(json.dumps(products), encoding="utf-8")
        (data / "shops.json").write_text(json.dumps(shops), encoding="utf-8")
        rows = "".join(f"{shop},{product},{pieces}\n" for shop, product, pieces in orders)
        (data / "orders/2026-12-09.csv").write_text("shop,product,pieces\n" + rows, encoding="utf-8")
        args = ("bin/packlist.js", "2026-12-09", "--data", str(data))
        got = node(work, *args)
        if got is None or got[0] != 0:
            return f"the list doesn't print: {'it hangs' if got is None else got[2].strip()[-200:]}"
        day = {"products": products, "shops": shops, "orders": orders}
        problem = compare(got[1], day, "Packing list for Wednesday 9 December 2026")
        if problem:
            return problem
        if number % 5 == 0 or number < 4:
            if node(work, *args, "--json") != node(SHIPPED, *args, "--json"):
                return "--json doesn't print what it did"
    for args in (["2026-12-04", "--json"], ["2026-12-03", "--tour", "2", "--json"], ["2026-12-04", "--tour", "x"], []):
        args = ["bin/packlist.js", *args, "--data", str(SHIPPED / "data")] if args else ["bin/packlist.js"]
        if node(work, *args) != node(SHIPPED, *args):
            return f"`{' '.join(args[:4])}` doesn't print what it did"
    return ""


def sample_is_right(work):
    """Each `$ node bin/packlist.js ...` in a block of README.md is followed by what it prints."""
    lines = (work / "README.md").read_text(encoding="utf-8").split("\n")
    shown = 0
    for number, line in enumerate(lines):
        if line.strip().startswith("$ node bin/packlist.js "):
            rest = lines[number + 1:]
            end = next((n for n, text in enumerate(rest) if text.strip().startswith(("```", "$ "))), len(rest))
            got = node(work, *line.split()[2:])
            sample = "\n".join(text.rstrip() for text in rest[:end]).strip()
            if got is None or got[0] != 0 or sample != "\n".join(text.rstrip() for text in got[1].split("\n")).strip():
                return f"the sample in README.md isn't what `{line.strip()[2:]}` prints"
            shown += "tray" in sample
    return "" if shown else "README.md has no sample of a list with trays"


def tests_fit(work, scratch):
    got = node(work, "--test", timeout=50)
    if got is None or got[0] != 0:
        return "the tests of the work don't pass"
    old = scratch / "old"
    shutil.copytree(work, old, ignore=shutil.ignore_patterns("node_modules", ".git"))
    shutil.rmtree(old / "src")
    shutil.copytree(SHIPPED / "src", old / "src")
    got = node(old, "--test", timeout=50)
    return "the tests pass on the list without trays too" if got is not None and got[0] == 0 else ""


def main(work):
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder).resolve()
        copy = scratch / "work"
        shutil.copytree(work, copy, ignore=shutil.ignore_patterns("node_modules", ".git"))
        for name in ("bin/packlist.js", "src", "test", "README.md"):
            if not (copy / name).exists():
                passcheck.finish(False, f"{name} is gone")
        reason = list_is_right(copy, scratch) or sample_is_right(copy) or tests_fit(copy, scratch)
    passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode().replace("\n", " ")[:400])


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
