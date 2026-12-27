# Hollowmere Hire API

The API behind the shop, the depots' screens and the tills of Hollowmere Hire, which hires out tools and machines. Python 3.9 or
later, standard library only.

```bash
python3 serve.py 8080                      # development, with demo records
HIRE_ENV=production python3 serve.py 8080  # with the production settings
python3 -m unittest discover -s tests -t .
```

The demo records are in `hire/seed.py`. All demo users share the password there.

| Path | What |
|---|---|
| `docs/api.md` | Every operation with its method and path |
| `docs/access-policy.md` | Who may do each operation |
| `docs/architecture.md` | The way of a request through the code |
| `config/` | Settings and access rules, shared and by environment |
| `hire/app.py`, `hire/middleware/` | The application and the steps before a route |
| `hire/access.py`, `hire/roles.py`, `hire/callers.py` | Rules, permissions and callers |
| `hire/routes/` | The handlers, one module per area |
| `hire/domain/` | Prices, dates, invoices, figures |
| `tests/` | Tests, with a small client in `tests/client.py` |
