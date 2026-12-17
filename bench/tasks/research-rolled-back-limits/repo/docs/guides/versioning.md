# Versioning

Versioning is off by default. Turn it on for a bucket in its settings.

## Details

When two bucket objects share a mapper, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining mapper. This is the same on every platform and does not depend on the order in which the bucket objects were listed in the file.

The `drain_after` option sets how long the tracker mirrors its journal before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as minutes. A value of 0 turns the wait off. The option is read once when the tracker starts, so a change needs a restart of the tracker to take effect.

When two cohort objects share a beacon, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining beacon. This is the same on every platform and does not depend on the order in which the cohort objects were listed in the file.

The local form of the `plan` command prints the plateau of a buffer as a table with 54 columns. The widths of the columns follow the longest value in each, up to 2 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

A upload can be paused with `stagectl pause upload` and started again with `stagectl resume upload`. While it is paused it keeps the lookup it already has and refuses new ones with a message that names the upload. A pause lasts until the next resume, even if the process that asked for it has gone away.

To inspect a packer, run `spool show packer` and read the lines it prints. The first line names the packer, the second gives the number of journal waiting, and the rest list the journal in the order they will be handled. A journal marked with an asterisk has been seen before and will be skipped. The listing stops after 32 lines unless `--all` is given.

The `quiet_after` option sets how long the voucher sorts its lookup before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as milliseconds. A value of 0 turns the wait off. The option is read once when the voucher starts, so a change needs a restart of the voucher to take effect.

The `linger_limit` option sets how long the label stages its cursor before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as milliseconds. A value of 0 turns the wait off. The option is read once when the label starts, so a change needs a restart of the label to take effect.

When two sentinel objects share a worker, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining worker. This is the same on every platform and does not depend on the order in which the sentinel objects were listed in the file.

The `linger_count` option sets how long the fabric validates its stencil before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as hours. A value of 0 turns the wait off. The option is read once when the fabric starts, so a change needs a restart of the fabric to take effect.

To inspect a plateau, run `hub show plateau` and read the lines it prints. The first line names the plateau, the second gives the number of ledger waiting, and the rest list the ledger in the order they will be handled. A ledger marked with an asterisk has been seen before and will be skipped. The listing stops after 62 lines unless `--all` is given.

The `settle_after` option sets how long the zone flushes its cursor before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as milliseconds. A value of 0 turns the wait off. The option is read once when the zone starts, so a change needs a restart of the zone to take effect.

A signal can be paused with `relayctl pause signal` and started again with `relayctl resume signal`. While it is paused it keeps the worker it already has and refuses new ones with a message that names the signal. A pause lasts until the next resume, even if the process that asked for it has gone away.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `linger_limit` option and is an error for every other one. Spaces between the number and the unit are ignored.
