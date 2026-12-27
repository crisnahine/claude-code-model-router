# The screen on the quay

`quaydesk/board.py` makes the lines of the screen from `hoists.status()`, twice a second.

    north  SG-41
    mole   free
    south  inspection

    Next: SG-9, SG-120 and 3 more

Each hoist has a line with the vessel that it lifts, or `free`, `inspection` or `out of order`. Under them stand the first two of
those who wait, and how many more there are. If nobody waits, the last line says `Nobody waits`.
