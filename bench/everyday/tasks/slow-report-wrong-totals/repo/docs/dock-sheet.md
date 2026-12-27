# The dock sheet

`python3 -m coldbook dock HAR 2026-11-03` lists the moves of a site on a day, door by door, in the order in which the
terminals wrote them. The shift lead prints it at the end of the late shift and checks it against the delivery notes.

Doors 1 to 6 at Harwick are for lorries and 7 is the hatch to the blast freezer. Saltmere has doors 1 to 4 and Tolcross
1 to 3. A move of the kind `turn` never goes through a door: the terminal writes the nearest one.

A sheet that doesn't agree with the notes is corrected the same evening, with `coldbook correct moves <id> pallets <n>`.
A move for the wrong customer is removed and entered again on the terminal.
