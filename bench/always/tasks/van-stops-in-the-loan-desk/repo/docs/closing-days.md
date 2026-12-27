# Closing days

Each branch is open on certain days of the week. `close DAY REASON` closes all branches on one day, for a public holiday, and
`close DAY REASON --branch CODE` closes one, say for a burst pipe.

A closing day may be entered late, when copies are due on it already:

1. A loan that isn't back and is due on that day at a branch that is now closed is due on the next day on which the branch is
   open. Other loans stay as they are.
2. For holds that are ready at such a branch, the day until which they are kept is worked out again, since there is now one
   open day less.
