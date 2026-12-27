# Reading a stage plan

All lengths are in centimetres, seen from above. `x` goes from left to right as the audience sees it, with 0 in the middle of
the house. `y` goes from the stage into the house, with 0 at the edge of the stage as it always was: the stage has negative
values and the seats have positive ones. The `x_cm` and `y_cm` in `house/seats.csv` are measured in the same way and mean the
head of whoever sits there.

| Field | What it is |
| :-- | :-- |
| `forestage` | The part that is built out over the old edge, from `x_from` to `x_to`, and as far as `depth` into the house. `null` when there is none. |
| `seats_out` | Seats that are taken out for this version, for a desk, a camera or a way through. |
| `marks` | Where the play happens, and for how many `minutes` of the evening. |
| `walls` | Everything that stands on the stage and can't be seen through, from the point `x1`, `y1` to the point `x2`, `y2`, with its height. |

Each file has the whole stage. Nothing carries over from an earlier version that isn't in the file.
