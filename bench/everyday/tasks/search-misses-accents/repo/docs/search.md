# Searching for members

`find` on the command line and the search box of the members' page use the same search. Secretaries type what they
remember of a name, on whatever keyboard they have.

## What it searches

It looks at the first name, the surname and the town. It doesn't look at the e-mail address or the number.

Text is cut into words. A word is a run of letters and digits, and anything else ends it: `Anne-Lise O'Dell` has the
words Anne, Lise, O and Dell.

A member is found when **every** word that was typed is the beginning of some word of theirs. The words can stand in any
order. `dell ann` finds Anne-Lise O'Dell, `ell` doesn't.

Members who have left are only found with `--former` (`former=1` on the web). Whoever types no word at all finds nobody.

## Letters that count as the same

Names come from all over Europe and beyond, in Latin letters. When the search compares, how a name is written makes no
difference, in what was typed just as in the register:

- Capitals and small letters are the same.
- A letter with a mark is the same as the letter without it: á, à, â, ä and ą are all a, and č, ç and ć are all c. That
  holds for every letter and every mark, also for several marks on one letter, as in ễ. It makes no difference either
  whether letter and mark are one character or two: some clubs' computers send é as an e followed by the mark alone.
- These letters have no letter without a mark in Unicode's eyes, but people type them in another way:

  | Letter | Counts as |
  | :-- | :-- |
  | ß | ss |
  | æ | ae |
  | œ | oe |
  | ø | o |
  | ł | l |
  | đ, ð | d |
  | þ | th |
  | ı (the i without a dot) | i |

Nothing else counts as the same. A letter that isn't in the table and that Unicode doesn't take apart, such as ħ or ə, is
a letter of its own, just like a or b. And we don't guess at spellings: `mueller` doesn't find Müller, and `soeren`
doesn't find Søren.

## What it shows

The members come in the order of their numbers. Names and towns are shown as they stand in the register, character for
character.
