# What an archive does

An archive is any object with a coroutine `save(candidate, sheet)`. `candidate` is a string, and `sheet` is a dict that has
the text of each item, `{"1a": "although", "2": "Dear Ms ..."}`.

- When `save` returns, the archive has this sheet, in place of the one it had for this candidate before.
- When it raises `ArchiveBusy`, it has taken nothing. It still has the sheet from before, and it may be asked again.
- It raises nothing else.
- It can take any time, from a few milliseconds to half a minute, and different sheets take different times. It may read
  the `sheet` at any moment until it returns, and an archive can keep it for longer than that.
- It can work on several sheets at once, but the file servers get slow when there are too many. How many we allow is a
  setting of the saver, `slots`.
- Two saves for one candidate at the same time are trouble: whichever ends last stays, and that can be the older one.
- A save that is cancelled halfway leaves nobody knowing what the archive has. We never cancel one.
