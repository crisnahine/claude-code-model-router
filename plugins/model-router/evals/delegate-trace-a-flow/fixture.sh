#!/bin/bash
set -eu

mkdir -p app/config app/http app/services app/ledger app/notify

cat > app/config/defaults.py <<'PYEOF'
REFUND_WINDOW_DAYS = 21
RETURN_SHIPPING_CENTS = 899
CURRENCY = "USD"
EMAIL_SENDER = "billing@shop.example"
MAX_REFUND_CENTS = 500000
PYEOF

cat > app/config/flags.py <<'PYEOF'
FLAGS = {
    "sms_receipts": False,
    "bulk_refunds": False,
}


def enabled(name):
    return FLAGS.get(name, False)
PYEOF

cat > app/http/routes.py <<'PYEOF'
from app.http.orders import get_order
from app.http.refunds import post_refund
from app.http.returns import post_return

ROUTES = {
    ("GET", "/orders"): get_order,
    ("POST", "/refunds"): post_refund,
    ("POST", "/returns"): post_return,
}


def dispatch(method, path, body):
    handler = ROUTES.get((method, path))
    if handler is None:
        return 404, {"error": "not found"}
    return handler(body)
PYEOF

cat > app/http/refunds.py <<'PYEOF'
from app.services.orders_service import load_order
from app.services.refund_service import issue_refund


def post_refund(body):
    order = load_order(body["order_id"])
    if order is None:
        return 404, {"error": "order not found"}
    result = issue_refund(order, int(body["amount_cents"]))
    if not result.ok:
        return 409, {"error": result.reason}
    return 200, {"status": "refunded", "amount_cents": result.amount_cents}
PYEOF

cat > app/http/returns.py <<'PYEOF'
from datetime import date

from app.notify.mailer import send_return_email
from app.services.orders_service import load_order
from app.services.returns_policy import return_allowed


def post_return(body):
    order = load_order(body["order_id"])
    if order is None:
        return 404, {"error": "order not found"}
    if not return_allowed(order.purchased_on, date.today()):
        return 409, {"error": "outside return window"}
    send_return_email(order.id)
    return 200, {"status": "return accepted"}
PYEOF

cat > app/http/orders.py <<'PYEOF'
from app.services.orders_service import load_order


def get_order(body):
    order = load_order(body["order_id"])
    if order is None:
        return 404, {"error": "order not found"}
    return 200, {"id": order.id, "total_cents": order.total_cents}
PYEOF

cat > app/services/orders_service.py <<'PYEOF'
from dataclasses import dataclass
from datetime import date


@dataclass
class Order:
    id: str
    total_cents: int
    purchased_on: date


ORDERS = {
    "o-1001": Order("o-1001", 4500, date(2026, 10, 8)),
    "o-1002": Order("o-1002", 1200, date(2026, 9, 1)),
}


def load_order(order_id):
    return ORDERS.get(order_id)
PYEOF

cat > app/services/policy.py <<'PYEOF'
from app.config.defaults import REFUND_WINDOW_DAYS


def refund_allowed(purchased_on, today):
    days = (today - purchased_on).days
    return 0 <= days <= REFUND_WINDOW_DAYS
PYEOF

cat > app/services/returns_policy.py <<'PYEOF'
RETURN_WINDOW_DAYS = 14


def return_allowed(purchased_on, today):
    days = (today - purchased_on).days
    return 0 <= days <= RETURN_WINDOW_DAYS
PYEOF

cat > app/services/refund_service.py <<'PYEOF'
from dataclasses import dataclass
from datetime import date

from app.ledger.entries import record_reversal
from app.notify.mailer import send_refund_email
from app.services.policy import refund_allowed


@dataclass
class RefundResult:
    ok: bool
    amount_cents: int = 0
    reason: str = ""


def issue_refund(order, amount_cents):
    if amount_cents <= 0 or amount_cents > order.total_cents:
        return RefundResult(ok=False, reason="invalid amount")
    if not refund_allowed(order.purchased_on, date.today()):
        return RefundResult(ok=False, reason="outside refund window")
    record_reversal(order.id, amount_cents)
    send_refund_email(order.id, amount_cents)
    return RefundResult(ok=True, amount_cents=amount_cents)


def legacy_refund(order, amount_cents):
    if (date.today() - order.purchased_on).days > 30:
        raise ValueError("order too old")
    return amount_cents
PYEOF

cat > app/ledger/models.py <<'PYEOF'
from dataclasses import dataclass


@dataclass
class LedgerEntry:
    kind: str
    order_id: str
    amount_cents: int
    note: str = ""
PYEOF

cat > app/ledger/entries.py <<'PYEOF'
from app.ledger.models import LedgerEntry

ENTRIES = []


def record_reversal(order_id, amount_cents):
    entry = LedgerEntry(kind="reversal", order_id=order_id, amount_cents=-amount_cents)
    ENTRIES.append(entry)
    return entry


def record_adjustment(order_id, amount_cents, note):
    entry = LedgerEntry(kind="adjustment", order_id=order_id, amount_cents=amount_cents, note=note)
    ENTRIES.append(entry)
    return entry
PYEOF

cat > app/ledger/accounts.py <<'PYEOF'
from app.ledger.entries import ENTRIES


def balance(order_id):
    return sum(entry.amount_cents for entry in ENTRIES if entry.order_id == order_id)
PYEOF

cat > app/notify/templates.py <<'PYEOF'
def render_refund_text(order_id, amount_cents):
    dollars = amount_cents / 100
    return f"Order {order_id}: we refunded ${dollars:.2f}."


def render_return_text(order_id):
    return f"Order {order_id}: your return is confirmed."
PYEOF

cat > app/notify/mailer.py <<'PYEOF'
from app.config.defaults import EMAIL_SENDER
from app.notify.templates import render_refund_text, render_return_text


def send_refund_email(order_id, amount_cents):
    return _deliver(render_refund_text(order_id, amount_cents))


def send_return_email(order_id):
    return _deliver(render_return_text(order_id))


def _deliver(body):
    return {"from": EMAIL_SENDER, "body": body}
PYEOF

cat > app/notify/sms.py <<'PYEOF'
from app.config.flags import enabled


def send_sms(number, text):
    if not enabled("sms_receipts"):
        return None
    return {"to": number, "text": text}
PYEOF
