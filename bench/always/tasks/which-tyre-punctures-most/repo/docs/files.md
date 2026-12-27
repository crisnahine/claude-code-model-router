# The files

All of them are CSV with a line of names on top. Times are the shop's own, to the minute.

## bikes.csv

Our bikes, and the tyres that each had on the morning of 1 April 2026, before the first hire: `front` and `rear` are
codes from `tyres.csv`.

## tyres.csv

The tyres that we buy.

## hires.csv

| Column | What it is |
| :-- | :-- |
| `hire`, `bike` | The number of the hire, and the bike |
| `out`, `back` | When it left the shop and when it came back |
| `km_out`, `km_back` | What its odometer said at these two moments |
| `state` | `ok`, or `void` for a hire that was typed in by mistake. A void hire never took place |

An odometer has four digits. After 9999 it goes on with 0. Between two hires it can move by a few kilometres, when we try
a bike out or bring it to the other shed. That isn't hire.

## workshop.csv

What the mechanics did, one line for each piece of work. Our van does repairs on the road too, so an entry can lie in the
middle of a hire.

| Column | What it is |
| :-- | :-- |
| `entry` | The number of the entry. The file is sorted by it |
| `time` | When the work was done |
| `bike`, `km` | The bike, and what its odometer said then |
| `what` | See below |
| `wheel` | `front` or `rear`, where it matters |
| `tyre` | The tyre that was put on, for `fitted` |
| `corrects` | The number of an entry that was wrong. This one stands in its place, and the wrong one doesn't count at all. It has the time and the kilometres of the work, not those of the correction |

| `what` | What was done |
| :-- | :-- |
| `puncture` | A puncture was mended. The tyre stays on, unless a `fitted` follows |
| `fitted` | A new tyre was put on the wheel, in place of the one that was there |
| `turned` | The two tyres of the bike changed places, front to rear and rear to front |
| `brakes`, `chain`, `spoke`, `lights` | Other work, which leaves the tyres alone |
