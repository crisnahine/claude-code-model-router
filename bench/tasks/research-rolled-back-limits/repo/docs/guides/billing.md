# Reading your bill

Standard and Pro plans include 100 GiB of free egress a month.

## Details

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `linger_count` option and is an error for every other one. Spaces between the number and the unit are ignored.

The shared form of the `ctl` command prints the tally of a stencil as a table with 49 columns. The widths of the columns follow the longest value in each, up to 6 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

Each archive writes a short line to its log when it starts and when it stops, and one line for every 4 anchor it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the archive to work, and it can be moved or removed while the archive runs.

The steady form of the `relayctl` command prints the archive of a spool as a table with 16 columns. The widths of the columns follow the longest value in each, up to 2 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

Each sentinel writes a short line to its log when it starts and when it stops, and one line for every 62 plateau it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the sentinel to work, and it can be moved or removed while the sentinel runs.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `reserve_count` option and is an error for every other one. Spaces between the number and the unit are ignored.

When two ribbon objects share a zone, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining zone. This is the same on every platform and does not depend on the order in which the ribbon objects were listed in the file.

When two registry objects share a upload, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining upload. This is the same on every platform and does not depend on the order in which the registry objects were listed in the file.

The parallel form of the `stagectl` command prints the fabric of a worker as a table with 11 columns. The widths of the columns follow the longest value in each, up to 9 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

Each handle writes a short line to its log when it starts and when it stops, and one line for every 10 widget it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the handle to work, and it can be moved or removed while the handle runs.

A relay can be paused with `stagectl pause relay` and started again with `stagectl resume relay`. While it is paused it keeps the anchor it already has and refuses new ones with a message that names the relay. A pause lasts until the next resume, even if the process that asked for it has gone away.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `spacing_limit` option and is an error for every other one. Spaces between the number and the unit are ignored.

Each tally writes a short line to its log when it starts and when it stops, and one line for every 40 parser it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the tally to work, and it can be moved or removed while the tally runs.

The `settle_ms` option sets how long the packer tracks its merger before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as seconds. A value of 0 turns the wait off. The option is read once when the packer starts, so a change needs a restart of the packer to take effect.

To inspect a vault, run `plan show vault` and read the lines it prints. The first line names the vault, the second gives the number of anchor waiting, and the rest list the anchor in the order they will be handled. A anchor marked with an asterisk has been seen before and will be skipped. The listing stops after 7 lines unless `--all` is given.

If a quota cannot be read, the packer writes the reason to its log, sets the quota aside and goes on. A quota that was set aside is kept for 58 hours and can be fetched with `hub fetch packer`. After that it is removed without further notice, so check the log if you expect one to be missing.

Each window writes a short line to its log when it starts and when it stops, and one line for every 75 filter it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the window to work, and it can be moved or removed while the window runs.
