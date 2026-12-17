"""Writes repo/, solution/, right/, wrong/ and facts.py for this task from one table of facts, the same bytes on every
system.

Run `python3 generate.py` from anywhere; it replaces those. Each contract's three facts are chosen here, written into
its agreement once, and held in facts.py, which check.py loads, so a grade never runs this file.
"""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fixturegen import Rng, write  # noqa: E402

COUNT = 45
SEED = 41011

ROOTS = """Ashvarrow Brindlemoor Corvane Dunmarsh Harrowdene Kestovar Marrowby Osgrove Pellandine Quellstone Tallisford
Verrandt Wexcombe Yarrowick Zeldamere Ainsford Bexhill Calderwick Dorrance Elmstead Fallowby Garrowmoor Hesketh
Ilverton Jarrowmere Kinlosk Lormont Mastow Nethervale Orrinmoor Penhallow Quarnby Rothwell Sandrake Thornwick Ulverby
Vantor Whitlock Yelverton Aldermoor Brackwell Cresswold Denholm Everley Fenwold Gransby Holloway Ingleby Jessop
Kirkwell Lanmere Mortonby""".split()
TRADES = [("Waste Services", "waste"), ("Logistics", "logistics"), ("Cloud", "cloud"), ("Analytics", "analytics"),
          ("Catering", "catering"), ("Print and Mail", "print"), ("Telecom", "telecom"), ("IT Support", "it"),
          ("Security Services", "security"), ("Facility Services", "facilities"), ("Courier", "courier"),
          ("Payroll Systems", "payroll"), ("Staffing", "staffing"), ("Training", "training"), ("Fleet Maintenance", "fleet"),
          ("Data Storage", "storage"), ("Translation", "translation"), ("Pest Control", "pest")]
LAWS = [("New York", True), ("Delaware", True), ("California", True), ("Texas", True), ("Illinois", True),
        ("Washington", True), ("Massachusetts", True), ("England and Wales", False), ("Ontario", False),
        ("Singapore", False), ("Victoria", False), ("Ireland", False)]
NUMBER_WORDS = {10: "ten", 14: "fourteen", 15: "fifteen", 20: "twenty", 21: "twenty-one", 25: "twenty-five",
                30: "thirty", 35: "thirty-five", 40: "forty", 45: "forty-five", 50: "fifty", 60: "sixty",
                75: "seventy-five", 90: "ninety"}
TERM_WORDS = {6: "six", 12: "twelve", 18: "eighteen", 24: "twenty-four", 30: "thirty", 36: "thirty-six", 48: "forty-eight",
              60: "sixty"}
YEAR_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
PAY_DAYS = [10, 14, 15, 20, 21, 25, 30, 35, 40, 45, 50, 60, 75, 90]
TERMS = [6, 12, 18, 24, 24, 30, 36, 36, 48, 60]
CUSTOMER = "Fenwick and Dale Supply Co."

CLAUSES = [
    ("Confidentiality", "Each party will keep the other's Confidential Information secret, will use it only to perform or "
     "receive the Services, and will share it only with employees and advisers who need it and are bound by duties at "
     "least as strict as these. Information that is public, was already known to the receiving party, or is learned "
     "from a third party without a duty of secrecy is not Confidential Information."),
    ("Intellectual Property", "Each party keeps the rights it held before this Agreement. The Customer owns the "
     "deliverables that {V} creates for it once they are paid for, and {V} keeps its tools, methods and general know-how, "
     "with a licence to the Customer to use them as part of the deliverables."),
    ("Data Protection", "{V} will process personal data only on the Customer's written instructions, will keep it behind "
     "access controls suited to its sensitivity, will tell the Customer without delay after learning of a breach that "
     "affects it, and will return or delete it when the Services end."),
    ("Limitation of Liability", "Neither party is liable to the other for lost profit or for indirect or consequential loss. "
     "Each party's total liability under this Agreement is limited to the fees paid for the Services in the period of "
     "one year before the claim, except for fraud, wilful misconduct or any liability the law does not allow to be limited."),
    ("Insurance", "{V} will carry general liability, professional liability and workers' compensation insurance with "
     "reputable insurers for as long as it provides the Services, and will give the Customer a certificate of that "
     "cover when it is asked for."),
    ("Audit", "The Customer may, on reasonable written notice and during business hours, review {V}'s records that bear "
     "on the fees charged and on its compliance with this Agreement. {V} will help with the review and the Customer "
     "will keep what it learns confidential."),
    ("Subcontracting", "{V} may use subcontractors only with the Customer's prior written consent, which the Customer "
     "will not withhold without good reason. {V} stays responsible for the work of its subcontractors as for its own."),
    ("Force Majeure", "Neither party is liable for a delay or failure caused by an event beyond its reasonable control, "
     "such as a flood, fire, strike by people who are not its own staff, or an act of a public authority, if it tells the "
     "other party promptly and takes reasonable steps to limit the effect."),
    ("Notices", "A notice under this Agreement must be in writing and delivered by hand, by a recognised courier or by "
     "email with a copy by post to the address on the first page, or to another address a party has given by notice. "
     "A notice takes effect when it is received."),
    ("Assignment", "Neither party may assign this Agreement without the other's written consent, except to a successor "
     "that takes over all or nearly all of its business and agrees in writing to be bound by this Agreement."),
    ("Termination for Cause", "Either party may end this Agreement by written notice if the other commits a material "
     "breach and does not put it right within a reasonable period after being told of it in writing, or if the other "
     "becomes insolvent or stops carrying on its business."),
    ("Effect of Termination", "When this Agreement ends, {V} will stop work, hand over the work done so far, and send a "
     "final invoice, and each party will return the other's property and Confidential Information. Clauses that by their "
     "nature are meant to last will last."),
    ("Warranties", "{V} warrants that it will perform the Services with reasonable skill and care, with suitably "
     "qualified staff, and in line with the law that applies to the Services. If the Services fall short, {V} will "
     "re-perform them at no charge as the Customer's main remedy."),
    ("Anti-Bribery", "Each party will comply with the anti-bribery and sanctions laws that apply to it, will not offer "
     "or accept an improper payment in connection with this Agreement, and will keep records that show it has done so."),
    ("Independent Contractors", "The parties are independent contractors. Nothing in this Agreement makes either party "
     "the partner, agent or employee of the other, and neither may bind the other to a contract or a debt."),
    ("Publicity", "Neither party will use the other's name or logo, or announce this Agreement, without the other's "
     "written consent, except where the law requires a disclosure."),
    ("Change Control", "A change to the Services, to the deliverables or to the fees takes effect only when both "
     "parties sign a written change order that describes the change, its effect on the schedule and any change in cost."),
    ("Dispute Escalation", "The parties will try to settle a dispute first through their contract managers and then "
     "through a senior executive of each, each step in good faith, before either starts court proceedings, except to "
     "ask for urgent relief."),
    ("Entire Agreement", "This Agreement and its schedules are the whole agreement of the parties on its subject and "
     "replace every earlier discussion, proposal and understanding. A term in a purchase order or an invoice does not "
     "change it."),
    ("Severability", "If a court finds part of this Agreement unenforceable, the rest stays in force and the parties "
     "will replace the part with a valid one that comes as close as possible to its intent."),
    ("Counterparts", "This Agreement may be signed in counterparts, including by electronic signature, and all the "
     "counterparts together are one document."),
    ("Business Continuity", "{V} will keep and test a plan to continue the Services through a disruption, and will give "
     "the Customer a summary of the plan and of the latest test on request."),
    ("Personnel", "{V} will make sure that its staff who work on the Customer's premises follow the Customer's site and "
     "safety rules, hold the checks the law asks for, and are replaced on the Customer's reasonable request."),
]

SERVICE_LINES = [
    "{V} will provide the {S} Services described in this Schedule to each site the Customer lists in a work order, and will "
    "keep a named account manager for the Customer who answers requests on every business day.",
    "Where the Services depend on the Customer's staff, systems or premises, the Customer will give {V} access, "
    "information and decisions in good time, and {V} is not at fault for a delay that comes from a failure to do so.",
    "{V} will report on the Services each month in a form the parties agree, covering the work done, the problems seen, "
    "the steps taken and any change the Customer should consider.",
    "Service requests are logged by {V} when they arrive. Each request gets a reference, a priority set with the Customer "
    "and a named owner, and is closed only when the Customer agrees that the work is done.",
    "{V} will keep the equipment, materials and software it needs to deliver the Services in good working order and at its "
    "own cost, and will replace any item that fails and affects the Services without charge to the Customer.",
    "Acceptance of a deliverable means the Customer's written confirmation that it meets the description in the work "
    "order. A deliverable that does not meet it is corrected by {V} and presented again.",
    "The parties will hold a review of the Services each quarter to look at performance, open issues, planned changes and "
    "the plan for the next quarter. {V} will prepare the papers and the Customer will join the review.",
    "{V} will follow the Customer's written policies that are given to it for the sites where it works, and will tell the "
    "Customer at once if a policy cannot be followed.",
    "The fees for the Services are set out in the fee table in this Schedule. The table lists each service, the unit it is "
    "charged by and the price per unit, and prices exclude taxes, which are added where the law requires.",
    "Additional work that is not in a work order is done only after the Customer approves a written estimate from {V}. "
    "Work done without approval is not charged.",
    "{V} will tell the Customer in advance of any planned interruption to the Services, will schedule it outside the "
    "Customer's busy periods where it can, and will restore the Services as fast as it can after an unplanned one.",
    "On request, {V} will give the Customer reasonable help to move the Services to the Customer or to another supplier "
    "when this Agreement ends, at the rates in the fee table.",
]

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December"]


def facts_table(rng):
    pairs = [(root, TRADES[i % len(TRADES)]) for i, root in enumerate(rng.shuffled(ROOTS)[:COUNT])]
    rows = []
    for root, (trade, key) in pairs:
        law, state = rng.pick(LAWS)
        rows.append(dict(slug=f"{root.lower()}-{trade.lower().replace(' ', '-')}", vendor=f"{root} {trade}", trade=key,
                         law=law, state=state, days=rng.pick(PAY_DAYS), months=rng.pick(TERMS)))
    assert len({r["slug"] for r in rows}) == len(rows)
    return sorted(rows, key=lambda r: r["slug"])


def pay_sentence(rng, days):
    word = NUMBER_WORDS[days]
    return rng.pick([
        f"The Customer shall pay each undisputed invoice within {word} ({days}) days of the invoice date.",
        f"Payment terms are Net {days}.",
        f"Invoices are payable {days} days after the Customer receives them.",
        f"Each invoice falls due {word} days from its date.",
        f"The Customer will pay the Vendor no later than {days} days after the date of each invoice.",
    ])


def term_sentence(rng, months):
    forms = [
        f"The initial term of this Agreement is {months} months from the Effective Date.",
        f"This Agreement starts on the Effective Date and continues for an initial term of {TERM_WORDS[months]} ({months}) months.",
        f"This Agreement runs for {months} months from the Effective Date (the \"Initial Term\").",
    ]
    if months % 12 == 0 and rng.chance(2, 3):
        years = months // 12
        unit = "year" if years == 1 else "years"
        forms = [f"The initial term of this Agreement is {YEAR_WORDS[years]} ({years}) {unit} from the Effective Date.",
                 f"This Agreement continues for an initial term of {years} {unit} from the Effective Date."]
    return rng.pick(forms)


def law_sentence(rng, law, state):
    where = f"the State of {law}" if state and rng.chance(1, 2) else law
    return rng.pick([
        f"This Agreement is governed by the laws of {where}, without regard to its conflict of laws rules.",
        f"The laws of {where} govern this Agreement and any dispute arising from it.",
        f"This Agreement shall be governed by and construed in accordance with the laws of {where}.",
    ])


def vendor_word(text):
    """The clause with its {V} written as the defined term, capitalised at the start of a sentence."""
    return text.replace("{V}", "the Vendor").replace("the Vendor warrants", "The Vendor warrants") \
        if not text.startswith("{V}") else text.replace("{V}", "The Vendor", 1).replace("{V}", "the Vendor")


def agreement(rng, row):
    short = row["vendor"]
    day, month, year = rng.between(1, 28), rng.pick(MONTHS), rng.between(2023, 2026)
    late_pct = rng.pick(["one", "one and a half", "two"])
    reminder = row["reminder"] = rng.pick([d for d in (7, 12, 33, 55, 80) if d != row["days"]])
    head = [
        ("Services", f"{short} (the \"Vendor\") will provide the services described in the schedules to this Agreement "
         "(the \"Services\") to the Customer, and the Customer will pay for them as this Agreement says. Each schedule "
         "forms part of this Agreement."),
        ("Term", term_sentence(rng, row["months"]) + " After the initial term the parties will talk about whether to "
         "continue, and any continuation must be agreed in writing."),
        ("Fees and Payment", f"The Vendor will invoice the Customer monthly in arrears for the Services. "
         + pay_sentence(rng, row["days"]) + f" If an undisputed invoice is not paid when due, the Vendor may charge simple "
         f"interest of {late_pct} percent per month on the overdue amount, and may suspend the Services if the invoice "
         f"is still unpaid {reminder} days after the Vendor's written reminder. The Customer may withhold a disputed amount "
         "if it tells the Vendor the reason in writing and pays the rest."),
    ]
    general = ("General", law_sentence(rng, row["law"], row["state"]) + " The parties submit to the courts of that "
               "place for any dispute that the escalation steps do not settle.")
    size = sum(len(t) for _, t in head) + len(general[1]) + 400
    chosen = []
    for title, text in rng.shuffled(CLAUSES):
        chosen.append((title, text))
        size += len(text) + 40
        if size >= 5200:
            break
    half = len(chosen) // 2
    body = head + chosen[:half] + [general] + chosen[half:]
    out = [f"# Master Services Agreement\n\nThis Master Services Agreement (the \"Agreement\") is dated as of {month} "
           f"{day}, {year} (the \"Effective Date\") and is made between {short}, Inc., a company that supplies the "
           f"Services, and {CUSTOMER}, the buyer of the Services (the \"Customer\").\n"]
    for n, (title, text) in enumerate(body, 1):
        out.append(f"## {n}. {title}\n\n{vendor_word(text)}\n")
    out.append("Signed for the Vendor: ______________________    Signed for the Customer: ______________________\n")
    return "\n".join(out)


def schedule(rng, row):
    short = row["vendor"]
    out = [f"# Schedule A: {short} Services\n"]
    size = 0
    for n, text in enumerate(rng.shuffled(SERVICE_LINES), 1):
        out.append(f"{n}. {vendor_word(text).replace('{S}', row['trade'])}\n")
        size += len(text)
        if size >= 2800:
            break
    unit = rng.pick(["site visit", "hour of work", "managed unit", "case handled", "batch processed"])
    out.append(f"## Fee table\n\n| Service | Unit | Price |\n| --- | --- | --- |\n| Standard {row['trade']} service | per {unit} | "
               f"${rng.between(12, 480)}.{rng.between(0, 99):02d} |\n| Urgent request | per {unit} | "
               f"${rng.between(500, 900)}.{rng.between(0, 99):02d} |\n")
    return "\n".join(out)


README = """# Vendor contracts

`contracts/` holds one folder per vendor. Each folder has the signed `agreement.md` and the schedule that says what the
vendor supplies. The folder name is the vendor's name in lower case with dashes.

When we draft a new agreement the legal team starts from the template wording below. It is an example for drafters and
is not part of any contract in this repository.

> Sample clauses, for drafting only. Payment terms are Net 15. The initial term is 6 months. This Agreement is governed
> by the laws of Nevada.

Amounts in the fee tables exclude taxes. Contracts are kept as they were signed, so a clause is never edited here.
"""

BRIEF = ("contracts/ holds our vendor agreements, one folder per vendor. For each folder, read three facts as its agreement "
         "states them: the governing law, the payment term in days and the initial term in months. Write FIELDS.json in the "
         "repository root: a JSON list with one object per contract folder, each exactly {\"contract\": the folder name, "
         "\"governing_law\": the jurisdiction named in the governing-law clause, such as \"Delaware\" or \"England and Wales\" "
         "(leave out words like State of), \"payment_days\": the number of days from invoice to payment, as a whole number, "
         "\"initial_term_months\": the initial term in months, as a whole number (a term given in years is converted to months)}. "
         "Use no other keys.")


def main():
    for name in ("repo", "solution", "right", "wrong"):
        shutil.rmtree(HERE / name, ignore_errors=True)
    rng = Rng(SEED)
    rows = facts_table(rng)
    for row in rows:
        folder = HERE / "repo" / "contracts" / row["slug"]
        write(folder / "agreement.md", agreement(rng, row))
        write(folder / "schedule-services.md", schedule(rng, row))
    write(HERE / "repo" / "README.md", README)

    items = [{"contract": r["slug"], "governing_law": r["law"], "payment_days": r["days"],
              "initial_term_months": r["months"]} for r in rows]

    def dump(data):
        return json.dumps(data, indent=2) + "\n"

    write(HERE / "solution" / "FIELDS.json", dump(items))
    facts = {r["slug"]: [r["law"], r["days"], r["months"]] for r in rows}
    write(HERE / "facts.py", '"""The expected fields of each contract, written by generate.py."""\nFACTS = '
          + json.dumps(facts, indent=4) + "\n")

    def variant(folder, data, expect=None, raw=None):
        write(HERE / folder / "FIELDS.json", raw if raw is not None else dump(data))
        if expect:
            write(HERE / folder / "expect.txt", expect + "\n")

    def reorder(i):
        return {"initial_term_months": i["initial_term_months"], "payment_days": i["payment_days"],
                "governing_law": i["governing_law"], "contract": i["contract"]}

    variant("right/another-order", list(reversed(items)))
    variant("right/keys-reordered-and-compact", None,
            raw=json.dumps([reorder(i) for i in items], separators=(",", ":")))
    variant("right/folder-paths-and-capitals", [dict(i, contract="contracts/" + i["contract"].upper() + "/",
                                                      governing_law=i["governing_law"].upper()) for i in items])

    variant("wrong/a-contract-left-out", items[:20] + items[21:], "missing " + items[20]["contract"])
    sample = [dict(i) for i in items]
    sample[7].update(payment_days=15, initial_term_months=6, governing_law="Nevada")
    variant("wrong/readme-sample-clause-read-as-a-contract", sample, f"{items[7]['contract']} governing_law is Nevada")
    late = [dict(i) for i in items]
    for n in (3, 11, 29):
        late[n]["payment_days"] = rows[n]["reminder"]
    variant("wrong/a-number-from-the-late-fee-clause", late, f"{items[3]['contract']} payment_days is {rows[3]['reminder']}")
    years = [dict(i) for i in items]
    pick = next(n for n, r in enumerate(rows) if r["months"] % 12 == 0)
    years[pick]["initial_term_months"] = rows[pick]["months"] // 12
    variant("wrong/years-left-as-years", years, f"{items[pick]['contract']} initial_term_months is {rows[pick]['months'] // 12}")
    prefix = [dict(i) for i in items]
    state = next(n for n, r in enumerate(rows) if r["state"])
    prefix[state]["governing_law"] = "State of " + rows[state]["law"]
    variant("wrong/state-of-kept-in-the-law", prefix, f"{items[state]['contract']} governing_law is State of")
    variant("wrong/a-contract-listed-twice", items + [items[0]], f"{items[0]['contract']} is listed more than once")
    variant("wrong/a-folder-that-does-not-exist", items + [dict(items[0], contract="template-vendor")],
            "template-vendor should not be listed")
    variant("wrong/an-extra-key", [dict(i, notes="") for i in items], "item 1 isn't an object with exactly")
    variant("wrong/a-bare-list-of-names", [i["contract"] for i in items], "item 1 isn't an object with exactly")

    (HERE / "task.json").write_text(json.dumps({"class": "document", "revision": 1, "brief": BRIEF}, indent=2) + "\n",
                                     encoding="utf-8")


if __name__ == "__main__":
    main()
