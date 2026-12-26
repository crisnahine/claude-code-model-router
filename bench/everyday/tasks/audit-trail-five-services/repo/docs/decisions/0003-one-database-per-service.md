# 3. One database for each service

Accepted.

The first version had one database, and `payments` read the name of a tenant straight from the table of `tenants`. When a tenant was erased, statements could no longer be printed, and a column that `tenants` dropped took `payments` down for a morning.

Each service now has a database of its own, and reads no other. Where a service needs an id of another, it keeps the id and nothing else. The gateway puts pages together.

The price: nothing checks that an id in one database exists in the other. A nightly report lists the ones that don't.
