# Sessions

How members stay signed in, from release 9.0 on. Until then every session was a cookie. The phone app never got on
with that, so sessions become tokens, for the web app too.

## 1. The two tokens

1.1. Signing in starts a session and gives the client two tokens. It sends the access token with every request, as
`Authorization: Bearer <token>`. That one is good for 10 minutes. With the refresh token it gets the next pair.

1.2. A refresh token works once. Using it gives a new pair, and the old one is used up. The database has the SHA-256
of a refresh token, never the token.

1.3. A refresh token is good for 14 days. A session ends 60 days after the member signed in, however often it was
refreshed: after that no refresh token of it is good, and the member signs in again.

1.4. When a refresh token that is used up comes a second time, two parties have it, and one of them stole it. The
session ends at once, so that the token that replaced it is worth nothing either. There is no grace period: a client
that lost the answer to its refresh has to sign in again.

## 2. Requests

2.1. An access token is signed with our key (`docs/security.md`) and made for this purpose alone. Nothing else that we
sign is accepted in its place.

2.2. The token says who somebody is. What they may do is looked up for each request: a new role counts from the next
request on, and a member who was deactivated is turned away from the next request on, whatever tokens they still have.

2.3. When a request has an `Authorization` header, that header alone counts, even if a cookie comes with it. If it is no
good, the answer is 401.

2.4. Otherwise an access token can't be taken back. When its session has ended, it stays good until it runs out. We
accept these 10 minutes.

## 3. The end of a session

3.1. Signing out is for whoever is signed in: the request needs an access token that is still good, or a cookie. With a
cookie it ends that session, otherwise the one of the refresh token in the body. It isn't checked whose token that is.

3.2. Signing out everywhere ends all sessions of the member, and so does a new password, whether it was changed by the
member or reset with a link. That goes for sessions of both kinds.

3.3. A member sees their token sessions as a list: when each began and when it ends at the latest.

3.4. The nightly purge deletes a session a week after it has ended or its last refresh token has run out.

## 4. The way over

4.1. Nobody gets a new cookie from release 9.0 on. A cookie session from before goes on as it was, with its CSRF
token, until it ends 30 days after its sign-in.

4.2. A client that has a cookie can trade it in: `POST /session/exchange`, a write like any other, answers with a pair
of tokens. The cookie session is over then, and the token session counts from the day on which the member signed in
for the cookie.
