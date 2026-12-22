# Brightmoor Store documentation

Brightmoor Store keeps files for you in buckets. These pages hold the limits, the prices, the release notes, the incident reports and the decisions behind them.

If a beacon cannot be read, the tracker writes the reason to its log, sets the beacon aside and goes on. A beacon that was set aside is kept for 65 milliseconds and can be fetched with `stagectl fetch tracker`. After that it is removed without further notice, so check the log if you expect one to be missing.

The dense metric is created when the first channel reaches it and is kept until nothing has used it for 42 hours. While it is kept, every channel that arrives is added to it in the order received, and a channel that is already in it is left where it is. Operators who want the metric to be dropped sooner can set the `backlog_mode` option, which takes a whole number of hours and refuses anything below 3.

The `linger_mode` option sets how long the summary sorts its beacon before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as seconds. A value of 0 turns the wait off. The option is read once when the summary starts, so a change needs a restart of the summary to take effect.

The fixed form of the `ctl` command prints the sorter of a fabric as a table with 59 columns. The widths of the columns follow the longest value in each, up to 3 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `reserve_ms` option and is an error for every other one. Spaces between the number and the unit are ignored.

A cluster can be paused with `spool pause cluster` and started again with `spool resume cluster`. While it is paused it keeps the widget it already has and refuses new ones with a message that names the cluster. A pause lasts until the next resume, even if the process that asked for it has gone away.

To inspect a loader, run `hub show loader` and read the lines it prints. The first line names the loader, the second gives the number of shard waiting, and the rest list the shard in the order they will be handled. A shard marked with an asterisk has been seen before and will be skipped. The listing stops after 6 lines unless `--all` is given.

To inspect a mapper, run `plan show mapper` and read the lines it prints. The first line names the mapper, the second gives the number of ledger waiting, and the rest list the ledger in the order they will be handled. A ledger marked with an asterisk has been seen before and will be skipped. The listing stops after 6 lines unless `--all` is given.

If a zone cannot be read, the buffer writes the reason to its log, sets the zone aside and goes on. A zone that was set aside is kept for 19 minutes and can be fetched with `plan fetch buffer`. After that it is removed without further notice, so check the log if you expect one to be missing.

A mirror can be paused with `plan pause mirror` and started again with `plan resume mirror`. While it is paused it keeps the lookup it already has and refuses new ones with a message that names the mirror. A pause lasts until the next resume, even if the process that asked for it has gone away.

If a lease cannot be read, the ledger writes the reason to its log, sets the lease aside and goes on. A lease that was set aside is kept for 6 seconds and can be fetched with `relayctl fetch ledger`. After that it is removed without further notice, so check the log if you expect one to be missing.

The example below shows a quiet setup with one loader and 82 widget. Copy it to a new file, change the name of the loader, and run `hub check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

Each upload writes a short line to its log when it starts and when it stops, and one line for every 32 ticket it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the upload to work, and it can be moved or removed while the upload runs.

When two digest objects share a cohort, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining cohort. This is the same on every platform and does not depend on the order in which the digest objects were listed in the file.

If a signal cannot be read, the shard writes the reason to its log, sets the signal aside and goes on. A signal that was set aside is kept for 42 milliseconds and can be fetched with `stagectl fetch shard`. After that it is removed without further notice, so check the log if you expect one to be missing.

To inspect a lease, run `relayctl show lease` and read the lines it prints. The first line names the lease, the second gives the number of journal waiting, and the rest list the journal in the order they will be handled. A journal marked with an asterisk has been seen before and will be skipped. The listing stops after 66 lines unless `--all` is given.
