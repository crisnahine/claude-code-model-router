"""The report that hangs in the office."""


def lines(quotas, book):
    for vessel, stock in sorted(quotas):
        landed = sum(entry.live for entry in book.entries(vessel, stock) if not entry.bycatch)
        yield f"{vessel:6} {stock:9} {quotas[vessel, stock]:>7} {landed:>7} {book.left(vessel, stock):>7}"
