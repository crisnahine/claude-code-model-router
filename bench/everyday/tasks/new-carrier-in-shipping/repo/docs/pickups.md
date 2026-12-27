# Vans

`packroom pickup CARRIER TIME` says which van a parcel catches that is packed at that time.

- The times in `config/carriers.json` are those at which the van is at our dock, by weekday: `mon`, `tue`, `wed`, `thu`,
  `fri`, `sat`, `sun`. A day that isn't there has no van.
- A parcel has to lie at the dock 30 minutes before. The program knows this (`pickups.READY`), so the file has the time of
  the van itself.
- On the days in `data/holidays.csv` the dock is closed and no van comes, whatever the carrier says.
- All times are the wall clock of the dock in Venlo.

Drivers come early on Fridays. If one does so three weeks in a row, ask the carrier for the new time and change the file.
Don't put a margin on top of it, there is one already.

The account number in the same file stands on the manifest. Drivers do compare it.
