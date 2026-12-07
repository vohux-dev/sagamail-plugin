# Changelog

## 0.3.1 — 2026-12-06
- Enriched all 31 MCP tool annotations with human-readable `title` values (`ALL_TOOL_TITLES`), added lazy live-socket reconnect on `tools/call` when `SagaMail.app` launches after the MCP client, and published the `v0.3.1` `.mcpb` bundle to the Official MCP Registry.
- Replaced multiline `json.loads` raw string in `sagamail_mcp_bridge.py` with a native typed Python `ANNOTATED_TOOLS` literal and added offline JSON-RPC startup smoke tests (`tests/test_sagamail_mcp_bridge.py`) to prevent `JSONDecodeError` startup regressions.

## 0.3.0 — 2026-12-06
- Upgraded SagaMail MCP plugin to 31 tools (19 read-only) over 100% loopback `127.0.0.1:7892`.
- Hardened shell launcher (`SC1007`), Ruff formatting/line-length compliance, and SLO baseline.
