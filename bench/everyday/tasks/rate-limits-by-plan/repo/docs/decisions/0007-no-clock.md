# 7. The gateway has no clock

12 March 2026, accepted.

Tests of key expiry and of the cache used to sleep, took minutes, and still failed on a slow machine. We decided that no module
asks for the time. `Gateway.handle` gets `now` from its caller, and hands it to each step that needs it.

- `now` is a whole number of milliseconds. Floats were tried first and gave two answers for one request, a rounding apart.
- The caller makes sure that `now` never goes back. In production that is the server loop, which holds the last value if the
  system clock is set back.
- Days are days in UTC. `clock.day(now)` gives the date.
