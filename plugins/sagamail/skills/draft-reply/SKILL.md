---
name: draft-reply
description: Draft context-aware email replies or new messages in SagaMail using thread history, Context Brain profiles, and attachment text while enforcing draft-first confirmation.
---

# SagaMail Draft Reply

Use this skill when the user asks to reply to an email, draft correspondence, or prepare an outbound message in SagaMail.

## Workflow

1. **Gather Thread & Context:**
   - Call `search_emails` or `get_thread` to read the full conversation history and confirm the exact receiving `account` (`from` identity must match the account that received the thread unless the user specifies otherwise).
   - Call `get_context` for the correspondent/domain to honor any Context Brain guardrails, open loops, or tone preferences.
   - If the thread references attachments, call `get_attachment_text` to verify facts before drafting.
2. **Draft-First Creation:**
   - Create a draft in SagaMail (when `draftAndOrganize` or `fullWithConfirmSend` is enabled) or present the complete To / Cc / Subject / Account / Body preview in chat.
   - Match the user's natural conciseness and sign-off; avoid filler phrases.
3. **Explicit Send Gate:**
   - Never call `send_draft` or `send_email` unless the user explicitly confirms sending the reviewed draft.
