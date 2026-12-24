"""Writes repo/, solution/, right/, wrong/ and check.py for this task, the same bytes on every system.

Run `python3 generate.py` from anywhere; it replaces those. credit() below applies the policy the documents state, to
the cases the documents hold; each wrong answer is the same function with one rule left out. check.py holds the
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
HOLIDAYS = {
    "us": ["2026-01-01", "2026-01-19", "2026-02-16", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07",
           "2026-10-12", "2026-11-11", "2026-11-26", "2026-11-27", "2026-12-25", "2027-01-01"],
    "eu-west": ["2026-01-01", "2026-04-03", "2026-04-06", "2026-05-01", "2026-05-14", "2026-05-25", "2026-08-15",
                "2026-11-01", "2026-12-25", "2026-12-26", "2027-01-01"],
    "ap-south": ["2026-01-26", "2026-03-04", "2026-03-20", "2026-04-03", "2026-05-01", "2026-08-15", "2026-10-02",
                 "2026-10-20", "2026-11-08", "2026-11-09", "2026-11-24", "2026-12-25"],
}
REGION_NAMES = {"us": "United States", "eu-west": "Western Europe", "ap-south": "South Asia"}
TIER_FROM = dt.date(2026, 5, 1)       # A-1: incidents that start on or after this date use a 10 minute floor
BUSINESS_15_FROM = dt.date(2026, 7, 1)  # A-2: Business plan claims get 15 business days from this end date
TOLERANCE_45_FROM = dt.date(2026, 8, 15)  # A-4: maintenance that starts on or after this date
FREE_EU_FROM = dt.date(2026, 9, 1)    # A-3: Free plan, eu-west, incidents that end on or after this date

ALL = dict(calendar=False, holidays=True, a1=True, a2=True, a3=True, a4=True, overrun=True, short_overrun=True,
           publication=True, region_wide=True, caps=True, doc_defect=True, late_notice=True, customer=True, notice=True)


def is_business(region, day, rules):
    if day.weekday() >= 5:
        return False
    return not (rules["holidays"] and day.isoformat() in HOLIDAYS[region])


def count(region, after, upto, rules):
    """Business days d with after < d <= upto."""
    if rules["calendar"]:
        return max(0, (upto - after).days)
    n, day = 0, after + dt.timedelta(days=1)
    while day <= upto:
        n += is_business(region, day, rules)
        day += dt.timedelta(days=1)
    return n


def ts(text):
    return dt.datetime.strptime(text, "%Y-%m-%d %H:%M")


def credit(case, rules=ALL):
    plan, region = case["plan"], case["region"]
    start, end = ts(case["detected"]), ts(case["restored"])
    minutes = int((end - start).total_seconds() // 60)
    cause = case["cause"]
    if cause == "customer":
        if rules["customer"] and not (case["doc_defect"] and rules["doc_defect"]):
            return 0
    if cause == "maintenance":
        m = case["maintenance"]
        on_time = count(region, D(m["notified"]), start.date(), rules) >= 5 or not rules["notice"]
        if on_time and rules["overrun"]:
            minutes = max(0, minutes - m["window_minutes"])
            tolerance = 45 if (rules["a4"] and start.date() >= TOLERANCE_45_FROM) else 30
            if minutes <= tolerance and rules["short_overrun"]:
                minutes = 0
        elif on_time:
            minutes = 0
        elif not rules["late_notice"]:
            minutes = 0
    floor = 10 if (rules["a1"] and start.date() >= TIER_FROM) else 15
    base = 0 if minutes < floor else 5 if minutes < 60 else 10 if minutes < 240 else 25 if minutes < 720 else 50
    if plan == "free":
        if not case["region_wide"] and rules["region_wide"]:
            return 0
        full = rules["a3"] and region == "eu-west" and end.date() >= FREE_EU_FROM
        value = base if full else base // 2
        cap = 25
    elif plan == "standard":
        value, cap = base, 25
    elif plan == "business":
        value, cap = base * 3 // 2, 40
    else:
        value, cap = base * 2, 60
    if rules["caps"]:
        value = min(value, cap)
    window = {"free": 10, "standard": 10, "business": 10, "enterprise": 20}[plan]
    if plan == "business" and rules["a2"] and end.date() >= BUSINESS_15_FROM:
        window = 15
    clock = end.date()
    published = D(case["report_published"])
    if rules["publication"] and count(region, clock, published, rules) > 2:
        clock = published
    if count(region, clock, D(case["claim_filed"]), rules) > window:
        return 0
    return value


def nth_business_day(region, after, n):
    day = after
    while n:
        day += dt.timedelta(days=1)
        n -= is_business(region, day, ALL)
    return day


def notice_with(region, start_day, n):
    """The latest business day before start_day whose count of business days up to start_day is exactly n."""
    day = start_day - dt.timedelta(days=1)
    while True:
        if is_business(region, day, ALL) and count(region, day, start_day, ALL) == n:
            return day
        day -= dt.timedelta(days=1)


CASES = []


def case(plan, region, cause, detected, minutes, claim_after, wide=False, doc=False, maint=None,
         published_after=0):
    """The claim is filed on the `claim_after`th business day after the clock start."""
    start = ts(detected)
    end = start + dt.timedelta(minutes=minutes)
    pub_day = end.date() if not published_after else nth_business_day(region, end.date(), published_after)
    clock = pub_day if published_after > 2 else end.date()
    filed = nth_business_day(region, clock, claim_after)
    entry = dict(plan=plan, region=region, cause=cause, region_wide=wide, doc_defect=doc, detected=detected,
                 restored=end.strftime("%Y-%m-%d %H:%M"), maintenance=None, report_published=pub_day.isoformat(),
                 claim_filed=filed.isoformat())
    if maint:
        notice_n, window = maint
        notified = notice_with(region, start.date(), notice_n)
        entry["maintenance"] = {"notified": notified.isoformat(), "window_minutes": window}
    CASES.append(entry)


def build_cases():
    # Provider incidents on the tier edges, across plans.
    case("standard", "us", "provider", "2026-02-10 09:00", 14, claim_after=3)
    case("standard", "us", "provider", "2026-02-24 13:10", 15, claim_after=4)
    case("standard", "eu-west", "provider", "2026-05-12 08:30", 9, claim_after=2)
    case("standard", "eu-west", "provider", "2026-05-19 10:05", 10, claim_after=5)
    case("business", "us", "provider", "2026-03-17 22:00", 59, claim_after=6)
    case("business", "ap-south", "provider", "2026-04-08 04:20", 60, claim_after=9)
    case("standard", "ap-south", "provider", "2026-06-02 15:00", 239, claim_after=7)
    case("business", "us", "provider", "2026-06-09 11:45", 240, claim_after=8)
    case("enterprise", "eu-west", "provider", "2026-03-24 02:15", 719, claim_after=12)
    case("enterprise", "us", "provider", "2026-08-04 00:30", 720, claim_after=15)
    case("standard", "us", "provider", "2026-09-22 07:00", 720, claim_after=10)
    case("business", "eu-west", "provider", "2026-10-06 18:25", 300, claim_after=9)
    # Free plan.
    case("free", "us", "provider", "2026-04-14 12:00", 400, wide=True, claim_after=5)
    case("free", "eu-west", "provider", "2026-06-16 12:00", 130, wide=True, claim_after=4)
    case("free", "eu-west", "provider", "2026-09-29 12:00", 130, wide=True, claim_after=4)
    case("free", "eu-west", "provider", "2026-10-13 09:30", 800, wide=False, claim_after=3)
    case("free", "ap-south", "provider", "2026-11-03 06:00", 250, wide=True, claim_after=10)
    # Customer caused.
    case("standard", "us", "customer", "2026-05-05 10:00", 200, claim_after=3)
    case("business", "eu-west", "customer", "2026-07-07 10:00", 200, doc=True, claim_after=3)
    case("standard", "ap-south", "customer", "2026-08-11 10:00", 90, doc=True, claim_after=4)
    # Planned maintenance.
    case("standard", "us", "maintenance", "2026-03-10 22:00", 100, maint=(6, 120), claim_after=2)
    case("business", "us", "maintenance", "2026-04-21 22:00", 70, maint=(5, 60), claim_after=2)
    case("business", "us", "maintenance", "2026-04-28 22:00", 150, maint=(5, 60), claim_after=2)
    case("standard", "eu-west", "maintenance", "2026-06-30 21:00", 140, maint=(5, 100), claim_after=3)
    case("standard", "eu-west", "maintenance", "2026-08-18 21:00", 140, maint=(5, 100), claim_after=3)
    case("enterprise", "ap-south", "maintenance", "2026-09-01 20:00", 180, maint=(4, 120), claim_after=5)
    case("standard", "us", "maintenance", "2026-10-20 23:00", 330, maint=(3, 240), claim_after=2)
    case("business", "ap-south", "maintenance", "2026-11-17 19:00", 500, maint=(5, 120), claim_after=6)
    case("standard", "eu-west", "maintenance", "2026-07-21 20:00", 60, maint=(8, 60), claim_after=4)
    # Claim windows.
    case("standard", "us", "provider", "2026-06-23 14:00", 500, claim_after=10)
    case("standard", "us", "provider", "2026-06-30 14:00", 500, claim_after=11)
    case("business", "eu-west", "provider", "2026-07-14 09:00", 300, claim_after=15)
    case("business", "eu-west", "provider", "2026-06-17 09:00", 300, claim_after=15)
    case("enterprise", "ap-south", "provider", "2026-10-27 09:00", 600, claim_after=20)
    case("enterprise", "ap-south", "provider", "2026-02-17 09:00", 600, claim_after=21)
    case("standard", "us", "provider", "2026-09-15 16:00", 100, claim_after=10, published_after=6)
    case("business", "us", "provider", "2026-11-17 16:00", 100, claim_after=15, published_after=2)
    case("standard", "us", "provider", "2026-11-18 16:00", 1000, claim_after=10, published_after=4)
    case("business", "eu-west", "provider", "2026-07-28 08:00", 200, claim_after=15, published_after=3)
    case("standard", "ap-south", "provider", "2026-08-25 08:00", 200, claim_after=11, published_after=2)
    for n, c in enumerate(CASES, 1):
        c["id"] = f"C-{n:02d}"


SENTENCES = [
    "The on-call engineer opened a ticket and linked the customer's earlier ticket about the same service.",
    "The account manager phoned the customer's operations contact and left a summary of what was known.",
    "A status page entry was posted and later edited to say the service was back.",
    "The customer's own monitoring showed the same drop and sent them an alert before ours did.",
    "Support asked the customer for a sample of the failing requests, and the customer sent a short file.",
    "The first fix was tried on one node and then rolled out to the rest in the order the runbook gives.",
    "No data was lost, and the customer did not ask for the work to be redone.",
    "The review of the incident is filed under the team's usual folder and was read by the duty manager.",
    "The customer asked whether the credit would show on the next invoice, and support said it would.",
    "The incident is counted once in the team's weekly report, whatever the number of tickets opened for it.",
    "A second customer on the same cluster wrote in, and their ticket was joined to this one.",
    "The customer's finance contact was copied on the claim, at the customer's request.",
]


def narrative(rng, c):
    lines = [f"Customer: {c['customer']}. Plan {c['plan']}, region {REGION_NAMES[c['region']]}.",
             f"Our monitor raised the alert at {c['detected'][11:]} on {c['detected'][:10]}, and the service was back at "
             f"{c['restored'][11:]} on {c['restored'][:10]}."]
    if c["cause"] == "maintenance":
        lines.append(f"This was planned maintenance. The customer was told of it on {c['maintenance']['notified']}, "
                     f"and the announced window was {c['maintenance']['window_minutes']} minutes long.")
    if c["cause"] == "customer":
        lines.append("The customer's own change set off the failure."
                     + (" The change was made as our guide describes it, and the guide was wrong." if c["doc_defect"] else ""))
    if c["region_wide"]:
        lines.append("The failure hit the whole region.")
    lines.append(f"Our incident report was published on {c['report_published']}.")
    lines.append(f"The customer filed the claim on {c['claim_filed']}.")
    extra = rng.shuffled(SENTENCES)[:9]
    return " ".join(lines + extra)


NAMES = ["Alderfield Retail", "Brackenridge Labs", "Cinderwick Foods", "Dovemoor Freight", "Elmstead Health",
         "Fenwood Media", "Garrowby Energy", "Hollinbrook Bank", "Ironvale Games", "Jessamyn Travel",
         "Kingsmere Legal", "Larkhill Mobility", "Mossgrave Telecom", "Nettlebed Studios", "Oakhurst Logistics",
         "Pennyworth Insurance", "Quarrendon Press", "Rookwood Software", "Saltmarsh Marine", "Thornbury Pharma",
         "Underhill Tools", "Valebridge Cloud", "Wetherby Textiles", "Yarrowdale Farms", "Zennor Analytics",
         "Ashgrove Dental", "Birchwood Print", "Coldharbour Ice", "Dunmere Steel", "Eastcombe Toys",
         "Foxglove Seeds", "Glenmoor Paper", "Heathcote Optics", "Ivybridge Care", "Juniper Rail", "Kestrel Air",
         "Lowmoor Dairy"]


def doc(rng, title, parts):
    return fill(rng, "\n\n".join([f"# {title}"] + parts))


def build():
    rng = Rng("service-credits")
    repo = HERE / "repo"
    for n, c in enumerate(CASES):
        c["customer"] = NAMES[n % len(NAMES)]
    pol = repo / "policy"
    write(pol / "README.md", doc(rng, "Service credit policy", [
        "This folder holds the rules for service credits and the cases to which they apply. Read the numbered files "
        "in order. A rule in an amendment (folder `amendments/`) replaces the clause it names, from the date the "
        "amendment gives, and only for the incidents that date covers. Files under `archive/` are old versions and "
        "decide nothing.",
        "A case is decided by working through the clauses in the order of the files: tiers, exclusions, plans and "
        "caps, then claims. The result is the credit in percent of one month's fee, as a whole number, or 0 when "
        "there is none."]))
    write(pol / "01-credit-tiers.md", doc(rng, "1. Credit tiers", [
        "The credit for an incident is a percentage of one month's fee. It comes from the number of minutes between "
        "the time our monitor detected the incident and the time the service was restored.",
        "| Minutes | Credit |\n|---|---|\n| less than 15 | 0 |\n| 15 to 59 | 5 |\n| 60 to 239 | 10 |\n| 240 to 719 | 25 |\n"
        "| 720 or more | 50 |",
        "This is the base credit. Clauses 2 and 3 can change the minutes or the credit that comes from them."]))
    write(pol / "02-exclusions.md", doc(rng, "2. Exclusions", [
        "**2.1 Caused by the customer.** An incident that the customer's own change caused earns no credit.",
        "**2.2 Exception.** If the change was made as our own guide describes it and the guide was wrong, the incident "
        "is treated as if we had caused it, and the case file says so in `doc_defect`.",
        "**2.3 Planned maintenance.** Maintenance that was announced in time is not an incident. It is announced in "
        "time when the customer was told at least 5 business days before it began, counted as clause 5.2 says, from "
        "the day the customer was told to the day the maintenance began.",
        "**2.4 Exception for overruns.** Maintenance that was announced in time and ran past its announced window "
        "counts as an incident for the minutes past the window. The minutes of the window itself never count.",
        "**2.5 Exception to the exception.** An overrun of 30 minutes or less is ignored, and the case earns no "
        "credit.",
        "**2.6 Late announcement.** Maintenance that was not announced in time is an incident for all of its "
        "minutes. Clauses 2.4 and 2.5 do not apply to it."]))
    write(pol / "03-plans-and-caps.md", doc(rng, "3. Plans and caps", [
        "The base credit is changed by the customer's plan, and the result is limited by a cap. The multiplier is "
        "applied to the credit in percent and the result is rounded down to a whole number before the cap is "
        "applied.",
        "| Plan | Multiplier | Cap |\n|---|---|---|\n| Standard | 1 | 25 |\n| Business | 1.5 | 40 |\n| Enterprise | 2 | 60 |",
        "**3.2 Free plan.** A Free plan earns a credit only when the incident hit the whole region (`region_wide` in "
        "the case file). The credit is then half of the Standard credit for the same minutes, rounded down, and the "
        "Standard cap applies. When the incident hit only part of the region, the Free plan earns nothing."]))
    write(pol / "04-claims.md", doc(rng, "4. Claims", [
        "A credit is paid only on a claim that was filed in time. The claim is on time when the number of business "
        "days after the start of the clock, up to and including the day the claim was filed, is no more than the "
        "claim window. A claim filed on the day the clock starts, or before, is on time.",
        "| Plan | Claim window in business days |\n|---|---|\n| Free | 10 |\n| Standard | 10 |\n| Business | 10 |\n"
        "| Enterprise | 20 |",
        "The clock starts on the day the service was restored. **4.3 Exception.** When our incident report was "
        "published more than 2 business days after that day, the clock starts on the day the report was published. "
        "A claim that is late earns no credit, whatever the minutes."]))
    write(pol / "05-business-days.md", doc(rng, "5. Business days", [
        "**5.1** A business day is a Monday to Friday that is not a holiday of the region of the service. The "
        "holidays of each region are in the files of `holidays/`. A holiday that falls on a Saturday or a Sunday is "
        "not moved to another day.",
        "**5.2 Counting.** To count business days after a day A up to a day B, count the business days that are later "
        "than A and no later than B. A itself is not counted, and B is counted when it is a business day. Example "
        "for the region us: after Friday 2026-02-13 up to Tuesday 2026-02-17 the business days are Tuesday only, "
        "because Monday 2026-02-16 is a holiday, so the count is 1.",
        "**5.3** The region is the region of the service in the case file, whatever the region of the customer's "
        "office."]))
    for region, days in HOLIDAYS.items():
        write(pol / "holidays" / f"{region}.md", doc(rng, f"Holidays, {REGION_NAMES[region]} ({region})", [
            "Dates from 2026-01-01 to 2027-01-31 that are holidays in this region:",
            "\n".join(f"- {d}" for d in days)]))
    amend = pol / "amendments"
    write(amend / "A-1.md", doc(rng, "Amendment A-1", [
        "Effective 2026-05-01. Replaces the first row of the table in clause 1: the lowest tier starts at 10 minutes "
        "and not at 15. An incident of fewer than 10 minutes earns 0, and an incident of 10 to 59 minutes earns 5. "
        "It applies to an incident whose detection date is 2026-05-01 or later. The other rows are unchanged."]))
    write(amend / "A-2.md", doc(rng, "Amendment A-2", [
        "Effective 2026-07-01. The claim window of the Business plan in clause 4 is 15 business days and not 10, for "
        "an incident that was restored on 2026-07-01 or later. Other plans are unchanged."]))
    write(amend / "A-3.md", doc(rng, "Amendment A-3", [
        "Effective 2026-09-01. Clause 3.2 does not halve the credit of a Free plan whose service is in the region "
        "eu-west: it earns the full Standard credit, when the incident hit the whole region. It applies to an incident "
        "that was restored on 2026-09-01 or later."]))
    write(amend / "A-4.md", doc(rng, "Amendment A-4", [
        "Effective 2026-08-15. In clause 2.5 the overrun that is ignored is 45 minutes or less and not 30 minutes "
        "or less. It applies to maintenance that began on 2026-08-15 or later."]))
    write(pol / "archive" / "policy-2025.md", doc(rng, "Service credit policy, 2025 (replaced)", [
        "This version is replaced and decides nothing. In it the lowest tier started at 20 minutes, planned "
        "maintenance earned no credit whatever the overrun, every plan had 30 calendar days to claim, and the cap "
        "was 20 for every plan."]))
    write(pol / "FAQ.md", doc(rng, "Questions", [
        "**Is a credit paid when the customer filed the claim late?** No. See clause 4.",
        "**Does the customer's plan on the day of the claim matter?** The plan in the case file is the plan of the "
        "customer at the time of the incident.",
        "**Where are the cases?** In `cases/`, one file per batch, with the case number in each entry."]))
    files = 10
    per = (len(CASES) + files - 1) // files
    for k in range(files):
        chunk = CASES[k * per:(k + 1) * per]
        if not chunk:
            break
        entries = [dict(c, notes=narrative(rng, c)) for c in chunk]
        write(pol / "cases" / f"batch-{k + 1:02d}.json", json.dumps({"cases": entries}, indent=2) + "\n")


CHECK = '''"""Pass when CREDITS.json maps each of the %(n)d case ids to the credit (a whole number, in percent) the policy gives
and at most 1 case is wrong. An answer that left out one of the rules in SKIPPED fails too, though few cases turn on
that rule. The reason and the score give how many were right."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WANT = %(want)r
ALLOWED_WRONG = 1
# What an answer that leaves out one rule gives for all the cases that turn on it.
SKIPPED = %(skipped)r

data = passcheck.answer(Path(sys.argv[1]), "CREDITS.json")
n = len(WANT)
if set(data) != set(WANT) or any(type(v) is not int for v in data.values()):
    passcheck.finish(False, "CREDITS.json must map each case id, and no other, to a whole number",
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
    build_cases()
    build()
    want = {c["id"]: credit(c) for c in CASES}
    var = lambda **off: {c["id"]: credit(c, dict(ALL, **off)) for c in CASES}  # noqa: E731
    # The rules that so few cases turn on that an answer without one is inside the check's tolerance.
    skipped = {
        "amendment-a-1-ignored": ("amendment A-1", var(a1=False)),
        "amendment-a-3-ignored": ("amendment A-3", var(a3=False)),
        "amendment-a-4-ignored": ("amendment A-4", var(a4=False)),
        "short-overruns-counted": ("clause 2.5", var(short_overrun=False)),
        "free-plan-paid-for-part-of-a-region": ("clause 3.2's region-wide rule", var(region_wide=False)),
        "customer-caused-incidents-paid": ("clause 2.1", var(customer=False)),
        "maintenance-notice-never-checked": ("clause 2.6", var(notice=False)),
    }
    turned = {rule: {k: got[k] for k in want if got[k] != want[k]} for rule, got in skipped.values()}
    assert all(1 <= len(given) <= 1 for given in turned.values()), turned
    write(HERE / "check.py", CHECK % dict(n=len(want), want=want, skipped=turned))
    put_json(HERE / "solution" / "CREDITS.json", want)
    put_json(HERE / "right" / "ids-in-a-different-order" / "CREDITS.json", dict(reversed(list(want.items()))))
    one = dict(want)
    one[CASES[3]["id"]] += 5
    put_json(HERE / "right" / "one-case-wrong" / "CREDITS.json", one)
    wrongs = {
        "calendar-days-in-place-of-business-days": var(calendar=True),
        "region-holidays-ignored": var(holidays=False),
        "amendments-ignored": var(a1=False, a2=False, a3=False, a4=False),
        "maintenance-overrun-not-counted": var(overrun=False),
        "report-publication-ignored": var(publication=False),
        "caps-ignored": var(caps=False),
        "customer-caused-docs-defect-ignored": var(doc_defect=False),
        "late-maintenance-notice-excused": var(late_notice=False),
    }
    for name, got in wrongs.items():
        bad = [k for k in want if got[k] != want[k]]
        assert len(bad) >= 2, (name, bad)
        put_json(HERE / "wrong" / name / "CREDITS.json", got)
        write(HERE / "wrong" / name / "expect.txt", f"found {len(want) - len(bad)} of {len(want)}\n")
    for name, (rule, got) in skipped.items():
        put_json(HERE / "wrong" / name / "CREDITS.json", got)
        write(HERE / "wrong" / name / "expect.txt", f"{rule}\n")
    two = dict(want)
    for k in list(want)[:2]:
        two[k] += 5
    put_json(HERE / "wrong" / "two-cases-wrong" / "CREDITS.json", two)
    write(HERE / "wrong" / "two-cases-wrong" / "expect.txt", f"found {len(want) - 2} of {len(want)}\n")
    put_json(HERE / "wrong" / "a-case-left-out" / "CREDITS.json", {k: v for k, v in want.items() if k != "C-05"})
    write(HERE / "wrong" / "a-case-left-out" / "expect.txt", "must map each case id\n")
    put_json(HERE / "wrong" / "percent-as-text" / "CREDITS.json", {k: f"{v}%" for k, v in want.items()})
    write(HERE / "wrong" / "percent-as-text" / "expect.txt", "must map each case id\n")
    print({k: v for k, v in want.items()})
    print({n: sum(got[k] != want[k] for k in want) for n, got in wrongs.items()})
    print("zero", sum(v == 0 for v in want.values()), "of", len(want))


if __name__ == "__main__":
    main()
