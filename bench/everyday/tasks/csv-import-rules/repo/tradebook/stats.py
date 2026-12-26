"""How many customers there are, and where."""
from collections import Counter

from tradebook import money, tables
from tradebook.record import is_closed


def lines(store, today):
    """The report as lines of text."""
    records = store.all()
    open_ones = [record for record in records if not is_closed(record, today)]
    found = [f"{len(records)} customers, {len(open_ones)} of them open", ""]
    by_branch = Counter(record["ref"][:2] for record in open_ones)
    for code, branch in sorted(tables.branches().items()):
        if by_branch[code] or branch["open"]:
            found.append(f"{branch['name']:<12}{by_branch[code]:>6}{'' if branch['open'] else '  (closed branch)'}")
    found.append("")
    by_country = Counter(record["country"] for record in open_ones)
    for code, count in sorted(by_country.items(), key=lambda pair: (-pair[1], pair[0])):
        found.append(f"{code:<12}{count:>6}")
    found += ["", f"Credit granted: {money.text(sum(record['credit_limit'] for record in open_ones))}"]
    return found
