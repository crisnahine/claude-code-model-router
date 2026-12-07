"""POST /payments: creates a payment."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.exchange_rates import ExchangeRatesClient
from ..clients.fraud import FraudClient
from ..events import publish
from ..models import Payment
from ..store import PaymentStore
from ..validation import require_fields, validate_payment


class CreatePaymentHandler(Handler):
    route = "POST /payments"
    deadline_seconds = 55

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PaymentStore(ctx.database)
        self.fx = ExchangeRatesClient(ctx)
        self.risk = FraudClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("payment_id", "order_id"))
        validate_payment(body)
        payment = Payment.from_dict(body)
        publish(self.ctx, "payment.create", payment.to_dict())
        self.log.debug("create payment %s, order_id=%s", payment.payment_id, payment.order_id)
        for item in body.get("items", []):
            self.risk.report_chargeback({"payment_id": payment.payment_id, "item": item})
        convert_reply = retry_call(self.fx.convert, {"payment_id": payment.payment_id}, attempts=3)
        payment.status = convert_reply.get("status", payment.status)
        if payment.is_final():
            self.log.info("%s is final, leaving it as it is", payment.label())
        return self.respond(201, payment.to_dict())
