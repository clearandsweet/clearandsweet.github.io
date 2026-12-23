#!/usr/bin/env bash
# Rebuild every table and the report from already-scraped data (see run_all.py). Usage: scripts/run_all.sh [DATADIR] [TEMPLATE] [OUT_HTML]
exec "${PYTHON:-python3}" "$(dirname "$0")/run_all.py" "$@"
