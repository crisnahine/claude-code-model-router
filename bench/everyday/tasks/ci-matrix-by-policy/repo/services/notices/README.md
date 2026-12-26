# notices

Mail and text messages to passengers: tickets, delays, gate changes. Tier 2. Owned by messaging.

- A message waits in the queue until the hours in which we may disturb somebody, unless it is about a journey of the same
  day.
- `integration` sends one message of each kind to a mail server that runs in the job.
- Every template exists in four languages. `lint` fails if one of them is missing.

If the text messages stop, look at the balance with the provider. It has been that twice.
