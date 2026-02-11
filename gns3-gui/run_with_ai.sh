#!/usr/bin/env bash
# Run GNS3 GUI with AI and local server.
set -e
cd "$(dirname "$0")"
if [ -d ".venv" ]; then
  source .venv/bin/activate
fi
exec python3 -m gns3 "$@"
