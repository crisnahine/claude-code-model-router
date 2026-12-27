# How it runs

The API and the jobs take turns. A request or a job begins when the one before it has ended, opens the data file, and
has written it when it ends. So nothing changes between a read and a write, and there are no locks.

```
30 0 * * *   node bin/job.js reorder
0 6 * * 1    node bin/job.js low-stock
15 1 1 * *   node bin/job.js monthly-spend
```

The times are local, Europe/Copenhagen. The server itself runs in UTC, and cron has `CRON_TZ` for it.

- `reorder` is described in [ordering.md](ordering.md). It writes the report when everything else is done. If the report
  itself can't be sent, the job ends with an error, and cron tells us.
- `low-stock` tells purchasing on Mondays what is below half of its `safetyKg`. That is the same for all bakeries.
- `monthly-spend` tells purchasing what we owe each supplier for the month before: for every order with its delivery day
  in that month, what has arrived at the price of the order.
