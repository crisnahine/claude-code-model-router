# The API for clients

JSON in, JSON out. An error is `{"error": "<text>"}` with a fitting status. Times are UTC, such as
`2026-11-03T10:15:00Z`.

| Request | What it does |
| :-- | :-- |
| `POST /sign-in` `{email, password}` | A pair of tokens: `{access_token, refresh_token, expires_in}`, in seconds |
| `POST /session/refresh` `{refresh_token}` | The next pair, in the same form |
| `POST /session/exchange` | Trades a cookie for a pair, in the same form |
| `POST /sign-out` `{refresh_token}` | Ends the session. With a cookie it needs no body |
| `POST /sign-out-everywhere` | Ends all sessions of the member |
| `GET /sessions` | The member's token sessions |
| `GET /me`, `POST /me/password` `{old, new}` | The member, and a new password for them |
| `POST /password-reset` `{email}` | A mail with a link |
| `POST /password-reset/<link>` `{new}` | A new password for whoever has the link |
| `GET /me/calendar-link` | A new address of the member's calendar |
| `GET /calendar/<link>.ics` | That calendar, for calendar programs |
| `GET /rooms`, `GET /rooms/<id>/day/<YYYY-MM-DD>` | The rooms, and what is booked on a day |
| `GET /bookings`, `POST /bookings` `{room, starts_at, ends_at}` | The member's bookings to come, and a new one |
| `DELETE /bookings/<id>` | Cancels one |
| `GET /invoices` | The member's invoices |
| `POST /members/<id>/deactivate`, `POST /members/<id>/role` `{role}` | For managers |
| `POST /invitations` `{email, plan}` | For managers |
| `POST /invitations/<link>` `{name, password}` | An account for whoever was invited |

A client gets 401 when it isn't signed in or its access token has run out. It then refreshes, and signs in when that
gets a 401 too. More than 120 requests a minute get a 429, counted for each member, or for each address when nobody
is signed in.
