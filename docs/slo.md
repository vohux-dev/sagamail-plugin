# SagaMail MCP Plugin Service Level Objectives (SLOs)

- **Headless Discovery Availability:** 100% of `initialize`, `ping`, and `tools/list` JSON-RPC calls return valid MCP schemas in < 200ms even when `SagaMail.app` is closed.
- **Zero-Cloud Privacy Boundary:** 100% of bridge sockets bind strictly to `127.0.0.1` with zero outbound network connections.
