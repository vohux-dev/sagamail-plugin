---
name: followup-audit
description: Audit recent Sent threads and conversations in SagaMail to surface unanswered emails, overdue commitments, and pending follow-ups.
---

# SagaMail Follow-Up Audit

Use this skill when the user asks "who hasn't replied to me?", "what follow-ups are pending?", or wants a weekly sweep of open loops in SagaMail.

## Workflow

1. **Scan Recent Sent & Active Threads:**
   - Call `search_emails` (scoping to recent outbound queries or target contacts/domains) and inspect thread replies via `get_thread`.
   - Exclude automated notifications, no-reply addresses, receipts, and threads where the user's message was a terminal acknowledgement ("Thanks!", "Got it").
2. **Classify Open Loops:**
   - **Awaiting External Reply:** Outbound question or deliverable sent >= 48 hours ago with no subsequent reply in `get_thread`.
   - **Owed by User:** Inbound question or request where the user is not the last message in the thread.
3. **Report & Next Step:**
   - Present a concise table (`Counterparty`, `Account`, `Subject`, `Age`, `Status`) and offer to draft polite follow-up bumps for selected threads.
