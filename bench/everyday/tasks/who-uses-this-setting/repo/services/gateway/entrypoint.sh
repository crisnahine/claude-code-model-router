#!/usr/bin/env bash
# Fills in nginx.conf and starts nginx.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)

: "${PHOTO_MAX_MB:?the gateway needs PHOTO_MAX_MB}"
: "${INTAKE:?}" "${PARTNERS:?}" "${STOREFRONT:?}" "${ACCOUNTS:?}"

# A photo comes in a form, with the title, the album and the boundaries around it.
export UPLOAD_BODY_MB=$((PHOTO_MAX_MB + 4))

envsubst '$INTAKE $PARTNERS $STOREFRONT $ACCOUNTS $UPLOAD_BODY_MB' \
    < "$here/nginx.conf.template" > /etc/nginx/nginx.conf
nginx -t
exec nginx -g 'daemon off;'
