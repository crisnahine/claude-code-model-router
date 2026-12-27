# How we write code here

- Node 22, JavaScript modules, no packages.
- The store answers with promises, since it will be a database one day. It takes one request at a time, so we wait for each before we make the
  next and don't use `Promise.all` on it.
- What `store` hands out are copies. A change is kept only by `store.save`.
- Whatever reads something and then writes it runs in a `store.transaction`. Nobody else gets at the store meanwhile, and when it throws,
  the store is as it was before. Each request to the API is one.
- Times are milliseconds. `now` is handed in and never asked for below `bin/` and `src/api/app.js`.
- What can't be done is a `Refused` with an HTTP status. Anything else that is thrown is a mistake of ours.
- At the end of a run the lamp over the laboratory's door is told how many results are held. Nothing waits for the lamp, and when it doesn't
  answer, that is nobody's business: no log, no error.
