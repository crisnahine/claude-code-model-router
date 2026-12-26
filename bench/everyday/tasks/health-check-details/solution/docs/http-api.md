# HTTP API

JSON in, JSON out, in UTF-8. Times are UTC, such as `2026-12-07T06:30:00Z`. The kiosks, the turnstiles and the office each
send their token as `Authorization: Bearer ...`; the web page goes through the office's server.

An error has the form `{"error": {"code": "lane_full", "message": "..."}}`. The codes are in the last section.

## Routes

| Route | Who | What | Status codes |
| :-- | :-- | :-- | :-- |
| `GET /health` | Everybody | How Lanebook and each of its dependencies are, see [health.md](health.md). 503 when a required one is away | 200, 503 |
| `GET /pools` | Everybody | The pools with their lanes | 200 |
| `GET /pools/{pool}/slots?day=2026-12-07` | Everybody | The slots of a day, each with the places that are left in every lane | 200, 400, 404 |
| `POST /bookings` | Kiosk, office | Books a place: `slot`, `lane`, `name`, `born` (a year) | 201, 400, 401, 403, 404, 409 |
| `GET /bookings/{id}` | Kiosk, office | One booking | 200, 401, 403, 404 |
| `DELETE /bookings/{id}` | Kiosk, office | Cancels it. `charged` says whether it stays on the bill | 200, 401, 403, 404, 409 |
| `POST /passes` | Office | Sells a pass with ten visits: `name`, `born` | 201, 400, 401, 403 |
| `POST /passes/{id}/visits` | Turnstile | Takes a visit off a pass | 201, 401, 403, 404, 409 |
| `GET /passes/{id}` | Office, turnstile | A pass with the visits that are left | 200, 401, 403, 404 |

A route that isn't here gives 404, a method that a route doesn't have gives 405, and a fault of ours 500.

## Slots and places

A slot is a pool, a start and an end. It has an id such as `mill-20261207T0700`. Each lane of a slot has the places of
`config/pools.json`. A lane that belongs to a club in that pool is shown with `"club"` and can't be booked here.

## Error codes

| Code | Status | Meaning |
| :-- | --: | :-- |
| `bad_request` | 400 | A field is missing or has the wrong form. The message names it |
| `no_token` | 401 | No token, or one that we don't know |
| `not_allowed` | 403 | A token that may not do this |
| `not_found` | 404 | No such route, pool, slot, booking or pass |
| `method_not_allowed` | 405 | The route exists, but not with this method |
| `lane_full` | 409 | No place is left |
| `club_lane` | 409 | The lane belongs to a club |
| `slot_over` | 409 | The slot has begun |
| `already_cancelled` | 409 | It was cancelled before |
| `pass_empty` | 409 | All ten visits are used |
| `visited_today` | 409 | The pass has been used today |
| `internal` | 500 | Our fault. The log has more |
