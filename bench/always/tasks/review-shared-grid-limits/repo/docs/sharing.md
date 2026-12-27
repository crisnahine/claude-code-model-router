# Sharing a limit

Since version 3.2 several parks can hang on one connection. The limit is for the connection, and it's up to us how the parks share it.

- **SHR-1.** What a connection may deliver is its installed power (ORD-6) times the limit.
- **SHR-2.** The parks are served by `rank`, a whole number from 1 to 99. The parks with the lowest number come first and get as much as they can deliver, which
  is their AC power. What is left goes to the next number, and so on. We throttle those first that lose the least money, and they have the
  highest numbers.
- **SHR-3.** Where what is left isn't enough for all the parks with the same rank, they share it in proportion to their AC power.
- **SHR-4.** Where a limit is shared out, a park that is out of service gets the set point 0 and takes no part in the sharing. When the limit is
  over, it gets its release with the others (SND-6).
- **SHR-5.** Set points are whole kilowatts, rounded down. What is lost by that stays unused: a kilowatt too little does no harm, and one too many does.
