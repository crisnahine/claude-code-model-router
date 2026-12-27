# Webhooks

*Agreed with Lantern & Quay and Hollis Barrier Hire on 12 February 2026. Not built yet: today we have the register of
endpoints and its routes, and nothing is sent. Why it is made this way: [decision 4](decisions.md).*

The words here: an **event** is a row of the event log ([events.md](events.md)). An **endpoint** is an address in the register.
A **delivery** is one event for one endpoint. It is `pending`, `delivered` or `dead`. An **attempt** is one request.

`App.tick()` runs the webhooks as its last job, after the holds, the audit log and the notices. So an event that one of
those jobs records leaves in the same tick. Each run first makes the deliveries of new events, then sends what can go.

## 1. Making deliveries

Every event is looked at once, in the order of `seq`. It gets a delivery for each endpoint that

- is enabled at that moment,
- was created before the event or at the same time (`created_at` is not later than `occurred_at`), and
- subscribed to the type of the event.

An endpoint's `events` is a list. The entry `*` stands for every type, and `invoice.*` for every type that begins with
`invoice.`. Any other entry is the name of one type. An endpoint gets an event once, however many entries match. The two
internal types of [events.md](events.md) go to nobody.

A delivery's ID has the prefix `wd_`. IDs are given in the order of `seq` and, for one event, in the order of the endpoint
IDs.

**Switching on.** The office's database has events in its log and endpoints in its register. Partners have those events from our
API. So events that are in the log when a database gets the new version are never sent.

## 2. Sending

A pending delivery can go when all of this is true:

- the time of its next attempt has come. For a new delivery that is the time at which it was made,
- its endpoint is enabled, and
- no earlier event with the same subject is still pending for the same endpoint. "Earlier" is by `seq`.

The run sends one request at a time. It takes the delivery with the lowest `seq` of all those that can go and, for one event, the
lowest endpoint ID. When it has the outcome, it looks again, and it ends when nothing can go. So a delivery that waited for an
earlier one goes in the same run as soon as that one is delivered or dead, and a delivery that has to be tried again holds back
the later events about its subject at its endpoint, and nothing else.

An event that is recorded while a run is sending waits for the next run.

### The request

A POST through `App.transport`, to the endpoint's URL, with `webhook_timeout_seconds` as the timeout. URL and secret are those that
the endpoint has when the attempt is made.

The body is the canonical JSON ([conventions.md](conventions.md)) of an object with five fields: `id`, `type`, `occurred_at` and
`subject` of the event, and its `data`, without the internal fields. It is made once, with the delivery. Every attempt sends
the same bytes, also after a replay.

| Header | Value |
| :-- | :-- |
| `Content-Type` | `application/json` |
| `User-Agent` | `Stallbook-Webhooks/1` |
| `Stallbook-Delivery` | The delivery's ID |
| `Stallbook-Event` | The type of the event |
| `Stallbook-Attempt` | 1 for the first request of this delivery, 2 for the second. It goes on counting after a replay |
| `Stallbook-Signature` | See below |

### The signature

`t=1772868600,v1=5f0c...`: `t` is the time of the attempt in whole seconds since 1970, and `v1` is an HMAC-SHA256 in lower-case hex.

- What is signed: `t` as text, a full stop, the delivery's ID, a full stop, and the body.
- The key: a secret looks like `whsec_` and then base64. The key is the bytes that the base64 stands for, not the text.
- After a secret was changed, the old one stays good until `previous_secret_expires_at`. Until that moment the header has two
  signatures, the current secret's first: `t=...,v1=<current>,v1=<old>`. From that moment on it has one again.

An example. Secret `whsec_G3e6j/n1pyJdL0P7MIn606iAqcVVuGA3`, delivery `wd_000017`, `t` 1772868600 and the body

```
{"data":{"bookings":17,"day":"2026-03-14","market":{"id":"MK-000003","name":"Vättern Square","town":"Skelwick"},"reason":"Road works"},"id":"ev_000412","occurred_at":"2026-03-07T07:29:58.120Z","subject":"market:MK-000003","type":"market.closed"}
```

give

```
t=1772868600,v1=1a16835de5274132869d9e42972563a21e1162bf51b14f5c9da5b9c992f47c80
```

### The outcome

| Answer | Outcome |
| :-- | :-- |
| 200 to 299 | Delivered |
| 408, 425, 429, 500 to 599, or none (`TransportError`) | Failed. It is tried again, or it is dead when that was the last try |
| 410 | Dead, `gone`. More in section 3 |
| Anything else, a redirect too | Dead at once, `rejected` |

**Six tries.** After the first failed one we wait 30 seconds, then 2 minutes, 10 minutes, 1 hour and 6 hours. When the sixth fails,
the delivery is dead, `exhausted`. The wait begins when the attempt has failed. There is no random part.

**Retry-After.** An answer 429 or 503 can have this header: whole seconds, however many, or an HTTP date like
`Mon, 02 Mar 2026 10:00:00 GMT`. The next attempt is then at the time it gives or at the time of our schedule, whichever is later,
but at most 12 hours after the attempt has failed. We ignore the header when it is neither, and with any other status.

### A stop at any moment

- The outcome of each request is committed before the next request goes out.
- No transaction is open while a request is on its way: a partner's server may well call our API before it answers.
- If the process ends during a request, it is as if that attempt was never made. The next run sends it again, with the same ID
  and the same attempt number.
- An exception from the transport that isn't a `TransportError` is a bug of ours and no outcome. It leaves `App.tick()`, and
  that attempt was never made either.

## 3. Endpoints that change

- **Disabled by hand.** No new deliveries are made for it. Its pending ones stay as they are and wait. Once it is enabled again,
  those whose time has come go with the next run.
- **It answers 410.** The partner took the address away. The delivery is dead, `gone`. The endpoint is disabled, with
  `disabled_reason` `gone`, and all its other pending deliveries are dead too, `endpoint_gone`.
- **Deleted.** Its pending deliveries are deleted with it, one whose request is on its way too, whatever the answer will be. The
  dead ones stay, for the record.
- **Changed.** Another URL or secret holds from the next attempt on. Another list of events holds for deliveries that aren't made
  yet.

## 4. Dead letters

A dead delivery is a dead letter. It is kept for 30 days after it died, and as long as it is kept, it can be replayed. A
delivered one is kept for 7 days after it was delivered. `App.nightly()` deletes what is older.

A replay makes the delivery pending again, with the next attempt at once and six new tries on the usual schedule. It keeps its ID and
its place in the order: later events about the subject that are still pending for the endpoint wait for it, as section 2 says.
Those that were delivered meanwhile aren't sent again.

A dead letter can't be replayed while its endpoint is disabled (409, `endpoint_disabled`) or once it is deleted (409,
`endpoint_deleted`).

## 5. Routes

The conventions of [http-api.md](http-api.md) hold for all four: roles, errors, bodies, lists.

| Route | Role | What it does |
| :-- | :-- | :-- |
| `GET /v1/webhook-endpoints/{id}/deliveries` | viewer | The deliveries of an endpoint. Filter: `status` |
| `GET /v1/dead-letters` | viewer | All dead deliveries, those of deleted endpoints too. Filter: `endpoint_id` |
| `POST /v1/dead-letters/{id}/replay` | manager | Replays one and answers with the delivery. 404 for an ID that isn't a dead letter |
| `POST /v1/webhook-endpoints/{id}/replay` | manager | Replays all dead letters of the endpoint: `{"replayed": 3}` |

A delivery in an answer has exactly these fields:

| Field | What it holds |
| :-- | :-- |
| `id`, `endpoint_id`, `event_id`, `event_type`, `subject` | |
| `status` | `pending`, `delivered` or `dead` |
| `reason` | Of a dead one: `rejected`, `exhausted`, `gone` or `endpoint_gone`. Otherwise null |
| `attempts` | How many requests were made for it in all, from before a replay too |
| `created_at` | When the delivery was made |
| `next_attempt_at` | Of a pending one: the time of its next attempt, also when something else holds it back. Otherwise null |
| `last_attempt_at` | When the last request went out, or null |
| `last_status` | The status of the last answer. Null before the first attempt, and when the last attempt had no answer |
| `finished_at` | When it was delivered or died, so when the outcome was there. Null while it is pending |
