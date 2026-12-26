# Uploads

People send four kinds of files. Three are tables, and a document can be anything on paper.

| Kind | Who sends it | Form | What happens |
| :-- | :-- | :-- | :-- |
| `readings` | Caretakers, the reading service | commas, decimal point | Readings are added; one of the same meter and day is replaced |
| `tenants` | The letting office | commas | The file is the whole list. Whoever isn't in it has moved out today |
| `tariffs` | Suppliers | semicolons, decimal comma, remarks | Prices are added; one of the same kind and first day is replaced |
| `documents` | Anybody with the role | PDF, PNG or JPEG | It is kept as it is |

## What a table looks like

The text is UTF-8, with or without a byte order mark, and with line ends of any system. The first line that isn't blank is the header. Every other line that isn't blank is a row. Columns can be in any order, capitals in their names don't matter, and we skip columns that we don't know. In `readings` and `tenants` a cell can be in quotes, and a comma or a line end between the quotes is part of the cell. The number of a line counts every line end in the file.

A line is blank if there is nothing in its cells but spaces and tabs: spreadsheets like to end a table with some lines of `,,,`. In a tariff sheet, a line that starts with `#` is a remark and counts as blank too. Blank lines can be anywhere, before the header as well.

## Readings

| Column | |
| :-- | :-- |
| `meter` | The number of a meter at this site |
| `read_on` | The day, as in `2026-11-30`, not later than today |
| `value` | What the meter shows, in kWh or cubic metres, with up to three places |
| `note` | May be left out. `replaced` marks the first reading of a new meter that began at zero; other notes are for people |

A meter has one reading a day. Without `replaced`, a value can't be lower than the one before it.

The answer is `{"rows": 28, "first": "2026-11-29", "last": "2026-11-30"}`: how many readings came in, and their first and last day.

## Tenants

| Column | |
| :-- | :-- |
| `unit` | The unit, as the meters have it. Each unit is in the file once at most |
| `name` | The name on the statement. Another name than before is another tenant |
| `moved_in` | The day |
| `email` | May be left out or empty |

The answer is `{"rows": 14, "new": 1, "left": 1}`: the units in the file, the tenants who are new, and those who have moved out.

## Tariffs

| Column | |
| :-- | :-- |
| `kind` | `power`, `heat` or `water` |
| `valid_from` | The first day of the price. It is the same in all rows of a sheet |
| `unit_price` | Euros for a kWh or a cubic metre, with up to four places |
| `monthly_fee` | Euros for a meter and month, with up to two places |

The answer is `{"rows": 2, "valid_from": "2026-11-01"}`.

## Documents

The name comes in the header `X-File-Name`. The answer is `{"rows": 1, "document": 118}`, with the number under which the document can be fetched.

## The order of the checks

A file is checked in this order, and the first thing that is wrong is the answer.

| | What is checked | Status and code |
| :-- | :-- | :-- |
| 1 | The token | 401 `not_signed_in` |
| 2 | The role | 403 `not_allowed` |
| 3 | The site | 404 `unknown_site` |
| 4 | Whether the site is closed | 409 `site_closed` |
| 5 | The type of the file | 415 `wrong_type` |
| 6 | Its size | 413 `too_large` |
| 7 | The encoding of a table | 422 `not_utf8` |
| 8 | Whether there is anything in it: a table needs a row below its header, a document at least one byte | 422 `empty_file` |
| 9 | The header of a table | 422 `wrong_header` |
| 10 | The rows, from the top | 422 `bad_row`, with the line |

A file that is refused changes nothing at all but the import log.

## The import log

An upload that got as far as check 4 has an entry in the log, whether it was accepted or refused: the time, the kind, the person, the outcome, and either the number of rows or the code and the line. The line is null where the fault isn't in one line. The caretakers look there in the morning to see what became of the night import.
