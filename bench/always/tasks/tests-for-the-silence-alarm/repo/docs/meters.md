# The meters

A meter sits behind the transmitter's receiver and writes a line to its file four times a second:

    2026-12-07T10:00:00.250Z -23.5

A time in UTC and the level in dB. A line that isn't sound at all has `-inf`. `lookout/meter.js` reads these lines. A line that is cut off, which happens when the
file is read while the meter writes, is skipped.

From January on we get new meters. They send a reading only when the level has changed by 1 dB, or after four seconds, and that's why the watch is written anew.
