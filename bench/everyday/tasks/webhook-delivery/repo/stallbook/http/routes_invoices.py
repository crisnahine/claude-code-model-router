from stallbook import money
from stallbook.http.messages import fields


def _shape(invoice):
    lines = [{"text": line["text"], "amount": money.as_json(line["amount"])} for line in invoice["lines"]]
    return dict(invoice, total=money.as_json(invoice["total"]), lines=lines)


def get_invoice(ctx):
    return 200, _shape(ctx.app.invoices.get(ctx["invoice_id"]))


def pay(ctx):
    (terminal_ref,) = fields(ctx.request.json(), required=("terminal_ref",))
    return 200, _shape(ctx.app.invoices.pay(ctx["invoice_id"], terminal_ref, ctx.actor))


def payment_failed(ctx):
    code, text, terminal_ref = fields(ctx.request.json(), required=("code", "text", "terminal_ref"))
    return 200, _shape(ctx.app.invoices.payment_failed(ctx["invoice_id"], code, text, terminal_ref, ctx.actor))


def add_routes(router):
    router.add("GET", "/v1/invoices/{invoice_id}", "viewer", get_invoice)
    router.add("POST", "/v1/invoices/{invoice_id}/pay", "clerk", pay)
    router.add("POST", "/v1/invoices/{invoice_id}/payment-failed", "clerk", payment_failed)
