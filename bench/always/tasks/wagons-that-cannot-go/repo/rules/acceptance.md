# When a wagon can't go

*Version 9, in force since 1 April 2026.*

A wagon can't go with its train when it breaks at least one of the eight rules below. Each has a code. Every rule is looked at on its own, so a wagon can break more than one.

Look at each train the way its page has it, with all its wagons in their places. A wagon counts as a neighbour for the others even when it can't go itself.

## `overhaul`

Every wagon has to be overhauled from time to time. An overhaul holds six years, and four years for a tank wagon (type Z), up to and including the same day of the year: one of 3 May 2021 holds through 3 May 2027, or through 3 May 2025 for a tank wagon.

The register has the last overhaul that was known when it was printed. When the workshop has overhauled the wagon since then and its sheet is `released`, the day in the sheet counts instead. An extension with a `released` sheet makes the overhaul hold three months longer, through the same day of the month three months later. A sheet that is `open` changes nothing.

A wagon can't go when its overhaul no longer holds on the day on which the train arrives at its last stop.

## `weight`

A wagon can't go when it is too heavy for a section that its train runs over. [weights.md](weights.md) says how heavy it is and what a section carries.

## `defect`

A wagon can't go when it has an open finding that keeps it here. [defects.md](defects.md) says what a finding is, when it is open and which ones do.

## `brake`

A wagon whose brake is isolated doesn't brake. That is an open finding with the code 31 ([defects.md](defects.md)). It can go with its train, except in two places:

- as the last wagon of the train,
- right behind another wagon whose brake is isolated. The one in front of the two can stay.

## `dangerous`

Some dangerous goods have to be kept apart in the train. Of two wagons that are too close, the one further back can't go. [dangerous-goods.md](dangerous-goods.md) has the distances.

## `tunnel`

Goods of class 1 and class 2.1 don't go through a tunnel. A wagon with them can't go when its train runs over a section with one.

## `height`

This rule is for wagons that carry units, which are the ones whose note has a table of them. The load is as high as the floor of the wagon plus the highest of its units. A wagon can't go when that is more than the height of a section that its train runs over. Exactly the height of the section is fine.

Notices can change the height of a section ([weights.md](weights.md) says when a notice counts). On the sections that a permit names, the wagon can be as high as the permit says instead. A permit holds only for the wagon, the train and the day of departure that it names.

## `route`

A wagon can't go when the place its note sends it to isn't one of the stops of its train.
