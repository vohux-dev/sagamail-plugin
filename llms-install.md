# Cline One-Click Installation Guide — SagaMail MCP Server

SagaMail MCP Server (`app.sagamail/sagamail`) is a zero-dependency Python 3 stdio MCP server that connects AI agents over loopback (`127.0.0.1:7892`) to SagaMail for macOS (with automatic offline tool-schema discovery when SagaMail.app is not running).

## Setup Steps for Cline

1. Clone this repository into Cline's MCP servers directory (e.g., `~/Documents/Cline/MCP/sagamail-plugin`):
   ```bash
   git clone https://github.com/vohux-dev/sagamail-plugin.git
   ```
2. No `pip install` or API keys are required (`sagamail_mcp_bridge.py` uses only the Python 3 standard library).
3. Add the `sagamail` server entry to `cline_mcp_settings.json`:
   ```json
   {
     "mcpServers": {
       "sagamail": {
         "command": "python3",
         "args": [
           "/ABSOLUTE/PATH/TO/sagamail-plugin/plugins/sagamail/scripts/sagamail_mcp_bridge.py"
         ],
         "disabled": false,
         "autoApprove": [
           "get_unread",
           "list_accounts",
           "list_labels",
           "sagamail_bundle_list",
           "get_today_briefing"
         ]
       }
     }
   }
   ```
4. Verify the server starts cleanly and exposes all 22 read-only tools (`search_emails`, `semantic_search`, `read_email`, `get_thread`, `get_unread`, `list_accounts`, `list_labels`, `get_contacts`, `get_contact_dossier`, `get_subscriptions`, `sagamail_analytics`, `sagamail_bundle_list`, `list_drafts`, `read_draft`, `get_today_briefing`, `get_attachment_text`, `list_agent_actions`, `get_context`, `get_waiting_for_reply`, `extract_receipts`, `list_calendar_invites`, `get_compliance_status`).
