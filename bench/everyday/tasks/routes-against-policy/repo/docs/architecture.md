# How a request is answered

`serve.py` turns an HTTP call into a `hire.http.Request` and hands it to `hire.app.App.handle`. The app answers with a
`Response`, or with the response of an `HttpError` that was raised on the way.

1. **Middleware.** The steps in `hire/middleware/` run in the order of `MIDDLEWARE` in `hire/app.py`, before the route is known.
   The first one finds out who is calling and sets `request.caller`. Later ones may refuse the request by its path and method.
2. **Route.** `hire.routing.Router` takes the first route that fits method and path. Routes are registered by the modules in
   `hire/routes/`, one group per area.
3. **Rule.** `hire.access.enforce` checks the rules of the route. They come from `config/access.json` and the access file of the
   environment, from the handler, or from the group, in that order.
4. **Handler.** It checks what depends on the record or the caller, does the work and writes a line in the audit log for each
   change.

## Roles and permissions

`hire/roles.py` gives each role its permissions. `Caller.can` answers whether a caller has one, `Caller.need` insists on it, and
`Caller.must_own` holds a customer to their own records.

## Environments

`HIRE_ENV` is `development`, `staging` or `production`. `config/settings.json` and `config/access.json` hold for all three, and
the files with the environment's name replace single entries. We deploy the whole `config/` folder everywhere.

## Data

`hire/store.py` keeps the records in memory, one table per kind. The business rules in `hire/domain/` get plain records and know
nothing about requests or roles.
