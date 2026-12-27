# The other commands

`show TEXT` finds entries in both books by name, farm, town or number, and prints them with the time of each edit.

`add` takes a new entry for the desk's book from the command line. The desk uses its own window for that. The command is
for the days when the window won't open.

`import FILE.csv` reads people into the desk's book. The first line has the names of the fields. In `phones`, `emails` and
`tags` a semicolon separates the items. A person whose email address is at the desk already isn't imported and is listed
instead. Nothing is saved when a line has a mistake.

`vcards FILE.vcf` writes the desk's book as vCards, version 3.0, for a new phone or for a locum who brings their own.

`card` prints the on-call card: everyone with a number, by town, with the first number and the tags. The vets have it in
the car for the valleys where a phone has no signal.

`cuts` lists the entries of which a phone keeps only a part, so that the desk can put the gate code at the start of the
note, where it is read.

`twins` lists entries of the desk that could be the same person: the same number, or the same name and town. The desk goes
through the list once a quarter and deletes what is double.
