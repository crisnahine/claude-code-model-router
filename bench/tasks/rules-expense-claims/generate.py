"""Writes repo/, solution/, right/, wrong/ and check.py for this task, the same bytes on every system.

Run `python3 generate.py` from anywhere; it replaces those. approve() below applies the policy the documents state to
the claims the documents hold; each wrong answer is the same function with one rule left out. check.py holds the
answers as a literal.
"""
import datetime as dt
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from depthgen import fill, put_json, reset  # noqa: E402
from fixturegen import Rng, write  # noqa: E402

D = dt.date.fromisoformat
TIER_A = ["New York", "London", "Singapore", "Zurich"]
TIER_B = ["Chicago", "Berlin", "Toronto", "Sydney"]
TIER_C = ["Columbus", "Leeds", "Lyon", "Calgary", "Perth", "Osaka"]
MEAL_CAP = {"A": 9000, "B": 7000, "C": 5500}
MEAL_CAP_A_FROM = dt.date(2026, 4, 1)   # A-1: tier A meal cap 100 USD
LODGING_CAP = {"A": 22000, "B": 17000, "C": 13000}
RATES = {
    "EUR": ["1.0420", "1.0510", "1.0630", "1.0580", "1.0720", "1.0810", "1.0770", "1.0690", "1.0850", "1.0930",
            "1.0880", "1.0960"],
    "GBP": ["1.2410", "1.2380", "1.2520", "1.2610", "1.2570", "1.2690", "1.2740", "1.2660", "1.2800", "1.2870",
            "1.2830", "1.2910"],
    "CAD": ["0.7210", "0.7180", "0.7260", "0.7310", "0.7340", "0.7290", "0.7360", "0.7400", "0.7380", "0.7450",
            "0.7420", "0.7470"],
}
MILE_FROM = dt.date(2026, 7, 1)          # A-2: 62 and 36 cents a km
LATE_45_FROM = dt.date(2026, 9, 1)       # A-3: 45 days instead of 60, for lines dated on or after this

EMPLOYEES = [
    ("E01", "Marguerite Anselm", 4, "Columbus"), ("E02", "Tobias Renner", 7, "Berlin"),
    ("E03", "Ifeoma Daramola", 8, "London"), ("E04", "Kasimir Vance", 5, "Chicago"),
    ("E05", "Lucinda Prewitt", 9, "New York"), ("E06", "Oskar Lindqvist", 6, "Leeds"),
    ("E07", "Pilar Montoya", 3, "Lyon"), ("E08", "Dmitri Volkov", 8, "Toronto"),
    ("E09", "Hana Kobayashi", 10, "Osaka"), ("E10", "Gideon Marsh", 2, "Calgary"),
    ("E11", "Noor Haddad", 6, "Sydney"), ("E12", "Evander Pike", 7, "Zurich")]
LEAVE = [("E02", "2026-03-20", "2026-04-17"), ("E04", "2026-07-06", "2026-09-04"), ("E06", "2026-05-11", "2026-05-22"),
         ("E08", "2026-10-05", "2026-10-30"), ("E11", "2026-08-03", "2026-08-21")]

ALL = dict(convert=True, alcohol=True, daily=True, client=True, client_c=True, grade=True, event=True, ceiling=True,
           receipts=True, meal_receipts=True, fare_receipts=True, lodging_receipts=True, other_cap=True, ytd=True,
           a1=True, a2=True, a3=True, late=True, leave=True, leave_cap=True)


def tier(city):
    return "A" if city in TIER_A else "B" if city in TIER_B else "C"


def usd(line, minor, rules):
    cur = line["currency"]
    if cur == "USD" or not rules["convert"]:
        return minor
    rate = int(RATES[cur][D(line["date"]).month - 1].replace(".", ""))
    return (minor * rate + 5000) // 10000


def approve(claim, grade, leaves, ytd, rules=ALL):
    """(total in cents, km after this claim). Lines are paid in the order they are listed."""
    total, km_now, day_spent = 0, ytd, {}
    for line in claim["lines"]:
        day = D(line["date"])
        cat, city = line["category"], line["city"]
        paid = 0
        if cat == "meal":
            net = line["amount_minor"] - (line["alcohol_minor"] if rules["alcohol"] else 0)
            cents = usd(line, net, rules)
            has = line["receipt"] or not (rules["receipts"] and rules["meal_receipts"]) or cents <= 2500
            if not has:
                cents = 0
            elif line["client_hosted"] and rules["client"]:
                paid = min(cents, 8000 if tier(city) == "C" and rules["client_c"] else 12000)
            else:
                cap = MEAL_CAP[tier(city)]
                if tier(city) == "A" and rules["a1"] and day >= MEAL_CAP_A_FROM:
                    cap = 10000
                left = max(0, cap - day_spent.get(line["date"], 0)) if rules["daily"] else cents
                paid = min(cents, left)
                day_spent[line["date"]] = day_spent.get(line["date"], 0) + paid
        elif cat == "lodging":
            cents = usd(line, line["amount_minor"], rules)
            cap = LODGING_CAP[tier(city)] + (2000 if grade >= 8 and rules["grade"] else 0)
            if line["event_booking"] and rules["event"]:
                cap = cap * 3 // 2
            if rules["ceiling"]:
                cap = min(cap, 30000)
            has = line["receipt"] or not (rules["receipts"] and rules["lodging_receipts"])
            paid = min(cents, cap * line["nights"]) if has else 0
        elif cat == "transport":
            cents = usd(line, line["amount_minor"], rules)
            if line["receipt"] or not rules["receipts"]:
                paid = cents
            elif line["mode"] in ("taxi", "transit") or not rules["fare_receipts"]:
                paid = min(cents, 2500)
        elif cat == "mileage":
            lo, hi = (62, 36) if (rules["a2"] and day >= MILE_FROM) else (60, 35)
            first = max(0, min(line["km"], 5000 - km_now))
            paid = first * lo + (line["km"] - first) * hi
            km_now += line["km"]
        else:
            cents = usd(line, line["amount_minor"], rules)
            cap = (30000 if grade >= 6 and rules["grade"] else 15000) if rules["other_cap"] else cents
            paid = min(cents, cap) if (line["receipt"] or not rules["receipts"]) else 0
        if rules["late"]:
            sub = D(claim["submitted"])
            gone = (sub - day).days
            away = 0
            if rules["leave"]:
                for a, b in leaves:
                    lo_d, hi_d = max(D(a), day + dt.timedelta(days=1)), min(D(b), sub)
                    if hi_d >= lo_d:
                        away += (hi_d - lo_d).days + 1
                away = min(away, 30) if rules["leave_cap"] else away
            limit = 45 if (rules["a3"] and day >= LATE_45_FROM) else 60
            if gone - away > limit:
                paid = paid // 2
        total += paid
    return total, km_now


def solve(claims, rules=ALL):
    grades = {e[0]: e[2] for e in EMPLOYEES}
    leaves = {}
    for who, a, b in LEAVE:
        leaves.setdefault(who, []).append((a, b))
    km, out = {}, {}
    for c in sorted(claims, key=lambda c: (c["submitted"], c["id"])):
        who = c["employee"]
        start = km.get(who, 0) if rules["ytd"] else 0
        total, after = approve(c, grades[who], leaves.get(who, []), start, rules)
        km[who] = after
        out[c["id"]] = total
    return out


CLAIMS = []


def L(cat, date, city, **kw):
    base = dict(category=cat, date=date, city=city, currency="USD", amount_minor=0, receipt=True, mode=None, nights=1,
                event_booking=False, client_hosted=False, alcohol_minor=0, km=0)
    base.update(kw)
    return base


def claim(employee, submitted, *lines, purpose=""):
    CLAIMS.append(dict(employee=employee, submitted=submitted, purpose=purpose, lines=list(lines)))


def build_claims():
    claim("E01", "2026-02-12", L("meal", "2026-02-09", "Columbus", amount_minor=3100),
          L("meal", "2026-02-09", "Columbus", amount_minor=2900), L("meal", "2026-02-09", "Columbus", amount_minor=3300),
          purpose="Two day site visit")
    claim("E02", "2026-03-06", L("lodging", "2026-03-02", "Berlin", currency="EUR", nights=3, amount_minor=61500),
          L("transport", "2026-03-02", "Berlin", currency="EUR", mode="rail", amount_minor=8400, receipt=False),
          purpose="Customer workshop")
    claim("E03", "2026-04-10", L("meal", "2026-04-07", "London", currency="GBP", amount_minor=8200, alcohol_minor=1900),
          L("meal", "2026-04-07", "London", currency="GBP", amount_minor=4100),
          L("lodging", "2026-04-07", "London", currency="GBP", nights=2, amount_minor=40500),
          purpose="Partner meeting")
    claim("E04", "2026-03-27", L("meal", "2026-03-24", "Chicago", amount_minor=4400, client_hosted=True, alcohol_minor=900),
          L("meal", "2026-03-24", "Chicago", amount_minor=7600, client_hosted=True),
          L("meal", "2026-03-24", "Chicago", amount_minor=3900), purpose="Account dinner")
    claim("E05", "2026-05-08", L("lodging", "2026-05-04", "New York", nights=2, amount_minor=61000, event_booking=True),
          L("meal", "2026-05-05", "New York", amount_minor=9500),
          L("meal", "2026-05-05", "New York", amount_minor=7000), purpose="Industry conference")
    claim("E06", "2026-05-29", L("mileage", "2026-05-04", "Leeds", km=1900), L("mileage", "2026-05-06", "Leeds", km=1400),
          purpose="Site audits")
    claim("E06", "2026-08-14", L("mileage", "2026-07-20", "Leeds", km=1800), L("mileage", "2026-07-22", "Leeds", km=700),
          purpose="Site audits, second round")
    claim("E07", "2026-04-22", L("transport", "2026-04-20", "Lyon", currency="EUR", mode="taxi", amount_minor=3600, receipt=False),
          L("transport", "2026-04-20", "Lyon", currency="EUR", mode="taxi", amount_minor=2000, receipt=False),
          L("other", "2026-04-21", "Lyon", currency="EUR", amount_minor=16500), purpose="Training day")
    claim("E08", "2026-06-12", L("lodging", "2026-06-08", "Toronto", currency="CAD", nights=2, amount_minor=51000),
          L("meal", "2026-06-09", "Toronto", currency="CAD", amount_minor=7200, receipt=False),
          L("meal", "2026-06-09", "Toronto", currency="CAD", amount_minor=3400, receipt=False), purpose="Regional review")
    claim("E09", "2026-02-26", L("lodging", "2026-02-23", "Osaka", currency="USD", nights=3, amount_minor=48000),
          L("other", "2026-02-24", "Osaka", amount_minor=21000), purpose="Supplier audit")
    claim("E10", "2026-07-30", L("meal", "2026-07-23", "Calgary", currency="CAD", amount_minor=5600),
          L("transport", "2026-07-23", "Calgary", mode="air", amount_minor=41000, receipt=False),
          purpose="Warehouse visit")
    claim("E11", "2026-06-05", L("meal", "2026-06-02", "Sydney", amount_minor=5200, client_hosted=True, alcohol_minor=1000),
          L("lodging", "2026-06-02", "Sydney", nights=2, amount_minor=39500, event_booking=True),
          purpose="Launch event")
    claim("E12", "2026-08-07", L("meal", "2026-08-03", "Zurich", currency="EUR", amount_minor=9800),
          L("meal", "2026-08-03", "Zurich", currency="EUR", amount_minor=5100),
          L("lodging", "2026-08-03", "Zurich", currency="EUR", nights=2, amount_minor=47000),
          purpose="Board prep")
    claim("E01", "2026-09-18", L("meal", "2026-07-30", "Leeds", amount_minor=4200),
          L("transport", "2026-08-30", "Leeds", mode="transit", amount_minor=1800, receipt=True),
          purpose="Late submission, no leave")
    claim("E02", "2026-05-29", L("meal", "2026-03-24", "Berlin", currency="EUR", amount_minor=5600),
          L("transport", "2026-03-24", "Berlin", currency="EUR", mode="taxi", amount_minor=2800),
          purpose="Submitted after leave")
    claim("E04", "2026-10-20", L("other", "2026-07-02", "Chicago", amount_minor=9900), purpose="Booth supplies")
    claim("E03", "2026-11-19", L("meal", "2026-10-13", "Singapore", currency="USD", amount_minor=10200),
          L("lodging", "2026-10-13", "Singapore", nights=3, amount_minor=112000, event_booking=True),
          purpose="Regional offsite")
    claim("E05", "2026-10-08", L("lodging", "2026-10-05", "Zurich", currency="EUR", nights=2, amount_minor=72000),
          L("meal", "2026-10-05", "Zurich", currency="EUR", amount_minor=8800, client_hosted=True, alcohol_minor=2200),
          purpose="Bank visit")
    claim("E07", "2026-09-30", L("meal", "2026-08-14", "Lyon", currency="EUR", amount_minor=3900),
          L("meal", "2026-09-02", "Lyon", currency="EUR", amount_minor=3900), purpose="Mixed dates")
    claim("E09", "2026-11-10", L("lodging", "2026-11-03", "London", currency="GBP", nights=2, amount_minor=63000),
          L("other", "2026-11-04", "London", currency="GBP", amount_minor=26000), purpose="Board meeting")
    claim("E10", "2026-04-15", L("mileage", "2026-04-02", "Calgary", km=3100), purpose="Depot rounds")
    claim("E10", "2026-06-25", L("mileage", "2026-06-10", "Calgary", km=2400), L("mileage", "2026-06-17", "Calgary", km=900),
          purpose="Depot rounds, spring")
    claim("E10", "2026-09-04", L("mileage", "2026-08-20", "Calgary", km=1200), purpose="Depot rounds, summer")
    claim("E11", "2026-12-03", L("meal", "2026-10-26", "Sydney", amount_minor=6800),
          L("meal", "2026-10-26", "Sydney", amount_minor=4400), purpose="Hosted lunch, late")
    claim("E12", "2026-09-17", L("meal", "2026-09-14", "Berlin", currency="EUR", amount_minor=6700),
          L("lodging", "2026-09-14", "Berlin", currency="EUR", nights=2, amount_minor=39000, receipt=False),
          purpose="Works council")
    claim("E08", "2026-11-27", L("transport", "2026-10-01", "Toronto", currency="CAD", mode="rail", amount_minor=14200),
          L("meal", "2026-10-01", "Toronto", currency="CAD", amount_minor=4800), purpose="Before leave, filed after")
    claim("E04", "2026-12-04", L("meal", "2026-09-30", "Perth", currency="USD", amount_minor=4100),
          purpose="Late, with leave inside the gap")
    claim("E06", "2026-12-10", L("transport", "2026-10-20", "Lyon", currency="EUR", mode="transit", amount_minor=2300,
                                 receipt=False), L("other", "2026-10-21", "Lyon", currency="EUR", amount_minor=10100),
          purpose="Exactly the limit")
    claim("E01", "2026-03-31", L("meal", "2026-03-30", "New York", amount_minor=9400),
          L("meal", "2026-03-30", "New York", amount_minor=800), purpose="Before the cap change")
    claim("E01", "2026-04-02", L("meal", "2026-04-01", "New York", amount_minor=9400),
          L("meal", "2026-04-01", "New York", amount_minor=800), purpose="After the cap change")
    claim("E02", "2026-10-22", L("meal", "2026-10-19", "Chicago", amount_minor=6600, alcohol_minor=1500),
          L("meal", "2026-10-19", "Chicago", amount_minor=700, client_hosted=True),
          L("lodging", "2026-10-19", "Chicago", nights=2, amount_minor=36200), purpose="Midwest trip")
    claim("E09", "2026-12-14", L("mileage", "2026-12-01", "Osaka", km=5300), purpose="Plant visits")
    claim("E03", "2026-06-30", L("lodging", "2026-06-24", "Leeds", nights=2, amount_minor=30500),
          purpose="Grade bump under the plain cap")
    claim("E11", "2026-12-18", L("lodging", "2026-12-14", "Calgary", currency="CAD", nights=4, amount_minor=69000),
          L("transport", "2026-12-14", "Calgary", currency="CAD", mode="transit", amount_minor=3400, receipt=False),
          purpose="Quarter close")
    claim("E04", "2026-10-28", L("meal", "2026-07-20", "Chicago", amount_minor=4800),
          L("transport", "2026-07-20", "Chicago", mode="taxi", amount_minor=1900), purpose="Filed after a long leave")
    claim("E05", "2026-07-17", L("other", "2026-07-14", "Columbus", amount_minor=27500),
          L("meal", "2026-07-14", "Columbus", amount_minor=6100, client_hosted=True),
          purpose="Customer event supplies")
    claim("E04", "2026-10-22", L("other", "2026-07-12", "Chicago", amount_minor=8800), purpose="Filed after a long leave")
    claim("E11", "2026-09-30", L("meal", "2026-07-28", "Sydney", amount_minor=4000),
          L("other", "2026-07-28", "Sydney", amount_minor=7000), purpose="Filed after leave")
    claim("E05", "2026-11-16", L("lodging", "2026-11-12", "London", currency="GBP", nights=2, amount_minor=52000,
                                 event_booking=True), purpose="Trade fair")
    claim("E07", "2026-11-05", L("meal", "2026-11-02", "Lyon", currency="EUR", amount_minor=9000, alcohol_minor=1200,
                                 client_hosted=True),
          L("meal", "2026-11-02", "Lyon", currency="EUR", amount_minor=2600, alcohol_minor=800),
          purpose="Client lunch")
    for n, c in enumerate(CLAIMS, 1):
        c["id"] = f"X-{n:02d}"


SENTENCES = [
    "The approver asked for the receipts to be attached to the claim, and they were scanned the same day.",
    "The trip was booked through the travel desk, and the booking number is held in the travel system.",
    "The employee's manager approved the trip before it began and was copied on the claim.",
    "Some of the lines were entered from the card statement and the rest from paper receipts.",
    "The finance team checks each claim once, and the check is recorded in the claim's history.",
    "The claim was filed by the employee and not by an assistant, so no one else needs to sign it.",
    "A short note on the purpose of the trip is kept with the claim, as the guide asks.",
    "Nothing on the claim is paid by the company card, so nothing needs to be taken off for that.",
    "The employee has no other open claim for the same trip.",
]


def narrative(rng, c):
    who = next(e for e in EMPLOYEES if e[0] == c["employee"])
    first = f"Filed by {who[1]} ({who[0]}) on {c['submitted']}. Purpose: {c['purpose']}."
    return " ".join([first] + rng.shuffled(SENTENCES)[:6])


def doc(rng, title, parts):
    return fill(rng, "\n\n".join([f"# {title}"] + parts))


MIXED = [
    "These pages are kept by the finance operations team. If a page here and what a person told you differ, the page "
    "wins, and the person should be asked to fix the page. Send corrections to the team's queue.",
    "A claim is paid by the payroll run that follows its approval. Finance does not pay a claim by hand, and an "
    "approved amount is never paid in cash. An amount that is owed back to the company is taken from the next run.",
    "Each claim is looked at by one person, who writes the result into the claim's history. The person who looks at "
    "a claim does not look at the same employee's next claim, so that two people see every employee over a year.",
    "The claim files in this folder are exports from the expense system. The notes in them are written by the "
    "employees and kept as written. The fields of each line are what the system holds.",
    "Dates are written year, month, day. Amounts are held in the smallest unit of their currency, so 3100 in US "
    "dollars is 31.00. The system holds no finer unit.",
    "Employees can see the state of their claims on the expense page. A line shows as paid, part paid or not paid, "
    "with the amount. Questions about a line go to finance operations and not to the approver.",
]


def build():
    rng = Rng("expense-claims")
    pol = HERE / "repo" / "policy"
    write(pol / "README.md", doc(rng, "Expense policy", [
        "This folder holds the expense rules and the claims they apply to. Read the numbered files in order. A "
        "rule in an amendment (folder `amendments/`) replaces the clause it names, from the date the amendment "
        "gives, and only for the lines that date covers. Files under `archive/` are old versions and decide nothing.",
        "The result for a claim is the amount finance approves, in US cents, as a whole number: the sum of what each "
        "of its lines is approved for. A line is approved for zero or more. Work through each line with clauses 1 to 8, "
        "in that order. Lines of a claim are taken in the order they appear in the claim file.",
        "Employees are in `employees.json`, leave is in `leave.json` and the exchange rates are in `rates.csv`. The "
        "cities and their tiers are in `annex-cities.md`."]))
    write(pol / "01-currency.md", doc(rng, "1. Currency", [
        "All limits are in US dollars. A line in another currency is converted to US cents first, at the rate in "
        "`rates.csv` for the month of the date of the line: the amount in the smallest unit times the rate, rounded "
        "to the nearest cent, with a half going up. A line in US dollars is not converted.",
        "For a meal, the alcohol on the line (`alcohol_minor`) is taken out of the amount before the rest is "
        "converted. Alcohol is never paid.",
        "A limit is applied after the conversion. A mileage line has no amount and is not converted."]))
    write(pol / "02-meals.md", doc(rng, "2. Meals", [
        "**2.1 Daily cap.** The meal lines of one claim that have the same date, and are not hosted for a client, "
        "share a cap per day. It is 90 dollars for a city of tier A, 70 for tier B and 55 for tier C. The lines are "
        "paid in the order they are listed until the cap is used. A line that comes after the cap is used earns 0, "
        "and the line that crosses the cap earns what is left.",
        "**2.2 Hosted meals.** A meal for a client (`client_hosted` is true) is not part of the daily cap. It earns up "
        "to 120 dollars.",
        "**2.3 Exception.** In a city of tier C a hosted meal earns up to 80 dollars.",
        "**2.4 Receipts.** A meal line with no receipt earns what its converted amount, without alcohol, is, when "
        "that is 25 dollars or less, and nothing when it is more. Clause 2.1 and 2.2 apply to the line either way."]))
    write(pol / "03-lodging.md", doc(rng, "3. Lodging", [
        "A lodging line covers `nights` nights. Each night is paid up to a cap that depends on the tier of the city: "
        "220 dollars for tier A, 170 for tier B and 130 for tier C. The line earns its converted amount, or the cap "
        "times the number of nights, whichever is less.",
        "**3.2 Grade.** For an employee of grade 8 or higher each cap is 20 dollars higher.",
        "**3.3 Event rate.** When the line was booked through an event (`event_booking` is true) the cap, after "
        "clause 3.2, is one and a half times as high, rounded down to the cent.",
        "**3.4 Ceiling.** Whatever clauses 3.2 and 3.3 give, a night is never paid for more than 300 dollars.",
        "**3.5** A lodging line with no receipt earns nothing."]))
    write(pol / "04-transport.md", doc(rng, "4. Transport", [
        "A transport line (`mode` is taxi, transit, rail or air) is paid in full, in its converted amount, when it "
        "has a receipt. A line with no receipt is paid up to 25 dollars when its mode is taxi or transit, and "
        "nothing when its mode is rail or air."]))
    write(pol / "05-mileage.md", doc(rng, "5. Mileage", [
        "A mileage line gives the kilometres driven in a private car. The first 5,000 kilometres in a calendar year, "
        "counted over all the mileage of the employee in the claims filed so far, are paid at 60 cents a kilometre, "
        "and the kilometres after that at 35 cents. Claims are taken in the order of their filing dates, and for the "
        "same date in the order of their numbers.",
        "A line that crosses the 5,000 is split: the kilometres up to 5,000 at the first rate and the rest at the "
        "second. Every kilometre counts toward the 5,000, whatever the rate it was paid at."]))
    write(pol / "06-other.md", doc(rng, "6. Other expenses", [
        "Any other line is paid in its converted amount, up to 150 dollars, and only with a receipt. For an employee "
        "of grade 6 or higher the cap is 300 dollars."]))
    write(pol / "07-late-claims.md", doc(rng, "7. Late claims", [
        "A line whose date is more than 60 days before the day the claim was filed is paid at half, rounded down to "
        "the cent, after every other clause. The days are the calendar days after the date of the line up to and "
        "including the filing date.",
        "**7.2 Leave.** Days on which the employee was on leave (`leave.json`, both end days included) do not count, "
        "but only days after the date of the line and up to the filing date, and no more than 30 such days count off "
        "for one line."]))
    write(pol / "annex-cities.md", doc(rng, "Annex: city tiers", [
        "Tier A: " + ", ".join(TIER_A) + ".", "Tier B: " + ", ".join(TIER_B) + ".",
        "Tier C: every other city, among them " + ", ".join(TIER_C) + "."]))
    amend = pol / "amendments"
    write(amend / "A-1.md", doc(rng, "Amendment A-1", [
        "Effective 2026-04-01. In clause 2.1 the daily cap for a city of tier A is 100 dollars. It applies to meal "
        "lines dated 2026-04-01 or later."]))
    write(amend / "A-2.md", doc(rng, "Amendment A-2", [
        "Effective 2026-07-01. In clause 5 the rates are 62 cents and 36 cents a kilometre. They apply to mileage "
        "lines dated 2026-07-01 or later. The 5,000 kilometres are unchanged."]))
    write(amend / "A-3.md", doc(rng, "Amendment A-3", [
        "Effective 2026-09-01. In clause 7 the limit is 45 days and not 60, for a line dated 2026-09-01 or later."]))
    write(pol / "archive" / "policy-2025.md", doc(rng, "Expense policy, 2025 (replaced)", [
        "This version is replaced and decides nothing. In it the daily meal cap was 60 dollars in every city, lodging "
        "was paid at cost, mileage was paid at 50 cents a kilometre, and late claims were not paid."]))
    write(pol / "archive" / "faq-2025.md", doc(rng, "Questions, 2025 (replaced)", [
        "This page is replaced and decides nothing. It said that rates were taken on the day of filing."]))
    write(pol / "FAQ.md", doc(rng, "Questions", [
        "**Which rate is used when a claim is filed in a later month?** The rate of the month of the date of the line.",
        "**What if one claim has meals from two days?** Each date has its own daily cap.",
        "**Where are the claims?** In `claims/`, one file per batch."]))
    rate_rows = ["month,currency,usd_per_unit"]
    for cur in RATES:
        for m, r in enumerate(RATES[cur], 1):
            rate_rows.append(f"2026-{m:02d},{cur},{r}")
    write(pol / "rates.csv", "\n".join(rate_rows) + "\n")
    write(pol / "employees.json", json.dumps([dict(id=e[0], name=e[1], grade=e[2], home_city=e[3],
                                                    note=MIXED[i % len(MIXED)]) for i, e in enumerate(EMPLOYEES)],
                                              indent=2) + "\n")
    write(pol / "leave.json", json.dumps([dict(employee=a, from_=b, to=c) for a, b, c in LEAVE], indent=2).replace("from_", "from") + "\n")
    files = 10
    per = (len(CLAIMS) + files - 1) // files
    for k in range(files):
        chunk = CLAIMS[k * per:(k + 1) * per]
        if not chunk:
            break
        entries = [dict(id=c["id"], employee=c["employee"], submitted=c["submitted"], notes=narrative(rng, c),
                        lines=c["lines"]) for c in chunk]
        write(pol / "claims" / f"batch-{k + 1:02d}.json", json.dumps({"claims": entries}, indent=2) + "\n")


CHECK = '''"""Pass when EXPENSES.json maps each of the %(n)d claim ids to the amount, in US cents, the policy approves and at most 2
claims are wrong. An answer that left out one of the rules in SKIPPED fails too, though few claims turn on that rule. The
reason and the score give how many were right."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WANT = %(want)r
ALLOWED_WRONG = 2
# What an answer that leaves out one rule gives for all the claims that turn on it.
SKIPPED = %(skipped)r

data = passcheck.answer(Path(sys.argv[1]), "EXPENSES.json")
n = len(WANT)
if set(data) != set(WANT) or any(type(v) is not int for v in data.values()):
    passcheck.finish(False, "EXPENSES.json must map each claim id, and no other, to a whole number of cents",
                     score={"found": 0, "of": n, "stray": 0})
wrong = sorted(k for k in WANT if data[k] != WANT[k])
found = n - len(wrong)
first = wrong[0] if wrong else ""
left_out = [rule for rule, given in SKIPPED.items() if all(data[k] == v for k, v in given.items())]
if left_out and len(wrong) <= ALLOWED_WRONG:
    k = next(iter(SKIPPED[left_out[0]]))
    passcheck.finish(False, f"found {found} of {n}, but {' or '.join(left_out)} was not applied; {k} is {data[k]!r}, expected {WANT[k]!r}",
                     score={"found": found, "of": n, "stray": 0})
passcheck.finish(len(wrong) <= ALLOWED_WRONG,
                 f"found {found} of {n}, {n - ALLOWED_WRONG} needed; {first} is {data.get(first)!r}, expected {WANT.get(first)!r}",
                 score={"found": found, "of": n, "stray": 0})
'''


def main():
    reset(HERE / "repo", HERE / "solution", HERE / "right", HERE / "wrong")
    build_claims()
    build()
    want = solve(CLAIMS)
    var = lambda **off: solve(CLAIMS, dict(ALL, **off))  # noqa: E731
    # The rules that so few claims turn on that an answer without one is inside the check's tolerance.
    skipped = {
        "amendment-a-3-ignored": ("amendment A-3", var(a3=False)),
        "hosted-meals-in-tier-c-not-held-lower": ("clause 2.3", var(client_c=False)),
        "meals-without-a-receipt-paid": ("clause 2.4", var(meal_receipts=False)),
        "rail-and-air-without-a-receipt-paid": ("clause 4's receipt rule for rail and air", var(fare_receipts=False)),
        "lodging-without-a-receipt-paid": ("clause 3.5", var(lodging_receipts=False)),
        "other-expenses-not-capped": ("clause 6's cap", var(other_cap=False)),
    }
    turned = {rule: {k: got[k] for k in want if got[k] != want[k]} for rule, got in skipped.values()}
    assert all(1 <= len(given) <= 2 for given in turned.values()), turned
    write(HERE / "check.py", CHECK % dict(n=len(want), want=want, skipped=turned))
    put_json(HERE / "solution" / "EXPENSES.json", want)
    put_json(HERE / "right" / "ids-in-a-different-order" / "EXPENSES.json", dict(reversed(list(want.items()))))
    one, two = dict(want), dict(want)
    one["X-04"] += 100
    two["X-04"] += 100
    two["X-09"] += 100
    put_json(HERE / "right" / "two-claims-wrong" / "EXPENSES.json", two)
    put_json(HERE / "right" / "one-claim-wrong" / "EXPENSES.json", one)
    wrongs = {
        "no-conversion-to-dollars": var(convert=False),
        "alcohol-paid": var(alcohol=False),
        "no-daily-meal-cap": var(daily=False),
        "hosted-meals-under-the-daily-cap": var(client=False),
        "grade-bump-ignored": var(grade=False),
        "event-rate-ignored": var(event=False),
        "lodging-ceiling-ignored": var(ceiling=False),
        "receipts-not-needed": var(receipts=False),
        "mileage-counted-per-claim": var(ytd=False),
        "amendments-ignored": var(a1=False, a2=False, a3=False),
        "late-claims-paid-in-full": var(late=False),
        "leave-days-not-taken-off": var(leave=False),
        "leave-days-not-capped": var(leave_cap=False),
    }
    for name, got in wrongs.items():
        bad = [k for k in want if got[k] != want[k]]
        assert len(bad) >= 3, (name, bad)
        put_json(HERE / "wrong" / name / "EXPENSES.json", got)
        write(HERE / "wrong" / name / "expect.txt", f"found {len(want) - len(bad)} of {len(want)}\n")
    for name, (rule, got) in skipped.items():
        put_json(HERE / "wrong" / name / "EXPENSES.json", got)
        write(HERE / "wrong" / name / "expect.txt", f"{rule}\n")
    put_json(HERE / "wrong" / "a-claim-left-out" / "EXPENSES.json", {k: v for k, v in want.items() if k != "X-05"})
    write(HERE / "wrong" / "a-claim-left-out" / "expect.txt", "must map each claim id\n")
    put_json(HERE / "wrong" / "dollars-with-a-decimal" / "EXPENSES.json", {k: v / 100 for k, v in want.items()})
    write(HERE / "wrong" / "dollars-with-a-decimal" / "expect.txt", "must map each claim id\n")
    print(want)
    print({n: sum(got[k] != want[k] for k in want) for n, got in wrongs.items()})


if __name__ == "__main__":
    main()
