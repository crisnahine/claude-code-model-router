from lido.errors import PaymentError, PaymentUncertain
from lido.routes import customer_of, field
from lido.services import gift_cards
from lido.web.router import created, route

ERRORS = {
    PaymentError: (402, "gift_card.not_sold"),
    PaymentUncertain: (503, "gift_card.unconfirmed"),
}


@route("POST", "/v1/gift-cards", errors=ERRORS)
def buy(app, request):
    card = gift_cards.buy(app, customer_of(request), field(request, "amount", int), field(request, "card_token"),
                          field(request, "recipient"), field(request, "greeting", default=""))
    key = "gift_card.sent" if card["status"] == "active" else "gift_card.sent_later"
    return created(key, id=card["id"], amount=card["amount"], recipient=card["recipient"], valid_until=card["valid_until"])
