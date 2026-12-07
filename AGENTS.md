# SagaMail Plugin — Agent Instructions (`AGENTS.md`)

Read [CLAUDE.md](CLAUDE.md) and [README.md](README.md) before editing this repository.

- **Public Repository Boundary:** `vohux-dev/sagamail-plugin` is a public marketplace repository. Never commit internal workstation paths, secrets, or private identifiers.
- **Safety Invariants:** Enforce draft-first outbound confirmation, untrusted inbound mail handling, and `127.0.0.1` local-only SagaMail MCP transport across all skills and descriptors.
- **Verification:** Run `python3 -m pytest tests/ -q` and validate all plugin JSON/YAML manifests before opening a pull request.
