#!/bin/sh
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHONSAFEPATH=1 PYTHONPATH="$SCRIPT_DIR" exec python3 -m app.main "$@"
