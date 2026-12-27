# The hanging plan

The rules are in [hanging-rules.md](hanging-rules.md). This page is about what comes out of them.

## In the program

`flies.planning.plan(folder, season)` takes the folder with `house/`, `shows/` and `seasons/`, and the name of a season file
without its `.json`. It returns a dict that can be written as JSON as it is:

| Key | Value |
| :-- | :-- |
| `season` | The `title` of the season. |
| `hung` | A list with one dict for each load that hangs. They come by the position of the bar, from the front to the back. Loads on the same bar come by the first day of the stay. |
| `not_hung` | A list with one dict for each load that doesn't, in the order in which the rules took them. |
| `heaviest` | A dict with the `day` on which most hangs from the grid, among the days of all stays, and with `load_g`, the grams on that day. The house's own counts as in 5.6 of the rules. If there are several such days, it is the first. |

A dict in `hung`:

| Key | Value |
| :-- | :-- |
| `bar`, `position_cm` | The bar and where it is, as numbers. |
| `show`, `from`, `to` | The stay. |
| `pieces` | The ids of the load's pieces: the one that has the bar, then those on it, in the order of the hang list. |
| `load_g` | The weight of the load in grams. |
| `blocks` | A dict with the number of blocks for `"12"`, `"6"` and `"2"`, all three always there. `null` (`None`) for a bar with a motor. |
| `moves` | `true` or `false`. |

A dict in `not_hung` has `show`, `from`, `to` and `pieces` in the same way, and `reason`: the word from section 5 of the rules.

## On paper

`python3 -m flies plan SEASON` prints the plan. For a small season it looks like this:

    Hanging plan, Autumn 2026

    bar 3 | 60 cm | FOGH | 2026-10-02 to 2026-10-11 | sky | 48.4 kg | 4x12
    bar 7 | 145 cm | FOGH | 2026-10-02 to 2026-10-11 | mast + pennant | 90.7 kg | 7x12 1x6 | moves
    bar 7 | 145 cm | OTTO | 2026-10-14 to 2026-10-25 | lx1 | 103.7 kg | 8x12 1x6
    bar 11 | 230 cm | OTTO | 2026-10-14 to 2026-10-25 | arch | 240.0 kg | motor

    not hung: OTTO | 2026-10-14 to 2026-10-25 | lantern | too_close

    heaviest day: 2026-10-14, 1343.7 kg

- The three parts and the heading have one empty line between them. There is one line for each load, in the order of `hung`
  and `not_hung`. A part without a load is left out, with its empty line.
- Weights are in kilograms with one decimal, rounded up: 48 301 g is `48.4 kg`.
- Blocks are the number, an `x` and the kilograms, the heavy ones first. A kind that isn't needed is left out. If no block is
  needed at all, it says `no blocks`.
- ` | moves` is only there for a load that moves.

With `--json` the command prints the dict of the program as JSON instead. How the JSON is laid out doesn't matter.

The exit code is 0 when everything hangs, and 3 when something doesn't. The plan is printed in both cases. For a season
that isn't there, the command does what `show` does for a show that isn't there.
