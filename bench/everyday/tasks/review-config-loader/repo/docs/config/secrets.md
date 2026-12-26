# Secrets

A key is a **secret** when the last part of its name has one of the words `password`, `secret`, `token` or `apikey` in it:
`database.password`, `billing.bank_token`. An environment variable that `${env:...}` names is a secret by the same words, in
small letters or capitals.

## From a file

The machines at the terminals get their passwords as files. For a secret `password` the configuration can set
`password_file` in the same section:

```
[database]
password_file = /run/secrets/moorings-db
```

- Then `database.password` is the content of that file, for code and for references.
- One new line at the end of the file is not part of it, since editors put it there. Everything else is, blanks at the
  start and the end too. Some of the banks hand out passphrases that end in a blank.
- The file is UTF-8. A relative path is relative to the folder of the configuration.
- If `password` itself is set in any layer, that counts and the file isn't read.
- A file that can't be read is an error, and the error names the file. Everywhere else the path is hidden, since the word is
  in the name `password_file` too.

## What is never shown

`describe()`, `confshow` and the messages of errors show `***` in place of a secret. That holds for

- every secret, and
- every value that has a secret in it because of a reference, directly or by way of other keys. `database.url` that takes
  in `${password}` is shown as `***`, and so is `reports.source` that takes in `${database.url}`.

The output of `confshow` is pasted into tickets that the makers of our software read. What it shows is public.
