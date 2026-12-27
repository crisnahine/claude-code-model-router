# The encoder box

`box.open()` promises a session. It takes between half a second and ten, and it fails when the box is busy with itself.

A session has:

| Call | What it does |
| :-- | :-- |
| `encode(bytes, format)` | Promises the encoded bytes. `format` is `mp3`, `opus` or `aac`. |
| `check()` | Promises `true` if the session is still good. A session that was left alone for a while often isn't: the answer is then `false`, or an error, or it doesn't come at all. |
| `close()` | Promises to end the session. That can take a second or two. It can fail, and then the session is gone all the same. |

A session does one thing at a time. If it is asked for a second while the first isn't done, the sound of both is ruined.

## The licence

We have a licence for four sessions. The box counts a session from the call of `open()`. It stops counting it when the promise of
its `close()` has settled, whether that went well or not, or when the promise of `open()` has failed. As soon as it counts one more
than four, it ends all of them, the live ones too. That happened on 21 and on 26 November, both times while the night's work was on and a
fourth partner joined.
