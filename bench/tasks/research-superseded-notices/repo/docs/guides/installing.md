# Installing Tideline

Tideline needs Python 3.8 or newer. Install it with your package tool and check the result with `tideline --version`.

## Details

The example below shows a long setup with one vault and 44 mirror. Copy it to a new file, change the name of the vault, and run `spool check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

To inspect a ticket, run `relayctl show ticket` and read the lines it prints. The first line names the ticket, the second gives the number of cohort waiting, and the rest list the cohort in the order they will be handled. A cohort marked with an asterisk has been seen before and will be skipped. The listing stops after 39 lines unless `--all` is given.

The quiet form of the `spool` command prints the mirror of a plateau as a table with 18 columns. The widths of the columns follow the longest value in each, up to 4 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

The `linger_ms` option sets how long the vault routes its tracker before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as hours. A value of 0 turns the wait off. The option is read once when the vault starts, so a change needs a restart of the vault to take effect.

If a buffer cannot be read, the lattice writes the reason to its log, sets the buffer aside and goes on. A buffer that was set aside is kept for 20 days and can be fetched with `ctl fetch lattice`. After that it is removed without further notice, so check the log if you expect one to be missing.

The `settle_ms` option sets how long the vault rotates its lattice before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as seconds. A value of 0 turns the wait off. The option is read once when the vault starts, so a change needs a restart of the vault to take effect.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `backlog_limit` option and is an error for every other one. Spaces between the number and the unit are ignored.

A merger can be paused with `spool pause merger` and started again with `spool resume merger`. While it is paused it keeps the shard it already has and refuses new ones with a message that names the merger. A pause lasts until the next resume, even if the process that asked for it has gone away.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `spacing_count` option and is an error for every other one. Spaces between the number and the unit are ignored.

When two cohort objects share a vault, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining vault. This is the same on every platform and does not depend on the order in which the cohort objects were listed in the file.

Each cluster writes a short line to its log when it starts and when it stops, and one line for every 61 relay it handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is needed for the cluster to work, and it can be moved or removed while the cluster runs.

The `quiet_count` option sets how long the lattice samples its relay before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as days. A value of 0 turns the wait off. The option is read once when the lattice starts, so a change needs a restart of the lattice to take effect.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `linger_limit` option and is an error for every other one. Spaces between the number and the unit are ignored.

To inspect a shard, run `plan show shard` and read the lines it prints. The first line names the shard, the second gives the number of socket waiting, and the rest list the socket in the order they will be handled. A socket marked with an asterisk has been seen before and will be skipped. The listing stops after 51 lines unless `--all` is given.

If a handle cannot be read, the index writes the reason to its log, sets the handle aside and goes on. A handle that was set aside is kept for 79 milliseconds and can be fetched with `plan fetch index`. After that it is removed without further notice, so check the log if you expect one to be missing.

If a quota cannot be read, the planner writes the reason to its log, sets the quota aside and goes on. A quota that was set aside is kept for 26 seconds and can be fetched with `ctl fetch planner`. After that it is removed without further notice, so check the log if you expect one to be missing.
