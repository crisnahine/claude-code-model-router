# Operations

Two servers, `lane-a` and `lane-b`, in the cellar of the Harbour Baths, with a load balancer before them. One is active, the
other waits. Each runs one process of Lanebook, which answers one request after the other. That is enough: the busiest hour
of 2026 had 1,900 requests.

## The load balancer

It asks `/health` on both servers every two seconds. A server that gives anything other than 200 three times in a row gets
no more requests, until it gives 200 again. When neither gives 200, the kiosks show "Please pay at the desk".

## What Lanebook depends on

| Dependency | What it does for us | When it's away |
| :-- | :-- | :-- |
| `database` | The SQLite file on the server's own disk | Nothing works |
| `turnstiles` | The controller of the gates in all three halls | Passes can't be checked in. The desk opens the side gate |
| `payments` | Corvale, the host of our card terminals | No sale. The desk takes cash, the kiosks can't |
| `mail` | Fennick, the relay for confirmations | Mails wait in the table `outbox` and go out later |
| `lockers` | The new lockers, from February 2027 on | Not in use yet |

Corvale's host is the one that hurts. When it is overloaded it takes the connection and then says nothing, sometimes for
minutes. The controller of the turnstiles does the same while it restarts, which takes it about 40 seconds.

`python3 -m lanebook doctor` asks all of them, one after the other, and waits as long as it takes. Stop it with Ctrl-C when it
doesn't go on: the last name on the screen is the one that hangs.

## A release

1. `python3 -m unittest discover -s tests -t .` on your machine.
2. Copy the folder to the server that waits, and start it there with `python3 -m lanebook serve`.
3. `python3 -m lanebook release http://lane-b:8064` asks `/health` every two seconds, for a minute at most. It ends with 0 when
   the new version is ready.
4. Turn the load balancer over to it, and stop the old process with SIGTERM. It must be gone within five seconds, or systemd
   kills it, and then the write-ahead log of SQLite stays behind.

We release on Tuesdays after nine in the evening, never on the day before a holiday.

## The evening of 19 November

From 18:10 to 20:05 nobody could pay by card. The kiosks printed "error 500" on every sale, and `/health` was green the whole
time, since all it says is that the process runs. A swimmer told us. We want the wallboard to tell us.
