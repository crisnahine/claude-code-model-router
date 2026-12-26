# 5. Errors with plain texts

Accepted.

The gateway used to turn error codes into texts, from a list that nobody kept up to date. People saw "Error T-17".

A service now raises `Invalid`, `NotFound` or `Refused` with a text that can be shown to the person as it is. It may use what the person can see anyway, such as the name of a file or of a tenant. The texts aren't made for programs: whoever needs to tell cases apart must not look at them, since they change.
