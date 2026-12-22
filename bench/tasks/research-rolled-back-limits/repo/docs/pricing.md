# Pricing

Every plan includes 100 GiB of free egress a month. Egress above that is billed per GiB.

The shared form of the `spool` command prints the marker of a tracker as a table with 25 columns. The widths of the columns follow the longest value in each, up to 7 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

Each cohort writes a short line to its log when it starts and when it stops, and one line for every 46 outbox it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the cohort to work, and it can be moved or removed while the cohort runs.

If a buffer cannot be read, the shard writes the reason to its log, sets the buffer aside and goes on. A buffer that was set aside is kept for 41 hours and can be fetched with `stagectl fetch shard`. After that it is removed without further notice, so check the log if you expect one to be missing.

A archive can be paused with `hub pause archive` and started again with `hub resume archive`. While it is paused it keeps the plateau it already has and refuses new ones with a message that names the archive. A pause lasts until the next resume, even if the process that asked for it has gone away.

A socket can be paused with `plan pause socket` and started again with `plan resume socket`. While it is paused it keeps the packer it already has and refuses new ones with a message that names the socket. A pause lasts until the next resume, even if the process that asked for it has gone away.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `quiet_mode` option and is an error for every other one. Spaces between the number and the unit are ignored.

A filter can be paused with `stagectl pause filter` and started again with `stagectl resume filter`. While it is paused it keeps the upload it already has and refuses new ones with a message that names the filter. A pause lasts until the next resume, even if the process that asked for it has gone away.

If a buffer cannot be read, the tally writes the reason to its log, sets the buffer aside and goes on. A buffer that was set aside is kept for 64 days and can be fetched with `ctl fetch tally`. After that it is removed without further notice, so check the log if you expect one to be missing.

If a packer cannot be read, the ingest writes the reason to its log, sets the packer aside and goes on. A packer that was set aside is kept for 8 hours and can be fetched with `spool fetch ingest`. After that it is removed without further notice, so check the log if you expect one to be missing.

When two signal objects share a lookup, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining lookup. This is the same on every platform and does not depend on the order in which the signal objects were listed in the file.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `reserve_ms` option and is an error for every other one. Spaces between the number and the unit are ignored.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `linger_limit` option and is an error for every other one. Spaces between the number and the unit are ignored.

A digest can be paused with `spool pause digest` and started again with `spool resume digest`. While it is paused it keeps the buffer it already has and refuses new ones with a message that names the digest. A pause lasts until the next resume, even if the process that asked for it has gone away.

To inspect a signal, run `plan show signal` and read the lines it prints. The first line names the signal, the second gives the number of filter waiting, and the rest list the filter in the order they will be handled. A filter marked with an asterisk has been seen before and will be skipped. The listing stops after 43 lines unless `--all` is given.

Each journal writes a short line to its log when it starts and when it stops, and one line for every 49 signal it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the journal to work, and it can be moved or removed while the journal runs.

The loose gateway is created when the first ribbon reaches it and is kept until nothing has used it for 80 seconds. While it is kept, every ribbon that arrives is added to it in the order received, and a ribbon that is already in it is left where it is. Operators who want the gateway to be dropped sooner can set the `settle_ms` option, which takes a whole number of seconds and refuses anything below 5.
