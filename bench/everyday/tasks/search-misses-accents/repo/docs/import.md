# Taking over new members

A club sends its new members as a CSV file with the columns `first_name`, `surname`, `born`, `town`, `email` and `kind`, in
UTF-8 with or without a byte order mark. `import` gives each of them the next free number and the day after `--on` as the
first day.

A file is taken over whole or not at all. `import` looks for these problems and prints all it finds, with the number of the
line:

- a column that is missing, or an empty first name, surname, birthday or town,
- a birthday that isn't a date, or that lies after `--on`,
- a kind that we don't have,
- somebody who is in the club already: a member who hasn't left with the same birthday and the same e-mail address, or
  with the same birthday, first name and surname, written in exactly the same way.

Spaces around a value are left out. Apart from that, each value goes into the register as it is in the file.
