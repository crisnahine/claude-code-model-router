"""shedbook lend: an item goes out."""
from shedbook import dates, money, values
from shedbook.errors import DataError
from shedbook.store import Loan

MOST_ITEMS = {"standard": 4, "concession": 4, "group": 12}
USUAL_DAYS = 7
MOST_DAYS = 28


def add(commands):
    parser = commands.add_parser("lend", help="lend an item to a member", description="Lend an item to a member.")
    parser.add_argument("item", metavar="ITEM", help="the number on the item's label")
    parser.add_argument("member", metavar="MEMBER", help="the number on the member's card")
    parser.add_argument("--days", metavar="N", default=str(USUAL_DAYS),
                        help=f"how long it is lent for, at most {MOST_DAYS} days (default: {USUAL_DAYS})")
    return parser


def run(args, store, today):
    days = values.whole_number(args.days, "--days", 1, MOST_DAYS)
    item = store.item(args.item)
    member = store.member(args.member)
    if item.condition == "broken":
        raise DataError(f"{item.id} ({item.name}) is broken")
    if store.open_loan(item):
        raise DataError(f"{item.id} ({item.name}) is out")
    if len(store.open_loans_of(member)) >= MOST_ITEMS[member.kind]:
        raise DataError(f"{member.id} has {MOST_ITEMS[member.kind]} items already, the most for {member.kind}")
    loan = Loan(store.next_loan_id(), item.id, member.id, today, dates.due_date(today, days), None)
    store.loans[loan.id] = loan
    store.save("loans")
    print(f"{loan.id}: {item.id} ({item.name}) to {member.id}, back by {loan.due}")
    if item.deposit:
        print(f"Take a deposit of {money.show(item.deposit)}")
