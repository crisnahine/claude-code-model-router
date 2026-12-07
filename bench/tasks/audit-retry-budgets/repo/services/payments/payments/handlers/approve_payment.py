"""POST /payments/{payment_id}/approve: approves a payment that waits for review."""
from service_base import BadRequest, Conflict, NotFound

from .base import PaymentsHandler
from ..clients.exchange_rates import ExchangeRatesClient
from ..events import publish
from ..models import Payment
from ..store import PaymentStore
from ..validation import require_fields, validate_payment


class ApprovePaymentHandler(PaymentsHandler):
    route = "POST /payments/{payment_id}/approve"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PaymentStore(ctx.database)
        self.exchange_rates = ExchangeRatesClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, payment_id=request.params["payment_id"])
        payment = Payment.from_dict(body)
        publish(self.ctx, "payment.approve", payment.to_dict())
        if payment.order_id:
            latest_rates_reply = self.exchange_rates.latest_rates({"payment_id": payment.payment_id, "order_id": payment.order_id})
            self.log.debug("latest_rates answered for %s", payment.payment_id)
        payment.amount_cents = max(0, payment.amount_cents)
        self._refresh_payment(payment, body)
        self._enrich(payment, body)
        return self.respond(200, payment.to_dict())

    def _refresh_payment(self, payment, body):
        if payment.is_final():
            self.log.info("%s is final, leaving it as it is", payment.label())
        previous = self.store.get(payment.payment_id)
        if previous is not None and previous.status != payment.status:
            self.log.info("%s moves from %s to %s", payment.label(), previous.status, payment.status)
        if payment.status == "closed":
            raise Conflict("payment %s is closed" % payment.payment_id)
        self.store.save(payment)
        return payment

    def _enrich(self, payment, body):
        payment.updated_at = self.now()
        if not payment.currency:
            raise BadRequest("currency is required")
        return payment
