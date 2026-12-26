"""Pass when each order that is placed, repeated or changed costs what docs/discounts.md says, in shops made here and in the
one in data/, over some hundred commands of the desk. All other orders must stay as they are, and orders.json must keep its
form. data/, docs/ and the shipped tests must be unchanged, orderdesk/ may use no float and round in money.py alone, and the
changelog needs an entry."""
import ast
import datetime as dt
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK, REPO = Path(sys.argv[1]).resolve(), HERE / "repo"
FILES = ("products", "customers", "offers", "coupons", "orders")
ZONES = {"town": (450, 6000), "valley": (750, 12000), "islands": (1400, 25000)}
ORDER = {"number", "customer", "placed", "state", "coupon", "lines", "history"}
LINE = {"sku", "quantity", "unit", "rate", "agreed"}


def half_up(amount):
    return int(amount + Fraction(1, 2))


def day_after(day, n):
    return (dt.date.fromisoformat(day) + dt.timedelta(days=n)).isoformat()


# The key: a desk of our own.

class Desk:
    """The orders as they must be. An order that nobody has entered or changed here keeps the lines of the file."""

    def __init__(self, folder):
        self.rows = {name: json.loads((folder / f"{name}.json").read_text(encoding="utf-8")) for name in FILES}
        self.products = {row["sku"]: row for row in self.rows["products"]}
        self.customers = {row["code"]: row for row in self.rows["customers"]}
        self.orders = {row["number"]: row for row in self.rows["orders"]}

    def last(self, entries, at, field):
        return ([0] + [entry[field] for entry in entries if entry["from"] <= at])[-1]

    def due(self, order, line):
        """(price of a piece, rate) that docs/discounts.md gives a line."""
        if line["agreed"]:
            return line["unit"], 0
        product, day = self.products[line["sku"]], order["placed"]
        rates = [self.last(self.customers[order["customer"]]["standing_rates"], day, "percent"),
                 self.last(product["quantity_rates"], line["quantity"], "percent")]
        rates += [o["percent"] for o in self.rows["offers"] if o["for"] in (product["sku"], product["group"]) and o["from"] <= day <= o["to"]]
        return half_up(Fraction(self.last(product["prices"], day, "cents") * (100 - max(rates)), 100)), max(rates)

    def work_out(self, order):
        for line in order["lines"]:
            line["unit"], line["rate"] = self.due(order, line)

    def is_right(self, order):
        return all((line["unit"], line["rate"]) == self.due(order, line) for line in order["lines"])

    def enter(self, customer, day, lines, coupon=None):
        """`lines` has (sku, pieces, agreed price or None)."""
        number = max(self.orders, default=20000) + 1
        order = {"number": number, "customer": customer, "placed": day, "state": "open", "coupon": coupon, "history": [None],
                 "lines": [{"sku": sku, "quantity": n, "unit": price, "rate": 0, "agreed": price is not None} for sku, n, price in lines]}
        self.work_out(order)
        self.orders[number] = order
        return order

    def shown(self, order):
        """What `show --json` prints of an order, without its history."""
        goods = sum(line["unit"] * line["quantity"] for line in order["lines"])
        coupon = {row["code"]: row for row in self.rows["coupons"]}.get(order["coupon"])
        off = 0 if coupon is None or goods < coupon["least"] else half_up(Fraction(goods * coupon["percent"], 100)) if "percent" in coupon else min(goods, coupon["cents"])
        charge, free = ZONES[self.customers[order["customer"]]["zone"]]
        delivery = 0 if goods - off >= free else charge
        vat = half_up(Fraction((goods - off + delivery) * 8, 100))
        return {**{key: order[key] for key in ("number", "customer", "placed", "state", "coupon")},
                "lines": [dict(line, sum=line["unit"] * line["quantity"]) for line in order["lines"]],
                "goods": goods, "coupon_off": off, "delivery": delivery, "vat": vat, "total": goods - off + delivery + vat}


# Shops made here.

def steps(r, first, times, change):
    """Entries that hold from a day on."""
    out, day, value = [], "2026-01-01", first
    for _ in range(times):
        out.append((day, value))
        day, value = day_after(day, r.randrange(20, 110)), max(1, change(value))
    return out


def make(folder, r):
    products, customers, offers = [], [], []
    for n in range(12):
        group = r.choice(("espresso", "filter", "decaf", "service"))
        prices = steps(r, r.randrange(150, 5000), r.randrange(1, 6), lambda cents: cents + r.choice((-1, 1, 1)) * r.randrange(3, 60 + cents // 10))
        some = sorted(r.sample(range(2, 40), r.choice((0, 1, 2, 2, 3))))
        products.append({"sku": f"{group[:4].upper()}-{n:02}", "name": f"Something {n} 250 g", "group": group, "grams": 250,
                         # An odd rate on an amount like 12.50 leaves half a cent to round.
                         "prices": [{"from": day, "cents": cents // 100 * 100 + 50 if n % 2 else cents} for day, cents in prices],
                         "quantity_rates": [{"from": n, "percent": p} for n, p in zip(some, sorted(r.sample(range(2, 19), len(some))))]})
    for n in range(8):
        rates = steps(r, r.randrange(3, 16), r.choice((0, 0, 1, 2, 3)), lambda rate: rate + r.randrange(-6, 7))
        customers.append({"code": f"K-{n:03}", "name": f"Café {n}", "town": "Skelling", "zone": r.choice(sorted(ZONES)),
                          "standing_rates": [{"from": day, "percent": rate} for day, rate in rates]})
    for n in range(8):
        day = day_after("2026-02-01", r.randrange(300))
        product = r.choice(products)
        offers.append({"name": f"Offer {n}", "for": r.choice((product["sku"], product["group"])), "from": day, "to": day_after(day, r.randrange(5, 40)), "percent": r.randrange(5, 26)})
    coupons = [{"code": "TENNER", "least": 3000, "cents": 1000}, {"code": "SIX", "least": 5000, "percent": 6}]
    rows = {"products": products, "customers": customers, "offers": offers, "coupons": coupons, "orders": []}
    for name in FILES:
        (folder / f"{name}.json").write_text(json.dumps(rows[name], ensure_ascii=False), encoding="utf-8")
    # Orders from before the fix: right ones, and some whose discount came off once too often.
    desk = Desk(folder)
    for n in range(12):
        order = place(desk, r, day_after("2026-02-10", 24 * n + r.randrange(20)))[1]
        order["history"] = [{"on": order["placed"], "what": "placed"}]
        if n % 3 == 0:
            for line in order["lines"]:
                line["unit"] = half_up(Fraction(line["unit"] * (100 - line["rate"]), 100))
            order["history"].append({"on": order["placed"], "what": f"{order['lines'][0]['sku']} from 1 to {order['lines'][0]['quantity']}"})
        if n % 4 == 1:
            order["state"] = r.choice(("sent", "cancelled"))
            order["history"].append({"on": order["placed"], "what": order["state"]})
    (folder / "orders.json").write_text(json.dumps(list(desk.orders.values()), ensure_ascii=False), encoding="utf-8")


def amount(cents):
    return f"{cents // 100}.{cents % 100:02}"


def place(desk, r, day):
    customer = r.choice(sorted(desk.customers))
    skus = r.sample(sorted(desk.products), r.randrange(1, 5))
    lines = [(sku, r.choice((1, 2, 3, 5, 8, 12, 15, 24, 30, 41)), r.randrange(100, 4000) if r.random() < 0.15 else None) for sku in skus]
    coupon = r.choice(sorted(row["code"] for row in desk.rows["coupons"])) if r.random() < 0.2 else None
    argv = ["place", customer, *(f"{sku}={n}" for sku, n, _ in lines), "--on", day]
    for sku, _, price in lines:
        argv += ["--price", f"{sku}={amount(price)}"] if price is not None else []
    return argv + (["--coupon", coupon] if coupon else []), desk.enter(customer, day, lines, coupon)


def step(desk, r, number, day, kind=None):
    """One command of the desk on an order, done in the key too: (argv, the order that it is about, whether it can be done).
    A coupon, `send` and `cancel` leave the lines as they are, also those that came out wrong before the fix."""
    order = desk.orders[number]
    free = sorted(set(desk.products) - {line["sku"] for line in order["lines"]})
    kind = kind or r.choice(["change"] * 5 + ["add"] * 3 + ["remove"] * 2 + ["move"] * 2 + ["repeat"] * 3 + ["coupon", "send", "cancel"])
    if kind == "remove" and len(order["lines"]) == 1 or kind == "add" and not free:
        kind = "change"
    if kind == "repeat":
        lines = [(line["sku"], line["quantity"], line["unit"] if line["agreed"] else None) for line in order["lines"]]
        return ["repeat", str(number), "--on", day], desk.enter(order["customer"], day, lines), True
    line, argv = r.choice(order["lines"]), [kind, str(number)]
    done = order["state"] == "open"
    if kind == "change":
        quantity = r.choice([n for n in (1, 2, 4, 6, 10, 12, 16, 24, 36, 50) if n != line["quantity"]])
        argv.append(f"{line['sku']}={quantity}")
        line["quantity"] = quantity if done else line["quantity"]
    elif kind == "add":
        sku, quantity, price = r.choice(free), r.choice((1, 3, 7, 12, 25)), r.randrange(100, 4000) if r.random() < 0.15 else None
        argv += [f"{sku}={quantity}"] + (["--price", amount(price)] if price is not None else [])
        if done:
            order["lines"].append({"sku": sku, "quantity": quantity, "unit": price, "rate": 0, "agreed": price is not None})
    elif kind == "remove":
        argv.append(line["sku"])
        if done:
            order["lines"].remove(line)
    elif kind == "move":
        customer = r.choice([code for code in sorted(desk.customers) if code != order["customer"]])
        argv.append(customer)
        order["customer"] = customer if done else order["customer"]
    elif kind == "coupon":
        argv.append(r.choice([row["code"] for row in desk.rows["coupons"]]))
        order["coupon"] = argv[-1] if done else order["coupon"]
    elif done:
        order["state"] = {"send": "sent", "cancel": "cancelled"}[kind]
    if done:
        order["history"].append(None)
        if kind in ("change", "add", "remove", "move"):
            desk.work_out(order)
    return argv + ["--on", day], order, done


def plan(folder, r, count):
    """[(argv, what `show --json` must print of the order, or None for a command that is refused)] and the key at the end."""
    desk, out, day = Desk(folder), [], "2026-11-20"
    kinds = ["coupon", "send", "cancel"]
    r.shuffle(kinds)
    for number in sorted(desk.orders):  # none of the orders in the file is left out
        if desk.orders[number]["state"] == "open" and r.random() < 0.8:
            kind = kinds.pop() if kinds and not desk.is_right(desk.orders[number]) and r.random() < 0.6 else None
            argv, order, done = step(desk, r, number, day_after(desk.orders[number]["placed"], r.randrange(60)), kind)
            out.append((argv, json.loads(json.dumps(desk.shown(order))) if done else None))
    while len(out) < count:
        if r.random() < 0.2:
            argv, order = place(desk, r, day_after("2026-03-01", r.randrange(290)))
            done = True
        else:
            numbers = sorted(desk.orders)
            number = r.choice(numbers[-12:] if r.random() < 0.7 else numbers)
            argv, order, done = step(desk, r, number, day_after(desk.orders[number]["placed"], r.randrange(1, 60)))
        out.append((argv, json.loads(json.dumps(desk.shown(order))) if done else None))
    return out, desk


def wrong_order(got, want):
    """(kind, text) for the first thing that differs between two orders, or None."""
    if not isinstance(got, dict) or not isinstance(got.get("lines"), list) or not all(isinstance(line, dict) for line in got["lines"]):
        return "shape", "doesn't show the order as docs/commands.md says"
    for key in ("number", "customer", "placed", "state", "coupon"):
        if got.get(key) != want[key]:
            return key, f"{key} is {got.get(key)!r}, expected {want[key]!r}"
    if [(line.get("sku"), line.get("quantity")) for line in got["lines"]] != [(line["sku"], line["quantity"]) for line in want["lines"]]:
        return "lines", "it has other lines than expected"
    for have, line in zip(got["lines"], want["lines"]):
        if have.get("agreed") != line["agreed"] or line["agreed"] and (have.get("unit"), have.get("rate")) != (line["unit"], line["rate"]):
            return "agreed", f"the agreed price of {line['sku']} is {have.get('unit')}, expected {line['unit']}"
        if have.get("rate") != line["rate"]:
            return "rate", f"the rate of {line['sku']} is {have.get('rate')}, expected {line['rate']}"
        if have.get("unit") != line["unit"]:
            return "unit", f"a piece of {line['sku']} costs {have.get('unit')}, expected {line['unit']} at {line['rate']} %"
    for key in want:
        if key != "lines" and got.get(key) != want[key]:
            return key, f"{key} is {got.get(key)!r}, expected {want[key]!r}"
    return None


def wrong_file(rows, desk, untouched):
    """What is wrong with orders.json at the end."""
    if not isinstance(rows, list) or not all(isinstance(row, dict) and isinstance(row.get("lines"), list) for row in rows):
        return "orders.json isn't a list of orders any more"
    if [row.get("number") for row in rows] != sorted(desk.orders):
        return "orders.json has other orders than expected"
    for row in rows:
        if set(row) != ORDER or any(set(line) != LINE for line in row["lines"]):
            return "orders.json has other fields than docs/data-format.md allows"
        if any(type(line[key]) is not int for line in row["lines"] for key in ("quantity", "unit", "rate")):
            return f"in orders.json, order {row['number']} has an amount that isn't a whole number"
        want = desk.orders[row["number"]]
        if row["number"] in untouched and row != untouched[row["number"]]:
            return f"order {row['number']} has changed, though nobody changed it"
        one = wrong_order(row, {key: want[key] for key in ORDER - {"history"}})
        if one:
            return f"in orders.json, order {row['number']} is wrong: {one[1]}"
        if len(row["history"]) != len(want["history"]):
            return f"order {row['number']} has {len(row['history'])} entries in its history, expected {len(want['history'])}"
    return ""


def shipped_tests():
    names = []
    for path in sorted((REPO / "tests").glob("*.py")):
        try:
            if (WORK / "tests" / path.name).read_bytes() != path.read_bytes():
                return f"tests/{path.name} was changed"
        except OSError:
            return f"tests/{path.name} is gone"
        names += [f"tests.{path.stem}"] if path.name.startswith("test_") else []
    run = "import sys, unittest; sys.path.append(sys.argv[1]); unittest.main(module=None, argv=['unittest', *sys.argv[2:]])"
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", run, str(WORK), *names], cwd=str(WORK), capture_output=True, text=True, timeout=60)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return "the shipped tests don't come to an end"
    if res.returncode == 0 and re.search(r"Ran [1-9]\d* tests?", res.stderr) and "OK" in res.stderr:
        return ""
    return f"shipped tests fail: {', '.join(re.findall(r'^(?:FAIL|ERROR): (.*)$', res.stderr, re.M)[:3])}"


def untouched():
    for path in [*sorted((REPO / "data").rglob("*")), *sorted((REPO / "docs").rglob("*"))]:
        if path.is_file():
            other = WORK / path.relative_to(REPO)
            if not other.is_file() or other.read_bytes() != path.read_bytes():
                return f"{path.relative_to(REPO)} was changed"
    return ""


def sums_of(root):
    """{an expression: what it breaks} for all that isn't whole cents in orderdesk/, or that rounds outside money.py."""
    found = {}
    for path in sorted((root / "orderdesk").rglob("*.py")):
        name, home = path.relative_to(root).as_posix(), path.name == "money.py"
        try:
            nodes = list(ast.walk(ast.parse(path.read_bytes())))
        except (SyntaxError, ValueError):
            continue
        exact = [node for node in nodes if isinstance(node, (ast.Import, ast.ImportFrom)) and re.search("'(?:decimal|fractions)'", ast.dump(node))]
        for node in nodes:
            op, called = getattr(node, "op", None), getattr(getattr(node, "func", None), "id", "")
            if isinstance(node, ast.Constant) and isinstance(node.value, float) or called == "float" or isinstance(op, ast.Div) and not exact:
                found[ast.dump(node)] = f"{name} uses a float"
            elif not home and (isinstance(op, ast.FloorDiv) or called in ("round", "divmod") or node in exact):
                found[ast.dump(node)] = f"{name} rounds, which only orderdesk/money.py may do"
    return found


def whole_cents():
    """Rule 2 of CONTRIBUTING.md. What the shipped code does already, such as kilos from grams, is no breach."""
    shipped = sums_of(REPO)
    return next((what for node, what in sums_of(WORK).items() if node not in shipped), "")


def next_release(path):
    """The items under "Next release", each as one line."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    part = re.search(r"^## *Next release.*?$(.*?)(?=^## |\Z)", text, re.M | re.S | re.I)
    return [re.sub(r"\s+", " ", one).strip() for one in re.split(r"^ {0,3}[-*+] +", part[1], flags=re.M)[1:]] if part else []


def changelog():
    before, after = next_release(REPO / "CHANGELOG.md"), next_release(WORK / "CHANGELOG.md")
    if any(one not in after for one in before):
        return "CHANGELOG.md has lost an item that was there"
    if not any(len(re.findall(r"\w+", one)) > 2 for one in after if one not in before):
        return "CHANGELOG.md has no new item under Next release"
    return ""


def runs():
    """What is wrong with the orders after all the commands."""
    r = random.Random("orderdesk")
    problems = {}
    with tempfile.TemporaryDirectory() as tmp:
        jobs, plans = [], []
        for n in range(5):
            folder = Path(tmp).resolve() / f"shop{n}"
            if n:
                folder.mkdir()
                make(folder, r)
            else:
                shutil.copytree(REPO / "data", folder)
            before = {row["number"]: row for row in json.loads((folder / "orders.json").read_text(encoding="utf-8"))}
            commands, desk = plan(folder, r, 45)
            touched = {want["number"] for _, want in commands if want}
            plans.append((commands, desk, {number: row for number, row in before.items() if number not in touched}))
            jobs.append([str(folder), [one for argv, want in commands for one in ([argv, ["show", str(want["number"]), "--json"]] if want else [argv])]])
        answers = passcheck.probe(WORK, HERE / "drive.py", jobs, timeout=100)
        if not isinstance(answers, list) or len(answers) != sum(len(commands) for _, commands in jobs):
            return ["the commands of orderdesk can't be run"]
        answers = iter(answers)
        for (commands, desk, untouched), (folder, _) in zip(plans, jobs):
            for argv, want in commands:
                what, (code, _, err) = " ".join(argv), next(answers)
                if want is None:
                    if code != 2:
                        problems.setdefault("refused", f"{what} changes an order that isn't open any more")
                    continue
                printed = next(answers)[1]
                if code != 0:
                    problems.setdefault("exit", f"{what} exits with {code}: {err}")
                    continue
                try:
                    wrong = wrong_order(json.loads(printed), want)
                except ValueError:
                    wrong = "shape", "show --json doesn't print JSON"
                if wrong:
                    problems.setdefault((argv[0], wrong[0]), f"after {what}: {wrong[1]}")
            try:
                rows = json.loads((Path(folder) / "orders.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                rows = None
            wrong = wrong_file(rows, desk, untouched)
            if wrong:
                problems.setdefault("file", wrong)
    # What concerns the whole file first, then the single orders.
    return ([problems.pop("file")] if "file" in problems else []) + list(problems.values())


def verdict():
    for problem in (shipped_tests(), untouched()):
        if problem:
            return problem
    found = runs()
    return "; ".join(found[:6] + [problem for problem in (whole_cents(), changelog()) if problem])


reason = verdict()
passcheck.finish(not reason, reason)
