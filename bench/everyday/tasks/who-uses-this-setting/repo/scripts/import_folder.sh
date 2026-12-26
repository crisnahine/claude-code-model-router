#!/usr/bin/env bash
# import_folder.sh FOLDER CUSTOMER
# For customers who bring their photos on a stick: hands every picture in a folder to the intake, as if the customer had
# uploaded it, and says which ones it left out.
set -euo pipefail

folder=${1:?which folder?}
customer=${2:?for which customer?}
intake=${INTAKE_URL:-http://localhost:8000}
[[ $customer =~ ^c[0-9]+$ ]] || { echo "$customer isn't a customer number" >&2; exit 2; }

max_bytes=$((${PHOTO_MAX_MB:-50} * 1000 * 1000))
sent=0
left=0
while IFS= read -r -d '' file; do
    size=$(wc -c < "$file")
    if ((size > max_bytes)); then
        echo "left out: $file ($((size / 1000000)) MB)"
        left=$((left + 1))
        continue
    fi
    if curl --silent --fail --output /dev/null -H "X-Customer: $customer" \
            -F "album=stick" -F "photo=@$file" "$intake/photos"; then
        sent=$((sent + 1))
    else
        echo "refused: $file"
        left=$((left + 1))
    fi
done < <(find "$folder" -type f \( -iname '*.jp*g' -o -iname '*.png' -o -iname '*.tif*' -o -iname '*.heic' \) -print0 | sort -z)

echo "$sent photos handed in, $left not"
