# The rack book

## Words

A **rack** has arms in a row, numbered from 1. `data/racks.json` has the racks, the number of their arms, and how many kilos one arm carries.

A **bundle** lies across neighbouring arms. How many it needs follows from its length: one arm for each metre begun, but never fewer than two. A bundle of 3,200 mm lies on four arms, and one of 900 mm on two.

The **place** of a bundle is its rack and the lowest of its arms. A bundle of 3,200 mm at `C3` `4` lies on the arms 4, 5, 6 and 7 of C3.

## Rules

- All arms of a bundle are arms of its rack. Nothing hangs over the end.
- An arm holds one bundle at most.
- A bundle's weight is shared evenly by its arms. No arm gets more than it carries.

## Commands that change the book

| Command | What it does |
| :-- | :-- |
| `put NUMBER LENGTH WEIGHT RACK ARM` | A new bundle is laid at a place. |
| `take NUMBER` | The bundle leaves the store, and the book forgets it. Its number can be used again. |
| `shift NUMBER RACK ARM` | The bundle goes to another place, on the same rack or on another one. It may come to lie on some of the arms that it lies on now: often a bundle is moved up by one arm to make room. |
| `swap NUMBER NUMBER` | Two bundles change places: each goes to the lowest arm of the other. They can have different lengths, and they can be neighbours. |
| `undo` | Takes back the last command that changed the book and hasn't been taken back yet. All bundles and arms are then as they were before that command. It can be given again to go back further, up to 50 commands. |

A command that would break one of the rules is refused. So is one that names a bundle or a rack that there isn't, a `put` with a number that is in the book, a `swap` of a bundle with itself, and an `undo` when there is nothing to take back. What a refused command says is one line, the exit code is 1, and the book stays as it was.

What a bundle itself lies on is no obstacle to its `shift`, and what the two bundles lie on is none to their `swap`, as long as they don't share an arm afterwards.

## Many commands at once

`run FILE` does the commands in a text file, one a line, just as if they were given one after the other. We use it on Mondays for what the drivers noted on paper at the weekend. A refused one is reported with the number of its line, and the others still go ahead. The exit code is 1 if any was refused. Empty lines are skipped.

## Commands that read it

`show RACK` prints the arms of a rack with what lies on each. `free LENGTH` prints the stretches of free arms that are long enough for a bundle of this length, the longest first. `find NUMBER` prints a bundle's place, and `loads` the weight on each rack.

## The file

The book is a JSON file with three parts.

- `bundles`: for each number its `length`, `weight`, `rack` and `arm`, the lowest one.
- `arms`: for each rack its arms with the number of the bundle that lies there. **The screens at the racks read this part and nothing else.** It names every arm that a bundle lies on, and no other arm.
- `log`: what `undo` needs. Nobody else reads it.
