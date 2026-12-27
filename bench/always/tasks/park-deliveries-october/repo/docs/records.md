# What is in the records

## `meters/register.csv`

One line for each meter, as of 10 November 2026.

| Column | What it holds |
|---|---|
| `serial` | The number on the meter |
| `park`, `point` | Where it hangs |
| `role` | `main`, `check`, or `sub` for a meter that only counts a part of what goes through the connection |
| `shows` | `primary` or `secondary` values, see section 2 of the delivery statement |
| `unit` | The unit of both registers |
| `digits` | The places of both registers before the point |
| `ct`, `vt` | The current and the voltage transformers that it is connected to today, or was connected to at the end. They are listed for `primary` meters too |
| `in_since`, `out_since` | The days on which it was put in and taken out |

## `readings/<park>.csv`

The control room reads the meters over the network on some nights of the month, each time at four full hours. `read_at` is in UTC.
`reg_1_8_0` and `reg_2_8_0` are the registers as the meter shows them.

## `protocols/<number>.md`

The first table of a protocol says what it is about, and the second has the readings. Times in protocols are by the clock in
the park. The number goes by the day on which the page was begun.

| Kind | When it is written |
|---|---|
| Meter exchange | A meter came out and another one went in |
| New transformers | The current transformers were changed and the meter stayed |
| Commissioning | A new metering point went into operation |
| Reading | Somebody read a meter's own memory, or the display |
| Main meter at fault | The main meter counted wrong for some time |
| Wrong wiring | The two directions were connected the wrong way round |
| Handover | A park became ours |
| Power transformer | The park's own transformer was changed |
| Inspection | Somebody had a look, and everything stayed as it was |
