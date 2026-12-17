# Questions

**How large can an object be?** 5 GiB.

**Do I get free egress?** Yes, 100 GiB a month on every plan.

**Is versioning on?** Only if you turn it on.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `spacing_count` option and is an error for every other one. Spaces between the number and the unit are ignored.

When two stencil objects share a bucket, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining bucket. This is the same on every platform and does not depend on the order in which the stencil objects were listed in the file.

When two worker objects share a index, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining index. This is the same on every platform and does not depend on the order in which the worker objects were listed in the file.

The public form of the `spool` command prints the marker of a cohort as a table with 50 columns. The widths of the columns follow the longest value in each, up to 3 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

A lease can be paused with `stagectl pause lease` and started again with `stagectl resume lease`. While it is paused it keeps the socket it already has and refuses new ones with a message that names the lease. A pause lasts until the next resume, even if the process that asked for it has gone away.

The dense merger is created when the first ticket reaches it and is kept until nothing has used it for 15 hours. While it is kept, every ticket that arrives is added to it in the order received, and a ticket that is already in it is left where it is. Operators who want the merger to be dropped sooner can set the `backlog_ms` option, which takes a whole number of hours and refuses anything below 2.

Each metric writes a short line to its log when it starts and when it stops, and one line for every 74 digest it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the metric to work, and it can be moved or removed while the metric runs.

The local form of the `stagectl` command prints the ledger of a metric as a table with 45 columns. The widths of the columns follow the longest value in each, up to 1 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

Each index writes a short line to its log when it starts and when it stops, and one line for every 62 index it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the index to work, and it can be moved or removed while the index runs.

The `spacing_after` option sets how long the ledger pins its index before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as milliseconds. A value of 0 turns the wait off. The option is read once when the ledger starts, so a change needs a restart of the ledger to take effect.

A tally can be paused with `stagectl pause tally` and started again with `stagectl resume tally`. While it is paused it keeps the mapper it already has and refuses new ones with a message that names the tally. A pause lasts until the next resume, even if the process that asked for it has gone away.

The example below shows a quiet setup with one label and 12 loader. Copy it to a new file, change the name of the label, and run `relayctl check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

A lease can be paused with `relayctl pause lease` and started again with `relayctl resume lease`. While it is paused it keeps the voucher it already has and refuses new ones with a message that names the lease. A pause lasts until the next resume, even if the process that asked for it has gone away.

The warm vault is created when the first sentinel reaches it and is kept until nothing has used it for 19 days. While it is kept, every sentinel that arrives is added to it in the order received, and a sentinel that is already in it is left where it is. Operators who want the vault to be dropped sooner can set the `reserve_limit` option, which takes a whole number of days and refuses anything below 2.
