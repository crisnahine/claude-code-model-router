# Regdesk

Registrations for the language exams at the Varrick Language Centre: from the form that a candidate fills in to the
certificate, or to the money that goes back.

- `regdesk/` is the application. `web.py` has what candidates do on the website, `office.py` what the staff do, and the
  other modules one matter each. The pages of the website and of the desk call these functions, and each one is in use.
- `jobs/` runs by itself: `nightly.sh` every night, `exam_day.sh` on the evening of an exam, `payouts.py` when the bank has
  sent its answer.
- `settings/` has `default.ini` and one file for each place where Regdesk runs, which goes over it. Production sets
  `REGDESK_ENV=production`.
- `db/schema.sql` has the tables.

Python 3.9 and SQLite. Tests: `python3 -m unittest discover -s tests -t .`
