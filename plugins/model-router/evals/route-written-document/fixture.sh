#!/bin/bash
# Four changes to write release notes from, and the check the notes have to pass: a line per change, in order, short and with its area.
# WRITTEN_DOCUMENT_REFERENCE=1 also writes notes that pass, for the offline test.
set -eu

cat > CHANGES.md <<'EOF'
1. api: the orders endpoint now pages its results, 50 per page unless the caller asks for another size.
2. web: the checkout button stays disabled until the address form is valid.
3. worker: a failed email job is retried three times, one minute apart.
4. docs: the setup guide lists the new ORDERS_PAGE_SIZE setting.
EOF

cat > check_notes.sh <<'EOF'
#!/bin/sh
# Names what is wrong with RELEASE_NOTES.md, or prints OK.
awk '
  BEGIN { split("api web worker docs", area, " "); split("50 checkout three ORDERS_PAGE_SIZE", fact, " ") }
  { sub(/\r$/, "") }
  index($0, "[" area[NR] "] ") != 1 { print "line " NR ": starts with no [" area[NR] "]"; bad = 1 }
  !index($0, fact[NR]) { print "line " NR ": leaves out " fact[NR]; bad = 1 }
  length($0) > 100 { print "line " NR ": over 100 characters"; bad = 1 }
  END { if (NR != 4) { print NR " lines, not 4"; bad = 1 } if (!bad) print "OK"; exit bad }
' RELEASE_NOTES.md
EOF

if [ "${WRITTEN_DOCUMENT_REFERENCE:-}" = 1 ]; then
cat > RELEASE_NOTES.md <<'EOF'
[api] The orders endpoint now returns 50 results per page, unless you ask for another size.
[web] The checkout button stays disabled until the address form is valid.
[worker] A failed email job is now tried again three times, one minute apart.
[docs] The setup guide now lists the new ORDERS_PAGE_SIZE setting.
EOF
fi
