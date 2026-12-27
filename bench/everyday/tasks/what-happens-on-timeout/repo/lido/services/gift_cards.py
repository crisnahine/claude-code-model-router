"""Gift cards, which we mail to the person they are for."""
import hashlib

from lido.clock import DAY
from lido.errors import InvalidRequest
from lido.services import mail

ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def buy(app, customer_id: int, amount: int, card_token: str, recipient: str, greeting: str) -> dict:
    """Sell a gift card. It works as soon as we have the money."""
    rules = app.settings["gift_cards"]
    if not isinstance(amount, int) or not rules["smallest"] <= amount <= rules["largest"]:
        raise InvalidRequest(f"no gift card over {amount!r}")
    if not card_token or "@" not in (recipient or ""):
        raise InvalidRequest("a gift card needs a card to pay with and somebody to go to")
    with app.db.transaction() as tx:
        buyer = tx.get("customers", customer_id)
        card_id = tx.insert("gift_cards", status="draft", customer_id=customer_id, amount=amount, recipient=recipient,
                            greeting=(greeting or "")[:300], valid_until=app.clock.now() + rules["valid_days"] * DAY)
        payment = app.payments.two_step("gift_card", amount, card_token, card_id)
        if payment.settled:
            _activate(tx, card_id, payment.id, buyer["email"])
        else:
            tx.update("gift_cards", card_id, status="held", payment_id=payment.id)
        return tx.get("gift_cards", card_id)


def release(app, payment_id: int) -> None:
    """Cardanell has collected the money for a card that we held."""
    with app.db.transaction() as tx:
        for card in tx.find("gift_cards", payment_id=payment_id, status="held"):
            buyer = tx.get("customers", card["customer_id"])
            _activate(tx, card["id"], payment_id, buyer["email"])


def _activate(tx, card_id: int, payment_id: int, buyer: str) -> None:
    tx.update("gift_cards", card_id, status="active", code=code_for(card_id, payment_id), payment_id=payment_id)
    card = tx.get("gift_cards", card_id)
    mail.queue(tx, "gift_card", card["recipient"], code=card["code"], amount=card["amount"], greeting=card["greeting"])
    mail.queue(tx, "gift_card_receipt", buyer, amount=card["amount"], recipient=card["recipient"])


def code_for(card_id: int, payment_id: int) -> str:
    """Twelve signs in groups of four, without those that look alike."""
    number = int.from_bytes(hashlib.sha256(f"gift:{card_id}:{payment_id}".encode()).digest()[:8], "big")
    signs = []
    for _ in range(12):
        number, rest = divmod(number, len(ALPHABET))
        signs.append(ALPHABET[rest])
    return "-".join("".join(signs[n:n + 4]) for n in (0, 4, 8))
