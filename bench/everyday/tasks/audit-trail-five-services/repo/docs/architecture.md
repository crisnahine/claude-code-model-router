# Architecture

```
 browser, app ──► gateway ──► identity    ──► identity.db
 contractors' app     │  ├──► tenants     ──► tenants.db
 nightly run ─────────┘  ├──► payments    ──► payments.db ──► the bank
 bank import             ├──► repairs     ──► repairs.db
                         └──► documents   ──► documents.db ──► the bucket
```

## The gateway

It is the only thing that the outside can reach. For each request it asks `identity` who is behind the session (`who_is`), makes a `Caller`, and calls one method of one service. It gives each request an id, which is in the answer's headers, so that a tenant can read it out on the phone. It turns our errors into answers:

| Error | Answer |
| :-- | :-- |
| `Invalid` | 400, with the error's text |
| `NotFound` | 404, with the error's text |
| `Refused` | 403, with the error's text |
| `TrailDown` | 503, "Please try again in a minute" |
| `BankError` | 502, "The bank didn't answer" |
| Anything else | 500, and a page for the platform team |

The nightly run and the bank import are callers of the kind `service`, with a certificate and a few permissions each.

## The services

A service is one class with its methods. It holds no state outside its database and never calls another service. When a page needs two of them, the gateway asks both. That keeps each one small enough to read in a sitting, and it is why an id such as `T-2001` in `payments` is just a text there: only `tenants` knows whether there is such a person.

Each method takes the `Caller` first. The method checks the input, looks things up, checks what the caller may do, and then does it. So a caller without any permission can still learn from a 404 that something isn't there. We know, and don't mind, since the ids are numbers in a row.

`sign_in`, `sign_out`, `who_is` and `open_link` have no caller, since nobody is signed in when they are called or the token itself says who it is.

## Staff who act for a tenant

On the phone, staff can open the pages of a tenant and see what the tenant sees. The gateway then sets `acting_for`. Their own permissions rest as long as that lasts: they can do what the tenant could, and no more. A few things only the tenant can do: the password and the bank details.

## Databases

SQLite with one writer for each service has been enough for eight years. A change is a transaction: `with self.db:`. The ids come from a counter in the same database, so a number is only used up when the transaction commits.
