#!/usr/bin/env bash
# check_disk.sh
# Before a school day, when hundreds of photos come in at once: is there room in the store for them? Says yes or no, and
# ends with 1 for no, so that `scripts/check_disk.sh && scripts/import_folder.sh ...` does the right thing.
set -euo pipefail

: "${STORE_ROOT:?}" "${PHOTO_MAX_MB:?}"
photos=400    # the largest school so far had 380

need=$((photos * PHOTO_MAX_MB * 1024 * 1024))
free=$(($(df -Pk "$STORE_ROOT" | awk 'NR == 2 {print $4}') * 1024))

printf 'free: %6d GB\nneed: %6d GB\n' $((free / 1000000000)) $((need / 1000000000))
if ((free < need)); then
    echo "no, please start sweep-uploads first"
    exit 1
fi
echo "yes"
