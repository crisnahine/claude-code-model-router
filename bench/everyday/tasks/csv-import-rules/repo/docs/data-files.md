# The tables in data/

| File | What it holds | Who keeps it |
| :-- | :-- | :-- |
| `countries.json` | Countries: names, currency, telephone, forms of postcodes and VAT numbers | Finance |
| `branches.csv` | Branches, open and closed | Finance |
| `column-names.csv` | Headings that we have seen in files, and the field that each stands for | IT |
| `problem-texts.csv` | The codes of an import's problems, with their texts | IT |
| `customers.json` | A small register to try things on. The real one isn't in this repository | nobody |

The code reads them when it needs them. A change of a table needs no change of the code.

## countries.json

| Key | What it is |
| :-- | :-- |
| `code` | Two letters, as in ISO 3166 |
| `names` | The names we accept for it |
| `served` | Whether we deliver there |
| `eu` | Whether it is in the EU |
| `currency` | Its currency |
| `calling_code` | Without the `+` |
| `trunk` | The digit that starts a national telephone number and falls away in an international one, or null |
| `postcode_shapes` | The forms of its postcodes |
| `vat_prefix` | The two letters that start its VAT numbers. Greece has `EL` |
| `vat_shapes` | The forms of what comes after the prefix |

In a **shape**, `9` stands for a digit, `A` for a letter from A to Z and `X` for either. Any other character stands for itself.
A country has more than one shape where its codes come in more than one form: a British postcode can be `M1 1AE` or `SW1A 1AA`.

## column-names.csv

Two columns, `heading` and `field`. When you compare a heading with the table, only its letters and digits count, and capitals don't
matter: `E-Mail`, `e mail` and `EMAIL:` are the same heading.
