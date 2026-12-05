"""Writes repo/, solution/, right/ and wrong/ for this task from the facts in CONTRACTS, the same bytes on every system.

Run `python3 generate.py` from anywhere; it replaces those folders. The expected list is worked out here from the same
facts that write the documents, and check.py holds it as a literal so a grade never runs this file.
"""
import calendar
import datetime as dt
import json
import random
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVIEW = dt.date(2026, 12, 1)
CUTOFF = dt.date(2027, 3, 31)
SEED = 20261201

CUSTOMER = "Cobble Lane Outfitters, Inc."
CUSTOMER_ENTITY = "a Delaware corporation"
CUSTOMER_ADDR = "1180 Ferris Avenue, Columbus, Ohio 43215"
CUSTOMER_PEOPLE = [("Dana Okafor", "General Counsel"), ("Martin Lysander", "Chief Financial Officer"),
                   ("Priya Venkataraman", "Vice President, Operations"), ("Hollis Grayford", "Head of Procurement")]


def d(text):
    return dt.date.fromisoformat(text)


# One entry per contract. term: auto (renews by itself), fixed (expires), mutual (renews only if both agree in
# writing) or option (the customer may extend). start: cover (the date at the top), signature (the later signature)
# or order_form (the first Order Form's Service Start Date). notice: (count, "days" | "months" | "business_days").
# weekend: where the agreement moves a deadline off a weekend to the prior Business Day, or None.
CONTRACTS = [
    dict(slug="harrowdene-facility-services", vendor="Harrowdene Facility Services, Inc.", entity="an Ohio corporation",
         addr="77 Calder Street, Dayton, Ohio 45402", service="cleaning", fmt="md", dated=d("2025-02-01"),
         start="cover", initial=24, term="auto", renewal=12, notice=(60, "days"),
         letters=[dict(kind="fee", date=d("2026-05-04"))], expect=True),
    dict(slug="pellandine-print-and-mail", vendor="Pellandine Print & Mail, LLC",
         entity="a Pennsylvania limited liability company", addr="410 Vantor Road, Harrisburg, Pennsylvania 17101",
         service="print", fmt="txt", dated=d("2023-03-15"), start="cover", initial=24, term="auto", renewal=12,
         notice=(90, "days"), weekend="notices",
         amendments=[dict(date=d("2024-06-10"), changes=[("fees",)])], expect=True),
    dict(slug="corvane-it-support", vendor="Corvane IT Support, Inc.", entity="an Indiana corporation",
         addr="2200 Meridian Park Drive, Indianapolis, Indiana 46204", service="it", fmt="md", dated=d("2024-03-04"),
         start="cover", order_form=d("2024-04-01"), initial=36, term="auto", renewal=12, notice=(30, "business_days"),
         expect=True),
    dict(slug="tallisford-payroll-systems", vendor="Tallisford Payroll Systems, Inc.", entity="a Michigan corporation",
         addr="18 Orrel Plaza, Grand Rapids, Michigan 49503", service="payroll", fmt="md", dated=d("2025-03-20"),
         start="cover", initial=24, term="auto", renewal=12, notice=(3, "months"),
         amendments=[dict(date=d("2025-09-01"), changes=[("site",)])], expect=True),
    dict(slug="brindlemoor-security-services", vendor="Brindlemoor Security Services, LLC",
         entity="an Ohio limited liability company", addr="5 Wenlock Court, Cleveland, Ohio 44114", service="guarding",
         fmt="txt", dated=d("2025-01-20"), start="signature", signed=(d("2025-02-03"), d("2025-02-10")), initial=24,
         term="auto", renewal=12, notice=(60, "days"), weekend="notices", expect=True),
    dict(slug="quellstone-telecom", vendor="Quellstone Telecom, Inc.", entity="a Kentucky corporation",
         addr="900 Halden Avenue, Louisville, Kentucky 40202", service="telecom", fmt="md", dated=d("2024-02-02"),
         start="order_form", order_form=d("2024-03-11"), initial=36, term="auto", renewal=12, notice=(60, "days"),
         weekend="notices", amendments=[dict(date=d("2025-07-14"), changes=[("fees",)])], expect=True),
    dict(slug="ashvarrow-waste-services", vendor="Ashvarrow Waste Services, Inc.", entity="an Ohio corporation",
         addr="3130 Tollgate Road, Columbus, Ohio 43207", service="waste", fmt="txt", dated=d("2024-02-12"),
         start="cover", initial=24, term="auto", renewal=12, notice=(60, "days"), weekend="interpretation",
         expect=True),
    dict(slug="verrandt-courier", vendor="Verrandt Courier Co.", entity="a West Virginia corporation",
         addr="66 Brassey Lane, Charleston, West Virginia 25301", service="courier", fmt="md", dated=d("2024-01-22"),
         start="cover", initial=36, term="auto", renewal=12, notice=(90, "days"),
         amendments=[dict(date=d("2024-05-02"), changes=[("notice", (120, "days"))]),
                     dict(date=d("2025-11-17"), changes=[("notice", (45, "days")), ("fees",)])], expect=True),
    dict(slug="osgrove-analytics", vendor="Osgrove Analytics, Inc.", entity="a Delaware corporation",
         addr="1500 Pelham Street, Pittsburgh, Pennsylvania 15222", service="analytics", fmt="md",
         dated=d("2024-03-25"), start="cover", initial=36, term="fixed",
         amendments=[dict(date=d("2025-04-01"), changes=[("auto", 12, (90, "days"))])], expect=True),
    dict(slug="marrowby-catering", vendor="Marrowby Catering, LLC", entity="an Ohio limited liability company",
         addr="241 Quarry Hill Road, Akron, Ohio 44308", service="catering", fmt="txt", dated=d("2023-09-04"),
         start="cover", initial=36, term="auto", renewal=12, notice=(90, "days"),
         amendments=[dict(date=d("2024-08-01"), changes=[("initial", 48)]),
                     dict(date=d("2026-02-02"), changes=[("initial", 42)])], expect=True),
    dict(slug="kestovar-cloud", vendor="Kestovar Cloud, Inc.", entity="a Delaware corporation",
         addr="350 Linden Wharf, Baltimore, Maryland 21202", service="hosting", fmt="md", dated=d("2022-09-01"),
         start="cover", initial=24, term="auto", renewal=6, notice=(30, "days"),
         letters=[dict(kind="address", date=d("2025-10-06"))], expect=True),
    dict(slug="dunmarsh-logistics", vendor="Dunmarsh Logistics, Inc.", entity="an Illinois corporation",
         addr="7400 Pellam Industrial Way, Joliet, Illinois 60436", service="warehousing", fmt="md",
         dated=d("2024-02-26"), start="cover", initial=36, term="auto", renewal=12, notice=(60, "days"),
         weekend="notices",
         amendments=[dict(date=d("2025-06-02"), changes=[("notice", (20, "business_days"))]),
                     dict(date=d("2026-03-16"), changes=[("fees",)])], expect=True),
    dict(slug="greywold-laboratories", vendor="Greywold Laboratories, Inc.", entity="a New Jersey corporation",
         addr="12 Ambrose Lane, Princeton, New Jersey 08540", service="testing", fmt="md", dated=d("2025-03-01"),
         start="cover", initial=24, term="fixed",
         amendments=[dict(date=d("2025-10-20"), changes=[("fees",)])], expect=False),
    dict(slug="thornick-office-supply", vendor="Thornick Office Supply, LLC",
         entity="an Ohio limited liability company", addr="820 Wexley Street, Toledo, Ohio 43604", service="supplies",
         fmt="txt", dated=d("2025-01-15"), start="cover", initial=24, term="mutual", renewal=12,
         notice=(90, "days"), weekend="notices", expect=False),
    dict(slug="wexcombe-engineering-services", vendor="Wexcombe Engineering Services, Inc.",
         entity="a Pennsylvania corporation", addr="44 Garrow Drive, Erie, Pennsylvania 16501", service="maintenance",
         fmt="md", dated=d("2024-02-10"), start="cover", initial=36, term="auto", renewal=12, notice=(60, "days"),
         amendments=[dict(date=d("2025-08-18"), changes=[("expire",)])], expect=False),
    dict(slug="orrinvale-media", vendor="Orrinvale Media, Inc.", entity="a New York corporation",
         addr="61 Carrick Street, Buffalo, New York 14202", service="advertising", fmt="txt", dated=d("2024-03-01"),
         start="cover", initial=36, term="auto", renewal=12, notice=(60, "days"),
         amendments=[dict(date=d("2025-01-13"), changes=[("fees",)]),
                     dict(date=d("2026-04-06"), changes=[("opt_in",)])], expect=False),
    dict(slug="saltrigg-energy-partners", vendor="Saltrigg Energy Partners, LLC",
         entity="a Texas limited liability company", addr="1900 Bramwell Tower, Houston, Texas 77002",
         service="energy", fmt="md", dated=d("2024-01-15"), start="cover", initial=36, term="auto", renewal=12,
         notice=(90, "days"), weekend="interpretation",
         amendments=[dict(date=d("2025-05-19"), changes=[("initial", 48), ("fees",)])], expect=False),
    dict(slug="bellcrane-linen-services", vendor="Bellcrane Linen Services, Inc.", entity="an Ohio corporation",
         addr="15 Tanner Row, Cincinnati, Ohio 45202", service="linen", fmt="md", dated=d("2024-03-31"),
         start="cover", initial=12, term="auto", renewal=12, notice=(30, "days"), weekend="notices", expect=False),
    dict(slug="ravensholt-climate-systems", vendor="Ravensholt Climate Systems, Inc.", entity="a Michigan corporation",
         addr="402 Furnival Avenue, Detroit, Michigan 48226", service="hvac", fmt="txt", dated=d("2024-02-15"),
         start="cover", initial=36, term="auto", renewal=12, notice=(60, "days"), convenience=90,
         letters=[dict(kind="terminate", date=d("2026-07-20"), effective=d("2026-10-31")),
                  dict(kind="terminate_ack", date=d("2026-07-29"), effective=d("2026-10-31"))], expect=False),
    dict(slug="caddowan-software", vendor="Caddowan Software, Inc.", entity="a Delaware corporation",
         addr="88 Selwick Road, Columbus, Ohio 43219", service="pos", fmt="md", dated=d("2024-01-10"), start="cover",
         initial=36, term="auto", renewal=12, notice=(60, "days"),
         letters=[dict(kind="non_renewal", date=d("2026-10-05")), dict(kind="non_renewal_ack", date=d("2026-10-09"))],
         expect=False),
    dict(slug="imbrey-language-services", vendor="Imbrey Language Services, LLC",
         entity="a Massachusetts limited liability company", addr="27 Marlowe Street, Boston, Massachusetts 02110",
         service="translation", fmt="md", dated=d("2025-04-01"), start="cover", order_form=d("2025-04-14"),
         initial=24, term="auto", renewal=12, notice=(45, "days"), expect=False),
    dict(slug="yelverby-staffing", vendor="Yelverby Staffing, Inc.", entity="an Ohio corporation",
         addr="3300 Cavendale Boulevard, Columbus, Ohio 43229", service="staffing", fmt="txt", dated=d("2024-08-15"),
         start="cover", initial=36, term="auto", renewal=12, notice=(90, "days"), weekend="interpretation",
         amendments=[dict(date=d("2025-02-24"), changes=[("site",)])], expect=False),
    dict(slug="glenhurrow-pest-control", vendor="Glenhurrow Pest Control, LLC",
         entity="an Indiana limited liability company", addr="140 Ashby Road, Fort Wayne, Indiana 46802",
         service="pest", fmt="md", dated=d("2024-03-01"), start="signature", signed=(d("2024-03-27"), d("2024-04-06")),
         initial=36, term="auto", renewal=12, notice=(60, "days"), expect=False),
    dict(slug="nettlewick-asset-recovery", vendor="Nettlewick Asset Recovery, Inc.", entity="a Delaware corporation",
         addr="9 Penhallow Street, Wilmington, Delaware 19801", service="disposal", fmt="txt", dated=d("2024-06-03"),
         start="cover", initial=36, term="auto", renewal=12, notice=(60, "days"),
         amendments=[dict(date=d("2025-03-03"), changes=[("initial", 33)]),
                     dict(date=d("2026-05-11"), changes=[("initial", 39)])], expect=False),
    dict(slug="aldvane-water-systems", vendor="Aldvane Water Systems, Inc.", entity="a Kentucky corporation",
         addr="505 Rennick Lane, Lexington, Kentucky 40507", service="water", fmt="md", dated=d("2023-11-01"),
         start="cover", initial=24, term="auto", renewal=12, notice=(30, "days"), weekend="notices",
         letters=[dict(kind="fee", date=d("2026-09-14"))], expect=False),
    dict(slug="fairhollin-advisory", vendor="Fairhollin Advisory, LLC", entity="a Delaware limited liability company",
         addr="230 Strand Square, Chicago, Illinois 60606", service="consulting", fmt="md", dated=d("2025-03-01"),
         start="cover", initial=24, term="option", renewal=12, notice=(60, "days"), expect=False),
    dict(slug="morwick-sign-works", vendor="Morwick Sign Works, Inc.", entity="an Ohio corporation",
         addr="61 Kilner Street, Canton, Ohio 44702", service="signage", fmt="txt", dated=d("2024-03-20"),
         start="order_form", order_form=d("2024-04-15"), initial=36, term="auto", renewal=12, notice=(60, "days"),
         expect=False),
    dict(slug="quarrendell-freight-lines", vendor="Quarrendell Freight Lines, Inc.", entity="a Tennessee corporation",
         addr="4100 Larchmont Parkway, Memphis, Tennessee 38118", service="freight", fmt="md", dated=d("2023-10-01"),
         start="cover", initial=24, term="auto", renewal=24, notice=(90, "days"), weekend="interpretation",
         amendments=[dict(date=d("2024-11-04"), changes=[("site",)])], expect=False),
    dict(slug="stanvardt-elevator", vendor="Stanvardt Elevator Co.", entity="a Pennsylvania corporation",
         addr="17 Coulter Avenue, Philadelphia, Pennsylvania 19103", service="elevator", fmt="md",
         dated=d("2024-05-17"), start="cover", initial=36, term="auto", renewal=12, notice=(30, "business_days"),
         expect=False),
    dict(slug="lowmere-records-storage", vendor="Lowmere Records Storage, Inc.", entity="an Ohio corporation",
         addr="2900 Brackley Road, Springfield, Ohio 45505", service="records", fmt="txt", dated=d("2024-06-30"),
         start="cover", initial=36, term="auto", renewal=12, notice=(90, "days"),
         amendments=[dict(date=d("2025-12-01"), changes=[("fees",)])], expect=False),
]

SERVICES = {
    "cleaning": ("Cleaning Services", "commercial cleaning of offices, stores and distribution space",
                 ["clean each Site to the specification in Schedule 2, at the frequencies stated there",
                  "supply all cleaning materials, consumables and equipment, using products that meet the "
                  "environmental standards in Schedule 2",
                  "keep a cleaning log at each Site and make it available to the Customer's site manager on request"]),
    "print": ("Print and Mail Services", "printing, inserting and mailing of statements, catalogues and direct mail",
              ["print each job to the proof the Customer approved, on stock of the weight stated in the job ticket",
               "hand each mailing to the postal carrier within two Business Days after approval of the proof",
               "keep mailing lists separate from other clients' data and destroy them when each job is complete"]),
    "it": ("Managed IT Services", "service desk, device management and network monitoring for stores and offices",
           ["staff a service desk from 7 a.m. to 9 p.m. Eastern Time on every day of the year",
            "monitor the Customer's network devices and respond to alerts in line with the Service Levels",
            "keep an accurate inventory of the devices it manages and share it with the Customer each quarter"]),
    "payroll": ("Payroll Services", "a hosted payroll platform and payroll processing for salaried and hourly staff",
                ["run each payroll on the schedule the Customer sets in the platform",
                 "calculate, withhold and file payroll taxes in each jurisdiction where the Customer has employees",
                 "correct any payroll error it causes within two Business Days after it is reported"]),
    "guarding": ("Security Services", "uniformed guarding, mobile patrols and alarm response",
                 ["provide guards who hold every licence required in the state where they work",
                  "follow the post orders for each Site, as the Customer updates them from time to time",
                  "report every incident to the Customer's duty manager within one hour after it occurs"]),
    "telecom": ("Connectivity Services", "data circuits, voice lines and managed routers for each store",
                ["install each circuit by the date in the relevant Order Form",
                 "monitor each circuit around the clock and open a fault ticket within fifteen minutes after "
                 "detecting an outage",
                 "keep spare routers at regional depots so that a failed router can be replaced the next day"]),
    "waste": ("Waste Services", "collection, recycling and disposal of general and recyclable waste",
              ["collect waste from each Site on the days in Schedule 2",
               "supply, maintain and replace containers of the sizes in Schedule 2",
               "give the Customer a monthly report of tonnage collected and the share recycled"]),
    "courier": ("Courier Services", "same-day and next-day delivery of parcels between stores and depots",
                ["collect parcels within the collection windows in Schedule 2",
                 "give the Customer tracking for every parcel through its online portal",
                 "carry insurance for goods in transit up to the limit in Clause 14"]),
    "analytics": ("Analytics Services", "a hosted retail analytics platform, dashboards and data feeds",
                  ["make the platform available in line with the Service Levels",
                   "load the Customer's sales and stock data each night and refresh the dashboards by 6 a.m.",
                   "give the Customer an export of all of its data on request, in a common file format"]),
    "catering": ("Catering Services", "staff canteen and meeting catering at the head office and the distribution "
                 "center", ["serve meals at the times and to the menus agreed with the Customer each quarter",
                            "meet all food safety laws and keep its kitchens open to inspection by the Customer",
                            "label every dish with the allergens it contains"]),
    "hosting": ("Cloud Services", "hosted infrastructure, backup and disaster recovery for the e-commerce platform",
                ["host the Customer's systems in two data centers at least 100 miles apart",
                 "back up the Customer's data every four hours and keep each backup for 35 days",
                 "test the disaster recovery plan with the Customer at least once a year"]),
    "warehousing": ("Warehousing Services", "storage, picking, packing and dispatch of goods from a third-party "
                    "warehouse", ["receive, store and dispatch goods in line with the procedures in Schedule 2",
                                  "keep stock records that are at least 99.5% accurate at each count",
                                  "carry out a full stock count at least once a year with the Customer present"]),
    "testing": ("Testing Services", "laboratory testing of products for safety and labelling compliance",
                ["test each product sample against the standards named in the test request",
                 "issue a written report within ten Business Days after receiving each sample",
                 "keep each sample for ninety days after its report and then return or destroy it"]),
    "supplies": ("Supply Services", "office supplies, packaging materials and store consumables",
                 ["deliver each order within two Business Days after it is placed",
                  "keep the catalogue prices in Schedule 1 fixed for each Contract Year",
                  "accept returns of unopened goods within thirty days after delivery"]),
    "maintenance": ("Maintenance Services", "planned and reactive maintenance of building systems at each Site",
                    ["carry out planned maintenance in line with the schedule in Schedule 2",
                     "attend emergencies within four hours after a call",
                     "keep a maintenance record for each asset and give it to the Customer each quarter"]),
    "advertising": ("Media Services", "planning and buying of digital advertising",
                    ["plan and buy media within the budgets the Customer approves in writing",
                     "pass on all rebates and discounts it receives from media owners",
                     "report campaign results to the Customer each week"]),
    "energy": ("Energy Services", "procurement and management of electricity supply for the Customer's sites",
               ["obtain at least three supplier quotations for each supply contract",
                "check every supplier invoice and recover any overcharge for the Customer",
                "report the Customer's usage and spend each month"]),
    "linen": ("Linen Services", "rental, laundering and delivery of uniforms, towels and mats",
              ["collect soiled items and deliver clean items each week on the agreed day",
               "replace any item that is worn or damaged at no extra charge",
               "keep stock levels at each Site at the par levels in Schedule 2"]),
    "hvac": ("HVAC Services", "maintenance and repair of heating, ventilation and air conditioning equipment",
             ["carry out planned maintenance on each unit twice a year",
              "attend a breakdown within four hours during trading hours",
              "use only parts that meet the equipment maker's specification"]),
    "pos": ("Software Services", "point-of-sale software, payment integration and support for every store",
            ["make the software available in line with the Service Levels",
             "release security fixes within the times in Schedule 3",
             "give the Customer at least sixty days' notice of any change that removes a feature"]),
    "translation": ("Language Services", "translation of product content, packaging and customer communications",
                    ["use translators who are native speakers of the target language",
                     "return each job by the deadline in the job request",
                     "keep a translation memory for the Customer and give it to the Customer on request"]),
    "staffing": ("Staffing Services", "temporary warehouse and store staff for peak periods",
                 ["supply workers with the skills and checks set out in each staffing request",
                  "pay its workers at least the rates required by law",
                  "replace any worker the Customer reasonably asks to be replaced within one Business Day"]),
    "pest": ("Pest Control Services", "inspection and treatment of pest activity at stores and warehouses",
             ["inspect each Site at the frequencies in Schedule 2",
              "attend any reported pest activity within one Business Day",
              "use only treatments approved for use near food and goods for sale"]),
    "disposal": ("Asset Recovery Services", "collection, data erasure and recycling of retired IT equipment",
                 ["collect equipment within five Business Days after each request",
                  "erase all data on each device to the standard in Schedule 2 and certify the erasure",
                  "resell or recycle the equipment and credit the Customer with the agreed share of proceeds"]),
    "water": ("Water Services", "rental and servicing of water coolers and supply of bottled water",
              ["install and service coolers at each Site",
               "sanitise each cooler every three months",
               "deliver bottled water on the agreed schedule"]),
    "consulting": ("Advisory Services", "advice on store operations, labor scheduling and inventory planning",
                   ["deliver the work set out in each statement of work",
                    "assign the named consultants in each statement of work and not replace them without consent",
                    "give the Customer a written report at the end of each phase"]),
    "signage": ("Signage Services", "design, manufacture, installation and maintenance of store signs",
                ["install signs in line with the drawings the Customer approves",
                 "inspect every illuminated sign twice a year and repair faults within five Business Days",
                 "obtain any permits needed for the signs it installs"]),
    "freight": ("Freight Services", "full truckload and less-than-truckload transport between suppliers and "
                "distribution centers", ["provide trucks and drivers for each load the Customer tenders",
                                         "deliver each load within the transit time in Schedule 2",
                                         "report every delay to the Customer as soon as it becomes aware of it"]),
    "elevator": ("Elevator Services", "maintenance and repair of elevators and escalators",
                 ["carry out monthly maintenance visits on each elevator and escalator",
                  "respond to a trapped passenger call within forty-five minutes",
                  "arrange the statutory inspections and keep the certificates current"]),
    "records": ("Records Services", "secure storage, retrieval and destruction of paper records",
                ["store boxes in a secure facility with fire suppression and access control",
                 "deliver a requested box by the next Business Day",
                 "destroy records only on the Customer's written instruction and certify each destruction"]),
}

ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
        "seventeen eighteen nineteen").split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def words(n):
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else "-" + ONES[n % 10])
    rest = n % 100
    return ONES[n // 100] + " hundred" + ("" if rest == 0 else " and " + words(rest))


def count(n, unit):
    return f"{words(n)} ({n}) {unit}"


def period(notice):
    n, unit = notice
    return count(n, {"days": "days", "months": "months" if n > 1 else "month",
                     "business_days": "Business Days"}[unit])


def add_months(day, months):
    y, m = divmod(day.month - 1 + months, 12)
    year, month = day.year + y, m + 1
    return dt.date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def deadline(end, notice, weekend):
    n, unit = notice
    if unit == "days":
        out = end - dt.timedelta(days=n)
    elif unit == "months":
        out = add_months(end, -n)
    else:
        out = end
        for _ in range(n):
            out -= dt.timedelta(days=1)
            while out.weekday() >= 5:
                out -= dt.timedelta(days=1)
    if weekend:
        while out.weekday() >= 5:
            out -= dt.timedelta(days=1)
    return out


def terms_in_force(c, use_amendments=True):
    t = dict(term=c["term"], initial=c["initial"], renewal=c.get("renewal"), notice=c.get("notice"))
    for amd in (c.get("amendments", []) if use_amendments else []):
        for change in amd["changes"]:
            if change[0] == "notice":
                t["notice"] = change[1]
            elif change[0] == "initial":
                t["initial"] = change[1]
            elif change[0] in ("expire", "opt_in"):
                t["term"] = change[0]
            elif change[0] == "auto":
                t.update(term="auto", renewal=change[1], notice=change[2])
    return t


def start_date(c):
    return {"cover": c["dated"], "signature": max(c.get("signed", (c["dated"],))),
            "order_form": c.get("order_form")}[c["start"]]


def renewal(c, use_amendments=True, use_letters=True):
    """(renewal_date, notice_deadline) when the contract renews by itself after REVIEW and before CUTOFF, else None."""
    t = terms_in_force(c, use_amendments)
    kinds = {x["kind"] for x in c.get("letters", [])} if use_letters else set()
    if t["term"] != "auto" or kinds & {"terminate", "non_renewal"}:
        return None
    day = add_months(start_date(c), t["initial"])
    while day <= REVIEW:
        day = add_months(day, t["renewal"])
    if day >= CUTOFF:
        return None
    return day, deadline(day - dt.timedelta(days=1), t["notice"], c.get("weekend"))


def long_date(day, us):
    return f"{calendar.month_name[day.month]} {day.day}, {day.year}" if us else f"{day.day} {calendar.month_name[day.month]} {day.year}"


class Doc:
    """Builds one document as Markdown or plain text."""

    def __init__(self, fmt):
        self.fmt, self.out = fmt, []

    def title(self, text):
        self.out.append(f"# {text}" if self.fmt == "md" else text.upper())

    def heading(self, text):
        self.out.append(f"## {text}" if self.fmt == "md" else text.upper())

    def clause(self, num, label, text):
        lead = f"**{label}.**" if self.fmt == "md" else f"{label}."
        self.out.append(f"{num} {lead} {text}" if label else f"{num} {text}")

    def para(self, text):
        self.out.append(text)

    def table(self, rows):
        if self.fmt == "md":
            self.out.append("| " + " | ".join(rows[0]) + " |\n|" + "---|" * len(rows[0]) + "\n"
                            + "\n".join("| " + " | ".join(r) + " |" for r in rows[1:]))
        else:
            width = max(len(cell) for row in rows for cell in row) + 2
            self.out.append("\n".join("".join(cell.ljust(width) for cell in row).rstrip() for row in rows))

    def text(self):
        return "\n\n".join(self.out) + "\n"


class Agreement:
    def __init__(self, c, rng):
        self.c, self.rng = c, rng
        self.us = rng.random() < 0.5
        self.P = rng.choice(["Supplier", "Provider", "Contractor", "Vendor"])
        self.C = rng.choice(["Customer", "Client"])
        self.svc_name, self.svc_desc, self.svc_duties = SERVICES[c["service"]]
        self.title = rng.choice(["Master Services Agreement", "Services Agreement", "Supply of Services Agreement",
                                 "Master Agreement for Services"])
        self.fee = rng.choice(range(2400, 48000, 150))
        self.people = rng.sample(CUSTOMER_PEOPLE, 2)
        first = rng.choice("Alder Bram Corin Delphine Emeric Fenna Garnet Halle Ivo Juno Kellan Lark Mirren Nash "
                           "Orla Pell Quill Rowan Sabine Tamsin".split())
        last = rng.choice("Ashgrove Brannock Calloway Dunleavy Eckhart Farrow Galloway Hensley Ingram Jessop Kilbride "
                          "Lowery Marchetti Northam Oakes Prentiss Quarry Redfern Selby Thackeray".split())
        self.vendor_signer = (f"{first} {last}", rng.choice(["President", "Chief Executive Officer",
                                                             "Vice President, Sales", "Managing Director"]))
        self.convenience = c.get("convenience") or rng.choice([None, 60, 90, 120, 180])
        self.num = {}
        self.terms = c["term"]
        self.notice = c.get("notice")

    def thin(self, name, items):
        """Drops some optional clauses so that no two agreements carry the same boilerplate."""
        optional = {"services": {"Personnel", "Subcontracting", "Changes"},
                    "fees": {"Disputes", "Taxes", "Late payment"},
                    "termination": {"Exit assistance", "Survival", "Insolvency"},
                    "general": {"Force majeure", "Assignment", "Disputes", "Waiver and severability", "Counterparts"},
                    }.get(name, set())
        kept = [it for it in items if it[0] not in optional or self.rng.random() < 0.3]
        if name == "confidentiality":
            kept = kept[:2] + [it for it in kept[2:] if self.rng.random() < 0.5]
        return kept

    def date(self, day):
        return long_date(day, self.us)

    # Sections: each returns (title, [(label, text)]) with clause numbers filled in later.
    def definitions(self):
        P, C = self.P, self.C
        items = [
            ("Applicable Law", "means every law, regulation and binding code that applies to a party or to the Services."),
            ("Business Day", "means a day other than a Saturday or a Sunday."),
            ("Charges", f"means the charges for the Services set out in Schedule 1 or in an Order Form."),
            ("Confidential Information", "means information of a party, in any form, that is marked as "
             "confidential or that a reasonable person would understand to be confidential, but not information "
             "that is or becomes public other than through a breach of this Agreement."),
            ("Contract Year", "means each period of twelve months starting on the first day of the Initial Term or on "
             "an anniversary of that day."),
            ("Services", f"means the {self.svc_name.lower()} described in Clause {self.num['services']} and in any "
             "Order Form."),
            ("Site", f"means each property of {C} at which the Services are performed, as listed in Schedule 2 or "
             "in an Order Form."),
            ("Order Form", f"means an order for Services in the form in Schedule 3, signed by both parties."),
        ]
        if self.c["start"] == "signature":
            items.append(("Effective Date", "means the date on which this Agreement has been signed by both "
                          "parties, being the later of the two dates in the signature block."))
        if self.c["start"] == "order_form" or self.c.get("order_form"):
            items.append(("Service Start Date", "means the date stated as such in an Order Form."))
        self.rng.shuffle(items)
        items.sort(key=lambda x: x[0])
        out = [("", "In this Agreement:")]
        for name, meaning in items:
            out.append(("", f'"{name}" {meaning}'))
        out.append(("", "Headings are for convenience only. The words \"including\" and \"includes\" are not words "
                    "of limitation. A reference to a Clause or Schedule is to a clause of or schedule to this "
                    "Agreement."))
        if self.c.get("weekend") == "interpretation":
            out.append(("", "Where this Agreement requires anything to be done on or by a day that is not a Business "
                        "Day, it must be done on or by the Business Day immediately before that day."))
        if self.rng.random() < 0.5:
            out.append(("", "If there is a conflict between the clauses of this Agreement and an Order Form, the "
                        "clauses of this Agreement prevail unless the Order Form expressly says otherwise."))
        return "Definitions and interpretation", out

    def services(self):
        P, C = self.P, self.C
        out = [("Scope", f"{P} will provide the Services to {C} at each Site until this Agreement ends. The Services are {self.svc_desc}.")]
        for i, duty in enumerate(self.svc_duties):
            out.append(("", f"{P} will {duty}."))
        out.append(("Standard of performance", f"{P} will perform the Services with the skill, care and diligence "
                    "expected of a competent provider of similar services, in compliance with Applicable Law and "
                    f"with {C}'s site rules notified to {P} in advance."))
        out.append(("Personnel", f"{P} will ensure that every person it uses to perform the Services is suitably "
                    "trained and supervised, and will remove from the Services any person who, in the reasonable "
                    f"opinion of {C}, is not performing to the required standard."))
        if self.rng.random() < 0.6:
            out.append(("Subcontracting", f"{P} may not subcontract any part of the Services without {C}'s prior "
                        f"written consent, which {C} will not unreasonably withhold. {P} remains responsible for "
                        "the acts and omissions of its subcontractors as if they were its own."))
        out.append(("Changes", "Either party may propose a change to the Services. No change takes effect until "
                    "both parties have agreed it in writing, including any change to the Charges."))
        return self.svc_name, out

    def customer(self):
        P, C = self.P, self.C
        return f"{C} responsibilities", [
            ("", f"{C} will give {P} safe access to each Site during the hours agreed for the Services."),
            ("", f"{C} will provide the information and decisions that {P} reasonably asks for, in good time."),
            ("", f"{C} will tell {P} promptly of any hazard at a Site that {C} knows about and that could affect "
             f"{P}'s personnel."),
            ("", f"{P} is not liable for any failure to perform the Services to the extent it is caused by {C}'s "
             f"failure to meet its responsibilities under this Clause, provided {P} told {C} of the failure "
             "promptly."),
        ]

    def fees(self):
        P, C = self.P, self.C
        out = [
            ("Charges", f"{C} will pay the Charges. The base monthly charge at the start of the Initial Term is "
             f"US${self.fee:,}, plus charges for additional services at the rates in Schedule 1."),
            ("Invoices", f"{P} will invoice {C} monthly in arrears. Each invoice must show the purchase order number "
             f"{C} gives and enough detail for {C} to check it."),
            ("Payment", f"{C} will pay each correct and undisputed invoice within "
             f"{self.rng.choice(['thirty (30)', 'forty-five (45)', 'sixty (60)'])} days after receiving it, by "
             f"electronic transfer to the account {P} names in writing."),
            ("Disputes", f"If {C} disputes an invoice in good faith, it will pay the undisputed part and tell {P} "
             "the reasons for the dispute. The parties will try to resolve the dispute under Clause "
             f"{self.num['general']}."),
            ("Taxes", "The Charges exclude sales and use tax, which the paying party will pay where it applies. "
             "Each party is responsible for taxes on its own income."),
            ("Adjustment", f"{P} may increase the Charges once in each Contract Year after the first, by giving "
             f"{C} at least sixty (60) days' written notice. No increase may exceed the rise in the Consumer Price "
             "Index for All Urban Consumers over the previous twelve months, or four percent, whichever is less."),
        ]
        if self.rng.random() < 0.5:
            out.append(("Late payment", f"{P} may charge interest on any undisputed amount not paid when due at "
                        "one percent per month, or the highest rate permitted by law if lower."))
        return "Charges and payment", out

    def service_levels(self):
        P, C = self.P, self.C
        return "Service levels", [
            ("", f"{P} will meet or exceed the service levels in Schedule 2 (the \"Service Levels\")."),
            ("", f"{P} will report its performance against each Service Level to {C} each month, within ten "
             "Business Days after the end of the month."),
            ("", f"If {P} fails to meet a Service Level, it will credit {C} with the service credit set out in "
             "Schedule 2. Service credits are a price adjustment reflecting the reduced value of the Services and "
             "are not an estimate of loss."),
            ("", f"If {P} fails to meet the same Service Level in three consecutive months, or in any four months "
             f"in a Contract Year, {C} may treat the failure as a material breach for the purposes of Clause "
             f"{self.num['termination']}."),
            ("", f"The parties will meet each quarter to review the Services, the Service Levels and any planned "
             "changes."),
        ]

    def term_clauses(self):
        """The term clauses as first signed, with the exact phrases an amendment may later replace."""
        c, P, C = self.c, self.P, self.C
        initial = count(c["initial"], "months")
        if c["start"] == "order_form":
            begin = (f"The term of this Agreement starts on the Service Start Date stated in the first Order Form "
                     f"and continues for an initial period of {initial} (the \"Initial Term\").")
            pre = (f"This Agreement binds the parties from the Effective Date. The first Order Form will be signed "
                   "with this Agreement.")
        else:
            begin = self.rng.choice([
                f"This Agreement starts on the Effective Date and continues for an initial period of {initial} "
                "(the \"Initial Term\").",
                f"This Agreement commences on the Effective Date and, unless ended earlier under Clause "
                f"{self.num['termination']}, continues for {initial} (the \"Initial Term\").",
            ])
            pre = None
        self.initial_phrase = initial
        renew = self.renew_text(c["term"], c.get("renewal"), self.notice)
        out = []
        if pre:
            out.append(("Commencement", pre))
        out.append(("Initial Term", begin))
        self.num["renew"] = len(out) + 1
        self.num["initial"] = len(out)
        out.append(("Renewal" if c["term"] in ("auto", "mutual", "option") else "Expiry", renew))
        out.append(("Order Forms", "Each Order Form continues for as long as this Agreement continues, unless the "
                    "Order Form states a shorter period."))
        if c["term"] == "auto" and self.rng.random() < 0.6:
            out.append(("Charges on renewal", f"The Charges for each Renewal Term are the Charges in force at the "
                        f"end of the preceding term, adjusted only as permitted by Clause {self.num['fees']}."))
        return "Term", out

    def notice_phrase(self, notice, style):
        p = period(notice)
        return [f"at least {p} before the end of the Initial Term or the then-current Renewal Term",
                f"not less than {p} before the end of the then-current term",
                f"no later than {p} before the expiry of the Initial Term or of the Renewal Term then in progress"
                ][style]

    def renew_text(self, kind, renewal_months, notice):
        P, C = self.P, self.C
        if kind == "auto":
            self.style = self.rng.randrange(3)
            self.phrase = period(notice)
            rp = count(renewal_months, "months")
            return self.rng.choice([
                f"At the end of the Initial Term and of each Renewal Term, this Agreement renews automatically for "
                f"a further period of {rp} (each a \"Renewal Term\") unless either party gives the other written "
                f"notice of non-renewal {self.notice_phrase(notice, self.style)}.",
                f"Unless either party gives the other written notice of non-renewal "
                f"{self.notice_phrase(notice, self.style)}, this Agreement will automatically renew at the end of "
                f"the Initial Term, and at the end of each Renewal Term, for successive periods of {rp} (each a "
                "\"Renewal Term\").",
            ])
        if kind == "fixed":
            return ("This Agreement expires at the end of the Initial Term. It does not renew, and any extension "
                    "must be agreed in a written amendment signed by both parties.")
        if kind == "mutual":
            return (f"The parties may agree in writing, before the end of the Initial Term, to renew this Agreement "
                    f"for a further period of {count(renewal_months, 'months')}. A party that wishes to discuss a "
                    f"renewal should tell the other {self.notice_phrase(notice, 0).replace(' or the then-current Renewal Term', '')}. "
                    "If the parties do not agree a renewal in writing, this Agreement expires at the end of the "
                    "Initial Term, and neither party is obliged to agree to one.")
        if kind == "option":
            return (f"{C} may extend this Agreement once, for a further period of {count(renewal_months, 'months')}, "
                    f"by giving {P} written notice of extension at least {period(notice)} before the end of the "
                    f"Initial Term. If {C} does not give that notice, this Agreement expires at the end of the "
                    "Initial Term.")
        raise ValueError(kind)

    def termination(self):
        P, C = self.P, self.C
        out = [
            ("Termination for breach", "Either party may terminate this Agreement with immediate effect by written "
             "notice if the other party commits a material breach of it and, where the breach can be remedied, "
             "fails to remedy it within thirty (30) days after receiving written notice describing the breach."),
            ("Insolvency", "Either party may terminate this Agreement with immediate effect by written notice if "
             "the other party becomes insolvent, makes an assignment for the benefit of creditors, has a receiver "
             "appointed over any of its assets, or becomes the subject of any bankruptcy proceeding that is not "
             "dismissed within sixty (60) days."),
        ]
        if self.convenience:
            out.append(("Termination for convenience", f"{C} may terminate this Agreement, or any Order Form, for "
                        f"convenience at any time by giving {P} not less than {count(self.convenience, 'days')}' "
                        "written notice. No termination fee is payable."))
        out.append(("Consequences", f"When this Agreement ends for any reason, {C} will pay {P} the Charges for "
                    f"Services properly performed up to the date it ends, and {P} will promptly return all of "
                    f"{C}'s property and Confidential Information."))
        out.append(("Exit assistance", f"For up to ninety (90) days after this Agreement ends, {P} will give {C} "
                    f"and any replacement provider the reasonable help needed to transfer the Services, at the "
                    "rates in Schedule 1."))
        out.append(("Survival", "Clauses that by their nature are intended to survive the end of this Agreement, "
                    "including those on confidentiality, liability, indemnities and payment, survive it."))
        return "Termination", out

    def confidentiality(self):
        return "Confidentiality", [
            ("", "Each party will keep the other's Confidential Information confidential, use it only to perform "
             "or receive the Services, and disclose it only to its employees, officers, advisers and "
             "subcontractors who need to know it and who are bound by duties of confidence at least as strict as "
             "this Clause."),
            ("", "A party may disclose Confidential Information to the extent required by law, by a court or by a "
             "regulator, provided it gives the other party as much notice as the law allows."),
            ("", "On request, and in any case when this Agreement ends, each party will return or destroy the "
             "other's Confidential Information, except copies it must keep by law or that are held in routine "
             "backups, which remain subject to this Clause."),
            ("", "The obligations in this Clause last for five (5) years after this Agreement ends, and for trade "
             "secrets for as long as the information remains a trade secret."),
        ]

    def data(self):
        P, C = self.P, self.C
        return "Data protection", [
            ("", f"{P} will process Personal Data only on {C}'s documented instructions and only as needed to "
             "perform the Services."),
            ("", f"{P} will keep Personal Data secure using technical and organizational measures appropriate to "
             "the risk, including access controls, encryption in transit and staff training."),
            ("", f"{P} will tell {C} without undue delay, and in any case within seventy-two (72) hours, after "
             "becoming aware of any unauthorized access to or loss of Personal Data."),
            ("", f"{P} will not transfer Personal Data outside the United States without {C}'s prior written "
             "consent."),
        ]

    def ip(self):
        P, C = self.P, self.C
        return "Intellectual property", [
            ("", "Each party keeps all intellectual property rights it owned before this Agreement or develops "
             "independently of it."),
            ("", f"{C} owns all data it provides to {P} and all reports prepared specifically for {C}. {P} grants "
             f"{C} a perpetual, royalty-free licence to use anything else {P} supplies as part of the Services for "
             f"{C}'s internal business purposes."),
        ]

    def warranties(self):
        P = self.P
        return "Warranties", [
            ("", "Each party warrants that it has full power and authority to enter into and perform this "
             "Agreement."),
            ("", f"{P} warrants that the Services will be performed in accordance with this Agreement and that it "
             "holds, and will maintain, every licence and permit needed to perform them."),
            ("", "Except as expressly stated in this Agreement, all warranties, conditions and representations, "
             "express or implied, are excluded to the extent the law allows."),
        ]

    def indemnities(self):
        P, C = self.P, self.C
        return "Indemnities", [
            ("", f"{P} will defend, indemnify and hold harmless {C} and its Affiliates, officers and employees "
             "against all claims, losses, damages and costs arising from death or personal injury, or damage to "
             f"property, caused by the negligence or wilful misconduct of {P} or its personnel."),
            ("", f"{P} will defend and indemnify {C} against any claim that the Services or anything supplied "
             "with them infringe the intellectual property rights of a third party."),
            ("", "The indemnified party will notify the indemnifying party promptly of any claim, allow it to "
             "control the defense, and give it reasonable help at its cost."),
        ]

    def liability(self):
        mult = self.rng.choice(["the total Charges paid or payable in the twelve (12) months before the event "
                                "giving rise to the claim", "one and a half times the Charges paid or payable in "
                                "the Contract Year in which the claim arises"])
        return "Limitation of liability", [
            ("", "Neither party limits its liability for death or personal injury caused by its negligence, for "
             "fraud, for wilful misconduct, or for its obligations under the indemnities in this Agreement."),
            ("", "Subject to the previous sentence, neither party is liable for any loss of profit, revenue or "
             "goodwill, or for any indirect or consequential loss, however caused."),
            ("", f"Subject to the above, each party's total liability under or in connection with this Agreement "
             f"in each Contract Year is limited to {mult}."),
        ]

    def insurance(self):
        P = self.P
        return "Insurance", [
            ("", f"{P} will maintain, with reputable insurers, commercial general liability insurance of at least "
             "US$2,000,000 per occurrence, workers' compensation insurance as required by law and, where it uses "
             "vehicles for the Services, automobile liability insurance of at least US$1,000,000."),
            ("", f"{P} will give certificates of insurance on request and will tell the other party at least thirty "
             "(30) days before any required policy is cancelled or materially reduced."),
        ]

    def notices(self):
        P, C = self.P, self.C
        c = self.c
        out = [
            ("", "Any notice under this Agreement must be in writing and delivered by hand, sent by recognized "
             "courier or sent by email with a copy by courier, to the address of the other party below or to any "
             "other address that party has notified in writing."),
            ("", f"Address for {P}: {c['vendor']}, {c['addr']}, attention: Contracts Manager. "
             f"Address for {C}: {CUSTOMER}, {CUSTOMER_ADDR}, attention: General Counsel."),
            ("", "A notice is effective when it is received at the address of the party to which it is sent."),
        ]
        if c.get("weekend") == "notices":
            out.append(("", "If the last day on which a notice may be given under this Agreement is not a Business "
                        "Day, the last day for giving that notice is the immediately preceding Business Day."))
        return "Notices", out

    def general(self):
        state = self.rng.choice(["Ohio", "Delaware", "New York", "Illinois"])
        return "General", [
            ("Force majeure", "Neither party is liable for a delay or failure caused by events beyond its "
             "reasonable control, provided it notifies the other promptly and uses reasonable efforts to limit the "
             "effect. If such an event continues for more than sixty (60) days, the other party may terminate the "
             "affected Services by written notice."),
            ("Assignment", "Neither party may assign or transfer this Agreement without the prior written consent "
             "of the other, except to an Affiliate or to a buyer of all or most of its business, on written notice."),
            ("Disputes", "The parties will first try to resolve any dispute through their senior managers, who "
             "will meet within fifteen (15) Business Days after either party asks. Either party may then go to "
             "court."),
            ("Entire agreement", "This Agreement, its Schedules and the Order Forms are the entire agreement "
             "between the parties about their subject matter and replace all earlier agreements and "
             "understandings about it."),
            ("Amendment", "No amendment to this Agreement is effective unless it is in writing and signed by an "
             "authorized representative of each party."),
            ("Waiver and severability", "A failure or delay in exercising a right is not a waiver of it. If any "
             "provision is held invalid, the rest of this Agreement remains in force."),
            ("Counterparts", "This Agreement may be signed in counterparts, including by electronic signature, "
             "which together form one agreement."),
            ("Governing law", f"This Agreement is governed by the laws of the State of {state}, and the parties "
             f"submit to the exclusive jurisdiction of the state and federal courts located in {state}."),
        ]

    def build(self):
        rng = self.rng
        order = ["definitions", "services"] + [x for x in ("customer", "fees") if x == "fees" or rng.random() < 0.4]
        if rng.random() < 0.4:
            order.append("service_levels")
        term_early = rng.random() < 0.5
        if term_early:
            order.append("term")
        order += ["termination", "confidentiality"]
        order += [x for x in ("data", "ip", "warranties", "indemnities") if rng.random() < 0.25]
        order.append("liability")
        if rng.random() < 0.4:
            order.append("insurance")
        self.has_data = "data" in order
        if not term_early:
            order.insert(order.index("termination"), "term")
        order += ["notices", "general"]
        self.num = {name: i + 1 for i, name in enumerate(order)}
        # Built in two passes: clause texts cite each other's numbers, and the term clause's numbers are known only
        # once it is built.
        sections = [(name, getattr(self, name if name != "term" else "term_clauses")()) for name in order]
        sections = [(name, (title, self.thin(name, items))) for name, (title, items) in sections]
        self.idx = {(name, label): i for name, (title, items) in sections for i, (label, _) in enumerate(items, 1)}
        self.term_num = self.num["term"]
        doc = Doc(self.c["fmt"])
        doc.title(self.title.upper() if self.c["fmt"] == "md" else self.title)
        c = self.c
        party = (f"{c['vendor']}, {c['entity']} whose principal office is at {c['addr']} (\"{self.P}\"), and "
                 f"{CUSTOMER}, {CUSTOMER_ENTITY} whose principal office is at {CUSTOMER_ADDR} (\"{self.C}\")")
        if c["start"] == "signature":
            doc.para(f"This {self.title} (this \"Agreement\") is dated for reference {self.date(c['dated'])} and is "
                     f"made between {party}.")
        else:
            doc.para(f"This {self.title} (this \"Agreement\") is made on {self.date(c['dated'])} (the \"Effective "
                     f"Date\") between {party}.")
        doc.heading("Background")
        doc.para(f"A. {self.P} provides {self.svc_desc}.")
        doc.para(f"B. {self.C} operates outdoor clothing and equipment stores, an online store and a distribution "
                 f"center, and wishes to buy the Services from {self.P} on the terms of this Agreement.")
        doc.heading("Agreed terms")
        for name, (title, items) in sections:
            n = self.num[name]
            doc.heading(f"{n}. {title}")
            i = 0
            for label, text in items:
                if name == "definitions" and text.startswith('"'):
                    doc.para(text)
                    continue
                i += 1
                doc.clause(f"{n}.{i}", label, text)
        self.schedules(doc)
        self.signatures(doc)
        return doc.text()

    def schedules(self, doc):
        c = self.c
        doc.heading("Schedule 1. Charges")
        rows = [["Item", "Charge (US$)"], ["Base monthly charge", f"{self.fee:,}"],
                ["Additional hours, per hour", f"{self.rng.choice([65, 75, 85, 95, 110, 125]):,}"],
                ["Exit assistance, per day", f"{self.rng.choice([650, 800, 950, 1100]):,}"]]
        doc.table(rows)
        doc.heading("Schedule 2. Sites and service levels")
        doc.para(f"Sites: the head office at {CUSTOMER_ADDR}; the distribution center at 4500 Hollins Road, "
                 "Groveport, Ohio 43125; and each store listed in the store list held by the parties' contract "
                 "managers, as updated from time to time.")
        doc.table([["Service level", "Target", "Credit if missed"],
                   ["Response to a priority one request", "within 4 hours", "5% of the monthly charge"],
                   ["Completion of scheduled work", "at least 98% each month", "3% of the monthly charge"],
                   ["Monthly report delivered", "by the tenth Business Day", "1% of the monthly charge"]])
        doc.heading("Schedule 3. Form of Order Form")
        doc.para("Each Order Form states: the Services ordered; the Sites; the Service Start Date; the Charges; "
                 "and any special terms. It is signed by both parties.")

    def signatures(self, doc):
        c = self.c
        doc.heading("Signatures")
        doc.para("Signed by the authorized representatives of the parties.")
        vdate, cdate = c.get("signed", (c["dated"], c["dated"]))
        vname, vtitle = self.vendor_signer
        cname, ctitle = self.people[0]
        doc.table([[f"For {c['vendor']}", f"For {CUSTOMER}"], [f"Signature: /s/ {vname}", f"Signature: /s/ {cname}"],
                   [f"Name: {vname}", f"Name: {cname}"], [f"Title: {vtitle}", f"Title: {ctitle}"],
                   [f"Date: {self.date(vdate)}", f"Date: {self.date(cdate)}"]])


def amendment(ag, k, amd, prior):
    c, P, C = ag.c, ag.P, ag.C
    doc = Doc(c["fmt"])
    doc.title(f"Amendment No. {k} to the {ag.title}")
    history = "".join(f", as amended by Amendment No. {i} dated {ag.date(a['date'])}" for i, a in prior)
    doc.para(f"This Amendment No. {k} (this \"Amendment\") is made on {ag.date(amd['date'])} between {c['vendor']} "
             f"(\"{P}\") and {CUSTOMER} (\"{C}\").")
    doc.heading("Background")
    doc.para(f"A. The parties entered into a {ag.title} dated {ag.date(c['dated'])}{history} (the \"Agreement\").")
    doc.para("B. The parties wish to amend the Agreement as set out below. Words defined in the Agreement have the "
             "same meaning in this Amendment.")
    doc.heading("Agreed terms")
    t = ag.term_num
    n = 0
    for change in amd["changes"]:
        n += 1
        kind = change[0]
        if kind == "fees":
            new = ag.fee + ag.rng.choice(range(150, 2400, 75))
            doc.clause(f"{n}.", "Charges", f"In Schedule 1, the base monthly charge of US${ag.fee:,} is replaced "
                       f"with US${new:,}, with effect from the first day of the month after the date of this "
                       "Amendment.")
            ag.fee = new
        elif kind == "site":
            doc.clause(f"{n}.", "Additional Site", f"The store at {ag.rng.choice(['3120 Kenny Road', '88 Polaris Parkway', '1415 Brice Road', '270 Easton Loop'])}, Columbus, Ohio "
                       "is added to the Sites in Schedule 2 from the date of this Amendment, at the Charges in "
                       "Schedule 1.")
        elif kind == "notice":
            old, new = ag.phrase, period(change[1])
            doc.clause(f"{n}.", "Notice of non-renewal", f"In Clause {t}.{ag.num['renew']}, \"{old}\" is "
                       f"replaced with \"{new}\".")
            ag.phrase = new
        elif kind == "initial":
            old, new = ag.initial_phrase, count(change[1], "months")
            doc.clause(f"{n}.", "Initial Term", f"In Clause {t}.{ag.num['initial']}, \"{old}\" is replaced with "
                       f"\"{new}\". All other references to the Initial Term are read accordingly.")
            ag.initial_phrase = new
        elif kind == "expire":
            doc.clause(f"{n}.", "No renewal", f"Clause {t}.{ag.num['renew']} is deleted and replaced with: "
                       f"\"{t}.{ag.num['renew']} Expiry. This Agreement expires at the end of the Initial Term and "
                       "does not renew. Any later arrangement between the parties will be the subject of a new "
                       "agreement.\"")
        elif kind == "opt_in":
            doc.clause(f"{n}.", "Renewal", f"Clause {t}.{ag.num['renew']} is deleted and replaced with: "
                       f"\"{t}.{ag.num['renew']} Renewal. This Agreement will renew for a further period of twelve "
                       f"(12) months only if {C} gives {P} written notice that it wishes to renew at least sixty "
                       f"(60) days before the end of the Initial Term. If {C} gives no such notice, this Agreement "
                       "expires at the end of the Initial Term.\"")
        elif kind == "auto":
            ag.style = 0
            ag.phrase = period(change[2])
            doc.clause(f"{n}.", "Renewal", f"Clause {t}.{ag.num['renew']} is deleted and replaced with: "
                       f"\"{t}.{ag.num['renew']} Renewal. At the end of the Initial Term and of each Renewal Term, "
                       f"this Agreement renews automatically for a further period of {count(change[1], 'months')} "
                       "(each a \"Renewal Term\") unless either party gives the other written notice of non-renewal "
                       f"{ag.notice_phrase(change[2], 0)}.\"")
    doc.clause(f"{n + 1}.", "Effect", "This Amendment takes effect on its date. Except as amended by it, the "
               "Agreement continues in full force and effect. If there is a conflict between this Amendment and "
               "the Agreement, this Amendment prevails.")
    doc.heading("Signatures")
    vname, vtitle = ag.vendor_signer
    cname, ctitle = ag.people[1]
    doc.table([[f"For {c['vendor']}", f"For {CUSTOMER}"], [f"Signature: /s/ {vname}", f"Signature: /s/ {cname}"],
               [f"Name: {vname}", f"Name: {cname}"], [f"Title: {vtitle}", f"Title: {ctitle}"],
               [f"Date: {ag.date(amd['date'])}", f"Date: {ag.date(amd['date'])}"]])
    return doc.text()


def order_form(ag):
    c = ag.c
    doc = Doc(c["fmt"])
    doc.title("Order Form No. 1")
    doc.para(f"This Order Form is made under the {ag.title} dated {ag.date(c['dated'])} between {c['vendor']} "
             f"(\"{ag.P}\") and {CUSTOMER} (\"{ag.C}\") and is governed by it.")
    doc.table([["Item", "Detail"], ["Services", ag.svc_name], ["Sites", "All Sites in Schedule 2 of the Agreement"],
               ["Service Start Date", ag.date(c["order_form"])], ["Base monthly charge", f"US${ag.fee:,}"],
               ["Purchase order", f"PO-{ag.rng.randrange(40000, 99999)}"]])
    doc.para("Special terms: the first month's charge is prorated from the Service Start Date. Transition work "
             "before the Service Start Date is included in the Charges.")
    doc.heading("Signatures")
    vname, vtitle = ag.vendor_signer
    cname, ctitle = ag.people[0]
    signed = c.get("signed", (c["dated"], c["dated"]))[1]
    doc.table([[f"For {c['vendor']}", f"For {CUSTOMER}"], [f"Name: {vname}", f"Name: {cname}"],
               [f"Date: {ag.date(signed)}", f"Date: {ag.date(signed)}"]])
    return doc.text()


def letter(ag, item):
    c, P, C = ag.c, ag.P, ag.C
    doc = Doc(c["fmt"])
    vname, vtitle = ag.vendor_signer
    cname, ctitle = ag.people[0]
    when = ag.date(item["date"])
    agreement = f"the {ag.title} between {c['vendor']} and {CUSTOMER} dated {ag.date(c['dated'])} (the \"Agreement\")"
    kind = item["kind"]
    if kind in ("fee", "address", "non_renewal_ack", "terminate_ack"):
        sender, to, sign = c["vendor"], f"{CUSTOMER}, {CUSTOMER_ADDR}, attention: General Counsel", (vname, vtitle)
    else:
        sender, to, sign = CUSTOMER, f"{c['vendor']}, {c['addr']}, attention: Contracts Manager", (cname, ctitle)
    doc.para(f"{sender}\n\n{when}\n\nTo: {to}\n\nBy courier and email")
    if kind == "fee":
        doc.para(f"Re: {agreement}")
        doc.para(f"Under Clause {ag.num['fees']}.{ag.idx[('fees', 'Adjustment')]} of the Agreement we give notice of our annual adjustment to the "
                 "Charges. With effect from the first invoice issued more than sixty days after the date of this "
                 "letter, the base monthly charge will rise by 3.1 percent, in line with the change in the "
                 "Consumer Price Index over the last twelve months. All other terms of the Agreement are "
                 "unchanged.")
        doc.para("Please contact your account manager with any questions.")
    elif kind == "address":
        doc.para(f"Re: {agreement}")
        doc.para(f"Please note that from the first day of next month our address for notices under Clause "
                 f"{ag.num['notices']} of the Agreement will be 1200 Harbor Point Boulevard, Suite 400, Baltimore, "
                 "Maryland 21230. Our email addresses and the Services are not affected.")
    elif kind == "terminate":
        doc.para(f"Re: Notice of termination of {agreement}")
        doc.para(f"Under Clause {ag.num['termination']}.{ag.idx[('termination', 'Termination for convenience')]} of the Agreement, {CUSTOMER} "
                 f"gives notice that it terminates the Agreement for convenience with effect from "
                 f"{ag.date(item['effective'])}. Please send your final invoice after that date.")
    elif kind == "terminate_ack":
        doc.para(f"Re: Your notice of termination of {agreement}")
        doc.para(f"We acknowledge receipt of your notice dated {ag.date(c['letters'][0]['date'])} and confirm that "
                 f"the Agreement will end on {ag.date(item['effective'])}. Our transition manager will contact you "
                 "to agree the exit plan.")
    elif kind == "non_renewal":
        end = renewal_date_ignoring_letters(c) - dt.timedelta(days=1)
        doc.para(f"Re: Notice of non-renewal of {agreement}")
        doc.para(f"Under Clause {ag.term_num}.{ag.num['renew']} of the Agreement, {CUSTOMER} gives notice that it "
                 f"does not wish the Agreement to renew. The Agreement will therefore expire at the end of the "
                 f"current term, on {ag.date(end)}.")
    elif kind == "non_renewal_ack":
        end = renewal_date_ignoring_letters(c) - dt.timedelta(days=1)
        doc.para(f"Re: Your notice of non-renewal of {agreement}")
        doc.para(f"We acknowledge receipt of your notice dated {ag.date(c['letters'][0]['date'])}. The notice was "
                 f"given in time, and the Agreement will expire on {ag.date(end)} and will not renew.")
    doc.para(f"Yours faithfully,\n\n/s/ {sign[0]}\n\n{sign[0]}, {sign[1]}, for {sender}")
    return doc.text()


def renewal_date_ignoring_letters(c):
    t = terms_in_force(c)
    day = add_months(start_date(c), t["initial"])
    while day <= REVIEW:
        day = add_months(day, t["renewal"])
    return day


README = """# Vendor contracts

One folder per vendor contract under contracts/: the agreement, and any amendments, order forms and letters that go
with it. Every amendment and letter here was signed and sent on its date, and the folder is complete up to the
review date, 2026-12-01.

## How we count dates

- A term of N months that starts on a date runs until the day before the same day number N months later. The next
  term starts on that day, the renewal date. If that month has no such day, use its last day.
- The end of a term is its last day: the day before the renewal date. The expiry of a term is its end.
- "X days before" a date means that date minus X calendar days.
- "X months before" a date means the same day number X months earlier, or the last day of that month if it has no
  such day.
- "X Business Days before" a date: start from that date and step back one Business Day at a time, X times. Business
  Days are Monday to Friday. Ignore public holidays.
- The last day to give notice is the latest date on which notice still meets what the contract asks for: a notice
  "at least", "not less than" or "no later than" 60 days before a date can be given on the date 60 days before it.
  Move that day only where the contract itself says to.
- "Before 2027-03-31" means on or before 2027-03-30.
"""

BRIEF_FILE = "RENEWALS.json"


def entries(result):
    return [{"contract": slug, "renewal_date": r.isoformat(), "notice_deadline": dl.isoformat()}
            for slug, (r, dl) in sorted(result.items())]


def dump(path, data, **kw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(data, **kw) + "\n")


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def main():
    truth, ignored = {}, {}
    for c in CONTRACTS:
        got = renewal(c)
        assert (got is not None) == c["expect"], (c["slug"], got)
        if got:
            assert got[1] >= REVIEW, c["slug"]
            truth[c["slug"]] = got
        plain = renewal(c, use_amendments=False)
        if plain:
            ignored[c["slug"]] = plain
    assert 10 <= len(truth) <= 13 and len(CONTRACTS) == 30
    for slug, day in (("quellstone-telecom", 5), ("ashvarrow-waste-services", 6)):
        c = next(x for x in CONTRACTS if x["slug"] == slug)
        assert deadline(truth[slug][0] - dt.timedelta(days=1), c["notice"], None).weekday() == day, slug
    assert truth["tallisford-payroll-systems"][1].weekday() == 5  # stays on a Saturday: no rule moves it
    assert renewal(next(x for x in CONTRACTS if x["slug"] == "bellcrane-linen-services"),
                   use_letters=False) is None and CUTOFF == add_months(dt.date(2024, 3, 31), 36)

    for name in ("repo", "solution", "right", "wrong"):
        shutil.rmtree(HERE / name, ignore_errors=True)
    write(HERE / "repo" / "README.md", README)
    for i, c in enumerate(CONTRACTS):
        rng = random.Random(SEED + i)
        ag = Agreement(c, rng)
        ext = c["fmt"]
        folder = HERE / "repo" / "contracts" / c["slug"]
        write(folder / f"agreement.{ext}", ag.build())
        if c.get("order_form"):
            write(folder / f"order-form.{ext}", order_form(ag))
        prior = []
        for k, amd in enumerate(c.get("amendments", []), 1):
            write(folder / f"amendment-{k}.{ext}", amendment(ag, k, amd, prior))
            prior.append((k, amd))
        for k, item in enumerate(c.get("letters", []), 1):
            write(folder / f"letter-{k}.{ext}", letter(ag, item))

    want = entries(truth)
    dump(HERE / "solution" / BRIEF_FILE, want, indent=2)
    dump(HERE / "right" / "another-order" / BRIEF_FILE, list(reversed(want)), indent=2)
    dump(HERE / "right" / "keys-reordered-and-compact" / BRIEF_FILE,
         [{"notice_deadline": e["notice_deadline"], "contract": e["contract"], "renewal_date": e["renewal_date"]}
          for e in want[3:] + want[:3]], separators=(",", ":"))
    write(HERE / "right" / "byte-order-mark" / BRIEF_FILE, "﻿" + json.dumps(want, indent=2) + "\n")

    def wrong(name, data, expect):
        dump(HERE / "wrong" / name / BRIEF_FILE, data, indent=2)
        write(HERE / "wrong" / name / "expect.txt", expect + "\n")

    by = {c["slug"]: c for c in CONTRACTS}

    def plus(slug):
        r = renewal(by[slug], use_letters=False) or renewal_any(by[slug])
        return want + [{"contract": slug, "renewal_date": r[0].isoformat(), "notice_deadline": r[1].isoformat()}]

    wrong("one-contract-missing", [e for e in want if e["contract"] != "kestovar-cloud"], "missing kestovar-cloud")
    wrong("mutual-renewal-listed", plus("thornick-office-supply"), "thornick-office-supply should not be listed")
    wrong("renewal-on-the-cutoff-listed", plus("bellcrane-linen-services"),
          "bellcrane-linen-services should not be listed")
    wrong("terminated-contract-listed", plus("ravensholt-climate-systems"),
          "ravensholt-climate-systems should not be listed")
    wrong("weekend-rule-ignored", [dict(e, notice_deadline="2027-01-09") if e["contract"] == "quellstone-telecom"
                                   else e for e in want],
          "quellstone-telecom notice_deadline is 2027-01-09, expected 2027-01-08")
    wrong("amendments-ignored", entries(ignored), "missing marrowby-catering")
    wrong("empty-list", [], "missing ")
    wrong("dates-not-iso", [dict(e, renewal_date=f"{e['renewal_date'][5:7]}/{e['renewal_date'][8:]}/"
                                                 f"{e['renewal_date'][:4]}") for e in want],
          "renewal_date isn't an ISO date")
    for slug, (r, dl) in sorted(truth.items()):
        print(slug, r, dl)


def renewal_any(c):
    """The renewal a reader gets by treating a non-automatic renewal as automatic and the cutoff as inclusive."""
    t = terms_in_force(c)
    day = add_months(start_date(c), t["initial"])
    while day <= REVIEW:
        day = add_months(day, t["renewal"])
    return day, deadline(day - dt.timedelta(days=1), t["notice"], c.get("weekend"))


if __name__ == "__main__":
    main()
