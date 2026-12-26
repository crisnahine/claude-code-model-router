# Access policy

Version 4.3, agreed by the management team on 8 September 2025. Owner: Freya Sandoval-Reed.

This document says who may do what through the API. When the code and this document differ, this document is right.

## 1. Scope

The policy covers every operation in `docs/api.md`, in production. Other environments may be looser.

## 2. Callers

There are nine kinds of callers. We always use these names:

| Name | Who |
|---|---|
| `anonymous` | Anybody without credentials |
| `customer` | A customer with an account |
| `staff` | People who work at a depot |
| `manager` | The people who run a depot |
| `finance` | The finance team |
| `support` | The telephone and email team |
| `auditor` | The outside auditors |
| `admin` | The two administrators |
| `service` | Our own programs, with an API key |

A customer often may see their own records and nobody else's. We write that as **`customer:own`**: a customer, for records
that belong to them and for no others. Plain `customer` means that a customer isn't held to their own records, either because
they get at those of other customers too or because the operation isn't about a customer's records at all. A customer's
records are their contact details, documents, notes, bookings, invoices and payments. The account that somebody signs in with
isn't one of them, so signing in, signing out and showing one's own account are for plain `customer`.

"Everyone" stands for all nine. "Signed in" stands for all but `anonymous`. In both, a customer counts as plain `customer`.

## 3. How to read the tables

The tables in section 4 name the callers of each operation. Four rules add to them:

1. **Admins** may do everything, whether a table names them or not, unless its notes say "not admins".
2. **Managers** may do whatever staff may do. Where a table names staff, managers are meant too.
3. **Auditors** may do every operation that only reads, which is every GET in `docs/api.md`, whether a table names them or
   not, unless its notes say "not auditors". They may do no other operation, unless the table names them or says "everyone" or
   "signed in".
4. **Nobody else** may do an operation. A dash means that a table names nobody, so only rules 1 and 3 give access.

## 4. Operations

### System

| Operation | Callers | Notes |
|---|---|---|
| Check health | everyone | |
| Read metrics | service | |

### Signing in

| Operation | Callers | Notes |
|---|---|---|
| Sign in | everyone | |
| Sign out | signed in | |
| Show my account | signed in | |

### Customers

Support looks after contact details. A depot sees them but sends changes to support, because we once lost addresses that way.
Identity documents are the most private thing we hold: whoever has no need to see them doesn't.

| Operation | Callers | Notes |
|---|---|---|
| Search customers | staff, finance, support | |
| Register a customer | staff, support | |
| Show a customer | customer:own, staff, finance, support | |
| Change contact details | customer:own, support | |
| Erase a customer | - | |
| List identity documents | customer:own, support | not auditors |
| Add an identity document | customer:own, staff, support | |
| List notes | staff, support | |
| Add a note | staff, support | |

### Bookings

| Operation | Callers | Notes |
|---|---|---|
| List bookings | customer:own, staff, finance, support, service | |
| Create a booking | customer:own, staff, support | A customer books for themselves only |
| Show a booking | customer:own, staff, finance, support, service | |
| Change a booking | staff, support | Customers cancel and book again |
| Cancel a booking | customer:own, staff, support | |
| Extend a booking | customer:own, staff, support | |
| Hand out equipment | staff | |
| Take equipment back | staff | |

### Equipment

| Operation | Callers | Notes |
|---|---|---|
| List equipment | everyone | |
| Show an item | everyone | |
| Add an item | manager | |
| Retire an item | - | Since version 4.2 this is up to the administrators |
| Show an item's history | staff, support | |
| Report a fault | customer, staff | On any item, hired or not |

### Stock

| Operation | Callers | Notes |
|---|---|---|
| List stock | staff, service | The tills show it |
| Show a depot's stock | staff, service | |
| Correct a count | manager | |
| Move stock between depots | manager | |
| Book sales from the tills | service | not admins |

### Depots

| Operation | Callers | Notes |
|---|---|---|
| List depots | everyone | |
| Change a depot | - | |
| Show the rota | staff | Names and working hours of colleagues |
| Write the rota | manager | |

### Pricing

| Operation | Callers | Notes |
|---|---|---|
| Show the price list | everyone | |
| Set a price | finance | |
| List discounts | staff, finance, support | Holds what we agreed with single customers |
| Add a discount | manager, finance | |

### Invoices

| Operation | Callers | Notes |
|---|---|---|
| List invoices | customer:own, finance, support | |
| Issue an invoice | finance | |
| Show an invoice | customer:own, finance, support | |
| Download an invoice | customer:own, finance, support | |
| Send an invoice | finance, support | |
| Void an invoice | finance | |

### Payments

Whoever sets up accounts must not be able to move money out. So payouts are closed to administrators.

| Operation | Callers | Notes |
|---|---|---|
| List payments | finance, support | |
| Pay an invoice | customer:own, finance | |
| Refund a payment | finance | |
| Release a payout | finance | not admins |
| Book the provider's answer | service | not admins |

### Reports

| Operation | Callers | Notes |
|---|---|---|
| Show utilisation | manager | |
| Show revenue | finance | |
| Show a depot's day sheet | staff, finance, support | |
| Start an export | finance, auditor | |
| Fetch an export | finance | |

### Users

| Operation | Callers | Notes |
|---|---|---|
| List users | - | |
| Add a user | - | |
| Change a role | - | |
| List a user's sessions | - | |

### API keys

| Operation | Callers | Notes |
|---|---|---|
| List keys | - | not auditors |
| Create a key | - | |
| Revoke a key | - | |

### Audit log

| Operation | Callers | Notes |
|---|---|---|
| Read the audit log | - | |
| Purge old entries | service | not admins |
