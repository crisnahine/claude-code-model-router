# Security

## Passwords

`auth/passwords.py` keeps a salted PBKDF2 hash. We never write a password down, not even for a moment, and a wrong
password and an unknown address get the same answer in about the same time.

## What we sign

`auth/signing.py` signs a small set of facts with our key and a time at which it runs out. Whoever has the text can read
it, but not change it. We use it where we don't want a row in the database for something that a member carries around:

| Purpose | Who has it | Good for |
| :-- | :-- | :-- |
| `reset` | Whoever forgot their password, by mail | 2 hours |
| `invite` | A guest whom a manager invited, by mail. `sub` is the invitation | 7 days |
| `calendar` | A member's calendar program. Members hand it on to assistants and to family | 1 year |
| `access` | The apps, from release 9.0 on (`docs/sessions.md`) | 10 minutes |

All of them are signed with the same key. `signing.read` checks the signature and the time and no more. What a text was
made for is in its `purpose`, and whoever reads one checks that it is the purpose they expect.

## Logs

What lets somebody in stays out of every log: passwords, cookies, CSRF tokens, signed texts and tokens of any kind. The
log goes to an outside company that searches it for us, and their staff can read it.

## Cookies

The cookie `alderwick_session` is `HttpOnly`, `Secure` and `SameSite=Lax`. A write that comes with it needs the
session's CSRF token in the header `X-CSRF-Token`. A request that shows who it is by a header of its own needs none,
since no other website can make a browser send that.
