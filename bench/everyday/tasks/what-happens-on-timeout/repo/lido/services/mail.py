"""Mails to customers. We only put them into the table `mails`; the mail host picks them up there."""

TEMPLATES = ("order_receipt", "membership_renewed", "membership_lapsed", "course_confirmed", "gift_card",
             "gift_card_receipt")


def queue(tx, template: str, to: str, **fields) -> int:
    if template not in TEMPLATES:
        raise ValueError(f"no mail template {template!r}")
    return tx.insert("mails", status="queued", template=template, recipient=to, fields=fields)
