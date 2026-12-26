#!/usr/bin/env bash
# Shortcut for `regard.py shoot` on macOS and Linux. Windows: python regard.py shoot …
#
#   ./shoot.sh --build build.py --out renders
#   ./shoot.sh --blend model.blend --out renders --views front,three_quarter,right --studio
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
for python in "${REGARD_PYTHON:-python3}" python; do
  # Running it, not just finding it: Windows ships a python3 that only opens the Store.
  if "$python" -c "" >/dev/null 2>&1; then
    exec "$python" "$HERE/regard.py" shoot "$@"
  fi
done
echo "Python 3 not found. Install it or set REGARD_PYTHON=/path/to/python." >&2
exit 1
