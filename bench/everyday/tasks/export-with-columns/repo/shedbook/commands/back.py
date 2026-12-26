"""shedbook back: an item comes back to the shed."""
from shedbook import fees, money
from shedbook.errors import DataError


def add(commands):
    parser = commands.add_parser("back", help="book an item back in", description="Book an item back in.")
    parser.add_argument("item", metavar="ITEM", help="the number on the item's label")
    parser.add_argument("--waive", action="store_true", help="ask no fee, whatever the rules say (default: no)")
    return parser


def run(args, store, today):
    item = store.item(args.item)
    loan = store.open_loan(item)
    if loan is None:
        raise DataError(f"{item.id} ({item.name}) isn't out")
    if today < loan.lent:
        raise DataError(f"{item.id} went out on {loan.lent}, after {today}")
    loan = loan._replace(back=today)
    store.loans[loan.id] = loan
    store.save("loans")
    print(f"{item.id} ({item.name}) is back, shelf {item.shelf}")
    owed = fees.fee(loan, store.members[loan.member], item, today)
    if owed and not args.waive:
        print(f"{fees.days_late(loan, today)} days late: ask for {money.show(owed)}")
    if item.condition == "worn":
        print("It is marked as worn: look it over before it goes on the shelf")
