# Storefront services

Twenty-four small services behind the storefront, one folder each under `services/`, and the libraries they share
under `libs/`.

- `libs/service_base`: the request handler and job base classes, the app that routes requests and holds each handler to
  its deadline, and test fakes.
- `libs/retrying`: the base class of every client of another service, its retry settings and a helper that retries a
  whole call.
- `libs/config`: loads `service.yaml` and lays the environment's file from `config/` over it.

Each service has `service.yaml`, `config/development.yaml`, `config/staging.yaml` and `config/production.yaml`, its
package (handlers, clients, jobs, models) and its tests. Production runs every service with `APP_ENV=production`.

Run one service: `PYTHONPATH=libs/service_base:libs/retrying:libs/config APP_ENV=development python -m
service_base.serve <service>`.

[RETRY_BUDGETS.md](RETRY_BUDGETS.md) says how long a call to another service can take and which deadline it must fit
in.
