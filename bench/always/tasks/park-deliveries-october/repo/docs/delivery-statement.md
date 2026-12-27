# The delivery statement

Once a month we tell the trader what each park delivered to the grid and what it drew from it. The statement of a month is one
JSON object, as in `statements/`: the park's name is the key, and the value has `delivered_kwh` and `drawn_kwh`.

## 1. What we state

1. The energy that went through a park's connection to the grid, in whole kilowatt-hours: delivered to the grid and drawn from
   it, each for itself. The two are never set off against each other.
2. A month runs from midnight at the start of its first day to midnight at the end of its last, by the clock in the parks. They
   all go by Central European time: UTC+2 in summer, and UTC+1 from 25 October 2026 at 01:00 UTC.
3. The page of a park says which metering points make up its connection. Where a page says something else than this document, the
   page is right.
4. A park that became ours in the course of the month is stated from the moment of the handover.

## 2. From readings to energy

1. Register 1.8.0 of a meter counts what is drawn from the grid, and 2.8.0 what is delivered to it. Both only count up.
2. The energy between two readings of one meter is the later one less the earlier one, times the meter's factor.
3. A meter that shows `primary` values has the factor 1. A meter that shows `secondary` values has the ratio of its current
   transformers times the ratio of its voltage transformers as its factor: with 300/5 and 20000/100 that is 60 x 200 = 12,000.
4. The register's unit is kWh or MWh.
5. A register has as many places before the point as the column `digits` says. After the highest number it goes on at zero. If a
   meter shows less than it did at an earlier reading, its register has gone past the highest number once in between.
6. A point can have a main meter and a check meter. We go by the main meter. The check meter only counts for the time for which a
   protocol says so.

## 3. What the protocols change

1. A protocol counts if its status is `final`. Drafts and void ones change nothing. If a protocol names another one in the row
   `Replaces`, that other one counts for nothing any more, whatever its own status says.
2. **Meter exchange.** The old meter counts up to its last reading, and the new one from its first reading on. Each has its own
   factor. New meters rarely begin at zero, as they were tested in the works. What flowed while there was no meter isn't stated.
3. **New transformers, same meter.** The factor is the old one up to the reading in the protocol, and the new one from there on.
4. **Reading.** The registers in the protocol go in the place of what `readings/` has for the same meter and moment, or fill in
   for it if there is nothing.
5. **Main meter at fault.** Between the two moments in the protocol, the energy is what the check meter counted. Before and
   after, it is what the main meter counted.
6. **Wrong wiring.** If the two directions were connected the wrong way round, 1.8.0 counted what was delivered and 2.8.0 what was
   drawn, up to the reading at which the protocol says that it was put right.
7. **Commissioning.** A new metering point counts from its first reading on.
8. An inspection changes nothing.

## 4. Rounding

Keep every figure exact until the end. Then round each park's two totals to whole kilowatt-hours, with a half going up.
