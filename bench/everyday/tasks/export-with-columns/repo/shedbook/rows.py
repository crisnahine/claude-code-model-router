"""Works out the rows of a table from the books: a dict for each entry, with a value for every column in columns.py."""
from collections import Counter

from shedbook import fees


def item_rows(store, today):
    out = {loan.item for loan in store.loans.values() if loan.back is None}
    lent = Counter(loan.item for loan in store.loans.values())
    return [{**item._asdict(), "out": item.id in out, "times_lent": lent[item.id]} for item in store.items.values()]


def member_rows(store, today):
    lent = Counter(loan.member for loan in store.loans.values())
    still = Counter(loan.member for loan in store.loans.values() if loan.back is None)
    owed = Counter()
    for loan in store.loans.values():
        owed[loan.member] += _fee(store, loan, today)
    return [{**member._asdict(), "loans_open": still[member.id], "times_lent": lent[member.id], "fees": owed[member.id]}
            for member in store.members.values()]


def loan_rows(store, today):
    return [{**loan._asdict(),
             "item_name": store.items[loan.item].name,
             "member_name": store.members[loan.member].name,
             "days_late": fees.days_late(loan, today),
             "fee": _fee(store, loan, today)}
            for loan in store.loans.values()]


def _fee(store, loan, today):
    return fees.fee(loan, store.members[loan.member], store.items[loan.item], today)


ROWS = {"items": item_rows, "members": member_rows, "loans": loan_rows}


def rows_of(store, what, today):
    return ROWS[what](store, today)
