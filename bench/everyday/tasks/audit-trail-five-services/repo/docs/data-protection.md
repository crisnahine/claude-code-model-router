# What we may keep

The short version of the data protection officer's handbook, for people who write code. Ask her when in doubt: privacy@larkmoor.example.

## Kinds of data

| Kind | Examples | Where it may be |
| :-- | :-- | :-- |
| Ids | `T-2001`, `P-1042`, a request's id | Anywhere |
| Contact | Names, e-mail addresses, phone numbers, addresses | The database of the service that needs it, and mails to that person |
| Sensitive | Dates of birth, support needs | `tenants` alone, and exports for a purpose on the list below |
| Money | Balances, amounts, bank details | `payments` alone |
| Secret | Passwords, tokens, API keys, access codes | Digests where a digest will do. An access code goes when the ticket closes |
| Text | Notes, descriptions, the names of files | The database that it was typed into. People write anything, so treat it as sensitive |

An id is personal data in the eyes of the law, since we can look up who it is. Once `tenants` has erased a person, it leads nowhere. That is why an id may stay in places that outlive the person, and a name may not.

## How long

- Tenants: two years after they have moved out, or when they ask us to erase them.
- Payments: seven years, for the tax office.
- Tickets: five years. The access code goes at once.
- Documents: seven years, longer while a dispute needs them.
- The audit trail: seven years. Nothing in it can be changed or taken out.
- Ordinary logs: 30 days.

## Exports

An export is a copy that we lose sight of. There are three purposes for one: the yearly survey, the council's register, and a tenant's request for their own data. Ask for the fields that the purpose needs, and delete the file after it.

## When something got out

Tell the data protection officer the same hour, on any day. She has 72 hours to tell the authority, and they start when the first of us knew.
