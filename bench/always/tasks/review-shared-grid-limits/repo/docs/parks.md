# `data/parks.json`

A list of connections. Each has an `id`, the name of its grid `operator`, and its `parks`. The order in the file is the order in which we show and serve them.

| Field of a park | What it holds |
| :-- | :-- |
| `id`, `name` | What we call it |
| `peakKw` | The power of all its modules in full sun, in kilowatts. It is on the sign at the gate |
| `acKw` | Its AC power: what its inverters can deliver to the grid at most, in whole kilowatts |
| `rank` | Its place when a limit is shared out, see [Sharing](sharing.md). New in 3.2 |
| `inService` | `false` while the park is switched off for a longer time |
| `controller` | The address of its controller |
