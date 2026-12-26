"""The figures of one day, worked out from its sales."""
from collections import Counter

TOP = 5


def report(name, sales, prices):
    """`sales`: the day's sale events that were not taken back."""
    sold, shops, priced = Counter(), Counter(), []
    for sale in sales:
        sold[sale["item"]] += sale["qty"]
        cents = prices.amount(sale)
        if cents is not None:
            priced.append((cents, sale["at"], sale["id"]))
            shops[sale["shop"]] += cents
    amounts = sorted(p[0] for p in priced)
    largest = min(priced, key=lambda p: (-p[0], p[1], p[2]), default=None)
    return {"day": name, "sales": len(sales), "unpriced": len(sales) - len(priced), "revenue": sum(amounts),
            "by_shop": dict(shops), "median": amounts[(len(amounts) - 1) // 2] if amounts else None,
            "largest": largest[2] if largest else None,
            "top": [[item, qty] for item, qty in sorted(sold.items(), key=lambda s: (-s[1], s[0]))[:TOP]]}
