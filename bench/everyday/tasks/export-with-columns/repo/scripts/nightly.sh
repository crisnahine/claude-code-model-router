#!/bin/sh
# Runs at 02:30 from the crontab of the computer in the shed. $1 is the folder of the memory stick.
set -eu
stick=${1:?the folder of the memory stick}
cd "$(dirname "$0")/.."

day=$(date +%F)
mkdir -p "$stick/books/$day" "$stick/council"
cp data/items.csv data/members.csv data/loans.csv "$stick/books/$day/"

# The council's spreadsheet takes its figures from this file. It goes by the names in the first line.
python3 -m shedbook export loans --since "$(date +%Y)-01-01" --out "$stick/council/loans.csv"
python3 -m shedbook export items --format json --out "$stick/council/items.json"

# Keep 60 days of copies.
ls "$stick/books" | sort -r | tail -n +61 | while read -r old; do rm -r "$stick/books/$old"; done
