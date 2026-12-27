# Feed files

Text in UTF-8, fields separated by semicolons, one header line:

```
meter;read_on;value;unit;note;crew
N-104417;2026-06-15;1204.318;m3;;N2
N-118204;2026-06-15;88131;l;;N2
N-101950;2026-06-15;;;NA;N2
```

| Field | |
| :-- | :-- |
| `meter` | The number on the meter: the letter of the area and six digits. |
| `read_on` | The day of the reading. |
| `value` | What the counter shows. Some handhelds write a decimal comma. |
| `unit` | `m3` or `l`. |
| `note` | Empty, or one of the codes below. |
| `crew` | Who read it. |

| Note | |
| :-- | :-- |
| `NA` | No access. The line has no value, and the import passes over it. |
| `EX` | The meter was exchanged on that day. The value is from the new counter, which started at zero. |
| `LK` | The crew saw a leak. The reading counts as any other. |
| `DG` | There is a dog. |

A crew that mistypes a value sends the meter again in the same file. The later line then replaces the earlier one.

The import turns a line down if it can't be read or can't be right by itself, and goes on with the next: an unknown
meter, one that was removed, a value that is no number or that the counter has no digits for, another unit. The log has
the line number, where the header is line 1.
