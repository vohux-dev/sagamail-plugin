#!/bin/sh
set -eu
SCRIPT_DIR="$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)"
for py in /opt/homebrew/bin/python3.15 /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3 python3; do
  if command -v "$py" >/dev/null 2>&1; then
    exec "$py" "$SCRIPT_DIR/sagamail_mcp_bridge.py" "$@"
  fi
done
echo '{"jsonrpc":"2.0","id":null,"error":{"code":-32000,"message":"Python 3 is required to run SagaMail MCP bridge."}}' >&2
exit 1
