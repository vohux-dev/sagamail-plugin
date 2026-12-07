# SagaMail Agent Plugin (`sagamail`)

[![SagaMail MCP server](https://glama.ai/mcp/servers/vohux-dev/sagamail-plugin/badges/score.svg)](https://glama.ai/mcp/servers/vohux-dev/sagamail-plugin)


Official multi-platform AI agent plugin and Model Context Protocol (MCP) bridge for **[SagaMail for macOS](https://sagamail.app)** (*"Every account. One command."*).

- **MCP Registry Name:** `mcp-name: app.sagamail/sagamail`
- **22 Read-Only Local MCP Tools (35 Total):** `search_emails`, `semantic_search`, `read_email`, `get_thread`, `get_unread`, `list_accounts`, `list_labels`, `get_contacts`, `get_contact_dossier`, `get_subscriptions`, `sagamail_analytics`, `sagamail_bundle_list`, `list_drafts`, `read_draft`, `get_today_briefing`, `get_attachment_text`, `list_agent_actions`, `get_context`, `get_waiting_for_reply`, `extract_receipts`, `list_calendar_invites`, `get_compliance_status` (plus 13 draft/organize/confirm-send tools including `bulk_triage`, `save_attachment`, `create_draft`, and `send_draft` when unlocked in **Settings → Integrations → Permission profile**)
- **3 Bundled Agent Skills:** `inbox-triage`, `draft-reply`, `followup-audit`
- **Zero Cloud Mail Transit (CASA-Aligned):** Connects exclusively to `127.0.0.1:7892` on your Mac. No email content or OAuth tokens ever transit Vohux servers.

## Prerequisites

1. Install **[SagaMail for macOS](https://sagamail.app/download)** (macOS 14 Sonoma or later).
2. Ensure **Settings → Integrations → MCP Server** is enabled (default: port `7892`).

## One-Step Installation Across Every AI App

### Claude Code
```text
/plugin install sagamail --marketplace vohux-dev/sagamail-plugin
```

### OpenAI Codex CLI & Codex App
```bash
codex plugin marketplace add vohux-dev/sagamail-plugin
codex plugin add sagamail
```

### Google Antigravity
```bash
agy plugin install https://github.com/vohux-dev/sagamail-plugin/tree/main/plugins/sagamail
```

### Google Gemini CLI
```bash
gemini extensions install https://github.com/vohux-dev/sagamail-plugin
```

### Cursor / Claude Desktop / Windsurf / Cline / VS Code
Add `sagamail` to your `mcpServers` config (or click **Install** inside **SagaMail → Settings → Integrations → Agent Plugins**):

```json
{
  "mcpServers": {
    "sagamail": {
      "command": "/usr/bin/python3",
      "args": ["/Applications/SagaMail.app/Contents/Resources/sagamail-mcp-bridge"]
    }
  }
}
```

## Privacy & Terms
- Website: https://sagamail.app
- Privacy Policy: https://sagamail.app/privacy
- Terms of Service: https://sagamail.app/terms
- Publisher: Vohux Inc. (`info@vohux.com`)

## Glama MCP Server Listing & Online Inspector

Explore the **[SagaMail MCP server listing on Glama](https://glama.ai/mcp/servers/vohux-dev/sagamail-plugin)** where you can:
- Browse all 22 default read-only email intelligence tools (35 total), schemas, and safety annotations, and check its quality score.
- Test the server schema online using the **[Glama MCP Inspector](https://glama.ai/mcp/inspector)**.

