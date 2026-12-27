# What the printer's gets

`python3 -m skibus day STOP --date 2027-01-15 --json` has all departures of one day of service from one stop, cancelled
ones too. The printer's script makes a poster from it. That script knows the fields `time`, `line`, `to` and
`cancelled`, and stops at any other.

Without `--json` the same comes as text, a paragraph for each line and destination, to look it over before it goes out.
