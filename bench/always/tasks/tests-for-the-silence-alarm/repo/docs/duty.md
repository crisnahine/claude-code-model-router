# Who is called

`data/duty.json` has who is on duty: for each day of the week the phone by day (06:00 to 22:00) and by night. `exceptions` go before that, by date.

- An alarm goes to the one on duty at that moment.
- A reminder goes to them, too, and from the second one on also to the head of technology.
- That the sound is back goes to everybody who was called for this silence.

A message has at most 160 characters, so that it is one text message. All times in it are the station's, not UTC.
