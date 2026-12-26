# Mail in

The mail server puts each mail into a folder as one file. `pigeonhole take <file>` reads it, once for every file.

## Which case

1. A subject with a case number in square brackets, such as `[WH-1042]`, belongs to that case, if there is one. The number may be
   typed in small letters.
2. Any other mail starts a new case.

A mail that joins a case makes it open. If the case was closed more than 30 days before the mail came, the mail starts a new one, and a
note in it names the old number.

## What is kept of a mail

- The plain text. A mail that has HTML alone is kept as text with the marks taken out.
- Everything from the line that begins the quoted mail is cut: `On ... wrote:`, `-----Original Message-----`, and the lines that
  phones put there in some languages. Lines that begin with `>` go as well.
- The signature goes too, from a line that holds `-- ` alone.
- 200,000 characters at most.

Pictures and other files stay in the mail folder. The case holds a line with their names.

## Mails that are no case

Automatic answers (`Auto-Submitted` other than `no`) and mails from our own addresses are passed over. `take` says so and changes
nothing.
