# The scanners

| Scanner | Where | Since |
| :-- | :-- | :-- |
| Tallis 4 | gate | September 2026 |
| Tallis 4 | cold room | September 2026 |
| Pictor desk scanner | office, for single packs | 2024 |

A scanner sends the code as it is printed on the pack, with every character of it, and wraps it up in its own way:

- All of them start with three characters that name the kind of code: `]d2` for the square code of a pack, `]C1` for the long
  bar code that some makers still use. What follows is the same for both.
- The Tallis sends the character with the number 2 before all that and the character with the number 3 behind it.
- The Pictor sends a carriage return at the end, and a line feed if somebody has set it up afresh.

The wrapping is no part of the code.

The Merle hand scanners, which we had up to August 2026, sent letters, digits and punctuation only, and dropped anything else
they found in a code.
