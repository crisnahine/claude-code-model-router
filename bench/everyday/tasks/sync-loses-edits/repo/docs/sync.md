# The sync

Hollinbeck Farm Vets has two address books. The front desk has its own, and the vets have one on their phones for their
rounds. People change both all day. Every night at 2:30 `python3 -m bookbridge sync` brings them to the same.

In code that is `sync(desk, rounds, state)` in `bookbridge.sync`. It takes the two books and the state that the last sync
returned (`None` for the first one), and returns the new state and a report. A book is anything that does what
[books.md](books.md) says. The state is a dict that goes into a JSON file and comes back out of it before the next sync.

These are the rules. We went through them with the desk and with the vets, and both count on them.

## 1. What holds after a sync

Each person is one entry in each book. The desk's entry has everything, and the entry on the phones has as much of it as
the phones can keep (section 6). An entry keeps its ID in its book for as long as it is there, since the phones' call log
hangs on it: a sync changes entries in place.

## 2. Pairs and edits

A pair is an entry of the desk and an entry of the phones that are the same person. Only the sync knows the pairs.

An entry was *edited* in a book when a field differs from what that book had in it after the last sync. Nothing else is
an edit. Books report an entry whenever it was written, also when it was the sync that wrote it.

## 3. New entries

An entry that is in no pair is new. A new entry of the desk and a new entry of the phones are the same person when they
have an email address in common and neither of the two has one in common with any other new entry of the other book. They
become a pair. They are merged by sections 4 and 5, as if both had been empty after a last sync: every field with
something in it counts as edited, and one that is empty doesn't.

Every other new entry is copied to the other book. That goes for two people at a farm who share its address too. A copy
too many is easy to delete, and two people in one entry can't be told apart again. Entries that are in a pair already,
and entries within one book, are never put together.

## 4. Texts: name, farm, town, notes

Each field is looked at by itself. If one book has an edit of it, that edit goes to the other book, also when it made the
field empty. If both have, the later edit wins, by the times that the books give in `changed`. The desk's wins when they
were made in the same second.

## 5. Lists: phones, emails, tags

Each item is looked at by itself, also when both books have edits of the list. What was added in either book is added,
and what was removed from either is removed. The new list is the desk's, in the desk's order, without what was removed on
the phones, and after it what was added on the phones, in their order.

## 6. What the phones can't keep

The phones keep the first 160 characters of the notes and the first three numbers. The desk keeps the rest. That a phone
has less is no edit: a note or a number is never lost at the desk because a phone had no room for it.

If somebody edits a note on a phone, that is an edit like any other, and the desk gets the note as it is on the phone. If
somebody removes one of the three numbers there, it goes at the desk too, and the phone gets the desk's next one in its
place. A number that was added on a phone comes last in the desk's list, and can so fall out of the first three.

## 7. Deletions

- Deleted in both books: the pair is forgotten.
- Deleted in one, and not edited in the other since the last sync: it is deleted there too.
- Deleted in one and edited in the other, whichever came first: the edit is worth more, and the entry comes back. It is
  put back as it was in that book after the last sync, with the edits of the other book in it, by the rules above. It gets
  a new ID there and stays paired.

## 8. Entries that a book refuses

A book can refuse to change or delete an entry: `Locked` while somebody has it open, `Stale` when it changed after the
sync had read it. The sync goes on with the others and leaves that pair for the next sync, which has to do all that this
one couldn't, whether or not the entry changes in the meantime. No edit and no deletion gets lost by that.

The desk's entry is always written first. When the desk refuses, the entry on the phones stays as it is for this time: a
number that was just added there may not fit any more once the phones have the merged list, and nobody else has it yet.

The next sync takes up a pair that was left like this:

- When the desk refused, or when a deletion was refused, nothing was done. For this pair the last sync is still the one
  before.
- When only the phones refused a change, the desk has the phones' edits already, so they count as edits no more. What the
  phones haven't got yet still counts as an edit of the desk.

## 9. Work during a sync

A sync can take minutes, and people go on working. Whatever they add, edit or delete after the sync has read the book is
taken up by the next sync at the latest.

## 10. A token that has expired

A book remembers deletions for a while only. When it refuses a token as too old, the sync reads that book from the start.
It isn't a first sync. The pairs still hold, and an entry of a pair that is no longer in the book was deleted.

## 11. Nothing to do

When neither book was changed since a sync that left nothing over, the next sync writes nothing to either.

## 12. State files

A state file outlives versions of this program. `fields` in a pair is what the person's entry held after the last sync,
all of it, as the desk keeps it.
