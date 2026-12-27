# What an import reports

*Agreed with [import-rules.md](import-rules.md). tradebook/importer.py and report.py do it.*

## The function

`tradebook.importer.import_file(data, store, today)` takes the bytes of a file, a `Store` and a `date`. It changes the
store in memory and leaves the saving to the caller. It returns a dict:

| Key | What it holds |
| :-- | :-- |
| `status` | `imported` or `refused` |
| `rows` | How many rows were read: those after the header that weren't skipped. 0 when the file was refused for its encoding or its header |
| `created`, `updated`, `unchanged` | Lists of customer numbers, in the order of the file. All three are empty when the file was refused |
| `rejected` | How many rows were rejected |
| `problems` | A list of problems, as below |

## A problem

A dict with six fields:

| Field | What it holds |
| :-- | :-- |
| `line` | The line of the file on which the row begins. The first line is 1, and skipped rows and line breaks inside quotes count, as in any text editor. 0 for a problem of the whole file |
| `ref` | The customer number of the row, cleaned, when it is two letters and five digits. Otherwise empty, and always empty for `too_many_cells` |
| `column` | The name of the field, as in customer-record.md. For `unknown_column`, `too_many_cells` and problems of the whole file it is empty |
| `severity` | `error` or `warning`: data/problem-texts.csv says which code is which |
| `code` | The code |
| `value` | What the cell of that column holds, with white space cleaned as in section 2.1 of the rules and otherwise as in the file, so `-` stays `-`. An empty string when the column isn't there or the row is too short. For `unknown_column` and `duplicate_column` it is the heading, cleaned in the same way, and for `too_many_cells` it is empty |

Which line, and what else is special:

- `encoding`, `no_header` and `too_many_rejected` are problems of the whole file. The value of `too_many_rejected` is like `7/30`: seven rows of
  thirty.
- `unknown_column`, `duplicate_column` and `missing_column` are on the line of the header. The column of `duplicate_column` is the field that is
  there twice, and that of `missing_column` is `ref`. A file can have several of them, and all are reported.

**Order.** By line. On the line of the header, in the order of the columns of the file, with `missing_column` last. In a row, in the order
of the fields in customer-record.md.

## The command

```bash
python3 -m tradebook --store data/customers.json import samples/hamburg-2026-01.csv --report report.csv
```

| Option | What it does |
| :-- | :-- |
| `--report FILE` | Writes the problems to a file. Without it they aren't written |
| `--dry-run` | Does everything but save the store |

It prints one line of JSON on stdout, with these keys: `status`, `rows`, `created`, `updated`, `unchanged`, `rejected`, `errors`, `warnings`.
All but the first are numbers: the last two count the problems by severity.

It ends with 0 when every row went in, with 1 when the file was imported but rows were rejected, and with 2 when it was refused.
The store is saved when the file was imported.

## The report file

Branch people open it in a spreadsheet, so it is made for that:

- UTF-8 with a byte order mark, `;` between the cells, CRLF at the end of each line, quotes only where they are needed.
- The header is `line;ref;column;severity;code;value;message`. Each problem is one row, in the order above. The message is the text of the
  code in data/problem-texts.csv.
- The file is there even when there are no problems, with the header alone.
- A value that begins with `=`, `+`, `-` or `@` would be a formula for the spreadsheet, and it comes from outside. It gets a `'` in
  front.

## An example

With an empty register, on 7 March 2026, this file

```
Kundennr.;Firma;Straße;PLZ;Ort;Land;Tel;USt-IdNr.;Kreditlimit;Sachbearbeiter
hb 0001-2;Tischlerei Osterkamp;Fährweg 9;20457;Hamburg;Deutschland;040/3178-220;DE811234567;2.500,00;Tjark
HB00025;Malerbetrieb Quast;Am Sande 4;2145;Lüneburg;DE;=1+1;DE811 234 575;1250.00;Tjark
```

gives

```
line;ref;column;severity;code;value;message
0;;;error;too_many_rejected;1/2;More than a fifth of the rows are wrong. Nothing was imported.
1;;;warning;unknown_column;Sachbearbeiter;We don't know this heading. The column was ignored.
3;HB00025;postcode;error;bad_postcode;2145;This is no postcode of that country.
3;HB00025;phone;warning;bad_phone;'=1+1;We couldn't read this telephone number. It was left out.
3;HB00025;credit_limit;error;bad_amount;1250.00;This is no amount as this file writes them.
```

and a result whose `status` is `refused`, with 2 `rows` and 1 `rejected`: one row of two is more than a fifth. The first row is fine, and its
telephone number would have become `+49403178220`.
