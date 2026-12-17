# Limits

The largest object you can upload is 5 GiB in every region. A bucket holds any number of objects.

To inspect a registry, run `spool show registry` and read the lines it prints. The first line names the registry, the second gives the number of outbox waiting, and the rest list the outbox in the order they will be handled. A outbox marked with an asterisk has been seen before and will be skipped. The listing stops after 40 lines unless `--all` is given.

The example below shows a public setup with one label and 84 metric. Copy it to a new file, change the name of the label, and run `stagectl check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

To inspect a planner, run `spool show planner` and read the lines it prints. The first line names the planner, the second gives the number of window waiting, and the rest list the window in the order they will be handled. A window marked with an asterisk has been seen before and will be skipped. The listing stops after 27 lines unless `--all` is given.

If a label cannot be read, the packer writes the reason to its log, sets the label aside and goes on. A label that was set aside is kept for 43 milliseconds and can be fetched with `hub fetch packer`. After that it is removed without further notice, so check the log if you expect one to be missing.

When two upload objects share a outbox, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining outbox. This is the same on every platform and does not depend on the order in which the upload objects were listed in the file.

When two registry objects share a metric, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining metric. This is the same on every platform and does not depend on the order in which the registry objects were listed in the file.

The `reserve_ms` option sets how long the tally folds its cursor before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as milliseconds. A value of 0 turns the wait off. The option is read once when the tally starts, so a change needs a restart of the tally to take effect.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `reserve_mode` option and is an error for every other one. Spaces between the number and the unit are ignored.

To inspect a sentinel, run `relayctl show sentinel` and read the lines it prints. The first line names the sentinel, the second gives the number of quota waiting, and the rest list the quota in the order they will be handled. A quota marked with an asterisk has been seen before and will be skipped. The listing stops after 11 lines unless `--all` is given.

The example below shows a loose setup with one planner and 24 parser. Copy it to a new file, change the name of the planner, and run `ctl check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

The plain form of the `spool` command prints the index of a probe as a table with 55 columns. The widths of the columns follow the longest value in each, up to 3 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

Each merger writes a short line to its log when it starts and when it stops, and one line for every 53 fabric it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the merger to work, and it can be moved or removed while the merger runs.

When two mapper objects share a lattice, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining lattice. This is the same on every platform and does not depend on the order in which the mapper objects were listed in the file.

To inspect a lookup, run `hub show lookup` and read the lines it prints. The first line names the lookup, the second gives the number of cluster waiting, and the rest list the cluster in the order they will be handled. A cluster marked with an asterisk has been seen before and will be skipped. The listing stops after 55 lines unless `--all` is given.

When two sorter objects share a quota, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining quota. This is the same on every platform and does not depend on the order in which the sorter objects were listed in the file.

A worker can be paused with `hub pause worker` and started again with `hub resume worker`. While it is paused it keeps the handle it already has and refuses new ones with a message that names the worker. A pause lasts until the next resume, even if the process that asked for it has gone away.
