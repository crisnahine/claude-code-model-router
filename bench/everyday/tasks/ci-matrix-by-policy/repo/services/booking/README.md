# booking

Seats, cabins and vehicles on every sailing and train. Tier 1. Owned by journeys.

- A seat is held for a while when somebody picks it, and goes back if nobody pays. `HOLD_MINUTES` says how long.
- The pages are drawn on the server, so a passenger with an old phone can book too. The `a11y` job looks at each page the
  way a screen reader does. We require it ourselves, since the harbour offices book through the same pages.
- The browser tests take about half an hour. If they get slower, look at the number of workers before anything else.

When booking is down, the harbour offices sell from the printed lists. Tell them at once, not after ten minutes.
