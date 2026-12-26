# Upstreams

An upstream is an index that Skerry asks for what it doesn't have. The list is in `/etc/skerry/upstreams`, or in the file
that you give with `--upstreams`: a prefix and an address on each line.

```
# prefix        address
/pypi/          https://pypi.example-mirror.net/simple/
/pypi/files/    https://files.example-mirror.net/
/npm/           https://npm.example-mirror.net/
```

- A prefix starts and ends with a slash.
- The longest prefix that fits a request wins, wherever it stands in the file.
- What follows the prefix is added to the address. `/pypi/requests/` becomes
  `https://pypi.example-mirror.net/simple/requests/`.
- A path that fits no prefix gets a 404 from Skerry itself.
- A `#` starts a comment.

The file is read once, at start.

## When an upstream is slow or down

Skerry tries again after a status of 408, 425, 429, 500, 502, 503 or 504, and after a connection that fails. The pause
doubles with each try, and a little is added by chance so that many machines don't come back at the same moment. Any other
status is an answer, and is passed on.

If all tries fail, the client gets a 502 with a line that says why. An object whose time in the store is up is not served
in its place. When you would rather have an old one than none, set `cache.offline` until the index is back.

## Two indexes for one kind of package

Skerry never mixes indexes: one prefix has one upstream. If you have an index of your own beside the public one, give each
a prefix, and tell the client about both. With pip, that is `index-url` for one and `extra-index-url` for the other. Think
about names that exist in both, since the client takes the higher version, whoever published it.
