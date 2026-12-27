# reports

Weekly and monthly figures, as pages and by mail. Tier 2. Owned by insight.

- The figures come from the warehouse, and some of the queries show single journeys with a name.
- `build` compiles the fonts and the chart library from source, and takes half an hour or a little more. The result is
  kept, but any change of the runner's image throws it away.
- `snapshots` draws every chart and compares it with the one that somebody last approved. It is required, since a chart
  that is wrong looks as good as one that is right.

Nobody is called at night for reports. If the Monday mail didn't go out, run the job again by hand.
