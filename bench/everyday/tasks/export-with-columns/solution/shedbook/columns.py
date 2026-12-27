"""The columns of each table that we print or export, in the order in which we show them.

`name` is the key of the column in a row, the header in a CSV file and the key in JSON. `title` heads it in text.
A `private` column holds what someone told us about themselves (see CONTRIBUTING.md)."""
from typing import NamedTuple

from shedbook import values
from shedbook.errors import UsageError

TEXT = "text"
NUMBER = "number"
MONEY = "money"
DATE = "date"
YES_NO = "yes/no"


class Column(NamedTuple):
    name: str
    title: str
    kind: str = TEXT
    private: bool = False


COLUMNS = {
    "items": (
        Column("id", "No."),
        Column("name", "Item"),
        Column("category", "Category"),
        Column("shelf", "Shelf"),
        Column("condition", "Condition"),
        Column("value", "Value", MONEY),
        Column("deposit", "Deposit", MONEY),
        Column("bought", "Since", DATE),
        Column("out", "Out", YES_NO),
        Column("times_lent", "Lent", NUMBER),
        Column("donor", "Given by", private=True),
        Column("note", "Note"),
    ),
    "members": (
        Column("id", "No."),
        Column("name", "Name", private=True),
        Column("kind", "Kind"),
        Column("joined", "Joined", DATE),
        Column("email", "Email", private=True),
        Column("phone", "Phone", private=True),
        Column("street", "Street", private=True),
        Column("loans_open", "Has now", NUMBER),
        Column("times_lent", "Lent", NUMBER),
        Column("fees", "Fees", MONEY),
    ),
    "loans": (
        Column("id", "No."),
        Column("item", "Item no."),
        Column("item_name", "Item"),
        Column("member", "Member"),
        Column("member_name", "Name", private=True),
        Column("lent", "Lent", DATE),
        Column("due", "Due", DATE),
        Column("back", "Back", DATE),
        Column("days_late", "Days late", NUMBER),
        Column("fee", "Fee", MONEY),
    ),
}


def columns_of(what, private=False):
    """The columns of a table, without the private ones unless `private` is true."""
    return [column for column in COLUMNS[what] if private or not column.private]


def pick(what, text, option, private=False):
    """The columns that the value of an option names, in the order in which it names them. A private one is a mistake
    unless `private` is true."""
    known = {column.name: column for column in COLUMNS[what]}
    names = values.names_in_order(text, list(known), option)
    for name in names:
        if known[name].private and not private:
            raise UsageError(f"{option}: {name!r} is private, it takes --private")
    return [known[name] for name in names]
