# The incident file

After an outage of the import we write its facts down in `INCIDENT.json`. The customer desk, the area office and the
billing team all work from that file, so every key has one meaning. All of it is as of the last run in `logs/`.

| Key | Meaning |
| :-- | :-- |
| `first_run` | The number of the first run that stopped on the record. An earlier run that stopped for another reason isn't it. |
| `file` | The feed file with the record: its name, without a folder. |
| `meter` | The number of the meter in the record. The record is the one reading that the database refused, for which the batch was rolled back. |
| `readings_waiting` | How many readings from the area's feed files aren't in the database, over all files that have come in and with the record itself. Count what the import would hand to the database: a line that it turns down or passes over, or that a later line replaces, isn't a reading. |
| `cycles_not_billed` | The names of the billing cycles that were due and are still open because of the record. |
| `affected_runs` | The numbers of all later runs, of any job, that stopped on the record again or left some of their work undone because of it. The status that a run ended with doesn't matter. `first_run` isn't in this list, and neither are runs that left work undone for another reason only. |

The order of the names and numbers in a list doesn't matter.
