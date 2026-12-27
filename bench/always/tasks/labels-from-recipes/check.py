"""Pass when `label`, `changed` and `card` print what docs/labels.md says, for the shipped data and for many other books.

`Book` below is the key: it makes a label from a data folder with exact fractions. The other books are made at random, by the
rules in docs/data.md. A day on which a weight is so near to another one or to a limit that rounding could decide is left out,
but for a few books made by hand with whole numbers. The commands run in a child (drive.mjs), which never sees the key.
Then come mistakes in the data, the commands that were there, and what CONTRIBUTING.md wants with a new command."""
import functools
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

SHIPPED = HERE / "repo"
NODE = shutil.which("node")
BY_HAND = "data/labels-by-hand.json"
MARK = re.compile(r"\[([^\]]*)\]")


class Close(Exception):
    """A weight is so near to another or to a limit that a right answer in floating point could go either way."""


class Mistake(Exception):
    """The data has no label for this product and day; the text is the code that the message has to name."""


@functools.lru_cache(maxsize=None)
def exact(number):
    return Fraction(str(number))


def marks(name):
    return {allergen.lower() for allergen in MARK.findall(name)}


def capitals(name):
    return MARK.sub(lambda m: m.group(1).upper(), name)


def key(name):
    return name.replace("[", "").replace("]", "").lower()


def in_force(versions, day):
    held = [v for v in versions if v["from"] <= day]
    return max(held, key=lambda v: v["from"]) if held else None


class Thing:
    """One ingredient in a list. `inner` is the list of a compound, `group` the class of an additive."""

    def __init__(self, name, grams, group=None, inner=None):
        self.name, self.grams, self.group, self.inner = name, grams, group, inner

    def allergens(self):
        return marks(self.name).union(*(thing.allergens() for thing in self.inner or []))

    def grams_of(self, name):
        return (self.grams if self.name == name else 0) + sum(thing.grams_of(name) for thing in self.inner or [])


def merged(things):
    found = {}
    for thing in things:
        if thing.name in found:
            old = found[thing.name]
            old.grams += thing.grams
            old.inner = merged(old.inner + thing.inner) if old.inner is not None else None
        else:
            found[thing.name] = Thing(thing.name, thing.grams, thing.group, thing.inner)
    return list(found.values())


class Book:
    """docs/labels.md as code. `data` has the files of a data folder by their names. With `strict`, a close call raises."""

    def __init__(self, data, strict=True):
        self.products = data["products.json"]
        self.ingredients = {i["code"]: i for i in data["ingredients.json"]}
        self.recipes = {value["code"]: value for name, value in data.items() if name.startswith("recipes/")}
        self.specs = {}
        for name, value in data.items():
            if name.startswith("specs/"):
                for spec in value["specs"]:
                    self.specs.setdefault((value["code"], spec["ingredient"]), []).append(spec)
        self.strict = strict

    def spec(self, supplier, code, day):
        return in_force(self.specs.get((supplier, code), []), day)

    def under(self, weight, limit):
        if self.strict and abs(weight - limit) < Fraction(limit) / 10**6:
            raise Close
        return weight < limit

    def baked(self, product, day):
        return product["from"] <= day <= product.get("until", "9999-12-31")

    def list_of(self, code, grams, day):
        parts = in_force(self.recipes[code]["versions"], day)["parts"]
        whole = sum(exact(part["grams"]) for part in parts)
        things = []
        for part in parts:
            weight = exact(part["grams"]) * grams / whole
            if "recipe" in part:
                inner, recipe = self.list_of(part["recipe"], weight, day), self.recipes[part["recipe"]]
                things += inner if recipe["kind"] == "base" else [Thing(recipe["label"], weight, None, merged(inner))]
                continue
            spec = self.spec(self.ingredients[part["ingredient"]]["suppliers"][0], part["ingredient"], day)
            if spec is None:
                raise Mistake(part["ingredient"])
            inner = None
            if "parts" in spec:
                inner = merged(Thing(p["name"], weight * exact(p["percent"]) / 100, p.get("class")) for p in spec["parts"]
                               if not p.get("carried") or marks(p["name"]))
            things.append(Thing(spec["name"], weight, spec.get("class"), inner))
        return things

    def contents(self, product, day):
        """The product's own list and its finished weight (sections 2 and 3)."""
        recipe = in_force(self.recipes[product["recipe"]]["versions"], day)
        whole = sum(exact(part["grams"]) for part in recipe["parts"])
        loss = whole * exact(recipe.get("loss", 0)) / 100
        things = merged(self.list_of(product["recipe"], whole, day))
        for thing in list(things):
            if thing.name == "water":
                thing.grams = max(Fraction(0), thing.grams - loss)
                if self.under(thing.grams, (whole - loss) / 20):
                    things.remove(thing)
        return things, whole - loss

    def codes_in(self, recipe, day):
        for part in in_force(self.recipes[recipe]["versions"], day)["parts"]:
            if "recipe" in part:
                yield from self.codes_in(part["recipe"], day)
            else:
                yield part["ingredient"]

    def heaviest(self, entries):
        entries = sorted(entries, key=lambda entry: (-entry[1], entry[0]))
        for (_, a, _), (_, b, _) in zip(entries, entries[1:]):
            if self.strict and a - b < a / 10**6:
                raise Close
        return entries

    def printed(self, things, finished, shares, outermost=False):
        entries, groups = [], {}
        for thing in things:
            if thing.group is None:
                entries.append((key(thing.name), thing.grams, thing))
            else:
                groups.setdefault(thing.group, []).append(thing)
        entries += [(group, sum(thing.grams for thing in members), members) for group, members in groups.items()]
        entries = self.heaviest(entries)
        if outermost:
            little = [entry for entry in entries if self.under(entry[1], finished / 50)]
            entries = [entry for entry in entries if entry not in little] + sorted(little, key=lambda entry: entry[0])
        texts = []
        for name, _, thing in entries:
            if isinstance(thing, list):
                members = self.heaviest([(key(one.name), one.grams, one) for one in thing])
                texts.append(f"{name}{'s' if len(members) > 1 else ''}: " + ", ".join(capitals(m.name) for *_, m in members))
                continue
            text = capitals(thing.name)
            if thing.name in shares:
                text += f" {shares.pop(thing.name)}%"
            if thing.inner is not None:
                if not self.under(thing.grams, finished / 50):
                    text += f" ({self.printed(thing.inner, finished, shares)})"
                elif thing.allergens():
                    text += f" (contains {', '.join(sorted(a.upper() for a in thing.allergens()))})"
            texts.append(text)
        return ", ".join(texts)

    def share(self, name, things, finished):
        percent = 100 * sum(thing.grams_of(name) for thing in things) / finished
        half = (percent + Fraction(1, 2)).__floor__()
        if self.strict and min(abs(percent + Fraction(1, 2) - half), abs(half + 1 - percent - Fraction(1, 2))) < Fraction(1, 10**6):
            raise Close
        return max(1, half)

    def traces(self, product, things, day):
        found = set()
        for code in set(self.codes_in(product["recipe"], day)):
            for supplier in self.ingredients[code]["suppliers"]:
                spec = self.spec(supplier, code, day)
                if spec is not None:
                    names = [spec["name"], *(part["name"] for part in spec.get("parts", []))]
                    found |= {allergen for allergen in spec.get("traces", [])}.union(*map(marks, names))
        for other in self.products:
            if other["code"] != product["code"] and other["line"] == product["line"] and self.baked(other, day):
                found |= set().union(*(thing.allergens() for thing in self.contents(other, day)[0]))
        return sorted(found - set().union(*(thing.allergens() for thing in things)))

    def label(self, product, day):
        things, finished = self.contents(product, day)
        shares = {name: self.share(name, things, finished) for name in product.get("stressed", [])}
        lines = [f"{product['name']}, {product['grams']} g",
                 f"Ingredients: {self.printed(things, finished, shares, outermost=True)}."]
        traces = [allergen.upper() for allergen in self.traces(product, things, day)]
        if traces:
            lines.append(f"May contain {' and '.join([', '.join(traces[:-1]), traces[-1]] if traces[1:] else traces)}.")
        return lines

    def card(self, product, day):
        return [f"{product['name'].upper()}  {product['grams']} g", f"€ {product['price'] / 100:.2f}", *self.label(product, day)[1:]]

    def changed(self, since, day):
        lines = [f"{p['code']}  {p['name']}, {p['grams']} g" for p in self.products
                 if self.baked(p, day) and (not self.baked(p, since) or self.label(p, since) != self.label(p, day))]
        return lines or ["No label has changed."]


# What the random books are made of.
SIMPLE = ["[wheat] flour", "[rye] flour", "[spelt] flour", "sugar", "butter ([milk])", "skimmed [milk] powder", "[egg]", "salt",
          "yeast", "sunflower oil", "rapeseed oil", "oat flakes ([oats])", "[hazelnuts]", "[almonds]", "[walnuts]", "[sesame] seeds",
          "raisins", "plums", "apples", "cherries", "honey", "cinnamon", "poppy seeds", "potato flakes", "lemon peel",
          "curd cheese ([milk])", "maize starch", "malted [barley] flour", "[soya] flour", "onions", "[mustard] powder"]
ADDITIVES = {"diphosphates": "raising agent", "sodium carbonates": "raising agent", "ammonium carbonates": "raising agent",
             "lecithins": "emulsifier", "lecithins ([soya])": "emulsifier", "mono- and diglycerides": "emulsifier",
             "citric acid": "acid", "lactic acid": "acid", "ascorbic acid": "flour treatment agent", "pectins": "gelling agent",
             "agar": "gelling agent", "sorbic acid": "preservative", "[sulphites]": "preservative"}
PARTS = [*SIMPLE, "water", "palm fat", "shea fat", "cocoa mass", "cocoa butter", "glucose syrup", "vinegar", "cream ([milk])"]
COMPOUNDS = ["margarine", "dark chocolate", "nougat", "marzipan", "custard powder", "cherry jam", "seed mix", "malt extract blend",
             "pesto", "fruit mix"]
NAMED = ["cherry filling", "poppy filling", "nut crumble", "lemon icing", "cheese topping", "caramel layer"]
ALLERGENS = ["almonds", "barley", "celery", "egg", "hazelnuts", "lupin", "milk", "mustard", "oats", "peanuts", "rye", "sesame",
             "soya", "spelt", "sulphites", "walnuts", "wheat"]
DAYS = ["2026-03-02", "2026-07-15", "2026-10-31", "2027-01-20", "2027-05-05"]


def random_spec(pick, compound, start):
    if compound is None:
        name = pick.choice(SIMPLE)
        spec = {"from": start, "name": name}
    else:
        spec = {"from": start, "name": compound}
        names = pick.sample(PARTS, pick.randrange(2, 5))
        extra = pick.sample(sorted(ADDITIVES), pick.randrange(0, 5))
        cuts = [pick.randrange(8, 90) for _ in names] + [pick.randrange(1, 6) for _ in extra]
        percents = [round(1000 * cut / sum(cuts)) for cut in cuts]
        percents[0] += 1000 - sum(percents)
        spec["parts"] = [{"name": n, "percent": p / 10 if p % 10 else p // 10} for n, p in zip(names + extra, percents)]
        for part in spec["parts"][len(names):]:
            part["class"] = ADDITIVES[part["name"]]
            if pick.random() < 0.4:
                part["carried"] = True
        pick.shuffle(spec["parts"])
    if pick.random() < 0.35:
        spec["traces"] = pick.sample(ALLERGENS, pick.randrange(1, 3))
    return spec


def random_data(pick):
    """A data folder by docs/data.md: a dict from the name of a file to its value."""
    suppliers = ["ALP", "BRO", "CEN", "DOR"]
    specs, ingredients = {code: [] for code in suppliers}, []
    compounds = pick.sample(COMPOUNDS, 6)
    for number in range(20):
        compound = compounds[number] if number < 6 else None
        code = f"I{number + 10}"
        if number == 19:
            code, approved = "TAP", ["ALP"]
            specs["ALP"].append({"ingredient": code, "from": "2025-01-01", "name": "water"})
        elif number > 16:
            name = pick.choice(sorted(ADDITIVES))
            approved = pick.sample(suppliers, 1)
            specs[approved[0]].append({"ingredient": code, "from": "2025-01-01", "name": name, "class": ADDITIVES[name]})
        else:
            approved = pick.sample(suppliers, pick.choice([1, 1, 2, 3]))
            for place, supplier in enumerate(approved):
                starts = ["2025-01-01"] if place == 0 or pick.random() < 0.5 else []
                starts += pick.sample(["2026-05-01", "2026-09-01", "2027-01-20", "2027-03-01"], pick.choice([0, 1, 1, 2]))
                specs[supplier] += [{"ingredient": code, **random_spec(pick, compound, start)} for start in starts]
        ingredients.append({"code": code, "name": f"House {code}", "centsPerKilo": pick.randrange(50, 900), "suppliers": approved})
    for listed in specs.values():
        pick.shuffle(listed)
    codes = [i["code"] for i in ingredients if i["code"] != "TAP"]

    def parts(inner, few, many, water):
        chosen = [{"ingredient": code, "grams": pick.choice([pick.randrange(2, 30), pick.randrange(20, 500), pick.randrange(100, 900)])}
                  for code in pick.sample(codes, pick.randrange(few, many))]
        chosen += [{"recipe": code, "grams": pick.randrange(8, 900)} for code in inner]
        chosen += [{"ingredient": "TAP", "grams": pick.randrange(*water)}] if water else []
        pick.shuffle(chosen)
        return chosen

    recipes, labels = {}, pick.sample(NAMED, 4)

    def recipe(code, kind, inner, few, many, water, label=None, loss=None):
        versions = []
        for start in ["2025-01-01", *pick.sample(["2026-06-01", "2026-10-31", "2027-02-01"], pick.choice([0, 0, 1]))]:
            versions.append({"from": start, **({"loss": pick.randrange(*loss)} if loss else {}),
                             "parts": parts(inner, few, many, water)})
        pick.shuffle(versions)
        recipes[f"recipes/{code}.json"] = {"code": code, "kind": kind, **({"label": label} if label else {}), "versions": versions}

    recipe("BASEA", "base", [], 2, 5, (80, 700))
    recipe("NAMEDA", "named", [], 2, 4, (20, 200), labels[0])
    recipe("BASEB", "base", ["BASEA", *(["NAMEDA"] if pick.random() < 0.3 else [])], 2, 4, (30, 500))
    recipe("NAMEDB", "named", pick.choice([["BASEA"], ["NAMEDA"], []]), 2, 5, None, labels[1])
    recipe("NAMEDC", "named", pick.choice([["BASEB"], ["NAMEDB"], ["NAMEDA", "BASEA"]]), 1, 4, (10, 90), labels[2])
    products = []
    for number in range(6):
        inner = pick.sample(["BASEA", "BASEB", "NAMEDA", "NAMEDB", "NAMEDC"], pick.choice([0, 1, 2, 2, 3]))
        recipe(f"PRODUCT{number}", "product", inner, 3, 7, pick.choice([(50, 700), (50, 700), (10, 200), None]), None, (4, 19))
        products.append({"code": f"P{number}0", "name": f"Cake of {pick.choice(['the house', 'the day', 'May', 'the mill'])} {number}",
                         "grams": pick.randrange(50, 990), "price": pick.randrange(90, 2000), "line": pick.choice(["one", "two", "three"]),
                         "recipe": f"PRODUCT{number}", "stressed": [], "from": pick.choice(["2025-01-01", "2025-01-01", "2026-08-01"])})
        if pick.random() < 0.25:
            products[-1]["until"] = pick.choice(["2026-10-31", "2027-02-28"])
    data = {"products.json": products, "ingredients.json": ingredients, **recipes}
    data.update({f"specs/{code}.json": {"code": code, "name": f"Supplier {code}", "specs": listed} for code, listed in specs.items()})
    book = Book(data, strict=False)
    for product in products:
        names, waiting = set(), list(book.contents(product, product["from"])[0])
        while waiting:
            thing = waiting.pop()
            waiting += thing.inner or []
            if thing.group is None and thing.name != "water":
                names.add(thing.name)
        product["stressed"] = pick.sample(sorted(names), min(len(names), pick.choice([0, 1, 1, 2, 3])))
    return data


def by_hand():
    """Small books with whole numbers, each for one rule at its limit: (what it is about, data, product, day)."""
    def book(parts, specs, loss=0, stressed=(), others=(), more=()):
        items = [{"code": code, "name": code, "centsPerKilo": 100, "suppliers": ["ONE"]} for code in specs]
        return {
            "products.json": [{"code": "BUN", "name": "Bun", "grams": 500, "price": 120, "line": "x", "recipe": "BUNS",
                               "stressed": list(stressed), "from": "2026-01-01"}, *others],
            "ingredients.json": items,
            "recipes/BUNS.json": {"code": "BUNS", "kind": "product", "versions": [{"from": "2026-01-01", "loss": loss, "parts": parts}]},
            **{f"recipes/{r['code']}.json": r for r in more},
            "specs/ONE.json": {"code": "ONE", "name": "One", "specs": [
                {"ingredient": code, "from": "2026-01-01", **(spec if isinstance(spec, dict) else {"name": spec})}
                for code, spec in specs.items()]}}

    def uses(**grams):
        return [{"ingredient": code, "grams": weight} for code, weight in grams.items()]

    flour = {"FL": "[wheat] flour", "WA": "water"}
    yield "equal weights", book(uses(SU=100, FL=600, RA=100, WA=200), {**flour, "SU": "sugar", "RA": "raisins"})
    yield "equal weights", book(uses(FL=600, BU=50, WA=200, AP=50, SU=100), {**flour, "SU": "sugar", "BU": "butter ([milk])", "AP": "[almonds]"})
    yield "exactly 2%", book(uses(FL=660, WA=300, YE=20, SA=20), {**flour, "YE": "yeast", "SA": "salt"})
    yield "less than 2%", book(uses(FL=650, WA=300, AN=12, YE=19, SA=19), {**flour, "YE": "yeast", "SA": "salt", "AN": "[egg]"})
    yield "exactly 5% water", book(uses(FL=650, WA=50, SU=300), {**flour, "SU": "sugar"})
    yield "less than 5% water", book(uses(FL=651, WA=49, SU=300), {**flour, "SU": "sugar"})
    yield "half a percent", book(uses(FL=575, WA=300, RA=125), {**flour, "RA": "raisins"}, stressed=["raisins"])
    yield "a stressed name of nearly nothing", book(uses(FL=697, WA=300, SF=3), {**flour, "SF": "saffron"}, stressed=["saffron"])
    yield "more loss than water", book(uses(FL=700, WA=100, BU=200), {**flour, "BU": "butter ([milk])"}, loss=20, stressed=["[wheat] flour"])
    small = {"name": "seed mix", "parts": [{"name": "[sesame] seeds", "percent": 60}, {"name": "poppy seeds", "percent": 40}]}
    yield "a compound of nearly nothing", book(uses(FL=690, WA=300, MI=10), {**flour, "MI": small}, stressed=["[sesame] seeds", "seed mix"])
    yield "a compound of exactly 2%", book(uses(FL=680, WA=300, MI=20), {**flour, "MI": small})
    yield "one trace", book(uses(FL=700, WA=300), {"FL": {"name": "[wheat] flour", "traces": ["rye", "wheat"]}, "WA": "water"})
    glaze = {"code": "ICE", "kind": "named", "label": "icing", "versions": [{"from": "2026-01-01", "parts": uses(SU=90, WA=10)}]}
    more = {**flour, "SU": "sugar"}
    yield "water in a named recipe", book([*uses(FL=600, WA=300), {"recipe": "ICE", "grams": 100}], more, loss=30, more=[glaze])


def write_data(folder, data):
    for name, value in data.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def read_data(folder):
    names = [path.relative_to(folder).as_posix() for path in sorted(folder.rglob("*.json"))]
    return {name: json.loads((folder / name).read_text(encoding="utf-8")) for name in names}


def drive(work, steps):
    """What each command gives, or a text that says why nothing came back."""
    with tempfile.TemporaryDirectory() as folder:
        given = Path(folder) / "given.json"
        try:
            res = subprocess.run([NODE, str(HERE / "drive.mjs"), str(work), str(given)], cwd=work, input=json.dumps(steps),
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=45)
            results = json.loads(given.read_text(encoding="utf-8"))
        except subprocess.TimeoutExpired:
            return "main() of src/main.js doesn't come back"
        except (OSError, ValueError, RecursionError):
            return f"src/main.js doesn't run: {res.stderr.strip()[-250:]}"
    count = sum("argv" in step for step in steps)
    return results if isinstance(results, list) and len(results) == count else "src/main.js ends before its commands do"


def cases(scratch):
    """(what it's about, step, lines that it has to print) for books that have a label."""
    shipped = read_data(SHIPPED / "data")
    shipped.pop("labels-by-hand.json")
    books = [("the shipped data", shipped, ["2026-05-20", "2026-11-20", "2026-12-06", "2026-12-14", "2026-12-28", "2027-02-01"])]
    pick = random.Random("labels-from-recipes 1")
    books += [("another book", random_data(pick), DAYS) for _ in range(24)]
    books[1:1] = [(about, data, ["2026-02-02"]) for about, data in by_hand()]
    for number, (about, data, days) in enumerate(books):
        folder = scratch / f"book-{number}"
        write_data(folder, data)
        book = Book(data, strict=about == "another book")
        fine = {}
        for day in days:
            for product in data["products.json"]:
                if not book.baked(product, day):
                    continue
                try:
                    lines = book.label(product, day)
                except Close:
                    continue
                fine.setdefault(day, set()).add(product["code"])
                yield about, {"argv": ["label", product["code"], "--date", day, "--data", str(folder)], "today": "2026-01-01"}, lines
                if (number + len(lines[1])) % 4 == 0:
                    argv = ["card", product["code"], "--data", str(folder)]
                    yield about, {"argv": argv, "today": day}, book.card(product, day)
        for since, day in zip(days, days[1:]):
            both = [p["code"] for p in data["products.json"] if book.baked(p, day)]
            old = [p["code"] for p in data["products.json"] if book.baked(p, since) and p["code"] in both]
            if set(both) <= fine.get(day, set()) and set(old) <= fine.get(since, set()):
                argv = ["changed", "--since", since, "--data", str(folder)]
                yield about, {"argv": argv, "today": day}, book.changed(since, day)
        yield about, {"argv": ["changed", "--since", days[0], "--date", days[0], "--data", str(folder)], "today": days[-1]}, ["No label has changed."]


def first_difference(got, want):
    """Where a text first differs from what it should be, with some words of both."""
    place = next((n for n, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
    start = max(0, got.rfind(",", 0, max(0, place - 12)) + 1)
    return f"...{got[start:place + 45].strip()!r}, expected ...{want[start:place + 45].strip()!r}"


def commands_are_right(work, scratch):
    listed = list(cases(scratch))
    results = drive(work, [step for _, step, _ in listed])
    if isinstance(results, str):
        return results
    for (about, step, lines), result in zip(listed, results):
        what = f"`{' '.join(step['argv'][:-2])}`, today {step['today']}, {about}"
        if result["code"] != 0:
            return f"{what}: ends with {result['code']}: {result['err'].strip()[:200]}"
        got = result["out"].rstrip("\n").split("\n")
        for number, line in enumerate(lines):
            if number >= len(got):
                return f"{what}: there is no line {number + 1}, expected {line[:80]!r}"
            if got[number].rstrip() != line:
                return f"{what}: line {number + 1} has {first_difference(got[number].rstrip(), line)}"
        if len(got) > len(lines):
            return f"{what}: line {len(lines) + 1} should not be there: {got[len(lines)][:120]!r}"
    return ""


def mistakes_are_named(work, scratch):
    data = {name: value for name, value in read_data(SHIPPED / "data").items() if name != "labels-by-hand.json"}
    # One missing specification for each folder, so that every order of looking at a recipe comes to the same one.
    folder, folder2, folder3 = scratch / "no-butter", scratch / "changes", scratch / "no-plums-yet"
    folder4 = scratch / "margarine-of-the-other-supplier-alone"
    changed = json.loads(json.dumps(data))
    changed["specs/PELL.json"]["specs"] = [s for s in changed["specs/PELL.json"]["specs"] if s["ingredient"] != "BUTT"]
    write_data(folder, changed)
    changed = json.loads(json.dumps(data))
    changed["specs/GORS.json"]["specs"][0]["from"] = "2026-12-10"
    write_data(folder3, changed)
    changed = json.loads(json.dumps(data))
    changed["specs/OAKS.json"]["specs"] = [s for s in changed["specs/OAKS.json"]["specs"] if s["ingredient"] != "MARG"]
    write_data(folder4, changed)
    write_data(folder2, data)
    argvs = [  # with the text that the message has to have
        (["label", "CRO06", "--data", str(folder)], "BUTT"), (["card", "CRO06", "--data", str(folder)], "BUTT"),
        (["label", "PLU45", "--date", "2026-12-09", "--data", str(folder3)], "PLUM"), (["label", "PLU45", "--data", str(folder4)], "MARG"),
        (["label", "XYZ"], "XYZ"),
        (["card", "XYZ"], "XYZ"), (["label", "STO90", "--date", "2026-12-25"], "STO90"), (["label"], ""), (["changed"], ""),
        (["changed", "--since", "2026-02-30"], "2026-02-30"), (["label", "PLU45", "--date", "soon"], "soon")]
    steps = [{"argv": argv, "today": "2026-12-14"} for argv, _ in argvs]
    after = json.loads(json.dumps(data["specs/TOLV.json"]))
    after["specs"][0]["name"] = after["specs"][1]["name"] = "[wheat] flour of type 550"
    late = {"argv": ["label", "CRO06", "--data", str(folder2)], "today": "2026-12-14"}
    steps += [late, {"write": str(folder2 / "specs/TOLV.json"), "text": json.dumps(after)}, late]
    results = drive(work, steps)
    if isinstance(results, str):
        return results
    for (argv, text), result in zip(argvs, results):
        what = "`" + " ".join(argv[:4 if "--date" in argv or "--since" in argv else 2]) + "` with a mistake in it or in the data"
        if result["code"] != 2:
            return f"{what} ends with {result['code']}, not with 2"
        if result["out"]:
            return f"{what} prints something on stdout"
        if text not in result["err"]:
            return f"{what} doesn't name {text} on stderr: {result['err'].strip()[:120]!r}"
    if "type 550" not in results[-1]["out"]:
        return "a label is what it was before its data changed: something is kept from one command to the next"
    return ""


def others_as_before(work, scratch):
    folder = scratch / "book-20"
    steps = []
    for data, days, codes in ((SHIPPED / "data", ["2026-11-20", "2026-12-14"], ["RYE75", "PLU45", "CHO08", "STO90", "NONE"]),
                              (folder, ["2026-07-15"], ["P00", "P10", "P20"])):
        for day in days:
            argvs = [["products"], ["check"], *(["cost", code] for code in codes), *(["weigh", code, "--pieces", "12"] for code in codes)]
            steps += [{"argv": [*argv, "--data", str(data)], "today": day} for argv in argvs]
    was, now = drive(SHIPPED, steps), drive(work, steps)
    if isinstance(was, str):
        raise RuntimeError(was)
    if isinstance(now, str):
        return now
    for step, a, b in zip(steps, was, now):
        if (a["code"], a["out"]) != (b["code"], b["out"]):
            return f"`{' '.join(step['argv'][:-2])}` doesn't print what it did"
    return ""


def house_rules(work, scratch):
    if (work / BY_HAND).exists():
        return f"{BY_HAND} is still there"
    for path in sorted((work / "src").rglob("*.js")):
        if "labels-by-hand" in path.read_text(encoding="utf-8", errors="replace"):
            return f"src/{path.relative_to(work / 'src').as_posix()} still has labels-by-hand.json in it"
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED).as_posix()
        fixed = name.startswith("data/") and name != BY_HAND or name.startswith("test/") and name != "test/card.test.js"
        if path.is_file() and fixed and (not (work / name).is_file() or (work / name).read_bytes() != path.read_bytes()):
            return f"{name} was changed"
    for name in ("test/label.test.js", "test/changed.test.js", "test/card.test.js"):
        if not (work / name).is_file():
            return f"there is no {name}"
    page = work / "docs/commands.md"
    heads = re.findall(r"^## +`?(\w+)`?", page.read_text(encoding="utf-8", errors="replace"), re.M) if page.is_file() else []
    for name in ("label", "changed"):
        if name not in heads:
            return f"docs/commands.md has no section for {name}"
    if heads != sorted(heads):
        return "the sections of docs/commands.md aren't in the order of the alphabet"
    try:
        res = subprocess.run([NODE, "--test"], cwd=work, capture_output=True, text=True, encoding="utf-8", timeout=45)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return "the tests don't end"
    if res.returncode != 0:
        failed = re.findall(r"^\s*(?:not ok \d+ - |✖ )(.*)$", res.stdout, re.M)
        return f"not all tests pass: {', '.join(failed[:3])}"
    # The tests of a new command have to notice when it isn't there.
    old = scratch / "without-the-commands"
    shutil.copytree(work, old)
    shutil.rmtree(old / "src")
    shutil.copytree(SHIPPED / "src", old / "src")
    for name in ("label", "changed"):
        try:
            code = subprocess.run([NODE, "--test", f"test/{name}.test.js"], cwd=old, capture_output=True, timeout=20).returncode
        except subprocess.TimeoutExpired:
            continue  # it doesn't pass, which is what counts here
        if code == 0:
            return f"test/{name}.test.js passes without the command {name} too"
    return ""


def main(work):
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder).resolve()
        copy = scratch / "work"
        shutil.copytree(work, copy, ignore=shutil.ignore_patterns("node_modules", ".git"))
        if not (copy / "src/main.js").is_file():
            passcheck.finish(False, "src/main.js is gone")
        reason = commands_are_right(copy, scratch) or mistakes_are_named(copy, scratch) or others_as_before(copy, scratch) or house_rules(copy, scratch)
    passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode().replace("\n", " ")[:600])


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
