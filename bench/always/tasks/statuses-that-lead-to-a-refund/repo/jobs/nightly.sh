#!/bin/sh
# Every night at 1:15: nightly.sh DATABASE [TODAY]
set -eu

db=$1
today=${2:-$(date +%F)}

# Whoever hasn't paid in time loses the place. The next ones on the waiting list get it in the morning.
sqlite3 "$db" <<SQL
BEGIN;
INSERT INTO history
    SELECT id, 'expired', 'nobody paid', '$today' FROM registrations
    WHERE status IN ('payment_due', 'offered') AND due_on < '$today';
UPDATE registrations SET status = 'expired', changed_on = '$today'
    WHERE status IN ('payment_due', 'offered') AND due_on < '$today';
COMMIT;
SQL

# Forms that nobody finished are deleted after two months.
sqlite3 "$db" "DELETE FROM registrations WHERE status = 'draft' AND changed_on < date('$today', '-2 months');"
