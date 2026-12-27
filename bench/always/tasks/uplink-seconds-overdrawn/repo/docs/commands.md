# Commands

    uplink [--book FOLDER] COMMAND

The folder is `book` unless it's given, and it's made when it isn't there. A day is written 2026-12-03 and is a day in UTC.
Seconds are whole numbers.

| Command | What it does | What it prints |
| :-- | :-- | :-- |
| `ask MISSION DAY SECONDS` | Books seconds for a transmission on that day. | The number of the booking: `17` |
| `ask MISSION DAY SECONDS --ref REF` | The same. When there is a booking with this REF already, nothing is booked, and the number is that of the booking, whatever has become of it. | `17` |
| `sent NUMBER SECONDS` | Writes down how long the transmission really was. That can't be longer than what was booked, and the rest is free again. | `17 sent, 95 s` |
| `cancel NUMBER` | Gives a booking back that hasn't been sent. | `17 cancelled` |
| `day DAY` | Lists what is booked for a day, by number, without what was cancelled. | see below |
| `tidy` | Makes the folder small. When nothing else is going on, it has at most ten files after that, however many bookings there are. The other commands go on giving the same answers. | `tidy` |

The bookings of a day:

    17 tern 95 s sent
    18 petrel 120 s asked
    215 s of 600 s

The last line is the sum. A booking counts with what was sent, or with what was asked as long as it isn't sent.

`sent` and `cancel` may be given again with the same words, which changes nothing and prints the same.

| Exit code | When |
| :-- | :-- |
| 0 | It's done. |
| 2 | The command can't be understood, or there is no such booking, or it was sent with more seconds than were booked. |
| 3 | `ask`: there's not enough left of the day. It says `no room, 40 s are left on 2026-12-03`. |
| 4 | `sent` or `cancel`: it was sent or cancelled before, with other words. It says what: `17 is sent, 95 s` or `17 is cancelled`. |

What goes wrong is printed to the error output, the rest to the normal one.
