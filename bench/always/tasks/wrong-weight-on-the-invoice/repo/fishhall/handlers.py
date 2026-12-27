"""What each type of event does to the hall. docs/events.md describes them one by one."""
from fishhall.things import Account, Box, Lot, Sale


def buyer(hall, event, day):
    hall.accounts[event["buyer"]] = Account([event["buyer"]], event["name"])


def renamed(hall, event, day):
    hall.account(event["buyer"]).name = event["name"]


def merged(hall, event, day):
    old, into = hall.account(event["buyer"]), hall.account(event["into"])
    if old is into:
        return
    into.numbers += old.numbers
    into.back += old.back
    for number in old.numbers:
        hall.accounts[number] = into


def landed(hall, event, day):
    for label, species, grade, weight in event["boxes"]:
        box = Box(label, event["vessel"], species, grade, weight, day)
        hall.landings.append(box)
        hall.labels[label] = box


def offered(hall, event, day):
    hall.clocks[event["clock"]] = Lot(event["lot"], [hall.labels[label] for label in event["boxes"]])


def sold(hall, event, day):
    lot = hall.clocks[event["clock"]]
    count = event.get("count") or len(lot.left)
    taken, lot.left = lot.left[:count], lot.left[count:]
    sale = Sale(len(hall.sales) + 1, day, lot.name, event["buyer"], event["price"], taken)
    hall.sales.append(sale)
    for box in taken:
        box.sale = sale.number
    if not lot.left:
        del hall.clocks[event["clock"]]


def passed(hall, event, day):
    del hall.clocks[event["clock"]]


def reweighed(hall, event, day):
    hall.labels[event["box"]].weight = event["weight"]


def regraded(hall, event, day):
    hall.labels[event["box"]].grade = event["grade"]


def returned(hall, event, day):
    box = hall.labels[event["box"]]
    sale = hall.sale_of(box)
    sale.boxes = [other for other in sale.boxes if other is not box]
    box.sale = None


def crates(hall, event, day):
    hall.account(event["buyer"]).back.append([day, event["count"]])


HANDLERS = {
    "buyer": buyer,
    "buyer.renamed": renamed,
    "buyer.merged": merged,
    "landed": landed,
    "offered": offered,
    "sold": sold,
    "passed": passed,
    "box.reweighed": reweighed,
    "box.regraded": regraded,
    "box.returned": returned,
    "crates.back": crates,
}
