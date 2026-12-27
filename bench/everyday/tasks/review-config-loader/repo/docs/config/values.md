# Values

In the files every value is text. Code asks for the kind it needs, and gets a `BadValue` when the text isn't of that kind.
The error names the key and says where it was set.

| Call | Takes | Gives |
| :-- | :-- | :-- |
| `get` | Any text | The text |
| `get_int` | Digits, with a sign or not, and with single `_` between digits: `8`, `-3`, `20_000` | `int` |
| `get_decimal` | Digits, with a sign or not, and with a decimal point and digits or not: `12.50` | `decimal.Decimal` |
| `get_bool` | `yes`, `true`, `on`, `1` and `no`, `false`, `off`, `0`, in small letters or capitals | `bool` |
| `get_duration` | Seconds, as in `90`, or parts with a unit, as in `1h30m` | Seconds, as a `float` |
| `get_size` | Bytes, as in `512`, or with a unit, as in `64k` | Bytes, as an `int` |
| `get_list` | See below | A list of texts |
| `get_path` | A path | `pathlib.Path` |

## Numbers

A number is decimal, always. Zeros in front mean nothing: the VHF channel `08` is 8, and berth `0110` is 110. The harbour
offices write them in this way, and their files are full of them.

## Durations

The units are `d`, `h`, `m`, `s` and `ms`, in this order, each at most once, with whole numbers and no blanks: `2d`, `1h30m`,
`250ms`. A number by itself is seconds.

## Sizes

The units are `k`, `M` and `G`, in small letters or capitals, for 1024, 1024² and 1024³ bytes.

## Lists

Entries are separated by commas or new lines, and blanks around them don't count. Empty entries are left out, so an empty
value is an empty list. The order stays, and an entry that is there twice stays there twice.

## Paths

A relative path is relative to the folder of the configuration, the one that holds `base.conf`, no matter which file sets it
and where the process was started. An absolute path stays as it is.
