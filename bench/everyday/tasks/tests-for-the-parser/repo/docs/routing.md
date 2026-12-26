# Routing

Every new case gets a team, and tags if it is plain what it's about. data/routing.json holds the rules, in this order:

1. The first rule that fits gives the team. A rule can name a `mailbox`, `words`, or both, and fits when the mail went to that
   mailbox and has at least one of the words in its subject or text.
2. Every rule that fits adds its `tags`, also after the team is settled.
3. If no rule gives a team, it's `office`.

Words are compared without regard to capitals and as whole words, so `lift` doesn't fit "lifting" or "shoplift". A word that
ends in `*` fits every word that begins like that: `leak*` fits "leak", "leaks" and "leaking".

`urgent_words` puts a case at the top of the list for the day. They are few on purpose: gas, flood, fire, smoke, locked out. When
everything is urgent, nothing is.

People move a case by hand when the rules were wrong. That is quicker than a perfect rule. If you move the same kind of case
three times, change the file and tell the others.
