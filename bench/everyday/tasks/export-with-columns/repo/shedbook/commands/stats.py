"""shedbook stats: a few numbers for the yearly report."""
from collections import Counter

from shedbook import money, values
from shedbook.rows import rows_of


def add(commands):
    parser = commands.add_parser("stats", help="print the numbers of a year",
                                 description="Print what was lent in a year, by category and by month.")
    parser.add_argument("--top", metavar="N", default="5", help="how many of the items lent most to name (default: 5)")
    parser.add_argument("--year", metavar="YEAR", help="the year to count (default: this one)")
    return parser


def run(args, store, today):
    top = values.whole_number(args.top, "--top", 1, 50)
    year = values.whole_number(args.year, "--year", 2015, today.year) if args.year else today.year
    loans = [row for row in rows_of(store, "loans", today) if row["lent"].year == year]
    print(f"{year}: {len(loans)} loans to {len({row['member'] for row in loans})} members, "
          f"{money.show(sum(row['fee'] for row in loans))} in fees\n")
    by_category = Counter(store.items[row["item"]].category for row in loans)
    for category, count in sorted(by_category.items(), key=lambda pair: (-pair[1], pair[0])):
        print(f"{category:<12}{count:>5}")
    print()
    by_month = Counter(row["lent"].month for row in loans)
    print(" ".join(f"{month:>3}" for month in range(1, 13)))
    print(" ".join(f"{by_month[month]:>3}" for month in range(1, 13)))
    print()
    by_item = Counter(row["item"] for row in loans)
    for item, count in sorted(by_item.items(), key=lambda pair: (-pair[1], pair[0]))[:top]:
        print(f"{count:>3}  {item}  {store.items[item].name}")
