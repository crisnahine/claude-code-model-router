# Standard replies

data/templates/ has the replies that we send again and again. The name of the file is the name of the reply.

A place to fill in is a name in double braces, such as `{{first_name}}`. These are known:

| Name | What stands there |
| :-- | :-- |
| `first_name` | The first word of the sender's name. "neighbour" when there is no name |
| `number` | The number of the case |
| `subject` | The subject of the case |
| `answer_by` | The last day for our first answer, as "Monday 9 November" |
| `team` | "the repairs team", "the rents team" or "the office" |

A name that isn't in the table is an error, so that no resident ever reads `{{firstname}}`.

We write to neighbours, not to customers. Say what happens next and when. Never promise a day that a contractor hasn't confirmed.
`closed` always tells people that they can simply answer the mail if the matter isn't settled.
