# The files

Lengths are whole centimetres and dates are written `2027-02-03`. Weights are kilograms with up to three decimals
(`86.5`) where a column or field ends in `_kg`, and whole grams where it ends in `_g`. The files are right: a name that
one of them uses is in the file that it belongs to, and nothing is there twice.

## house/bars.csv

| Column | What it is |
| :-- | :-- |
| `bar` | The number of the bar. Numbers don't always go up from the front to the back: bars were added later. |
| `position_cm` | How far behind the curtain line it hangs. No two bars have the same position. |
| `drive` | `counterweight`, or `motor` for one that is pulled by a motor and has no cradle. |
| `limit_kg` | What may hang on it. |
| `cradle` | How many blocks its cradle has room for. Empty for a motor. |
| `use` | `free` for the shows, or `house` for what hangs there all year: borders, the screen, the bar with our own lamps. |
| `house_load_kg`, `house_depth_cm` | For a `house` bar, the weight and the depth of what hangs on it. Empty for the others. |

## house/out-of-service.csv

`bar`, `from`, `to`, `why`. The bar is out from the day `from` to the day `to`, both included. With an empty `to` nobody
knows yet when it comes back.

## house/stock.csv

`item`, `weight_g`, and `needs`: what each piece of the item can't be hung without, as names of other items with a `+`
between them. It takes one of each. What it needs doesn't need anything itself.

## house/fabrics.csv

`fabric` and `weight_g`, the weight of a square metre.

## house/grid.json

`limit_kg`: what may hang from the grid on one day, on all bars together, those of the house included.

## shows/&lt;code&gt;.json

`code`, `title` and `pieces`, a list. A piece has

| Field | What it is |
| :-- | :-- |
| `id` | Its name in this show. |
| `kind` | `cloth`, `built` or `lamps`. |
| `at_cm` | Where the designer wants it, in centimetres behind the curtain line. |
| `give_cm` | How far from there it may hang, to the front or to the back. 0 means exactly there. |
| `on` | The `id` of the piece on whose bar it hangs, for a piece that has no bar of its own. It then has no `at_cm` and no `give_cm`. That other piece has a bar of its own. |
| `depth_cm` | How deep it is, from the front to the back. It hangs with its middle right under the bar. |
| `moves` | `true` when it goes up or down during the show. If it isn't there, the piece stays where it is. |
| `width_cm`, `height_cm`, `fabric` | For a `cloth`. |
| `fullness` | For a `cloth` in folds: how many per cent of the width it has in extra fabric. If it isn't there, the cloth is flat. |
| `hem` | For a `cloth`: the item of the stock that runs through its lower edge. If it isn't there, the hem is empty. The `weight_g` of that item is for one metre, and it needs nothing else. |
| `weight_kg` | For a `built` piece. |
| `lamps` | For `lamps`: how many of which item of the stock. |

## seasons/&lt;name&gt;.json

`title` and `stays`, a list of `show`, `from` and `to`. All that a show hangs up is there from the day `from` to the day
`to`, both included. A show can come back in the same season: that is another stay, and it hangs up everything again.
The stays of one show never share a day.
