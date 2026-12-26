# Cases

A case is one matter that somebody wrote to us about, with every mail, reply and note on it.

| Field | What it holds |
| :-- | :-- |
| `number` | `WH-` and digits. Given once, never again, also when the case is taken out of the store |
| `subject` | The subject of the first mail, without `Re:`, `Fwd:` and the like |
| `sender`, `address` | Name and address of the person who wrote first |
| `mailbox` | The mailbox they wrote to |
| `received` | When the first mail came in, local time, to the minute |
| `status` | `open`, `waiting` or `closed` |
| `team` | `repairs`, `rents` or `office` |
| `tags` | Any number, in small letters, no spaces or commas |
| `messages` | All that was said, oldest first. Each has `at`, `kind`, `by` and `text` |

The `kind` of a message is `mail` when it came from outside, `reply` when we wrote it, and `note` when it is for ourselves.

## Statuses

- **open**: it is our turn.
- **waiting**: we have answered and wait for the resident or for a contractor. A new mail makes the case open again.
- **closed**: done. A mail within 30 days opens the case again. After that it makes a new one.

## Tags

Anybody can make up a tag. These are in use all the time: `heating`, `water`, `lift`, `damp`, `keys`, `noise`, `rent`,
`move-out`, `complaint`. `closed-block` marks the homes in Alder Court that are empty until the works there are over.

## How a search looks at a case

`pigeonhole/match.py` takes the `Query` that the search box gives it ([search.md](search.md)).

| Field of the term | A case fits when |
| :-- | :-- |
| `text` | the value is in the subject or in one of its messages, notes too |
| `from` | the value is in the sender's name or address |
| `to` | the value is in the address of the mailbox |
| `tag` | it has exactly this tag |
| `status` | it has this status |
| `before` | it came in on an earlier day |
| `after` | it came in on this day or later |

Capitals make no difference. The order is `newest` or `oldest` by the time at which the case came in. `waiting` puts those first
whose last mail from outside is the longest ago and hasn't been answered, and then all the others, the newest first.
