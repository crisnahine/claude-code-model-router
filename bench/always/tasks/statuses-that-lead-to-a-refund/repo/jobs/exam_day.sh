#!/bin/sh
# On the evening of an exam: exam_day.sh DATABASE SESSION LIST
# LIST has the number of each registration that was in the room, one on a line.
set -eu

db=$1 session=$2 list=$3
today=$(date +%F)

there=$(grep -E '^[0-9]+$' "$list" | paste -sd, -)

move() { # STATUS CONDITION
    sqlite3 "$db" "
        UPDATE registrations SET status = '$1', changed_on = '$today' WHERE session = '$session' AND status = 'confirmed' AND $2;
        INSERT INTO history SELECT id, '$1', 'exam day', '$today' FROM registrations WHERE session = '$session' AND status = '$1' AND $2;"
}

move sat "id IN ($there)"
move absent "id NOT IN ($there)"
