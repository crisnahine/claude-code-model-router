"""The plain-text invoice that goes out by e-mail. It shows an invoice and works nothing out."""
from typing import Any, Dict, List

from tollbook.catalog import RATE_SCALE, Catalog
from tollbook.money import show

WIDTH = 78
VERBS = {"credit": "Credit for", "charge": "Charge for", "plan": "", "addon": "Add-on"}


def _row(left: str, right: str) -> str:
    return left + right.rjust(max(1, WIDTH - len(left)))


def _describe(line: Dict[str, Any], catalog: Catalog) -> str:
    title = catalog.title(line["item"])
    seats = "" if line["kind"] == "addon" else f", {line['quantity']} seat{'' if line['quantity'] == 1 else 's'}"
    return " ".join(part for part in (VERBS[line["kind"]], title) if part) + seats


def rate_text(rate: int) -> str:
    """19000 as "19 %", 8875 as "8.875 %"."""
    whole, rest = divmod(rate, RATE_SCALE // 100)
    return f"{whole}" + (f".{rest:03d}".rstrip("0") if rest else "") + " %"


def text(invoice: Dict[str, Any], name: str, region: str, catalog: Catalog) -> str:
    """The invoice as lines of at most WIDTH characters."""
    money = invoice["currency"]
    out: List[str] = [
        _row(f"Invoice {invoice['account']}-{invoice['number']:04d}", "Fennimore Desk Ltd"),
        name,
        f"Period {invoice['period']['from']} to {invoice['period']['to']}",
        "-" * WIDTH,
    ]
    for line in invoice["lines"]:
        out.append(_row(_describe(line, catalog), show(line["amount"], money)))
        if line["kind"] in ("credit", "charge"):
            days = f"{line['days']} day{'' if line['days'] == 1 else 's'}"
            out.append(f"    {line['from']} to {line['to']}, {days}")
    out.append("-" * WIDTH)
    out.append(_row("Net", show(invoice["subtotal"], money)))
    tax_name = catalog.tax_name(region)
    for tax in invoice["taxes"]:
        label = f"{tax_name} {rate_text(tax['rate'])} on {show(tax['base'], money)}"
        out.append(_row(label, show(tax["amount"], money)))
    out.append(_row("To pay" if invoice["total"] >= 0 else "In your favour", show(abs(invoice["total"]), money)))
    return "\n".join(out) + "\n"
