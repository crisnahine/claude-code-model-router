# Answers

- **ANS-1.** Each order gets one answer, when the round that follows it is through: `{ "id": "TN-20931", "revision": 1, "state": "accepted", "silent": [] }`.
  The state is `accepted` if every park took what it was sent in that round, `partly` if some did, and `failed` if none did. `silent` has the
  ids of the parks that didn't, in the order of `data/parks.json`.
- **ANS-2.** If nothing had to be sent in that round, the state is `accepted`. So it is for most orders that only begin later.
- **ANS-3.** An order that isn't as `docs/orders.md` says gets the status 400, and one for a connection that isn't ours gets 404. Neither is kept.
- **ANS-4.** `GET /status` shows each connection with the limit that holds now, or `null`, and with each of its parks and the last set point that it
  took, or `null`.
