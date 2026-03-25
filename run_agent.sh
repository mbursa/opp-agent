#!/usr/bin/env bash
set -euo pipefail

# Resolve the project root from the script location so cron can run it from anywhere.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "Script dir $SCRIPT_DIR"
cd "$SCRIPT_DIR"

# Load optional local environment variables when a dedicated file is present.
if [[ -f "$SCRIPT_DIR/.env.agent" ]]; then
  # Export every variable sourced from the local environment file.
  set -a
  # shellcheck disable=SC1091
  source "$SCRIPT_DIR/.env.agent"
  set +a
fi

# Create the output directory before writing the daily report file.
mkdir -p "$SCRIPT_DIR/out"

# Store each cron run in a date-stamped JSON report for later inspection.
REPORT_PATH="$SCRIPT_DIR/out/report-$(date +%F).json"

# Execute the municipal notice board agent directly from the local src layout.
python3 "$SCRIPT_DIR/src/oop-agent.py" --date 2026-03-12 --output "$REPORT_PATH"
