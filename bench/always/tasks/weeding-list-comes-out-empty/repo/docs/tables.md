# Tables

| Table | One row for |
| :-- | :-- |
| `branches` | A branch, by its three-letter code |
| `titles` | A title with its call number. `keep` is 1 for what we never weed |
| `copies` | A copy of a title: its barcode, its home branch, the day we bought it and where it is now (`status`) |
| `loans` | A loan, also when it is over. `returned_on` is empty while the book is out |
| `holds` | A hold, also when it is over. `copy_id` is set for a hold on a copy, `title_id` for a hold on a title, and never both |

Days are text in the form 2026-11-30. A copy's `status` is `on shelf`, `on loan`, `set aside`, `missing` or `withdrawn`.

Numbers and barcodes are never given out again. A withdrawn copy keeps its row, with its loans.
