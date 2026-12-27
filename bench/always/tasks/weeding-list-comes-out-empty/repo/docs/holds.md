# Holds

A reader who wants something that isn't on the shelf in front of them places a hold.

- **On a title.** The usual case since release 0.9. The reader gets the first copy that comes free, whichever branch it
  belongs to.
- **On a copy.** For the few cases where it has to be that one: volume 3 of a set, a signed copy, the large print
  edition that shares a title with the ordinary one. Until release 0.9 every hold was of this kind.

A hold says at which branch the reader picks the book up.

| Status | Meaning |
| :-- | :-- |
| `waiting` | No copy has come free yet |
| `ready` | A copy is set aside at the pickup branch, and the reader was told |
| `collected` | The reader has it. Done |
| `cancelled` | The reader doesn't want it any more. Done |
| `lapsed` | It stood ready for ten days and nobody came. Done |

When a copy comes back, the hold that has waited longest gets it: of those on that copy and those on its title, the one
with the earliest day, and the lower number on the same day. `holds.next_for` picks it. The copy is then `set aside`
until the reader comes or the hold ends.
