# Weights and lines

## How heavy a wagon is

- **A loaded wagon** weighs what the weighbridge says, if it was weighed after the time in `Loaded` on its note. If it was weighed more than once since then, the last weighing counts. A weighing with the remark `void` counts for nothing.
- If there is no such weighing, a loaded wagon weighs its tare and all that is on it. That is the mass of the goods and, for units, the own mass of each unit too.
- **An empty wagon** weighs its tare. That goes for wagons without a note and for those whose note has the state `empty, uncleaned`.

The **axle load** is the mass of the wagon divided by the number of its axles. The **metre load** is its mass divided by its length. Don't round either of them.

## What a section carries

| Class | Axle load, at most | Metre load, at most |
| :-- | --: | --: |
| B2 | 18.0 t | 6.4 t |
| C2 | 20.0 t | 6.4 t |
| C3 | 20.0 t | 7.2 t |
| C4 | 20.0 t | 8.0 t |
| D2 | 22.5 t | 6.4 t |
| D3 | 22.5 t | 7.2 t |
| D4 | 22.5 t | 8.0 t |

A wagon is too heavy for a section when its axle load or its metre load is more than that. Exactly as much is fine.

## Notices

A notice puts another class or another height in the place of the one in `network/sections.csv`, for one section and for a time. It counts for a train when the train enters the section at or after its `From` and before its `To`. When the train leaves the section again doesn't matter. A notice that is `withdrawn` counts for nothing, and one that another notice ends counts until then.
