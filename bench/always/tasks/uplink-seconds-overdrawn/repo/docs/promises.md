# What the missions rely on

1. **The sum of a day is never more than 600 seconds.** The permit office measures it.
2. **The numbers of the bookings are 1, 2, 3 and so on.** Each transmission carries its number, and a satellite stops listening
   when it hears one twice or when one is missing.
3. **What was answered is so.** When `ask` has printed a number, the seconds are booked, and every command that begins after
   that knows it.

These hold whatever the programs do:

- Any number of them may run any commands on the same book at the same time, `tidy` too, which a timer starts every hour. What
  comes out is what would have come out if the commands had run one after the other.
- A program may be ended at any point with `kill -9`. The command that it was in is then done as a whole or not at all. The
  others go on without anybody clearing up, and they aren't held up by it for more than a few seconds.
- A program may stand still at any point, even for an hour, since the computer is put to sleep now and then, or a mission is
  stopped with Ctrl+Z. After that it goes on where it was. The others may have to wait for it as long as that lasts, but what
  they do and what it does then must still come out right.

All programs run on one computer, and the book is on its own disk. When a program doesn't know whether its `ask` was still done, it
asks again with the same `--ref`.
