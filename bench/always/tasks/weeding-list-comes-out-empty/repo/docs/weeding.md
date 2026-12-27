# Weeding

Shelves are full, so each branch goes over its stock four times a year. `python3 -m stacks weeding BRANCH` lists what
may go. A librarian takes the list to the shelf, looks at each copy and decides. `python3 -m stacks withdraw BARCODE...`
then takes the copies that go out of the stock.

## What is on the list

A copy is on the list of its branch if all of this is true on the day of the list:

1. It is on the shelf. Copies that are on loan, set aside for a reader or missing aren't listed.
2. We have had it for five years or more.
3. Nobody has borrowed it in the last three years.
4. Its title isn't one we always keep. That is marked at the title: local history, and what the reading groups use.
5. Nobody waits for it. An open hold keeps what it was placed on: the one copy if it is a hold on a copy, and every copy
   at every branch if it is a hold on a title. A hold is open while it is `waiting` or `ready`.

The list is in the order of the shelves: by call number, and by barcode where two copies share one.

## Last copies

The last copy that we have at any branch is on the list like any other, with `last copy` at the end of its line. It
isn't thrown away: the county store takes it.

## What the list shows

One line for each copy: barcode, call number, title, the day we bought it, and the day it was last lent or `never`.
