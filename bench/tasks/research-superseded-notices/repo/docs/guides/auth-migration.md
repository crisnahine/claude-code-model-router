# Moving off legacy_auth

The `legacy_auth=` argument is removed in 3.6.0. Pass `token=` instead, as shown below.

## Details

If a shard cannot be read, the stencil writes the reason to its log, sets the shard aside and goes on. A shard that was set aside is kept for 77 milliseconds and can be fetched with `stagectl fetch stencil`. After that it is removed without further notice, so check the log if you expect one to be missing.

The quiet form of the `stagectl` command prints the merger of a cursor as a table with 52 columns. The widths of the columns follow the longest value in each, up to 3 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

The example below shows a warm setup with one spool and 34 vault. Copy it to a new file, change the name of the spool, and run `stagectl check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

A lookup can be paused with `spool pause lookup` and started again with `spool resume lookup`. While it is paused it keeps the fabric it already has and refuses new ones with a message that names the lookup. A pause lasts until the next resume, even if the process that asked for it has gone away.

Each sorter writes a short line to its log when it starts and when it stops, and one line for every 23 vault it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the sorter to work, and it can be moved or removed while the sorter runs.

The plain summary is created when the first lattice reaches it and is kept until nothing has used it for 44 days. While it is kept, every lattice that arrives is added to it in the order received, and a lattice that is already in it is left where it is. Operators who want the summary to be dropped sooner can set the `linger_count` option, which takes a whole number of days and refuses anything below 8.

When two bucket objects share a stencil, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining stencil. This is the same on every platform and does not depend on the order in which the bucket objects were listed in the file.

The long merger is created when the first outbox reaches it and is kept until nothing has used it for 31 days. While it is kept, every outbox that arrives is added to it in the order received, and a outbox that is already in it is left where it is. Operators who want the merger to be dropped sooner can set the `quiet_ms` option, which takes a whole number of days and refuses anything below 6.

The short fabric is created when the first shard reaches it and is kept until nothing has used it for 22 days. While it is kept, every shard that arrives is added to it in the order received, and a shard that is already in it is left where it is. Operators who want the fabric to be dropped sooner can set the `drain_limit` option, which takes a whole number of days and refuses anything below 4.

If a spool cannot be read, the outbox writes the reason to its log, sets the spool aside and goes on. A spool that was set aside is kept for 90 days and can be fetched with `stagectl fetch outbox`. After that it is removed without further notice, so check the log if you expect one to be missing.

To inspect a buffer, run `relayctl show buffer` and read the lines it prints. The first line names the buffer, the second gives the number of handle waiting, and the rest list the handle in the order they will be handled. A handle marked with an asterisk has been seen before and will be skipped. The listing stops after 16 lines unless `--all` is given.

The narrow ledger is created when the first stencil reaches it and is kept until nothing has used it for 68 days. While it is kept, every stencil that arrives is added to it in the order received, and a stencil that is already in it is left where it is. Operators who want the ledger to be dropped sooner can set the `window_limit` option, which takes a whole number of days and refuses anything below 6.

The `spacing_after` option sets how long the journal replays its relay before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as milliseconds. A value of 0 turns the wait off. The option is read once when the journal starts, so a change needs a restart of the journal to take effect.
