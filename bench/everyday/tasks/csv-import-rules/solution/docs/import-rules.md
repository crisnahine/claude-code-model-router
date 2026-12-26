# Importing a file of customers

*Agreed on 18 February 2026 by Joke Hazelhoff (head office), Wiebke Tjaden (finance) and the branch managers. tradebook/reader.py, rules.py and importer.py do it.*

A branch sends a file with new customers, with changes to customers, or both. This page says how we read it and what makes a row
wrong. [error-report.md](error-report.md) says how we tell the branch, and what the function and the command look like. The
fields are those of [customer-record.md](customer-record.md). What is wrong gets a code: `like_this`.

## 1. The file

*Empty* is meant here as section 2.2 says: a cell with nothing but spaces or a `-` is empty too.

1. A file is UTF-8, with or without a byte order mark. When it isn't valid UTF-8, it is Windows-1252. When it isn't that either, it is
   refused: `encoding`.
2. Cells are separated by `;`, `,` or a tab, the same in the whole file. It is the one that splits the header into the most cells. When
   two do so equally, the one named first here.
3. A cell can be in double quotes. Then it can hold separators, line breaks and, written twice, double quotes. Lines end with CRLF
   or LF.
4. A row in which every cell is empty is skipped, wherever it is, and doesn't count.
5. The first row that isn't skipped is the header. When there is none, the file is refused: `no_header`.
6. The headings are looked up in data/column-names.csv ([data-files.md](data-files.md) says how to compare). The columns can come in any
   order.
   - A heading that isn't in the table: a warning, `unknown_column`, and the column is ignored. A column whose heading is empty is ignored
     without a warning.
   - A second column for the same field: the file is refused, `duplicate_column`.
   - No column for `ref`: the file is refused, `missing_column`. No other column has to be there.
7. A row with more cells than the header is wrong, `too_many_cells`, unless all the cells that are too many are empty. Nothing else in such a
   row is looked at, and for the other rows it is as if it weren't there. A row with fewer cells than the header is fine: the others
   are empty.

## 2. The cells

1. White space at both ends of a cell is dropped, and any white space inside it, line breaks and no-break spaces too, becomes one
   space.
2. A cell that then holds nothing, or only `-` or `n/a` in any mix of capitals, is empty.
3. An **empty cell says nothing**, as does a column that isn't there. A new customer then gets the value of the last column of the table in
   customer-record.md. A customer that is in the register keeps the value it has.
4. To take a value away, the cell says `<clear>`, in any mix of capitals. That works for `email`, `phone`, `vat_id`, `closed_on` and
   `parent_ref`, and a new customer then has no value there either. For another field it is wrong: `cannot_clear`.

## 3. The rows

The `ref` comes first. Spaces, dots and hyphens in it are dropped and letters made capitals. When it is wrong, the row has that one
problem and nothing else in it is looked at. The first of these that applies:

| Code | The `ref` |
| :-- | :-- |
| `required` | is empty or `<clear>` |
| `bad_ref` | isn't two letters and five digits |
| `unknown_branch` | begins with two letters that are no branch |
| `bad_check_digit` | has a check digit that doesn't fit ([branches.md](branches.md)) |
| `duplicate_ref` | was in an earlier row of this file already, whatever became of that row |
| `closed_branch` | is of a new customer, and its branch is closed |

A row changes a customer when its `ref` is in the register, and makes a new one otherwise.

**All rules below look at the record as it would be after the import**: what the cells say, laid over the customer in the register or over
the values of a new one. So a rule can make a row wrong through a value that the file doesn't mention. A customer in the register
with 60 days, for one, can't be turned into a private person without giving other terms in the same row.

Fields are independent, but for the ones that need others: the table names them. **When a field that is needed has an error in this
row, the field isn't looked at**, since we couldn't say anything sure about it. A field has one problem at most, the first that applies in
the order in which the table names them.

| Field | Needs | What it may be |
| :-- | :-- | :-- |
| `name` | | `required`. At most 60 characters, otherwise `too_long` |
| `type` | | `company` or `person`, in any mix of capitals, otherwise `bad_value` |
| `street` | | `required`. At most 60 characters, otherwise `too_long` |
| `postcode` | `country` | `required`. Spaces, dots and hyphens are dropped and letters made capitals. Then it must fit one of the country's shapes, whose own spaces and hyphens don't count for this, otherwise `bad_postcode`. It is stored as the shape has it: `8011ab` becomes `8011 AB` |
| `city` | | `required`. At most 40 characters, otherwise `too_long` |
| `country` | | `required`. A code or one of the names of data/countries.json, in any mix of capitals, otherwise `unknown_country`. One that we serve, otherwise `not_served` |
| `email` | `invoice_by` | Exactly one `@` with something before it. After it a domain: two or more parts with dots between them, each of digits, hyphens and letters from a to z or A to Z. No spaces anywhere. Otherwise `bad_email`. The domain is stored in small letters, and what is before the `@` as it is. When the record has no address but `invoice_by` is `email`: `email_needed` |
| `phone` | `country` | See below. One that can't be read isn't worth losing a customer for. It is a warning, `bad_phone`, and the cell counts as empty |
| `vat_id` | `type`, `country` | See below |
| `currency` | | `CZK`, `DKK`, `EUR`, `GBP`, `PLN` or `SEK`, in any mix of capitals, otherwise `bad_value`. The one that a new customer gets from its country isn't looked at |
| `credit_limit` | `type` | An amount (see below), otherwise `bad_amount`. At most 250,000 euros for a company and 5,000 for a person, otherwise `over_limit` |
| `payment_days` | `type`, `credit_limit` | `0`, `14`, `30` or `60`, and nothing else in the cell, otherwise `bad_value`. 60 only for a company with a credit limit of 5,000 euros or more, otherwise `terms_not_allowed` |
| `invoice_by` | | `email` or `post`, in any mix of capitals, otherwise `bad_value` |
| `customer_since` | | A date (see below), otherwise `bad_date`. Not later than today, otherwise `date_in_future` |
| `closed_on` | `customer_since` | A date, otherwise `bad_date`. Not before `customer_since`, otherwise `closed_too_early` |
| `parent_ref` | | See below |

**Amounts.** The decimal mark goes with the separator of the file. In a file with `;` it is a comma, and a point can stand between groups of
three digits. In a file with `,` or tabs it is a point, and a comma can stand between the groups. An amount is digits, with or without
such marks between the groups, and then maybe the decimal mark with one or two digits. With marks, the first group has one to three
digits and each other one three, and no mark is left out. A `€` in front or behind, with or without a space, is fine. Nothing else is, no minus
either. So `1.250` is 1,250 euros in a file with `;`, and wrong in a file with `,`.

**Dates.** `2026-03-07`, `07.03.2026`, `7.3.2026`, `07/03/2026` or `7/3/2026`: the day comes before the month, and the year has four
digits. It must be a day that exists.

**Telephone numbers.** In a number that begins with `+` or `00`, a `(0)` is dropped. Then spaces, dots, hyphens, slashes and round brackets
are. Then `00` at the start becomes `+`. A number without a `+` is a national one: when the country has a `trunk` digit and the number begins with
it, that digit is dropped, and `+` and the country's `calling_code` go in front. What we have then must be a `+` and 8 to 15 digits.

**VAT numbers.** Spaces, dots and hyphens are dropped and letters made capitals. When there is one,

- it begins with the `vat_prefix` of the country, otherwise `vat_country`,
- the rest fits one of the country's `vat_shapes`, otherwise `bad_vat_id`,
- and in two countries its digits are checked, otherwise `bad_vat_id`. Belgium: the last two digits are 97 minus the remainder of the first
  eight divided by 97. Poland: multiply the first nine digits by 6, 5, 7, 2, 3, 4, 5, 6 and 7 and add up. The remainder of the sum divided
  by 11 is the tenth digit. A remainder of 10 fits no number.

When there is none, a company in an EU country other than the Netherlands gets `vat_needed`: without it we'd have to charge
Dutch VAT.

**Parents.** `parent_ref` is written like a `ref`: spaces, dots and hyphens are dropped, and letters made capitals. When the record has one, the
first of these that applies:

| Code | The parent |
| :-- | :-- |
| `bad_ref` | isn't two letters and five digits. The check digit isn't looked at here: a wrong one gives a number that doesn't exist |
| `own_parent` | is the customer itself |
| `unknown_parent` | is neither in the register nor the `ref` of a row in this file. The row can come later in the file |
| `parent_has_parent` | has a parent. When the parent has a row in this file, its cell says so: with something in it other than `<clear>` it has one, with `<clear>` it has none, and when it is empty the register counts. This holds even when that row is wrong. When there is no such row, the register counts |
| `is_a_parent` | can be fine, but the customer is itself the parent of another one in the register, as it was before the import |
| `parent_rejected` | is new in this file, and its row was rejected |

A row counts here by its cleaned `ref`, also when something is wrong with that `ref`. When a number is in more than one row, the row of
the parent is the first one.

## 4. What becomes of it

- A row with an error is **rejected**: nothing of it goes in. A row that has only warnings goes in. All the problems of a row are reported, not
  the first alone, and the warnings of a rejected row too.
- When more than a fifth of the rows are rejected, the whole file is **refused**: `too_many_rejected`. Skipped rows don't count, and exactly a
  fifth is still fine.
- A refused file changes nothing in the register.
- A row that leaves the record as it was is **unchanged**, and `updated_on` stays. Every other row that goes in sets `updated_on` to
  today.
