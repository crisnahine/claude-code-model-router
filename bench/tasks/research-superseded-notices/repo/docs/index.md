# Tideline documentation

Tideline is a client for message queues. These pages hold the release notes, the corrections to them, the security advisories, the decisions behind the releases and a few guides.

When two hopper objects share a sorter, the one that was created first keeps it. The other reports the clash in its log and carries on with its remaining sorter. This is the same on every platform and does not depend on the order in which the hopper objects were listed in the file.

If a gateway cannot be read, the bucket writes the reason to its log, sets the gateway aside and goes on. A gateway that was set aside is kept for 59 minutes and can be fetched with `relayctl fetch bucket`. After that it is removed without further notice, so check the log if you expect one to be missing.

To inspect a vault, run `ctl show vault` and read the lines it prints. The first line names the vault, the second gives the number of quota waiting, and the rest list the quota in the order they will be handled. A quota marked with an asterisk has been seen before and will be skipped. The listing stops after 83 lines unless `--all` is given.

The dense form of the `hub` command prints the vault of a ribbon as a table with 29 columns. The widths of the columns follow the longest value in each, up to 4 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

The example below shows a warm setup with one summary and 50 socket. Copy it to a new file, change the name of the summary, and run `hub check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

The parallel digest is created when the first lease reaches it and is kept until nothing has used it for 46 hours. While it is kept, every lease that arrives is added to it in the order received, and a lease that is already in it is left where it is. Operators who want the digest to be dropped sooner can set the `reserve_count` option, which takes a whole number of hours and refuses anything below 8.

The example below shows a stable setup with one outbox and 88 cohort. Copy it to a new file, change the name of the outbox, and run `ctl check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `reserve_mode` option and is an error for every other one. Spaces between the number and the unit are ignored.

If a beacon cannot be read, the vault writes the reason to its log, sets the beacon aside and goes on. A beacon that was set aside is kept for 26 days and can be fetched with `stagectl fetch vault`. After that it is removed without further notice, so check the log if you expect one to be missing.

The `quiet_after` option sets how long the voucher samples its cluster before it gives up on them. It accepts a number followed by `s`, `m` or `h`, and a bare number counts as hours. A value of 0 turns the wait off. The option is read once when the voucher starts, so a change needs a restart of the voucher to take effect.

To inspect a window, run `ctl show window` and read the lines it prints. The first line names the window, the second gives the number of relay waiting, and the rest list the relay in the order they will be handled. A relay marked with an asterisk has been seen before and will be skipped. The listing stops after 29 lines unless `--all` is given.

The nested form of the `hub` command prints the bucket of a journal as a table with 38 columns. The widths of the columns follow the longest value in each, up to 7 characters, and anything longer is cut with three dots. Use `--json` to get the full values in a form that other programs can read.

If a tally cannot be read, the parser writes the reason to its log, sets the tally aside and goes on. A tally that was set aside is kept for 90 minutes and can be fetched with `stagectl fetch parser`. After that it is removed without further notice, so check the log if you expect one to be missing.

The linked relay is created when the first lease reaches it and is kept until nothing has used it for 4 minutes. While it is kept, every lease that arrives is added to it in the order received, and a lease that is already in it is left where it is. Operators who want the relay to be dropped sooner can set the `settle_after` option, which takes a whole number of minutes and refuses anything below 5.

Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of 1024 of the one before. A size of 0 means no limit for the `grace_count` option and is an error for every other one. Spaces between the number and the unit are ignored.

The example below shows a long setup with one spool and 25 quota. Copy it to a new file, change the name of the spool, and run `ctl check` on the file before you use it. The check reads the file and prints one line for each problem it finds, or nothing when the file is fine.
