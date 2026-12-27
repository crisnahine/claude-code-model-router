"""The credits of a month. Section 5 of docs/month-report.md says what each kind is worth."""
from .. import money
from . import handling, jobs


def older_charges(store, credits, known, rates, prices):
    """The charges, by ID, that these credits give a share of and that aren't among the known ones."""
    wanted = {credit["of"] for credit in credits if credit["kind"] == "share"} - set(known)
    moves = store.read_many("moves", [row_id for row_id in wanted if row_id.startswith("M")])
    work = store.read_many("jobs", [row_id for row_id in wanted if row_id.startswith("J")])
    return {**{row_id: handling.charge(move, rates) for row_id, move in moves.items()},
            **{row_id: jobs.charge(job, prices) for row_id, job in work.items()}}


def amount(credit, charges, currency, exchange):
    """What a credit is worth in this currency."""
    if credit["kind"] == "sum":
        return credit["amount"]
    charge = charges[credit["of"]]
    return money.share(exchange.convert(charge["pence"], currency, charge["day"]), credit["percent"])
