# Readings

A buoy measures every ten minutes by a clock of its own, and keeps what it measured for some hours. When a satellite comes
over, the buoy sends all that it has, so nearly every reading comes several times. Radio is unkind to numbers. When a
reading comes again it may have other values than before.

**For one buoy and one time in UTC there is one reading: the one that we received last.** Within a pass, that's the one further down.

## The clocks

The clock of a buoy is seldom right. Now and then it's set, by the service boat or from the shore, and from then on the buoy
sends a new number of its *setting*, 1 more than before. We measure for each setting how many seconds the clock is ahead of
UTC. That stays the same until the next setting. It is less than 0 for a clock that is behind.

    time in UTC = what the clock showed - how far it is ahead

Every time that swellbook prints or stores in a segment is in UTC.

## The file of a pass

    # NOR-3, dish 2
    received 2026-08-14T09:41:00Z
    clock TN1 7 95
    TN1 7 2026-08-14T09:21:35Z 1.4 9.8 1016.2

A `clock` line has the buoy, the setting and the seconds that it is ahead. It comes before the first reading with that
setting, in the same pass or an earlier one, and says the same whenever it comes again. A reading has the buoy, the setting,
what the clock showed, the mean height of the waves in metres, the highest gust in metres per second and the pressure in
hectopascal.
