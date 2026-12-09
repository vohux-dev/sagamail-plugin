# Changelog

## 0.6.0 — 2026-12-08

- Added approval-gated outbound draft preview (`preview_outbound_draft`) with PHIPA preflight scan, Zero-Relay Lock verification, unresolved `{{variable}}` detection, and SHA-256 `approvalDigest`.
- Added grounded thread memory tool (`summarize_thread_memory`) and MCP resource template `sagamail://memory/thread/{threadID}` emitting `message://` citations and open commitments.
- Added first-class cross-product workflow bridges and MCP prompts for **ChartVault** (`prepare_chartvault_intake` / `chartvault-referral-intake` under strict `--privacy-tier cloud-safe`), **FinanceFlow & CorpBooks** (`extract_finance_ledger_batch` / `corpbooks-financeflow-receipts`), and **Moonitor** (`get_executive_escalation_digest` / `moonitor-executive-brief`).

## 0.5.0 — 2026-12-07
- Added MCP v0.5 `resources/list`, `resources/templates/list`, `resources/read` (`sagamail://briefing/today`, `sagamail://compliance/status`, `sagamail://thread/{threadID}`, `sagamail://dossier/{email}`) and `prompts/list` & `prompts/get` (`inbox-zero-sweep`, `followup-audit`, `clinic-phi-audit`), with transparent backwards-compatible tool translation for SagaMail 1.0.x/1.1.x sockets and auto-reconnecting persistent stdio sessions.

## 0.4.0 — 2026-12-07
- Upgraded SagaMail MCP plugin to **35 tools** (**22 read-only** by default + 13 draft/triage/send tools), adding `semantic_search`, `get_contact_dossier`, `get_compliance_status`, and `bulk_triage`.
- Aligned offline catalog metadata, `.mcpb` manifest, and multi-harness manifests (`0.4.0`) with SagaMail 1.0.0 GA.

## 0.3.1 — 2026-12-06
- Enriched all 31 MCP tool annotations with human-readable `title` values (`ALL_TOOL_TITLES`), added lazy live-socket reconnect on `tools/call` when `SagaMail.app` launches after the MCP client, and published the `v0.3.1` `.mcpb` bundle to the Official MCP Registry.
- Replaced multiline `json.loads` raw string in `sagamail_mcp_bridge.py` with a native typed Python `ANNOTATED_TOOLS` literal and added offline JSON-RPC startup smoke tests (`tests/test_sagamail_mcp_bridge.py`) to prevent `JSONDecodeError` startup regressions.

## 0.3.0 — 2026-12-06
- Upgraded SagaMail MCP plugin to 31 tools (19 read-only) over 100% loopback `127.0.0.1:7892`.
- Hardened shell launcher (`SC1007`), Ruff formatting/line-length compliance, and SLO baseline.
