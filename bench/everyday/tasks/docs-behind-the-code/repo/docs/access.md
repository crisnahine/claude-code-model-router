# Access

Three questions decide whether a request is answered, in this order.

1. **Where does it come from?** The address must be in one of the networks that you let in, and in none of those that you
   keep out. If it is in both, it stays out. The answer to anybody else is a 403.
2. **Has the address sent too many unknown tokens?** Then it is shut out for a quarter of an hour after its last try. A
   token that is known sets the count back.
3. **Who is it?** A request with a token must have a known one, or it gets a 401. Whether a request without a token is
   answered depends on `access.anonymous_read`.

Networks can be single addresses or ranges, for IPv4 and IPv6:

```ini
[access]
allow = 10.20.0.0/16, 2001:db8:20::/48
deny = 10.20.99.0/24
```

## Tokens

The token file has a name and a token on each line. The name is for you, so that you can tell whose token it is.

```
# name          token
build-linux     u3Zt0kPq9rVwY2nB
build-mac       Jx7cM4sLd8HgT1fE
```

Make a token with `openssl rand -base64 24`, and let only the user `skerry` read the file. To take a token back, delete
its line and run `skerry reload`.

## What Skerry doesn't do

It has no TLS of its own. Put a web server in front of it if clients come over a network that you don't trust, and set
`server.base_url` to the address that they use. The web server has to pass on the `Authorization` header. Note that all
requests come from the address of the web server then, so networks no longer tell your clients apart.
