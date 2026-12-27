# The code on a pack

Every pack that we buy has a square code. It is a string of fields, one straight behind the other. Each field starts with an
identifier of two or three digits, which says what follows. No identifier is the start of another one.

| Identifier | Field | What follows |
| :-- | :-- | :-- |
| `01` | Article number | always 14 digits |
| `11` | Day it was made | always 6 digits, `YYMMDD` |
| `17` | Use-by date | always 6 digits, `YYMMDD` |
| `10` | Lot | 1 to 20 characters |
| `21` | Serial number | 1 to 20 characters |
| `30` | Pieces in the pack | 1 to 8 digits |
| `240` | Maker's reference | 1 to 30 characters |
| `710` | Price list number | 1 to 20 characters |

Characters are letters, digits and `-`, `.`, `/` and `_`. Capitals and small letters are different: lot `b12` is not lot
`B12`.

## Where a field ends

- A field that always has the same length ends when it has that length. The next one starts straight behind it.
- The others end at the **separator**, which is the character with the number 29, or at the end of the code. Nothing else ends
  them.
- A separator that stands between two fields without being needed, such as behind a field of a fixed length, or at the start or the
  end of the code, has no meaning.

The makers choose the order of the fields, and which fields they print, each once at most. Nothing is ever guessed: what stands
inside a field belongs to that field, whatever it looks like.

Two examples, with the separator written as `<29>`:

| Code | What it says |
| :-- | :-- |
| `010401234500001817270430103F88K<29>2150071` | article 04012345000018, use by 30 April 2027, lot 3F88K, serial number 50071 |
| `10A-7<29>0104012345000018<29>17280200` | lot A-7, article 04012345000018, use by 29 February 2028 |

## Dates

The years are 2000 to 2099. A use-by date with the day `00` is the last day of the month.

## Codes that can't be read

A code can't be read when it has an identifier that isn't in the table, when a field has another length or other characters than
the table says, or when a date isn't in the calendar. Such a pack is put aside whole, also when the rest of its code is fine.
