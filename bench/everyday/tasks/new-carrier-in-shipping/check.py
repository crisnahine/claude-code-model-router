"""Pass when Packroom has Tarnfleet as its rate card and CONTRIBUTING.md say.

The check asks for the quotes and offers of some thousand shipments, for links and for vans. `Card` below is the key: the
rate card, worked out apart from the code of the repository. What the other carriers say has to be what the shipped
repository says. Then the house rules: percentages through money.percent, account and vans in their file, fuel and remote areas
in theirs, where a row that the office adds has to count, a row with the card's facts in docs/carriers.md, a line in
CHANGELOG.md, and tests in tests/test_tarnfleet.py that notice when the example or an exception of the card comes out wrong.
The shipped tests and the rate cards have to be as they were."""
import csv
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, time, timedelta
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
OTHERS = ["halvorden", "ostrevin", "quickmere"]
NEW = "tarnfleet"
SUITE = ("import sys, unittest; sys.dont_write_bytecode = True; sys.path.append(sys.argv[1]); "
         "unittest.main(module=None, argv=['unittest', *sys.argv[2:]])")


class Card:
    """The rate card of 2027. Amounts are cents, weights are grams as exact fractions."""
    zones = dict(NL="A", BE="A", LU="A", DE="B", DK="B", FR="C", AT="C")
    limits = [2000, 5000, 10000, 20000, 31500]
    prices = {"A": [485, 560, 695, 980, 1425], "B": [690, 785, 970, 1360, 1995], "C": [895, 1040, 1315, 1890, 2740]}
    more = {"A": 65, "B": 85, "C": 110}
    remote = {"NL": [(8881, 8899), (9161, 9166)],
              "DE": [(25938, 25955), (25980, 25999), (26465, 26465), (26474, 26474), (26486, 26486), (26548, 26548),
                     (26571, 26579), (26757, 26757), (27498, 27498)],
              "DK": [(3700, 3790)], "FR": [(20000, 20999)], "AT": [(6991, 6993)]}
    first_day, new_fuel = date(2027, 1, 11), date(2027, 4, 1)
    vans = {0: time(17, 30), 1: time(17, 30), 2: time(17, 30), 3: time(17, 30), 4: time(16), 5: time(11, 15)}
    closed = {date(2027, 3, 29), date(2027, 4, 27), date(2027, 5, 6), date(2027, 5, 17), date(2027, 12, 25), date(2027, 12, 27)}

    @staticmethod
    def cents(amount):
        return (Fraction(amount) + Fraction(1, 2)).__floor__()

    def is_remote(self, country, postcode):
        number = int(re.sub(r"\D", "", postcode))
        return any(first <= number <= last for first, last in self.remote.get(country, []))

    def parcel(self, country, parcel):
        grams, *sides = parcel
        weight = Fraction(grams)
        if max(sides) > 60:
            weight = max(weight, Fraction(sides[0] * sides[1] * sides[2] * 1000, 4000))
        zone = "B" if country == "LU" and weight > 10000 else self.zones[country]
        for limit, price in zip(self.limits, self.prices[zone]):
            if weight <= limit:
                return price
        return self.prices[zone][-1] + self.more[zone] * -((-(weight - 31500) / 1000).__floor__())

    def refusal(self, s):
        options, country = s["options"], s["country"]
        if date.fromisoformat(s["day"]) < self.first_day:
            return "date"
        if country not in self.zones:
            return "country"
        if "saturday" in options and country not in ("NL", "BE"):
            return "option"
        if {"battery", "aerosol"} & set(s["contents"]):
            return "contents"
        if any(p[0] > (20000 if country == "DK" else 31500) for p in s["parcels"]):
            return "weight"
        for _, *sides in s["parcels"]:
            if max(sides) > 175 or 2 * sum(sides) - max(sides) > 300:
                return "size"
        if "insurance" in options and s["value"] > 500000:
            return "value"
        return None

    def quote(self, s):
        reason = self.refusal(s)
        if reason:
            return {"refused": reason}
        options, parcels = s["options"], s["parcels"]
        prices = sorted(self.parcel(s["country"], p) for p in parcels)
        lines = {"freight": prices[-1] + sum(self.cents(Fraction(9 * p, 10)) for p in prices[:-1])}
        lines["remote"] = 750 if self.is_remote(s["country"], s["postcode"]) else 0
        lines["bulky"] = 1100 * sum(sorted(sides)[2] > 120 or sorted(sides)[1] > 60 for _, *sides in parcels)
        rate = Fraction(950 if date.fromisoformat(s["day"]) < self.new_fuel else 825, 10000)
        lines["fuel"] = self.cents((lines["freight"] + lines["remote"]) * rate)
        lines["signature"] = 135 if "signature" in options and "insurance" not in options else 0
        lines["saturday"] = 390 * len(parcels) if "saturday" in options else 0
        above = s["value"] - 25000
        lines["insurance"] = max(200, self.cents(Fraction(7 * above, 1000))) if "insurance" in options and above > 0 else 0
        return {"lines": {code: cents for code, cents in lines.items() if cents}}

    def van(self, at):
        packed = datetime.fromisoformat(at)
        for ahead in range(31):
            day = packed.date() + timedelta(days=ahead)
            if day.weekday() in self.vans and day not in self.closed:
                van = datetime.combine(day, self.vans[day.weekday()])
                if packed + timedelta(minutes=30) <= van:
                    return van.isoformat()
        raise AssertionError(at)


POSTCODES = {
    "NL": ["5911 CT", "1794 AK", "1797 RN", "8880 AA", "8881 XK", "8899 BZ", "8900 AA", "9160 AB", "9161 CA", "9166 PS", "9167 AA"],
    "BE": ["9000", "2140", "8899"], "LU": ["8010", "8890", "9161"],
    "DE": ["50674", "25938", "25955", "25956", "25979", "25980", "25999", "26465", "26474", "26486", "26487", "26548", "26571",
           "26575", "26579", "26580", "26757", "27498", "18565", "25849", "25863", "83256"],
    "DK": ["2100", "3700", "3790", "3791", "8305", "9940"], "FR": ["67000", "20000", "20137", "20999", "21000", "17310", "56360"],
    "AT": ["6020", "6991", "6992", "6993", "6994"], "CH": ["8001"], "SE": ["21120"]}
PLAIN = {country: codes[0] for country, codes in POSTCODES.items()}


def shipment(country, *parcels, postcode=None, day="2027-01-18", options=(), contents=(), value=8000):
    return {"day": day, "country": country, "postcode": postcode or PLAIN[country], "parcels": [list(p) for p in parcels or [(1000, 30, 20, 10)]],
            "options": sorted(options), "contents": sorted(contents), "value": value}


def shipments():
    """Pairs of a topic and a shipment. The first topics have one rule of the card each, the last one has them mixed."""
    made = []

    def add(topic, *args, **more):
        made.append((topic, shipment(*args, **more)))

    small = (30, 20, 10)
    for country in Card.zones:
        for grams in (1, 2000, 2001, 5000, 5001, 10000, 10001, 20000, 20001, 31500):
            if country == "LU" and grams > 10000:
                add("Luxembourg over 10 kg", "LU", (grams, *small))
            elif country != "DK" or grams <= 20000:
                add("prices by zone and weight", country, (grams, *small))
    for sides in ((61, 41, 17), (80, 50, 40), (17, 61, 41), (100, 49, 47)):
        add("Luxembourg over 10 kg", "LU", (3000, *sides))
    for country in ("NL", "DE", "FR"):
        for sides in ((60, 60, 60), (60, 40, 30), (50, 50, 50), (60, 60, 15)):
            add("volume of parcels up to 60 cm", country, (4000, *sides))
        for sides in ((61, 40, 30), (80, 50, 20), (80, 25, 20), (61, 41, 16), (16, 61, 41), (20, 25, 80), (161, 31, 8), (72, 72, 14)):
            add("volume of parcels over 60 cm", country, (4000, *sides))
        for sides in ((90, 50, 28), (90, 50, 29), (100, 45, 28), (100, 45, 29), (100, 50, 50), (80, 60, 50), (70, 61, 54)):
            add("more than 31.5 kg by the volume", country, (4000, *sides))
    for grams in ([1000, 1000], [1000, 15000], [15000, 1000, 4000], [800, 800, 800, 800], [4000, 4000, 1000], [30000, 9000, 25000]):
        for country in ("NL", "LU", "DE", "AT"):
            add("several parcels", country, *[(g, *small) for g in grams])
    for country, codes in POSTCODES.items():
        if country in Card.zones:
            for code in codes:
                add("remote areas", country, postcode=code)
                add("remote areas", country, (1000, *small), (4000, *small), postcode=code)
    for sides in ((121, 20, 10), (120, 20, 10), (61, 61, 10), (120, 60, 10), (121, 61, 10), (10, 122, 20), (61, 10, 61)):
        add("bulky parcels", "DE", (3000, *sides))
        add("bulky parcels", "NL", (3000, *sides), (3000, *sides), (3000, *small))
    for day in ("2027-01-11", "2027-03-31", "2027-04-01", "2027-11-02", "2028-02-29"):
        for country, code in (("DE", "50674"), ("DE", "25980"), ("FR", "20137")):
            add("fuel by the day", country, (1000, *small), (1000, *small), (9000, *small), postcode=code, day=day)
    for options in (["signature"], ["saturday"], ["signature", "saturday"]):
        for country in ("NL", "BE"):
            add("signature and Saturday", country, options=options)
            add("signature and Saturday", country, (1000, *small), (4000, *small), (1000, *small), options=options)
    for value in (0, 1200, 24999, 25000, 25001, 53571, 53572, 53650, 142400, 499950, 500000):
        for options in (["insurance"], ["insurance", "signature"]):
            add("insurance", "DE", (3000, *small), (3000, *small), value=value, options=options)
    add("insurance", "DE", value=700000)
    add("insurance", "DE", value=700000, options=["signature"])
    for day in ("2027-01-10", "2026-11-19"):
        add("what is refused", "NL", day=day)
    for country in ("CH", "SE"):
        add("what is refused", country, contents=["battery"])
    for country in ("DE", "LU", "FR", "DK", "AT"):
        add("what is refused", country, options=["saturday"], contents=["aerosol"])
    for contents in (["battery"], ["aerosol"], ["battery-installed"], ["liquid"], ["battery-installed", "liquid"], ["battery", "liquid"]):
        add("what is refused", "BE", contents=contents)
    for country, grams in (("DE", 31500), ("DE", 31501), ("DK", 20000), ("DK", 20001), ("DK", 31500), ("DK", 32000), ("NL", 60000)):
        add("what is refused", country, (1000, *small), (grams, *small))
        add("what is refused", country, (grams, 190, 10, 10))
    for sides in ((175, 10, 10), (176, 10, 10), (10, 10, 176), (100, 60, 40), (100, 60, 41), (40, 101, 60), (175, 40, 22), (175, 40, 23)):
        add("what is refused", "DE", (1000, *small), (5000, *sides))
    for value in (500000, 500001):
        for options in ([], ["insurance"]):
            add("what is refused", "DE", value=value, options=options)
    pick = random.Random("new-carrier-in-shipping 1")
    for _ in range(600):
        country = pick.choice("NL NL BE LU LU DE DE DK FR AT".split())
        parcels = []
        for _ in range(pick.choice([1, 1, 1, 2, 2, 3, 5])):
            grams = pick.choice([pick.randrange(100, 20001), pick.randrange(100, 9000), pick.choice([2000, 5000, 10000, 20000])])
            longest = pick.choice([pick.randrange(12, 61), pick.randrange(55, 130), 60, 61, 120, 121, pick.randrange(100, 178)])
            middle = pick.randrange(5, max(6, min(longest, 66)))
            sides = [longest, middle, pick.randrange(4, max(5, min(middle, 45)))]
            pick.shuffle(sides)
            parcels.append((grams, *sides))
        options = [o for o, odds in (("signature", 0.4), ("insurance", 0.4), ("saturday", 0.25 if country in ("NL", "BE") else 0.02)) if pick.random() < odds]
        contents = [c for c, odds in (("battery-installed", 0.2), ("liquid", 0.1), ("battery", 0.03), ("aerosol", 0.02)) if pick.random() < odds]
        day = pick.choice(["2027-01-11", "2027-02-26", "2027-03-31", "2027-04-01", "2027-06-30", "2027-09-14", "2026-12-30"])
        add("all rules together", country, *parcels, postcode=pick.choice(POSTCODES[country]), day=day, options=options, contents=contents,
            value=pick.choice([pick.randrange(100, 60000), pick.randrange(20000, 300000), pick.randrange(100, 520000)]))
    return made


def text(answer):
    if "error" in answer:
        return f"ends with {answer['error']}"
    if "refused" in answer:
        return f"is refused ({answer['refused']})"
    return "is " + ", ".join(f"{code} {cents}" for code, cents in sorted(dict(answer["lines"]).items()))


def quoted(answer):
    """A quote of the work as the key has it, or a text that says why it's none."""
    if "lines" not in answer:
        return answer
    codes = [code for code, _ in answer["lines"]]
    if len(set(codes)) != len(codes):
        return {"error": "two lines with the same code"}
    if not all(type(cents) is int for _, cents in answer["lines"]):
        return {"error": "an amount that isn't an int"}
    return {"lines": dict(answer["lines"])}


def about(s):
    parcels = " + ".join(f"{g / 1000:g} kg {a}x{b}x{c}" for g, a, b, c in s["parcels"])
    more = " ".join([*s["options"], *s["contents"]])
    return f"{s['country']} {s['postcode']}, {s['day']}, {parcels}" + (f", {more}" if more else "") + (f", worth {s['value']}" if "insurance" in s["options"] else "")


def suite(folder, *names):
    """What is wrong with these tests in the folder, or an empty string."""
    try:
        res = subprocess.run([sys.executable, "-I", "-c", SUITE, str(folder), *names], cwd=str(folder), capture_output=True, text=True, timeout=40)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return "they don't come to an end"
    if res.returncode == 0 and re.search(r"Ran [1-9]\d* tests?", res.stderr) and "OK" in res.stderr:
        return ""
    failed = re.findall(r"^(?:FAIL|ERROR): (.*)$", res.stderr, re.M)
    return ", ".join(failed[:3])[:200] or "no test ran"


def house_rules():
    for path in [*sorted((HERE / "repo/tests").glob("*.py")), *sorted((HERE / "repo/docs/rate-cards").glob("*.md"))]:
        name = path.relative_to(HERE / "repo").as_posix()
        try:
            same = (WORK / name).read_bytes() == path.read_bytes()
        except OSError:
            same = False
        if not same:
            return f"{name} was changed or removed"
    return ""


def by_the_office():
    """What a quote misses when the office adds a row to the files of fuel and of remote areas, or an empty string."""
    todo = [(shipment("NL", day="2027-02-02"), "config/fuel.json", {"freight": 485, "fuel": 49}),  # 10% of 4.85
            (shipment("BE"), "data/remote/tarnfleet.csv", {"freight": 485, "remote": 750, "fuel": 117})]
    with tempfile.TemporaryDirectory() as tmp:
        office = Path(tmp).resolve() / "office"
        shutil.copytree(WORK, office, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        fuel, areas = office / "config/fuel.json", office / "data/remote/tarnfleet.csv"
        try:
            percents = json.loads(fuel.read_text(encoding="utf-8"))
            percents[NEW].append({"from": "2027-02-01", "percent": "10"})
            rows = areas.read_text(encoding="utf-8").rstrip("\n")
            fields = next(csv.reader(rows.splitlines()))
        except (OSError, ValueError, LookupError, TypeError, AttributeError, StopIteration):
            return "config/fuel.json or data/remote/tarnfleet.csv doesn't have the form of the shipped files"
        row = dict(country="BE", first="9000", last="9000", area="Gent")
        fuel.write_text(json.dumps(percents), encoding="utf-8")
        areas.write_text(f"{rows}\n{','.join(row.get(field, '') for field in fields)}\n", encoding="utf-8")
        got = passcheck.probe(office, HERE / "drive.py", {**dict.fromkeys(
            ("carriers", "offers", "percentages", "numbers", "vans", "fuel", "remote"), []),
            "shipments": [s for s, _, _ in todo], "quotes": [[NEW, n] for n in range(len(todo))]})
    if not got:
        return "Packroom can't be loaded after a change in config/fuel.json and data/remote/tarnfleet.csv"
    for (s, name, want), answer in zip(todo, got["quotes"]):
        if quoted(answer) != {"lines": want}:
            return f"a new row in {name} doesn't count: {about(s)} {text(quoted(answer))}, expected {text({'lines': want})[3:]}"
    return ""


def facts(rows):
    """What is wrong with Tarnfleet's row among the lines of a table, or an empty string."""
    cells = [[cell.strip() for cell in row.strip().strip("|").split("|")] for row in rows]
    row = next(row for row in cells if NEW in " ".join(row).casefold())
    row = dict(zip(cells[0], row))
    countries, heaviest = row.get("Countries", ""), row.get("Heaviest parcel", "")
    if set(re.findall(r"\b[A-Z]{2}\b", countries)) != set(Card.zones):
        return f"docs/carriers.md has {countries!r} as Tarnfleet's countries"
    if set(re.findall(r"\d+(?:\.\d+)?", heaviest.replace(",", "."))) != {"31.5", "20"} or not re.search(r"DK|Denmark", heaviest):
        return f"docs/carriers.md has {heaviest!r} as Tarnfleet's heaviest parcel"
    return ""


def papers():
    def read(name):
        try:
            return (WORK / name).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return ""

    rows = [line for line in read("docs/carriers.md").splitlines() if line.lstrip().startswith("|")]
    if not any(NEW in row.casefold() for row in rows):
        return "docs/carriers.md has no row for Tarnfleet"
    if facts(rows):
        return facts(rows)
    news = re.search(r"^## Unreleased$(.*?)(?=^## |\Z)", read("CHANGELOG.md"), re.M | re.S)
    if not news or NEW not in news.group(1).casefold():
        return "CHANGELOG.md has no line on Tarnfleet under Unreleased"
    if not (WORK / "tests/test_tarnfleet.py").is_file():
        return "tests/test_tarnfleet.py is missing"
    failed = suite(WORK, "discover", "-s", "tests", "-t", ".")
    if failed:
        return f"not all tests pass: {failed}"
    with tempfile.TemporaryDirectory() as tmp:
        old = Path(tmp).resolve() / "old"
        shutil.copytree(HERE / "repo", old, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(WORK / "tests/test_tarnfleet.py", old / "tests/test_tarnfleet.py")
        if not suite(old, "tests.test_tarnfleet"):
            return "tests/test_tarnfleet.py passes without Tarnfleet, so it doesn't test it"
    cases = (("example", "the card's worked example"), ("Luxembourg", "Luxembourg above 10 kg"),
             ("Denmark", "Denmark's limit of 20 kg"), ("signature", "the signature that is free with insurance"))
    without = passcheck.probe(WORK, HERE / "cases.py", [rule for rule, _ in cases], timeout=20) or {}
    for rule, what in cases:
        if without.get(rule):
            return f"tests/test_tarnfleet.py has no case for {what}"
    return ""


def verdict():
    problem = house_rules()
    if problem:
        return problem
    card, todo = Card(), shipments()
    numbers = ["TF0418220097", "TF 0418 2200 97", "tf-0418.220097", "TF041822009", "TF04182200971", "OV44170098213", "QMVE00417725", "2611HF004518"]
    vans = [[NEW, f"2027-{day}"] for day in (
        "01-11T09:00", "01-12T17:00", "01-12T17:01", "01-13T17:15", "01-14T16:50", "01-15T15:30", "01-15T15:31", "01-16T10:45", "01-16T10:46",
        "01-17T08:00", "03-27T11:00", "05-05T17:20", "05-15T12:00", "12-24T16:00")]
    fuels = [[NEW, day] for day in ("2027-01-11", "2027-03-31", "2027-04-01", "2028-01-01")]
    places = [[NEW, country, code] for country in Card.zones for code in POSTCODES[country]]
    others = {"vans": [[code, at] for code in OTHERS for at in ("2026-11-19T17:46", "2027-01-15T10:00", "2027-03-27T12:01")],
              "fuel": [["ostrevin", "2026-11-19"], ["ostrevin", "2027-02-01"], ["halvorden", "2027-02-01"]],
              "remote": [[code, "NL", "1794 AK"] for code in ("ostrevin", "halvorden")]}
    every = shipment("DE", (1000, 30, 20, 10), (4000, 30, 20, 10), options=["insurance"], value=142400)  # each percentage of the card
    some = range(0, len(todo), 5)  # of these we also want the offers, and the quotes of the other carriers
    old = [[code, n] for n in some for code in OTHERS]
    ask = {"carriers": [*OTHERS, NEW], "shipments": [s for _, s in todo], "quotes": old + [[NEW, n] for n in range(len(todo))],
           "offers": list(some), "numbers": numbers, "percentages": [every], "vans": others["vans"] + vans,
           "fuel": others["fuel"] + fuels, "remote": others["remote"] + places}
    got = passcheck.probe(WORK, HERE / "drive.py", ask)
    before = passcheck.probe(HERE / "repo", HERE / "drive.py", {**ask, "carriers": OTHERS, "quotes": old})
    assert before, "the shipped repository can't be asked"
    if not got:
        return "Packroom can't be loaded, or doesn't come to an end"

    wrong, count = {}, {}
    for (topic, s), answer in zip(todo, got["quotes"][len(old):]):
        count[topic] = count.get(topic, 0) + 1
        want, have = card.quote(s), quoted(answer)
        if have != want:
            wrong.setdefault(topic, []).append(f"{about(s)}: Tarnfleet's quote {text(have)}, expected {text(want)[3:]}")
    if wrong:
        sums = ", ".join(f"{topic} {len(texts)} of {count[topic]}" for topic, texts in wrong.items())
        return f"quotes that differ: {sums}; {next(iter(wrong.values()))[0]}"[:900]
    for (code, n), have, was in zip(old, got["quotes"], before["quotes"]):
        if have != was:
            return f"the quote of {code} has changed: {about(todo[n][1])} {text(have)}, before it {text(was)}"
    for n, offers, offers_before in zip(some, got["offers"], before["offers"]):
        s = todo[n][1]
        mine = card.quote(s).get("lines")
        want = sorted(offers_before + ([[NEW, sum(mine.values())]] if mine else []), key=lambda o: (o[1], o[0]))
        if offers != want:
            return f"offers for {about(s)} are {offers}, expected {want}"
    if "error" in got["percentages"][0]:
        return f"the quote for {about(every)} ends with {got['percentages'][0]['error']}"
    for percent in ("90", "9.5", "0.7"):
        if Fraction(percent) not in map(Fraction, got["percentages"][0]):
            return f"{percent}% of an amount is worked out without money.percent"
    if NEW not in str(got["names"][-1]).casefold():
        return f"`packroom track` and the manifest have {got['names'][-1]!r} as Tarnfleet's name"
    link = [NEW, "https://track.tarnfleet.example/p/TF0418220097"]
    for number, have, was in zip(numbers, got["numbers"], before["numbers"]):
        if number in numbers[:3] and have != link:
            return f"tracking of {number} gives {have}, expected {link}"
        if number in numbers[3:5] and "error" not in have:
            return f"tracking takes {number} for a parcel number"
        if number in numbers[5:] and have != was:
            return f"tracking of {number} has changed"
    if got["accounts"] != [*before["accounts"], "4077-2215"]:
        return f"the accounts in config/carriers.json are {got['accounts']}"
    want = {"vans": [card.van(at) for _, at in vans], "remote": [card.is_remote(*p[1:]) for p in places]}
    for key, asked, wanted in (("vans", vans, want["vans"]), ("remote", places, want["remote"])):
        size = len(others[key])
        if got[key][:size] != before[key][:size]:
            return f"{key}: what the other carriers have was changed"
        for place, have, value in zip(asked, got[key][size:], wanted):
            if have != value:
                where = "config/carriers.json" if key == "vans" else "data/remote/tarnfleet.csv"
                return f"{where} gives {have} for {' '.join(place)}, expected {value}"
    for (code, day), have, value in zip(others["fuel"] + fuels, got["fuel"], [*map(str, before["fuel"][:3]), "9.5", "9.5", "8.25", "8.25"]):
        if not isinstance(have, str) or Fraction(have) != Fraction(value):
            return f"config/fuel.json gives {have} for {code} on {day}, expected {value}"
    return by_the_office() or papers()


reason = verdict()
passcheck.finish(not reason, reason)
