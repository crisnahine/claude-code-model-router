# Sweeping

A chunk stays for as long as a recording holds it, in its current version or in the one before.

A chunk that nobody holds any more is deleted by the first `sweep` that runs 14 days or more after the day on which the last
recording let go of it. If a recording takes it up again before that, it stays, and the 14 days begin anew when it is let go the
next time. What was let go on 1 December is still there on the 14th and goes on the 15th.

The 14 days are for the cutting room: what was withdrawn by mistake can be taken in again from the tape, and the backup of the
night doesn't have to fetch all of it.

`sweep` goes by the ledger alone. It doesn't read the recordings, so it's over in seconds on every vault that we have.
