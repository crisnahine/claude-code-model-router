# Picking

A picking list follows the aisles: A to F, and in each aisle from the low bay numbers to the high ones. `counter/picking.py`
sorts it. Goods without a bin are at the end of the list, and the picker asks at the counter.

- Heavy goods go on the trolley first. The list doesn't sort by weight, so read it through before you start.
- Two lines of the same product are picked together and packed apart, since the customer split them for a reason.
- Fixings are weighed, not counted, above 200 pieces.
- Tick what you have picked. A short line is written on the list, never fixed from another bin without a note.
