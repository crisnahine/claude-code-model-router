# Pennant Mail Relay, version 3

What we use of it, from their manual (their words, shortened).

## POST /v3/messages

Hands over one message. The body is JSON: `to`, `from`, `subject` and `text`. Two headers are required: `Authorization`
and `Idempotency-Key`, 1 to 64 letters, digits, `-`, `_` or `.`.

| Answer | Meaning |
| :-- | :-- |
| `202` `{"id": "msg_…"}` | We accepted the message and will deliver it. |
| `200` `{"id": "msg_…", "duplicate": true}` | We accepted a message with this key in the last 24 hours. We don't send this one. `id` is the first one's. |
| `409` `{"error": "key_reused"}` | We accepted a message with this key in the last 24 hours, and it had another content. We don't send this one. |
| `400`, `422` `{"error": "…"}` | We will never accept this message, such as one to an address that can't exist. Don't send it again. |
| `429`, `500`, `502`, `503` | We did not accept the message. Try again later: after `Retry-After` seconds if the header is there. |

Give up on an answer after 30 seconds. You can't know then whether we accepted the message. The same is true when your
side stops between the request and the answer. Send the request once more with the same key.

We remember a key for 24 hours from the moment at which we accepted its message. After that, a request with the key is a
new message to us, and we send it.

## GET /v3/messages?key=…

Lists what we accepted with this key in the last 90 days, the oldest first:
`{"messages": [{"id": "msg_…", "to": "…", "accepted_at": 1767225600}]}`. The list is empty when there was none. It is
up to date from the moment at which we accept a message, and there is no charge for it. `429` and `5xx` mean the same as
above.

A request that is more than 24 hours old should not be repeated without a look at this list.
