"""Postings for the finance system. docs/ledger-export.md has the accounts and the file format."""
import csv
import io
from typing import Any, Dict, Iterable, List, Tuple

from tollbook.catalog import Catalog
from tollbook.errors import LedgerError
from tollbook.money import plain, split

RECEIVABLE = "1200"
CREDITS_OWED = "2150"
REVENUE = {"plan": "4000", "credit": "4000", "charge": "4000", "addon": "4100"}
PRINTED = "4200"
TAX = {"standard": "3800", "reduced": "3801", "exempt": "3809"}
HEADER = ("document", "date", "account", "cost_centre", "amount", "currency", "text")

Posting = Tuple[str, str, int, str]  # account, cost centre, cents, text


def _revenue_account(line: Dict[str, Any]) -> str:
    return PRINTED if line["tax_class"] == "reduced" else REVENUE[line["kind"]]


def postings(invoice: Dict[str, Any], centres: Dict[str, int], catalog: Catalog) -> List[Posting]:
    """The postings of one invoice: a debit is positive, a credit negative, and they add up to zero.

    `centres` shares the revenue out: cost centre to weight. The tax and the receivable have none."""
    sums: Dict[Tuple[str, str], int] = {}
    for line in invoice["lines"]:
        key = (_revenue_account(line), catalog.title(line["item"]))
        sums[key] = sums.get(key, 0) + line["amount"]
    total = invoice["total"]
    found: List[Posting] = [(RECEIVABLE if total >= 0 else CREDITS_OWED, "", total, "invoice total")]
    names = sorted(centres) or [""]
    weights = [centres[n] for n in names] if centres else [1]
    for (account, title), cents in sorted(sums.items()):
        for name, part in zip(names, split(cents, weights)):
            if part:
                found.append((account, name, -part, title))
    for tax in invoice["taxes"]:
        if tax["amount"]:
            found.append((TAX[tax["class"]], "", -tax["amount"], f"tax {tax['class']}"))
    if sum(cents for _, _, cents, _ in found):
        raise LedgerError(f"postings of {invoice['account']}-{invoice['number']} don't add up to zero")
    return found


def export(invoices: Iterable[Dict[str, Any]], centres: Dict[str, Dict[str, int]], catalog: Catalog) -> str:
    """The import file for many invoices: semicolons, CRLF, a header."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    writer.writerow(HEADER)
    for invoice in invoices:
        document = f"{invoice['account']}-{invoice['number']:04d}"
        for account, centre, cents, text in postings(invoice, centres.get(invoice["account"], {}), catalog):
            writer.writerow((document, invoice["period"]["from"], account, centre, plain(cents),
                             invoice["currency"], text))
    return out.getvalue()
