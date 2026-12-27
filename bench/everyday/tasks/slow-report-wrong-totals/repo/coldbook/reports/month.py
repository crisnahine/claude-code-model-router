"""The month report: what each customer owes for a month, and what each site earned. docs/month-report.md says what it
has to show."""
from collections import Counter

from .. import dates, fx, lookups, money
from . import credits, handling, jobs, storage

SECTIONS = {"storage": storage, "handling": handling, "jobs": jobs}


def build(store, month):
    dates.bounds(month)  # refuses what is not a month
    charges = {name: section.charges(store, month) for name, section in SECTIONS.items()}
    everything = [charge for found in charges.values() for charge in found]
    lookups.prepare(store, {charge["customer"] for charge in everything})
    exchange = fx.for_month(store, month)
    lines = {}
    for name, found in charges.items():
        owed = Counter()
        for charge in found:
            owed[lookups.payer(store, charge["customer"]), charge["day"]] += charge["pence"]
        for (payer, day), pence in owed.items():
            line = _line(store, lines, payer)
            line[name] += exchange.convert(pence, line["currency"], day)
    for payer, amount in credits.amounts(store, month, everything, exchange):
        _line(store, lines, payer)["credits"] += amount
    for line in lines.values():
        line["total"] = line["storage"] + line["handling"] + line["jobs"] - line["credits"]
    return {"month": month, "customers": [lines[payer] for payer in sorted(lines)], "sites": _sites(charges)}


def _line(store, lines, payer):
    if payer not in lines:
        row = lookups.customer(store, payer)
        lines[payer] = {"customer": payer, "name": lookups.name(store, payer),
                        "currency": row["currency"] if row else money.HOME,
                        "storage": 0, "handling": 0, "jobs": 0, "credits": 0, "total": 0}
    return lines[payer]


def _sites(charges):
    sites = {}
    for name, found in charges.items():
        for charge in found:
            site = sites.setdefault(charge["site"], dict.fromkeys(("storage", "handling", "jobs"), 0))
            site[name] += charge["pence"]
    return [{"site": code, **sums, "total": sum(sums.values())} for code, sums in sorted(sites.items())]


def page(report):
    """The report as the office prints it."""
    out = [f"Month report, {dates.month_name(report['month'])}", ""]
    head = f"{'':5} {'Customer':28} {'Storage':>13} {'Handling':>13} {'Jobs':>13} {'Credits':>13} {'Total':>13}"
    out += [head, "-" * len(head)]
    for line in report["customers"]:
        sums = [money.text(line[name], line["currency"]) for name in ("storage", "handling", "jobs", "credits", "total")]
        out.append(f"{line['customer']:5} {line['name'][:28]:28} " + " ".join(f"{text:>13}" for text in sums))
    out += ["", f"{'Site':34} {'Storage':>13} {'Handling':>13} {'Jobs':>13} {'':13} {'Total':>13}"]
    for site in report["sites"]:
        sums = [money.text(site[name]) for name in ("storage", "handling", "jobs")]
        out.append(f"{site['site']:34} " + " ".join(f"{text:>13}" for text in sums)
                   + f" {'':13} {money.text(site['total']):>13}")
    return "\n".join(out) + "\n"
