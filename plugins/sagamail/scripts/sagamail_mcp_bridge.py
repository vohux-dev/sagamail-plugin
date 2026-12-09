#!/usr/bin/env python3
"""SagaMail Universal MCP Bridge (MIT License — Vohux Inc.).

Connects MCP hosts (Claude Code, Claude Desktop, OpenAI Codex, Google Antigravity,
Gemini CLI, Cursor, VS Code, Windsurf, Smithery, Glama, Cline) over stdio to the
local SagaMail macOS agent socket at 127.0.0.1:7892.

Privacy & CASA Guarantee:
- Connects exclusively to 127.0.0.1 (loopback) on your Mac.
- Zero email bodies, headers, attachments, or tokens ever transit Vohux or third-party
  cloud servers.
- When SagaMail.app is not running (e.g. during headless marketplace validation),
  `initialize`, `ping`, and `tools/list` remain available with full MCP safety annotations
  (`readOnlyHint: true`, `destructiveHint: false`, `openWorldHint: false`).
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

HOST = "127.0.0.1"
DEFAULT_PORT = 7892
SERVER_VERSION = "0.6.0"
JSONRPC_METHOD_NOT_FOUND = -32601  # gapwatch: canonical JSON-RPC 2.0 Method Not Found code
JSONRPC_INVALID_PARAMS = -32602  # gapwatch: canonical JSON-RPC 2.0 Invalid Params code
RECV_CHUNK_BYTES = 65536
PORT_FILE = Path.home() / "Library" / "Application Support" / "SagaMail" / "mcp-port"
TOKEN_FILE = Path.home() / "Library" / "Application Support" / "SagaMail" / "mcp-token"
KEYCHAIN_SERVICE = "com.sagamail.keychain"
KEYCHAIN_ACCOUNT = "com.sagamail.keychain.mcp.socket_bearer_token"

ANNOTATED_TOOLS: list[dict[str, Any]] = [
    {
        "annotations": {
            "title": "Search Emails",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "Search emails across accounts by query string",
        "inputSchema": {
            "properties": {
                "account": {"description": "Account ID filter", "type": "string"},
                "folder": {"description": "Folder/label filter", "type": "string"},
                "limit": {"description": "Max results (default 20)", "type": "integer"},
                "query": {"description": "Search query", "type": "string"},
            },
            "required": ["query"],
            "type": "object",
        },
        "name": "search_emails",
    },
    {
        "annotations": {
            "title": "Read Email",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "Read full email content by message ID",
        "inputSchema": {
            "properties": {"id": {"description": "Message ID", "type": "string"}},
            "required": ["id"],
            "type": "object",
        },
        "name": "read_email",
    },
    {
        "annotations": {
            "title": "Get Unread",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "Get unread message counts per account",
        "inputSchema": {
            "properties": {"account": {"description": "Specific account ID", "type": "string"}},
            "type": "object",
        },
        "name": "get_unread",
    },
    {
        "annotations": {
            "title": "List Accounts",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "List all configured email accounts",
        "inputSchema": {"type": "object"},
        "name": "list_accounts",
    },
    {
        "annotations": {
            "title": "Get Thread",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "Get all messages in an email thread",
        "inputSchema": {
            "properties": {"threadID": {"description": "Thread ID", "type": "string"}},
            "required": ["threadID"],
            "type": "object",
        },
        "name": "get_thread",
    },
    {
        "annotations": {
            "title": "List Labels",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "List all mail labels",
        "inputSchema": {
            "properties": {"account": {"description": "Account ID", "type": "string"}},
            "type": "object",
        },
        "name": "list_labels",
    },
    {
        "annotations": {
            "title": "Get Contacts",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "List contacts by message frequency",
        "inputSchema": {
            "properties": {"query": {"description": "Search query", "type": "string"}},
            "type": "object",
        },
        "name": "get_contacts",
    },
    {
        "annotations": {
            "title": "Get Subscriptions",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "List active email subscriptions",
        "inputSchema": {"type": "object"},
        "name": "get_subscriptions",
    },
    {
        "annotations": {
            "title": "Analytics",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "Get email analytics summary",
        "inputSchema": {
            "properties": {
                "account": {"type": "string"},
                "days": {"description": "Lookback days (default 30)", "type": "integer"},
            },
            "type": "object",
        },
        "name": "sagamail_analytics",
    },
    {
        "annotations": {
            "title": "Bundle List",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "List message bundles with counts",
        "inputSchema": {"type": "object"},
        "name": "sagamail_bundle_list",
    },
    {
        "annotations": {
            "title": "List Drafts",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "List drafts with previews",
        "inputSchema": {
            "properties": {"account": {"description": "Optional account ID", "type": "string"}},
            "type": "object",
        },
        "name": "list_drafts",
    },
    {
        "annotations": {
            "title": "Read Draft",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "Read full draft content by draft ID",
        "inputSchema": {
            "properties": {"draftID": {"description": "Draft ID", "type": "string"}},
            "required": ["draftID"],
            "type": "object",
        },
        "name": "read_draft",
    },
    {
        "annotations": {
            "title": "Get Today Briefing",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "Fetch today's structured TodayBriefing (needsYou, schedule, waiting, fyi)",
        "inputSchema": {"type": "object"},
        "name": "get_today_briefing",
    },
    {
        "annotations": {
            "title": "Get Attachment Text",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Extract fenced plain text locally from a PDF, DOCX, RTF, or text attachment"
        ),
        "inputSchema": {
            "properties": {"attachmentID": {"type": "string"}, "messageID": {"type": "string"}},
            "required": ["messageID", "attachmentID"],
            "type": "object",
        },
        "name": "get_attachment_text",
    },
    {
        "annotations": {
            "title": "List Agent Actions",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "Read recent MCP tool audit log entries",
        "inputSchema": {"properties": {"limit": {"type": "integer"}}, "type": "object"},
        "name": "list_agent_actions",
    },
    {
        "annotations": {
            "title": "Get Context",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "Read Context Brain profiles and resolved variables for recipients and "
        "account",
        "inputSchema": {
            "properties": {
                "account": {"description": "Optional account ID", "type": "string"},
                "recipients": {"items": {"type": "string"}, "type": "array"},
            },
            "type": "object",
        },
        "name": "get_context",
    },
    {
        "annotations": {
            "title": "Get Waiting for Reply",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "List unanswered sent threads and active Watch-for-Reply reminders",
        "inputSchema": {
            "properties": {
                "account": {"description": "Optional account ID filter", "type": "string"},
                "days": {"description": "Lookback window in days (default 14)", "type": "integer"},
                "limit": {"description": "Max results (default 30)", "type": "integer"},
            },
            "type": "object",
        },
        "name": "get_waiting_for_reply",
    },
    {
        "annotations": {
            "title": "Extract Receipts",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "Extract structured receipts and invoices (vendor, amount, currency, "
        "category, order number)",
        "inputSchema": {
            "properties": {
                "account": {"description": "Optional account ID filter", "type": "string"},
                "limit": {"description": "Max messages to scan (default 100)", "type": "integer"},
                "query": {
                    "description": "Optional search query (e.g. 'Stripe' or 'invoice')",
                    "type": "string",
                },
            },
            "type": "object",
        },
        "name": "extract_receipts",
    },
    {
        "annotations": {
            "title": "List Calendar Invites",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": "Extract upcoming calendar invites and meeting times from recent emails",
        "inputSchema": {
            "properties": {
                "account": {"description": "Optional account ID filter", "type": "string"},
                "limit": {"description": "Max messages to inspect (default 50)", "type": "integer"},
            },
            "type": "object",
        },
        "name": "list_calendar_invites",
    },
    {
        "annotations": {
            "title": "Semantic Search",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Zero-cloud local semantic RAG + FTS5 hybrid search over emails and "
            "attachment text, returning message:// citations"
        ),
        "inputSchema": {
            "properties": {
                "account": {"description": "Optional account ID filter", "type": "string"},
                "limit": {"description": "Max hits (default 10, max 50)", "type": "integer"},
                "query": {
                    "description": "Natural-language question or search query",
                    "type": "string",
                },
            },
            "required": ["query"],
            "type": "object",
        },
        "name": "semantic_search",
    },
    {
        "annotations": {
            "title": "Get Contact Dossier",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Get a contact's VIP score (0-100), median response latency, open "
            "commitments/deadlines, and Context Brain guardrails"
        ),
        "inputSchema": {
            "properties": {
                "account": {"description": "Optional account ID filter", "type": "string"},
                "email": {"description": "Contact email address", "type": "string"},
            },
            "required": ["email"],
            "type": "object",
        },
        "name": "get_contact_dossier",
    },
    {
        "annotations": {
            "title": "Get Compliance Status",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Inspect PHIPA/HIPAA compliance readiness score, Zero-Relay Locked account "
            "counts, tamper-evident audit hash chain status, and 30-day PHI block "
            "metrics (contains zero PHI)"
        ),
        "inputSchema": {"properties": {}, "type": "object"},
        "name": "get_compliance_status",
    },
    {
        "annotations": {
            "title": "Preview Outbound Draft",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Approval-gated preflight preview of a draft (PHIPA policy scan, Zero-Relay Lock "
            "status, unresolved {{variables}}, external recipient domains, and SHA-256 "
            "approvalDigest) without sending"
        ),
        "inputSchema": {
            "properties": {
                "draftID": {
                    "description": "Draft ID to preview before human-confirmed send_draft",
                    "type": "string",
                }
            },
            "required": ["draftID"],
            "type": "object",
        },
        "name": "preview_outbound_draft",
    },
    {
        "annotations": {
            "title": "Summarize Thread Memory",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Generate a grounded thread memory summary with message:// citations, open "
            "commitments, and Zero-Relay Lock enforcement"
        ),
        "inputSchema": {
            "properties": {
                "account": {"description": "Optional account ID filter", "type": "string"},
                "threadID": {"description": "Thread ID or message ID", "type": "string"},
            },
            "required": ["threadID"],
            "type": "object",
        },
        "name": "summarize_thread_memory",
    },
    {
        "annotations": {
            "title": "Prepare ChartVault Clinical Intake",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Zero-PHI clinical referral/consult intake bridge for ChartVault (--privacy-tier "
            "cloud-safe): returns opaque IDs and local attachment file paths without raw "
            "patient names or prose"
        ),
        "inputSchema": {
            "properties": {
                "account": {"description": "Optional clinic account ID filter", "type": "string"},
                "limit": {"description": "Max items (default 25, max 100)", "type": "integer"},
            },
            "type": "object",
        },
        "name": "prepare_chartvault_intake",
    },
    {
        "annotations": {
            "title": "Extract Finance Ledger Batch",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Extract structured double-entry bookkeeping & CRA GST/HST ledger candidates "
            "(FinanceFlow & CorpBooks GIFI categories + local attachment paths) with "
            "message:// citations"
        ),
        "inputSchema": {
            "properties": {
                "account": {"description": "Optional account ID filter", "type": "string"},
                "limit": {
                    "description": "Max receipts to inspect (default 50, max 250)",
                    "type": "integer",
                },
                "query": {"description": "Optional vendor or keyword filter", "type": "string"},
            },
            "type": "object",
        },
        "name": "extract_finance_ledger_batch",
    },
    {
        "annotations": {
            "title": "Get Executive Escalation Digest",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Moonitor executive triage bridge surfacing high-VIP unread threads, overdue "
            "waiting-for-reply commitments, and upcoming calendar invites"
        ),
        "inputSchema": {
            "properties": {
                "account": {"description": "Optional account ID filter", "type": "string"},
                "days": {"description": "Lookback window in days (default 14)", "type": "integer"},
                "limit": {"description": "Max items per bucket (default 20)", "type": "integer"},
            },
            "type": "object",
        },
        "name": "get_executive_escalation_digest",
    },
]
ANNOTATIONS_BY_NAME = {t["name"]: t["annotations"] for t in ANNOTATED_TOOLS}
ALL_TOOL_TITLES: dict[str, str] = {
    **{t["name"]: str(t["annotations"]["title"]) for t in ANNOTATED_TOOLS},
    "apply_label": "Apply Label",
    "bulk_triage": "Bulk Triage Emails",
    "cancel_send": "Cancel Queued Send",
    "create_draft": "Create Draft",
    "move_email": "Move Email",
    "sagamail_create_rule": "Create Automation Rule",
    "sagamail_screener_decide": "Decide Sender Screener",
    "sagamail_snooze": "Snooze Email",
    "save_attachment": "Save Attachment to Disk",
    "send_draft": "Confirm & Send Draft",
    "send_email": "Send Email",
    "update_context": "Update Context Brain Profile",
    "update_draft": "Update Draft",
}

DEFAULT_CAPABILITIES: dict[str, Any] = {
    "tools": {"listChanged": False},
    "resources": {"subscribe": False, "listChanged": False},
    "prompts": {"listChanged": False},
}

MCP_RESOURCES: list[dict[str, Any]] = [
    {
        "uri": "sagamail://briefing/today",
        "name": "Today Briefing",
        "description": (
            "Structured daily briefing across all accounts (needsYou, schedule, waiting, fyi)"
        ),
        "mimeType": "application/json",
    },
    {
        "uri": "sagamail://compliance/status",
        "name": "PHIPA/HIPAA Compliance Status",
        "description": (
            "Zero-PHI compliance readiness score, Zero-Relay Locked accounts, and "
            "tamper-evident audit hash chain status"
        ),
        "mimeType": "application/json",
    },
]

MCP_RESOURCE_TEMPLATES: list[dict[str, Any]] = [
    {
        "uriTemplate": "sagamail://thread/{threadID}",
        "name": "Email Thread Transcript",
        "description": "Chronological messages in an email thread by threadID",
        "mimeType": "application/json",
    },
    {
        "uriTemplate": "sagamail://memory/thread/{threadID}",
        "name": "Grounded Thread Memory",
        "description": (
            "Pooled-AI grounded thread summary, open commitments, and message:// citations "
            "with Zero-Relay Lock enforcement"
        ),
        "mimeType": "application/json",
    },
    {
        "uriTemplate": "sagamail://dossier/{email}",
        "name": "Contact VIP Dossier",
        "description": (
            "VIP score (0-100), median response latency, open commitments, and Context Brain "
            "guardrails for an email address"
        ),
        "mimeType": "application/json",
    },
]

MCP_PROMPTS: list[dict[str, Any]] = [
    {
        "name": "inbox-zero-sweep",
        "description": (
            "Triage unread Focus/Feed/Noise messages using Today Briefing without destructive "
            "mutations or auto-sending"
        ),
        "arguments": [
            {
                "name": "account",
                "description": "Optional account ID or email filter",
                "required": False,
            },
            {
                "name": "max_items",
                "description": "Maximum priority items to summarize (default 15)",
                "required": False,
            },
        ],
    },
    {
        "name": "followup-audit",
        "description": (
            "Surface unanswered Sent threads and overdue commitments, then stage draft-only "
            "follow-ups for human review"
        ),
        "arguments": [
            {
                "name": "days",
                "description": "Lookback window in days (default 14)",
                "required": False,
            },
            {
                "name": "account",
                "description": "Optional account ID filter",
                "required": False,
            },
        ],
    },
    {
        "name": "clinic-phi-audit",
        "description": (
            "Verify PHIPA/HIPAA posture, tamper-evident audit hash chain integrity, and "
            "Zero-Relay account locks without exposing PHI"
        ),
        "arguments": [
            {
                "name": "account",
                "description": "Optional clinic account ID to verify",
                "required": False,
            },
        ],
    },
    {
        "name": "chartvault-referral-intake",
        "description": (
            "Bridge incoming clinical referral/consult attachments to ChartVault "
            "(--privacy-tier cloud-safe) using opaque IDs and local file paths only"
        ),
        "arguments": [
            {
                "name": "account",
                "description": "Optional clinic account ID",
                "required": False,
            },
            {
                "name": "specialty",
                "description": "Optional ChartVault specialty pack (e.g. pain-msk)",
                "required": False,
            },
        ],
    },
    {
        "name": "corpbooks-financeflow-receipts",
        "description": (
            "Extract structured invoices and receipts with CRA GST/HST splits, CorpBooks GIFI "
            "account codes, and local PDF paths"
        ),
        "arguments": [
            {
                "name": "account",
                "description": "Optional corporate/business account ID",
                "required": False,
            },
            {
                "name": "query",
                "description": "Optional vendor or period filter",
                "required": False,
            },
        ],
    },
    {
        "name": "moonitor-executive-brief",
        "description": (
            "Generate a Moonitor executive briefing combining high-VIP unread threads, overdue "
            "waiting-for-reply escalations, and approval-gated reply drafts"
        ),
        "arguments": [
            {
                "name": "account",
                "description": "Optional account ID filter",
                "required": False,
            },
            {
                "name": "days",
                "description": "Lookback window in days (default 14)",
                "required": False,
            },
        ],
    },
]


def build_prompt_response(req_id: Any, params: dict[str, Any] | None) -> dict[str, Any]:
    data = params if isinstance(params, dict) else {}
    name = str(data.get("name") or "").strip()
    raw_args = data.get("arguments")
    args = raw_args if isinstance(raw_args, dict) else {}
    if name == "inbox-zero-sweep":
        acct = str(args.get("account") or "all accounts")
        cap = str(args.get("max_items") or "15")
        text = (
            f"Run a non-destructive Inbox Zero triage sweep across {acct} (top {cap} items).\n"
            "1. Read resource `sagamail://briefing/today` (or call `get_today_briefing` and "
            "`get_unread`).\n"
            "2. Group actionable threads into Needs Reply Today, Schedule/Calendar, Waiting on "
            "Others, and Bulk/Newsletter.\n"
            "3. Never send outbound email without explicit user confirmation; stage drafts only "
            "via `create_draft` when requested."
        )
        desc = MCP_PROMPTS[0]["description"]
    elif name == "followup-audit":
        days = str(args.get("days") or "14")
        acct = str(args.get("account") or "all accounts")
        text = (
            f"Audit unanswered Sent threads over the last {days} days across {acct}.\n"
            "1. Call `get_waiting_for_reply` with days="
            f"{days} and inspect top contacts via `get_contact_dossier`.\n"
            "2. Rank pending threads by VIP score and overdue commitments.\n"
            "3. Propose concise follow-up drafts (never auto-send)."
        )
        desc = MCP_PROMPTS[1]["description"]
    elif name == "clinic-phi-audit":
        acct = str(args.get("account") or "all configured clinic accounts")
        text = (
            f"Run a zero-PHI PHIPA/HIPAA readiness check for {acct}.\n"
            "1. Read `sagamail://compliance/status` (or call `get_compliance_status`) and "
            "`list_agent_actions`.\n"
            "2. Confirm `auditChainIntact` is true, verify Zero-Relay Locked accounts, and report "
            "30-day PHI cloud-egress block counts.\n"
            "3. Never paste raw patient names, health card numbers, or clinical prose into output."
        )
        desc = MCP_PROMPTS[2]["description"]
    elif name == "chartvault-referral-intake":
        acct = str(args.get("account") or "all Zero-Relay clinical accounts")
        pack = str(args.get("specialty") or "pain-msk")
        text = (
            f"Stage incoming clinical referrals from {acct} into ChartVault ({pack}) under "
            "strict `--privacy-tier cloud-safe` lock.\n"
            "1. Call `prepare_chartvault_intake` (zero raw PHI returned — opaque IDs and local "
            "file paths only).\n"
            "2. Pass each `localAttachmentPaths` file directly to "
            "`chartvault_ingest(file_path=...)` "
            "so OCR and local Ollama (`127.0.0.1`) process all PHI air-gapped.\n"
            "3. Never echo patient names, health card numbers, or consult prose into chat."
        )
        desc = MCP_PROMPTS[3]["description"]
    elif name == "corpbooks-financeflow-receipts":
        acct = str(args.get("account") or "all accounts")
        q = str(args.get("query") or "invoice OR receipt")
        text = (
            f'Extract a structured bookkeeping ledger batch across {acct} matching "{q}".\n'
            "1. Call `extract_finance_ledger_batch` to collect vendor, date, total, CRA GST/HST "
            "estimate, FinanceFlow category, CorpBooks GIFI code, and `message://` citations.\n"
            "2. Present a clean reconciliation table ready for FinanceFlow / CorpBooks import "
            "without mutating mail state."
        )
        desc = MCP_PROMPTS[4]["description"]
    elif name == "moonitor-executive-brief":
        acct = str(args.get("account") or "all accounts")
        days = str(args.get("days") or "14")
        text = (
            f"Build a Moonitor executive escalation briefing across {acct} "
            f"(lookback {days} days).\n"
            f"1. Call `get_executive_escalation_digest` with days={days}.\n"
            "2. Read `sagamail://memory/thread/{threadID}` for top VIP escalations to ground "
            "context with `message://` citations.\n"
            "3. Stage any requested reply drafts via `create_draft` + `preview_outbound_draft`; "
            "never call `send_draft` without explicit human confirmation in the current turn."
        )
        desc = MCP_PROMPTS[5]["description"]
    else:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {
                "code": JSONRPC_INVALID_PARAMS,
                "message": f"Unknown prompt name: {name}",
            },
        }
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "result": {
            "description": desc,
            "messages": [
                {
                    "role": "user",
                    "content": {"type": "text", "text": text},
                }
            ],
        },
    }


def resolve_resource_tool_mapping(uri: str) -> tuple[str, dict[str, Any]] | None:
    clean = uri.strip()
    if clean == "sagamail://briefing/today":
        return ("get_today_briefing", {})
    if clean == "sagamail://compliance/status":
        return ("get_compliance_status", {})
    if clean.startswith("sagamail://memory/thread/"):
        tid = clean.removeprefix("sagamail://memory/thread/").strip("/")
        if tid:
            return ("summarize_thread_memory", {"threadID": tid})
    if clean.startswith("sagamail://thread/"):
        tid = clean.removeprefix("sagamail://thread/").strip("/")
        if tid:
            return ("get_thread", {"threadID": tid})
    if clean.startswith("sagamail://dossier/"):
        email = clean.removeprefix("sagamail://dossier/").strip("/")
        if email:
            return ("get_contact_dossier", {"email": email})
    return None


def read_port() -> int:
    try:
        val = int(PORT_FILE.read_text(encoding="utf-8").strip())
        if 0 < val < 65536:
            return val
    except (OSError, ValueError):
        pass
    return DEFAULT_PORT


def read_token() -> str | None:
    try:
        tok = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if tok:
            return tok
    except OSError:
        pass
    if sys.platform == "darwin" and Path("/usr/bin/security").exists():
        try:
            res = subprocess.run(
                [
                    "/usr/bin/security",
                    "find-generic-password",
                    "-s",
                    KEYCHAIN_SERVICE,
                    "-a",
                    KEYCHAIN_ACCOUNT,
                    "-w",
                ],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            tok = res.stdout.strip()
            if tok:
                return tok
        except (OSError, subprocess.SubprocessError):
            pass
    return None


def connect_local_agent(port: int, timeout_s: float) -> socket.socket | None:
    deadline = time.monotonic() + max(0.0, timeout_s)
    while True:
        try:
            return socket.create_connection((HOST, port), timeout=1.5)
        except OSError:
            if time.monotonic() >= deadline:
                return None
            time.sleep(0.25)


def serve_offline_catalog() -> None:
    """Serve MCP metadata/tool discovery cleanly when SagaMail.app is not running."""
    for raw_line in sys.stdin.buffer:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(msg, dict):
            continue
        method = msg.get("method", "")
        req_id = msg.get("id")
        if req_id is None:
            continue
        if method == "initialize":
            params = msg.get("params") or {}
            proto = params.get("protocolVersion") or "2024-11-05"
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": proto,
                    "capabilities": DEFAULT_CAPABILITIES,
                    "serverInfo": {"name": "sagamail", "version": SERVER_VERSION},
                },
            }
        elif method == "ping":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {}}
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": ANNOTATED_TOOLS}}
        elif method == "resources/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"resources": MCP_RESOURCES}}
        elif method == "resources/templates/list":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"resourceTemplates": MCP_RESOURCE_TEMPLATES},
            }
        elif method == "prompts/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": MCP_PROMPTS}}
        elif method == "prompts/get":
            raw_params = msg.get("params")
            resp = build_prompt_response(
                req_id, raw_params if isinstance(raw_params, dict) else None
            )
        elif method == "resources/read":
            raw_params = msg.get("params")
            uri = str((raw_params or {}).get("uri") or "") if isinstance(raw_params, dict) else ""
            mapped = resolve_resource_tool_mapping(uri)
            if mapped is None:
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": JSONRPC_INVALID_PARAMS,
                        "message": f"Unknown resource URI: {uri}",
                    },
                }
            else:
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "application/json",
                                "text": json.dumps(
                                    {
                                        "offline": True,
                                        "message": (
                                            "SagaMail for macOS is not currently running on "
                                            "127.0.0.1:7892."
                                        ),
                                    }
                                ),
                            }
                        ]
                    },
                }
        elif method == "tools/call":
            live_resp = try_live_tool_call(msg)
            if live_resp is not None:
                resp = live_resp
            else:
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "isError": True,
                        "content": [
                            {
                                "type": "text",
                                "text": (
                                    "SagaMail for macOS is not currently running on "
                                    "127.0.0.1:7892. Install or launch SagaMail from "
                                    "https://sagamail.app/download and ensure "
                                    "Settings -> Integrations -> MCP Server is enabled."
                                ),
                            }
                        ],
                    },
                }
        else:
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": JSONRPC_METHOD_NOT_FOUND,
                    "message": f"Method not found: {method}",
                },
            }
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


def try_live_tool_call(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Attempt a single live RPC against SagaMailAgent if it started after the bridge booted."""
    token = read_token()
    if not token:
        return None
    conn = connect_local_agent(read_port(), 1.0)
    if conn is None:
        return None
    try:
        conn.settimeout(10.0)
        init_req = {
            "jsonrpc": "2.0",
            "id": "__bridge_init__",
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "_auth": token},
        }
        conn.sendall((json.dumps(init_req) + "\n" + json.dumps(msg) + "\n").encode("utf-8"))
        buf = b""
        responses: list[dict[str, Any]] = []
        while len(responses) < 2:
            chunk = conn.recv(RECV_CHUNK_BYTES)
            if not chunk:
                break
            buf += chunk
            while b"\n" in buf:
                raw_line, buf = buf.split(b"\n", 1)
                if raw_line.strip():
                    parsed = json.loads(raw_line.decode("utf-8"))
                    if isinstance(parsed, dict):
                        responses.append(parsed)
        for item in responses:
            if item.get("id") != "__bridge_init__":
                return item
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    finally:
        try:
            conn.close()
        except OSError:
            pass
    return None


def enrich_tools_response(raw_bytes: bytes) -> bytes:
    try:
        obj = json.loads(raw_bytes.decode("utf-8"))
        if isinstance(obj, dict) and isinstance(obj.get("result"), dict):
            result = obj["result"]
            caps = result.get("capabilities")
            if isinstance(caps, dict):
                merged_caps = dict(DEFAULT_CAPABILITIES)
                merged_caps.update(caps)
                result["capabilities"] = merged_caps
                return (json.dumps(obj) + "\n").encode("utf-8")
            tools = result.get("tools")
            if isinstance(tools, list):
                for tool in tools:
                    if not isinstance(tool, dict):
                        continue
                    name = str(tool.get("name", ""))
                    if "annotations" not in tool or not isinstance(tool["annotations"], dict):
                        ann = ANNOTATIONS_BY_NAME.get(name)
                        if ann:
                            tool["annotations"] = dict(ann)
                        elif name in ALL_TOOL_TITLES:
                            tool["annotations"] = {"title": ALL_TOOL_TITLES[name]}
                    else:
                        existing = dict(tool["annotations"])
                        if "title" not in existing and name in ALL_TOOL_TITLES:
                            existing["title"] = ALL_TOOL_TITLES[name]
                            tool["annotations"] = existing
                return (json.dumps(obj) + "\n").encode("utf-8")
    except (UnicodeDecodeError, json.JSONDecodeError):
        pass
    return raw_bytes if raw_bytes.endswith(b"\n") else raw_bytes + b"\n"


class LiveAgentSession:
    """Persistent, auto-reconnecting JSON-RPC session to local SagaMailAgent (127.0.0.1:7892).

    Survives SagaMail.app / SagaMailAgent restarts during Sparkle or DMG upgrades without
    closing the MCP host's stdio pipe, and drains every response cleanly before stdin EOF exit.
    """

    def __init__(self, connect_timeout_s: float) -> None:
        self.connect_timeout_s = connect_timeout_s
        self.conn: socket.socket | None = None
        self.rx_buf = b""
        self.cached_init_params: dict[str, Any] = {"protocolVersion": "2024-11-05"}
        self.has_initialized = False

    def close(self) -> None:
        if self.conn is not None:
            try:
                self.conn.close()
            except OSError:
                pass
            self.conn = None
        self.rx_buf = b""

    def _recv_line(self, sock: socket.socket, timeout_s: float = 30.0) -> bytes | None:
        sock.settimeout(timeout_s)
        while b"\n" not in self.rx_buf:
            chunk = sock.recv(RECV_CHUNK_BYTES)
            if not chunk:
                return None
            self.rx_buf += chunk
        line, self.rx_buf = self.rx_buf.split(b"\n", 1)
        return line

    def _ensure_connected(self, replay_init: bool) -> bool:
        if self.conn is not None:
            return True
        token = read_token()
        if not token:
            return False
        sock = connect_local_agent(read_port(), self.connect_timeout_s)
        if sock is None:
            return False
        self.conn = sock
        self.rx_buf = b""
        if replay_init:
            init_params = dict(self.cached_init_params)
            init_params["_auth"] = token
            init_req = {
                "jsonrpc": "2.0",
                "id": "__bridge_reinit__",
                "method": "initialize",
                "params": init_params,
            }
            try:
                sock.sendall((json.dumps(init_req) + "\n").encode("utf-8"))
                line = self._recv_line(sock, timeout_s=10.0)
                if line is None:
                    self.close()
                    return False
            except OSError:
                self.close()
                return False
        return True

    def _send_and_receive(
        self, msg: dict[str, Any], is_init: bool, expect_reply: bool
    ) -> bytes | None:
        for attempt in range(2):
            replay = self.has_initialized and not is_init
            if not self._ensure_connected(replay_init=replay):
                return None
            assert self.conn is not None
            payload_obj = dict(msg)
            if is_init:
                token = read_token()
                if not token:
                    self.close()
                    return None
                params = dict(payload_obj.get("params") or {})
                params["_auth"] = token
                payload_obj["params"] = params
            try:
                self.conn.sendall((json.dumps(payload_obj) + "\n").encode("utf-8"))
                if not expect_reply:
                    return b""
                resp_line = self._recv_line(self.conn, timeout_s=30.0)
                if resp_line is not None:
                    return enrich_tools_response(resp_line)
            except OSError:
                pass
            self.close()
            if attempt == 0:
                time.sleep(0.15)
        return None

    def handle_message(self, msg: dict[str, Any]) -> bytes | None:
        method = str(msg.get("method", ""))
        req_id = msg.get("id")
        expect_reply = req_id is not None

        if method == "initialize":
            raw_params = msg.get("params")
            if isinstance(raw_params, dict):
                self.cached_init_params = {k: v for k, v in raw_params.items() if k != "_auth"}
            live = self._send_and_receive(msg, is_init=True, expect_reply=expect_reply)
            self.has_initialized = True
            if live is not None:
                return live if expect_reply else None
            if not expect_reply:
                return None
            proto = self.cached_init_params.get("protocolVersion") or "2024-11-05"
            return (
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "protocolVersion": proto,
                            "capabilities": DEFAULT_CAPABILITIES,
                            "serverInfo": {"name": "sagamail", "version": SERVER_VERSION},
                        },
                    }
                )
                + "\n"
            ).encode("utf-8")

        live = self._send_and_receive(msg, is_init=False, expect_reply=expect_reply)
        if live is not None:
            if not expect_reply:
                return None
            if method in (
                "resources/list",
                "resources/templates/list",
                "resources/read",
                "prompts/list",
                "prompts/get",
            ):
                try:
                    parsed_live = json.loads(live.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    parsed_live = {}
                err_obj = parsed_live.get("error") if isinstance(parsed_live, dict) else None
                if isinstance(err_obj, dict) and err_obj.get("code") == JSONRPC_METHOD_NOT_FOUND:
                    fallback = self._compat_v05_fallback(method, req_id, msg.get("params"))
                    if fallback is not None:
                        return (json.dumps(fallback) + "\n").encode("utf-8")
            return live
        if not expect_reply:
            return None

        # Graceful offline fallback so stdio never drops with EOF during an app restart.
        if method == "ping":
            resp: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "result": {}}
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": ANNOTATED_TOOLS}}
        elif method == "resources/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"resources": MCP_RESOURCES}}
        elif method == "resources/templates/list":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"resourceTemplates": MCP_RESOURCE_TEMPLATES},
            }
        elif method == "prompts/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": MCP_PROMPTS}}
        elif method == "prompts/get":
            raw_p = msg.get("params")
            resp = build_prompt_response(req_id, raw_p if isinstance(raw_p, dict) else None)
        elif method == "resources/read":
            raw_p = msg.get("params")
            uri = str((raw_p or {}).get("uri") or "") if isinstance(raw_p, dict) else ""
            if resolve_resource_tool_mapping(uri) is None:
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": JSONRPC_INVALID_PARAMS,
                        "message": f"Unknown resource URI: {uri}",
                    },
                }
            else:
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "application/json",
                                "text": json.dumps(
                                    {
                                        "offline": True,
                                        "message": (
                                            "SagaMail for macOS is not currently running on "
                                            "127.0.0.1:7892."
                                        ),
                                    }
                                ),
                            }
                        ]
                    },
                }
        elif method == "tools/call":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "SagaMail for macOS is not currently running on "
                                "127.0.0.1:7892. Install or launch SagaMail from "
                                "https://sagamail.app/download and ensure "
                                "Settings -> Integrations -> MCP Server is enabled."
                            ),
                        }
                    ],
                },
            }
        else:
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": JSONRPC_METHOD_NOT_FOUND,
                    "message": f"Method not found: {method}",
                },
            }
        return (json.dumps(resp) + "\n").encode("utf-8")

    def _compat_v05_fallback(
        self, method: str, req_id: Any, raw_params: Any
    ) -> dict[str, Any] | None:
        params = raw_params if isinstance(raw_params, dict) else {}
        if method == "resources/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": MCP_RESOURCES}}
        if method == "resources/templates/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"resourceTemplates": MCP_RESOURCE_TEMPLATES},
            }
        if method == "prompts/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": MCP_PROMPTS}}
        if method == "prompts/get":
            return build_prompt_response(req_id, params)
        if method == "resources/read":
            uri = str(params.get("uri") or "")
            mapped = resolve_resource_tool_mapping(uri)
            if mapped is None:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": JSONRPC_INVALID_PARAMS,
                        "message": f"Unknown resource URI: {uri}",
                    },
                }
            tool_name, tool_args = mapped
            tool_msg = {
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": tool_args},
            }
            tool_raw = self._send_and_receive(tool_msg, is_init=False, expect_reply=True)
            text_payload = "{}"
            if tool_raw is not None:
                try:
                    tool_resp = json.loads(tool_raw.decode("utf-8"))
                    content_items = (tool_resp.get("result") or {}).get("content") or []
                    if isinstance(content_items, list) and content_items:
                        first = content_items[0]
                        if isinstance(first, dict) and isinstance(first.get("text"), str):
                            text_payload = first["text"]
                except (UnicodeDecodeError, json.JSONDecodeError):
                    pass
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": "application/json",
                            "text": text_payload,
                        }
                    ]
                },
            }
        return None


def main() -> None:
    try:
        wait_s = float(os.environ.get("SAGAMAIL_MCP_CONNECT_TIMEOUT", "2.0"))
    except ValueError:
        wait_s = 2.0

    session = LiveAgentSession(connect_timeout_s=wait_s)
    try:
        for raw_line in sys.stdin.buffer:
            line = raw_line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            if not isinstance(msg, dict):
                continue
            out = session.handle_message(msg)
            if out:
                sys.stdout.buffer.write(out)
                sys.stdout.buffer.flush()
    finally:
        session.close()


if __name__ == "__main__":
    main()
