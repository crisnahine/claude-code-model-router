"""Invoices, and what has been paid on them."""
from decimal import Decimal

from hire.domain.money import text
from hire.http import Conflict


SIGN = {"payment": -1, "refund": 1}


def balance(invoice, payments):
    """What is still owed: payments count down, refunds count up, and one that is only started doesn't count."""
    owed = Decimal(invoice["total"])
    for payment in payments:
        if payment["invoice_id"] == invoice["id"]:
            owed += Decimal(payment["amount"]) * SIGN.get(payment["kind"], 0)
    return owed


def paid_state(invoice, payments):
    if invoice["status"] == "void":
        return "void"
    owed = balance(invoice, payments)
    if owed <= 0:
        return "paid"
    return "part paid" if owed < Decimal(invoice["total"]) else invoice["status"]


def refundable(payment, payments):
    """What is left of a payment after the refunds made on it."""
    if payment["kind"] != "payment":
        raise Conflict("only a payment can be refunded")
    back = sum((Decimal(p["amount"]) for p in payments if p.get("refund_of") == payment["id"]), Decimal(0))
    return Decimal(payment["amount"]) - back


def summary(invoice, payments):
    return {**invoice, "status": paid_state(invoice, payments), "owed": text(max(balance(invoice, payments), Decimal(0)))}


def as_pdf(invoice, customer):
    """A one-page PDF with the lines of the invoice, small enough to build by hand."""
    lines = ["Hollowmere Hire", f"Invoice {invoice['id']} of {invoice['issued']}", customer["name"], customer["address"],
             f"Net {invoice['net']}  VAT {invoice['vat']}  Total {invoice['total']} EUR"]
    escaped = [line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for line in lines]
    text_ops = "BT /F1 11 Tf 60 780 Td 16 TL " + " ".join(f"({line}) Tj T*" for line in escaped) + " ET"
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
               f"<< /Length {len(text_ops)} >>\nstream\n{text_ops}\nendstream",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    table = "".join(f"{offset:010} 00000 n \n" for offset in offsets)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
    return (out + f"startxref\n{out.rindex('xref')}\n%%EOF\n").encode("latin-1", "replace")
