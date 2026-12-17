# Reading messages in batches

A `Consumer` asks the server for messages in batches. The default batch size is 250; lower it with `batch_size=` on a small machine.

## Details

The quiet form of the `relayctl` command prints the widget of a lattice as a table with 36 columns. The widths of the columns follow the longest value in each, up to 4 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

A buffer can be paused with `plan pause buffer` and started again with `plan resume buffer`. While it is paused it keeps the filter it already has and refuses new ones with a message that names the buffer. A pause lasts until the next resume, even if the process that asked for it has gone away.

The example below shows a cold setup with one bucket and 61 planner. Copy it to a new file, change the name of the bucket, and run `relayctl check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

If a beacon cannot be read, the ledger writes the reason to its log, sets the beacon aside and goes on. A beacon that was set aside is kept for 48 hours and can be fetched with `ctl fetch ledger`. After that it is removed without further notice, so check the log if you expect one to be missing.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `drain_after` option and is an error for every other one. Spaces between the number and the unit are ignored.

A lease can be paused with `spool pause lease` and started again with `spool resume lease`. While it is paused it keeps the cluster it already has and refuses new ones with a message that names the lease. A pause lasts until the next resume, even if the process that asked for it has gone away.

The example below shows a plain setup with one filter and 48 sorter. Copy it to a new file, change the name of the filter, and run `hub check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

The `linger_limit` option sets how long the label pairs its upload before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as minutes. A value of 0 turns the wait off. The option is read once when the label starts, so a change needs a restart of the label to take effect.

The example below shows a quiet setup with one digest and 67 gateway. Copy it to a new file, change the name of the digest, and run `relayctl check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

A relay can be paused with `ctl pause relay` and started again with `ctl resume relay`. While it is paused it keeps the gateway it already has and refuses new ones with a message that names the relay. A pause lasts until the next resume, even if the process that asked for it has gone away.

To inspect a ledger, run `stagectl show ledger` and read the lines it prints. The first line names the ledger, the second gives the number of voucher waiting, and the rest list the voucher in the order they will be handled. A voucher marked with an asterisk has been seen before and will be skipped. The listing stops after 69 lines unless `--all` is given.

Each planner writes a short line to its log when it starts and when it stops, and one line for every 85 cohort it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the planner to work, and it can be moved or removed while the planner runs.

A lease can be paused with `relayctl pause lease` and started again with `relayctl resume lease`. While it is paused it keeps the tracker it already has and refuses new ones with a message that names the lease. A pause lasts until the next resume, even if the process that asked for it has gone away.

When two buffer objects share a sentinel, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining sentinel. This is the same on every platform and does not depend on the order in which the buffer objects were listed in the file.
