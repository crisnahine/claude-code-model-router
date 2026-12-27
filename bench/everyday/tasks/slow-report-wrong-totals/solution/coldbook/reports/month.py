"""The month report: what each customer owes for a month, and what each site earned. docs/month-report.md says what it
has to show."""
from .. import dates, fx, money
from ..lookups import Customers
from ..rates import Rates
from . import credits, handling, jobs, storage


def build(store, month):
    first, last = dates.bounds(month)
    rates, prices = Rates(store), jobs.services(store)
    charges = {"storage": storage.charges(store, month, rates), "handling": handling.charges(store, month, rates),
               "jobs": jobs.charges(store, month, prices)}
    given = store.scan("credits", "month", month, month)
    by_id = {charge["id"]: charge for found in charges.values() for charge in found}
    by_id.update(credits.older_charges(store, given, by_id, rates, prices))
    customers = Customers(store, {row["customer"] for row in [*by_id.values(), *given]})
    exchange = fx.between(store, min([first, *(charge["day"] for charge in by_id.values())]), last)
    lines = {}
    for name, found in charges.items():
        for charge in found:
            line = _line(lines, customers, charge["customer"])
            line[name] += exchange.convert(charge["pence"], line["currency"], charge["day"])
    for credit in given:
        line = _line(lines, customers, credit["customer"])
        line["credits"] += credits.amount(credit, by_id, line["currency"], exchange)
    for line in lines.values():
        line["total"] = line["storage"] + line["handling"] + line["jobs"] - line["credits"]
    return {"month": month, "customers": [lines[payer] for payer in sorted(lines)], "sites": _sites(charges)}


def _line(lines, customers, customer_id):
    """The line that this customer's charges and credits go on."""
    payer = customers.payer(customer_id)
    if payer not in lines:
        lines[payer] = {"customer": payer, "name": customers.name(payer), "currency": customers.currency(payer),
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
