# Failure sheets

Support keeps a sheet for each thing that can fail outside our house, so nobody has to guess on the phone. A sheet has
an entry for each route. We fill it in from the code and the settings of production, not from what we think we once
agreed on.

## What a sheet assumes

- One thing fails, the one that the sheet is about, and it fails for as long as the request lasts. Everything else
  works and takes no time: our database, the network, the other provider.
- The request is in order. The customer is signed in, the body is valid, the card or the mandate is good, and what the
  customer wants to pay for can be paid for.
- The sheet describes the moment at which the customer has our answer. No job has run by then.

## The fields

| Field | What goes in |
| :-- | :-- |
| `status` | The HTTP status of our answer, as a number. |
| `message_key` | The `message.key` in our answer. |
| `requests` | How many HTTP requests we have sent to whatever is failing, each one counted, whatever it was for. |
| `seconds` | How long the customer has waited: every wait for the thing that fails, and every pause that our code makes. |
| `records` | One string for each row in our database that the request has added, or whose status it has changed, written `table:status` with the status that the row has now. A row that a rollback took away again isn't there. Two rows of one table with the same status give two strings. Their order is of no importance. |

## An entry

This one is from the sheet for a mail host that is down, for a course that still has places after this one:

```json
{"POST /v1/courses/{course_id}/enrolments": {
  "status": 201, "message_key": "course.enrolled", "requests": 0, "seconds": 0,
  "records": ["enrolments:confirmed", "payments:settled", "mails:queued"]
}}
```
