# Temperatures

Each chamber has two probes in the ceiling, and the controller writes the mean of both every half hour. A chamber has a
range (`coldest` to `warmest`, both allowed, in tenths of a degree):

| Class | Coldest | Warmest |
| :-- | --: | --: |
| `chill` | 0.5 °C | 4.0 °C |
| `frozen` | -24.0 °C | -18.0 °C |
| `deep` | -32.0 °C | -25.0 °C |

A breach is three or more readings in a row outside the range. One or two are a door that stood open. The report names
the first and the last reading of each breach and the one that was farthest from the middle of the range. A breach that
goes on past midnight is listed on both days.

Every breach has to be explained on paper within two working days, and the paper is kept for three years.
