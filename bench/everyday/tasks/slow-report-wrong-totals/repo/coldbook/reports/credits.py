"""The credits of a month. Section 5 of docs/month-report.md says what each kind is worth."""
from .. import lookups, money


def amounts(store, month, charges, exchange):
    """(payer, amount) for each credit of the month, in the payer's currency."""
    by_id = {charge["id"]: charge for charge in charges}
    found = []
    for credit in store.scan("credits", "month", month, month):
        payer = lookups.payer(store, credit["customer"])
        if credit["kind"] == "sum":
            found.append((payer, credit["amount"]))
        elif credit["of"] in by_id:
            charge = by_id[credit["of"]]
            row = lookups.customer(store, payer)
            currency = row["currency"] if row else money.HOME
            charged = exchange.convert(charge["pence"], currency, charge["day"])
            found.append((payer, money.share(charged, credit["percent"])))
    return found
