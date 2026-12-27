# Runbook

**Every answer is 502.** The services can't be reached from the gateway. Look at the network first; the gateway doesn't need a
restart after it is back.

**A customer says the key doesn't work.** Run `python3 -m causeway report <customer>`. It shows each key with its status and
last day. A key that was rotated is still listed, with the new one naming it in `replaces`.

**Maps are out of date.** Answers can be in the cache for as long as the route's `cache_seconds`. A restart empties the cache.
There is no other way to do it, on purpose: a purge button was used as a cure for everything.

**One customer slows down the others.** Ask billing to suspend the customer, and restart the gateway to read the new file. This
is a crude tool, and the reason for rate limits.

**Incident of 9 November 2026.** Quillfen's site asked for all of its listings again on every page view, 400 requests a second for
two hours. The routing service fell over at 14:20 and again at 15:05. Follow-up: agree on lower numbers with Quillfen, and
limit everybody.
