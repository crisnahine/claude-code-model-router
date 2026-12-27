# Between tablet and server

Lines of JSON in UTF-8, over TCP on port 7450.

| The tablet sends | The server answers |
| :-- | :-- |
| `{"do": "hello", "candidate": "24117"}` | `{"paper": "B2 Writing, December 2026", "items": ["1a", "1b"]}` |
| `{"do": "answer", "item": "1a", "text": "although"}` | `{"noted": "1a"}` |
| `{"do": "hand_in"}` | `{"handed_in": 6}`, with the number of answers in the archive. This can take a while, and other lines can come before it |
| `{"do": "ping"}` | `{"pong": true}` |

A request that can't be done gets `{"error": "..."}`, and the connection stays. The tablet sends an answer whenever the
candidate stops typing for a moment, always with the whole text of the item. It shows "handed in" when it has the number.
A tablet that lost its connection says hello again. If the candidate was handing in, it sends `hand_in` again too.
