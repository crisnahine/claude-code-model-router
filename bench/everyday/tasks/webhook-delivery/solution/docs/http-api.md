# HTTP API

JSON in, JSON out, under `/v1`. Every request needs `Authorization: Bearer <token>`. A token has a name and a role, and a
role can do all that the ones before it can: `viewer`, `clerk`, `manager`.

## What holds for all routes

**Answers.** `200`, or `201` when the request made something new. The body is an object.

**Errors.** `{"error": {"code": "pitch_taken", "message": "pitch A4 is taken on 2026-03-07"}}`. The code is for programs and
stays the same, the message is for people.

| Status | Code | When |
| :-- | :-- | :-- |
| 400 | `bad_request` | A field is missing, unknown or has a wrong value |
| 401 | `unauthorized` | No token, or one we don't know |
| 403 | `forbidden` | The role isn't enough |
| 404 | `not_found` | No such route, or no such thing |
| 409 | `conflict`, or a code of its own | The request is fine, but not in this state of things |

**Bodies.** An object, or nothing where the route takes no fields. A field that the route doesn't know is an error.

**Lists.** `{"items": [...], "next": "BK-000050"}`, in the order of the IDs, the oldest first. `?limit=` is how many (50, at
most 200) and `?after=` is the ID after which to go on. `next` is what to give as `after` for the next page, and null on the
last one. A filter that a list doesn't know is ignored.

## Routes

| Route | Role | What it does |
| :-- | :-- | :-- |
| `GET /v1/markets` | viewer | Markets with their pitches |
| `POST /v1/markets` | manager | `name`, `town`, `weekday` (0 is Monday), `opens`, `closes`, `pitches` |
| `POST /v1/markets/{id}/closures` | manager | `day`, `reason` |
| `GET /v1/traders` | clerk | Traders |
| `POST /v1/traders` | clerk | `name`, `trade`, `email` |
| `PUT /v1/traders/{id}/risk` | manager | `score`, 0 to 100 |
| `GET /v1/bookings` | viewer | Filters: `market_id`, `day`, `trader_id`, `status` |
| `POST /v1/bookings` | clerk | `market_id`, `pitch`, `day`, `trader_id`, and maybe `source`. Makes a hold |
| `GET /v1/bookings/{id}` | viewer | One booking |
| `POST /v1/bookings/{id}/confirm` | clerk | Takes no fields |
| `POST /v1/bookings/{id}/move` | clerk | `pitch`, `day` or both |
| `POST /v1/bookings/{id}/cancel` | clerk | `reason`, and maybe `note` |
| `GET /v1/invoices/{id}` | viewer | One invoice |
| `POST /v1/invoices/{id}/pay` | clerk | `terminal_ref` |
| `POST /v1/invoices/{id}/payment-failed` | clerk | `code`, `text`, `terminal_ref` |
| `GET /v1/webhook-endpoints` | viewer | Endpoints, without their secrets |
| `POST /v1/webhook-endpoints` | manager | `url`, `events`, and maybe `description`. The answer shows the secret |
| `GET /v1/webhook-endpoints/{id}` | viewer | One endpoint |
| `PUT /v1/webhook-endpoints/{id}` | manager | `url`, `events`, `description`: what is given changes |
| `DELETE /v1/webhook-endpoints/{id}` | manager | Takes the endpoint out of the register |
| `POST /v1/webhook-endpoints/{id}/rotate-secret` | manager | The answer shows the new secret. The old one is good for 24 hours |
| `POST /v1/webhook-endpoints/{id}/enable` | manager | |
| `POST /v1/webhook-endpoints/{id}/disable` | manager | |
| `GET /v1/webhook-endpoints/{id}/deliveries` | viewer | Its deliveries. Filter: `status` |
| `POST /v1/webhook-endpoints/{id}/replay` | manager | Replays its dead letters |
| `GET /v1/dead-letters` | viewer | Dead deliveries. Filter: `endpoint_id` |
| `POST /v1/dead-letters/{id}/replay` | manager | Replays one |

Webhook endpoints: `events` is a list of names from [events.md](events.md), of groups like `invoice.*`, or `*` for all.
