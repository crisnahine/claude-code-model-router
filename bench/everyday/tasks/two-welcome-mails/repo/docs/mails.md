# The mails

| Kind | When | Its own rules |
| :-- | :-- | :-- |
| `welcome` | A customer signs up. Who closes the account and signs up again gets another one. | |
| `order_shipped` | A parcel is on its way. An order in two parcels gives two mails. | |
| `parcel_waiting` | A parcel waits at the pick-up point. The shop asks for this mail once a day until it is fetched, with the same text each time. | |
| `password_link` | A customer asks for a new password. | The link works for an hour. Once the hour is over, the mail must not go out any more: it expires. |
| `newsletter` | Once a month. | Not for a customer who opted out, also when that happened after the newsletter was put in the queue: it is skipped. |

The text of a mail is made when it is put in the queue, from the files in `postroom/texts/`. The first line of a file is
the subject.
