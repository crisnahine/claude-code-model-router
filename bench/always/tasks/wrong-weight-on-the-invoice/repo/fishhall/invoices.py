"""The buyers' invoices, week by week. docs/invoices.md says what is on them."""
from fishhall import money
from fishhall.weeks import short, week_of

HANDLING = 15  # per mille of what the fish costs
DEPOSIT = 350  # cents for a crate


def sales_of(hall, account, week):
    return [sale for sale in hall.sales
            if sale.boxes and hall.accounts[sale.buyer] is account and week_of(sale.day) == week]


def invoice(hall, number, week):
    """The lines of the invoice for the account that a buyer's number belongs to."""
    account = hall.account(number)
    lines = [f"Invoice {week} for {account.name} ({', '.join(account.numbers)})", ""]
    fish = taken = 0
    for sale in sales_of(hall, account, week):
        amount = money.price_of(sale.weight, sale.price)
        lines.append(f"{short(sale.day)}  {sale.lot}  {money.kilos(sale.weight)} at {money.euros(sale.price)} = {money.euros(amount)}")
        lines += [f"        {box.label:05}  {box.species} {box.grade}  {money.kilos(box.weight)}" for box in sale.boxes]
        fish += amount
        taken += len(sale.boxes)
    back = sum(count for day, count in account.back if week_of(day) == week)
    handling = money.half_up(fish * HANDLING, 1000)
    crates = (taken - back) * DEPOSIT
    lines += ["", f"Fish: {money.euros(fish)}", f"Handling: {money.euros(handling)}",
              f"Crates, {taken} taken and {back} back: {money.euros(crates)}",
              f"To pay: {money.euros(fish + handling + crates)}"]
    return lines


def crates_out(hall):
    """How many of our crates each account has."""
    accounts = {id(account): account for account in hall.accounts.values()}
    for account in sorted(accounts.values(), key=lambda account: account.numbers[0]):
        taken = sum(len(sale.boxes) for sale in hall.sales if hall.accounts[sale.buyer] is account)
        back = sum(count for _, count in account.back)
        yield f"{', '.join(account.numbers)}  {account.name}: {taken - back}"
