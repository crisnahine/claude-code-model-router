# The web service

`oarlist/web.py` is a WSGI application for the members' page. The site's server starts it and lets only signed-in
secretaries through. It answers in JSON, in UTF-8.

| Address | Answer |
| :-- | :-- |
| `GET /members?q=WORDS` | The list of members that the search finds, as objects like those of `find --json`. `former=1` adds former members. |
| `GET /members/NUMBER` | One such object, or 404. |
| `GET /gate/CODE` | `{"opens": true}` or `{"opens": false}`. |

`web.App(folder)` reads the register once, when it starts. The site starts it anew after each import.
