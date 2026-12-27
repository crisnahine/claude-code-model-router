#!/usr/bin/env bash
# Copies the store to the second site. What was deleted here stays there for thirty days, in a folder with the date.
# Started by run.sh, which has set the variables.
set -euo pipefail

: "${STORE_ROOT:?}" "${BACKUP_TARGET:?}" "${PHOTO_MAX_MB:?}"
rate=${BACKUP_RATE_KB:-20000}
today=$(date -u +%F)
host=${BACKUP_TARGET%%:*}
folder=${BACKUP_TARGET#*:}

# Anything larger isn't a photo but something that went wrong, like the core dumps of last winter.
rsync --archive --delete --partial \
    --bwlimit="$rate" \
    --max-size="${PHOTO_MAX_MB}m" \
    --exclude='*.part' --exclude='_export/' \
    --backup --backup-dir="$folder-gone/$today" \
    "$STORE_ROOT/" "$BACKUP_TARGET/"

ssh "$host" "find '$folder-gone' -mindepth 1 -maxdepth 1 -type d -mtime +30 -exec rm -r {} +"

count=$(find "$STORE_ROOT" -name '*.json' -newermt '1 day ago' | wc -l)
echo "backup of $today done, $count new photos"
