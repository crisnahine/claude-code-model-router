# Commands

    python3 -m swellbook [--store FOLDER] COMMAND

The folder is `store` unless it's given. Times are written `2026-11-28T03:20:00Z`, days `2026-11-28`. A day and an hour hold
the readings from their first second up to, and without, the first second of the next.

| Command | What it does |
| :-- | :-- |
| `take FILE...` | Takes in the files of passes, in the order in which they're given, which is the order in which they were received. |
| `bulletin DAY` | A line for each buoy in the store and each hour of the day: how many readings there are, the mean of the waves, the highest gust and the lowest pressure. An hour without a reading has 0 and dashes. |
| `readings BUOY START END` | The readings of a buoy from START up to, and without, END, in the order of their times. |
| `latest` | For each buoy its newest reading, by the time at which it was made, and how the pressure has changed since the first reading in the hour that began three hours before it, or a dash if that hour has none. |
| `gaps BUOY DAY` | Where more than fifteen minutes lie between a reading of that day and the next one of that day. |
| `tidy` | Puts all segments into one. `take` does it by itself when there are more than eight. |

`take` and `tidy` write into the store. **The others never do.** The forecasters run them on last night's backup, on a disc
that can't be written to.
