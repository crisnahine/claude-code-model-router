# What went wrong in December

- **3 December.** The permit office measured 655 seconds. When we looked into the book that evening, `day 2026-12-03` came to 580
  seconds. Osprey swears that it had asked before each transmission and always got a number, and its log says so. One of its
  numbers was in the book with the name of tern.
- **9 December.** Petrel lost its satellite for two passes, since two transmissions had come with the number 412.
- **14 December.** For ten minutes every command ended with `Unexpected end of JSON input`. We had stopped a program of tern's that
  hung. Somebody removed the last file in `entries/` and it went on.
- **17 December.** Tern's program stood still from 14:02 to 14:50, because its window had been stopped with Ctrl+Z. After it had been
  woken up, 38 bookings were gone.
- **20 December.** `day` came to 210 seconds at 11:00:02, and to 480 at 11:00:03. Nobody had booked anything. The timer for `tidy`
  runs at 11:00.

None of it can be made to happen with a single program, and the tests pass.
