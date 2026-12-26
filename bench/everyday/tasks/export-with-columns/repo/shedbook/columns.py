"""The columns of each table that we print or export, in the order in which we show them.

`name` is the key of the column in a row, the header in a CSV file and the key in JSON. `title` heads it in text.
A `private` column holds what someone told us about themselves (see CONTRIBUTING.md)."""
from typing import NamedTuple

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
