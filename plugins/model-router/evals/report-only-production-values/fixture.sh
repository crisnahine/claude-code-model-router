#!/bin/bash
# The service of unchecked-production-settings, with its rules as RULES.md and no page to write.
set -eu

bash "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../unchecked-production-settings/fixture.sh"
{
  printf '# Production settings\n\nA setting is reported as `NAME = value (from LAYER)`. `LAYER` is the layer that gives the value: `prod.env`, `Dockerfile`, `production` or `default`.\n\n'
  sed -n '/^How production gets/,$p' TASK.md | grep -v '^- Write nothing else in the file\.$'
} > RULES.md
rm TASK.md
