# The customer record

A customer is an object with these fields, in this order. Code asks `record.FIELDS` for it. A field without a value holds an empty
string, never null.

| Field | What it holds | Value of a new customer when nothing is said |
| :-- | :-- | :-- |
| `ref` | The customer number, such as `ZW01045` ([branches.md](branches.md)) | must be given |
| `name` | Up to 60 characters | must be given |
| `type` | `company` or `person` | `company` |
| `street` | Street and number, up to 60 characters | must be given |
| `postcode` | In the form of its country, such as `8011 AB` | must be given |
| `city` | Up to 40 characters | must be given |
| `country` | A code of two letters from data/countries.json | must be given |
| `email` | One address | empty |
| `phone` | International, without spaces: `+31384210066` | empty |
| `vat_id` | With the prefix of the country and without spaces: `NL859123456B01` | empty |
| `currency` | The currency of the invoices | the currency of the country |
| `credit_limit` | In euros, whatever the currency of the invoices. A whole number of cents | 0 |
| `payment_days` | 0, 14, 30 or 60, a number | 30 |
| `invoice_by` | `email` or `post` | `email` when there is an e-mail address, otherwise `post` |
| `customer_since` | A date, `2026-03-07` | today |
| `closed_on` | The date on which the account closes or closed | empty |
| `parent_ref` | The number of the customer that this one belongs to | empty |
| `updated_on` | The day of the last change. Whoever changes a record sets it | today |

## Parents

A chain of shops can be one customer with a parent: the shops order, the parent agrees the terms. There are two levels and no more. A
customer that has a parent can't be one.

## Closing

Nobody is deleted, since old invoices point to them. An account is closed with `closed_on`. The date can be in the future.
