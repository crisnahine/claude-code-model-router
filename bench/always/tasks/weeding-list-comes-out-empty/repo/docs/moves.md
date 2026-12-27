# Moves between branches

A book that nobody asks for in Oxley Green may have a queue at Station Road. Every other month the van takes copies to
where they are read. `python3 -m stacks moves BRANCH` lists the copies that the branch could give away.

A copy is on the list if all of this is true on the day of the list:

1. It is on the shelf at the branch.
2. Nobody has borrowed it in the last twelve months.
3. Another branch has lent the same title at least twice in the last twelve months. The branch that lent it most is the
   one it should go to; where two lent it equally often, the first by its code.
4. Nobody waits for it, in the same sense as in [weeding](weeding.md). What somebody waits for goes to that reader and
   not into the van.

Titles that we always keep may move like others. The list is by the branch that a copy should go to, then by call number
and barcode.

A move is entered with `python3 -m stacks move BARCODE BRANCH` when the van has arrived.
