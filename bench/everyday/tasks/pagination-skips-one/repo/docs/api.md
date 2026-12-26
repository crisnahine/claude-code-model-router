# API

JSON over HTTP, in the yard's own network alone. There are no accounts: whoever stands in the office may do everything.

## Reading

| Address | Answer |
| :-- | :-- |
| `GET /jobs`, `/parts`, `/customers`, `/invoices` | A page of the list, see [lists.md](lists.md) |
| `GET /jobs/1093` | A job with the parts used for it |
| `GET /parts/511` | A part |
| `GET /customers/118` | A customer, and in `owed` what is still to be paid |
| `GET /invoices/3040` | An invoice |

## Fields

| List | Field | |
| :-- | :-- | :-- |
| jobs | `number` | On the card at the boat, written J-1093 |
| | `boat`, `customer`, `work` | Text. `customer` is the name |
| | `status` | `open`, `waiting` or `done` |
| | `opened` | The minute at which it was entered, as `2026-11-13T09:20` |
| | `due` | The day on which the boat goes back into the water, or null |
| | `hours` | The hours worked so far, in steps of 0.25 |
| parts | `name`, `supplier` | Text |
| | `shelf` | Such as `B-7`, or null for what lies on the floor |
| | `stock`, `minimum` | Pieces. Below the minimum, the part is short |
| | `price` | In cents without VAT, or null until a bill has come |
| customers | `name`, `town`, `phone`, `berth` | Text. All but the name can be null |
| invoices | `job`, `customer` | The number of the job and the name of the customer |
| | `issued`, `paid` | Days. `paid` is null as long as it is open |
| | `total` | In cents with VAT. A credit note is below zero |

## Writing

The body is a JSON object.

| Address | Fields | |
| :-- | :-- | :-- |
| `POST /jobs` | `customer` (a number), `boat`, `work`, `due` | A new job. `due` can be left out. The answer has its `number` |
| `POST /jobs/1093/status` | `status` | `done` is for good |
| `POST /jobs/1093/due` | `due` | Another day, or null for none |
| `POST /jobs/1093/hours` | `quarters` | Quarters of an hour, added to what is there |
| `POST /jobs/1093/parts` | `part`, `count` | Taken from the shelf |
| `POST /jobs/1093/invoice` | | The answer has the `number` of the invoice |
| `POST /invoices/3040/paid` | `day` | Today, if it is left out |
| `POST /invoices/3040/credit` | | The answer has the `number` of the credit note |

## Errors

`{"error": code, "message": text}` with status 400 for a request without sense, 404 for what isn't there and 409 for what can't be done with a job, a part or an invoice as it is now.

| Code | |
| :-- | :-- |
| `bad_sort`, `bad_filter`, `bad_size`, `bad_token` | See [lists.md](lists.md) |
| `bad_job`, `bad_day`, `bad_status`, `bad_hours`, `bad_count`, `missing_field`, `bad_json` | The body |
| `not_found` | 404 |
| `conflict` | 409 |
