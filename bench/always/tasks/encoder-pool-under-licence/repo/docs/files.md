# The files of a recording

The listen-again page needs a recording in three formats: `mp3`, `opus` and `aac`. `makeFiles(id, options)` in `files.js` makes them from
the studio's sound, and `runNight(day, options)` in `night.js` does so for all recordings of a day.

The sound is encoded in parts of 256 KB. A recording has all its three files or none: they are written once all of them are done.

`runNight` begins with all recordings at once, and the pool decides how fast it goes. A recording that can't be made doesn't hold up the
others. Its id and the reason are in what `runNight` gives in the end, and the next night tries it again.
