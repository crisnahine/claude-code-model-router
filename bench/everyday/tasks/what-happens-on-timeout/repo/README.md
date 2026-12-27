# Lido

The booking and shop backend of Brinefold Baths: four pools, a sauna and a swimming school. The web shop, the kiosks at the
doors and the members' app all talk to it over HTTP and JSON.

- `lido/routes/` takes the requests apart and builds the answers.
- `lido/services/` holds what the business does: orders, memberships, courses, gift cards.
- `lido/payments/` talks to our two payment providers, Monteveil and Cardanell.
- `lido/jobs/` is the work that happens later, picked from the table `jobs` by `python3 -m lido.jobs.runner`.
- `config/` has the settings, `db/schema.sql` the tables.

Start reading in [docs/architecture.md](docs/architecture.md). [CONTRIBUTING.md](CONTRIBUTING.md) has the house rules.

## Run it

```bash
python3 -m unittest discover -s tests
LIDO_ENV=staging LIDO_DSN=postgresql://localhost/lido python3 -m lido.web.server 8080
```

It needs Python 3.9. The tests need nothing else; the server needs `psycopg2`. Production sets `LIDO_ENV=production`.
