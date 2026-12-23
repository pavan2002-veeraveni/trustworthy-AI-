"""Writes the fictional "Nimbus" product corpus and the dev / held-out request sets."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DOCS = {
    "api-rate-limits": "Nimbus API rate limits changed in version 4.2. Each API token may send 600 requests per minute on the Team plan. Enterprise workspaces may send 3000 requests per minute. Requests over the limit receive HTTP status 429 with a Retry-After header. Rate limit counters reset every 60 seconds. Webhook deliveries do not count against the request limit.",
    "webhooks": "Webhooks now sign every delivery with an HMAC SHA-256 signature in the X-Nimbus-Signature header. Failed deliveries are retried 5 times with exponential backoff. A delivery times out after 10 seconds. After 3 days of continuous failures the endpoint is disabled and workspace admins receive an email.",
    "sso": "Single sign-on supports SAML 2.0 and OpenID Connect providers. Admins can require SSO for all members from the Security settings page. SSO is available on the Enterprise plan only. Users who already have a password keep it until an admin enforces SSO. Session length can be set between 1 hour and 30 days.",
    "audit-log": "The audit log records sign-ins, permission changes, exports and token creation. Events are retained for 365 days on Enterprise and 90 days on Team. Admins can filter events by actor, action and date range. The audit log can be exported as CSV or streamed to an external SIEM system.",
    "api-tokens": "Personal API tokens now expire after 90 days by default. Admins can set a maximum token lifetime of up to 1 year. Tokens are shown only once at creation time. Each token can be limited to read-only scope. Revoking a token takes effect within 60 seconds.",
    "v1-deprecation": "The v1 REST API has been removed in release 5.0. This is a breaking change for integrations that still call /api/v1 paths. Developers must migrate to the /api/v2 endpoints. The v2 task object renames the assignee field to assignees and returns a list. Old v1 tokens continue to work with v2 endpoints.",
    "pagination": "List endpoints in API v2 use cursor pagination. The default page size is 50 items and the maximum is 200 items. Responses include a next_cursor value when more results exist. Offset pagination parameters are no longer accepted. Cursors stay valid for 24 hours.",
    "csv-export": "Project exports can now be generated as CSV or JSON files. Exports larger than 10000 tasks run in the background and send an email with a download link. Download links expire after 72 hours. Only project admins and workspace admins can export a project. Attachments are not included in exports.",
    "dark-mode": "Dark mode is available in the web app and the desktop app. Users can choose Light, Dark or System from Profile settings. The System option follows the operating system preference. Printed pages always use the light theme. Custom project colours are adjusted for contrast in dark mode.",
    "mobile-offline": "The mobile app supports offline editing of tasks and comments. Changes made offline sync automatically when the device reconnects. The app keeps the 500 most recently viewed tasks available offline. Conflicting edits keep the newest change and record the older one in task history.",
    "notifications": "A daily digest email summarises mentions, assignments and due dates. Users can choose the digest delivery hour in their own time zone. Instant email notifications can be turned off per project. Mentions always appear in the in-app inbox. Notification settings are found under Profile settings.",
    "search": "Search now covers task titles, descriptions, comments and attachment file names. Results can be filtered by project, assignee, label and date. Search supports exact phrases in double quotes. New content appears in search results within 30 seconds. Recent searches are stored for 14 days.",
    "permissions": "Projects now have four roles: Owner, Editor, Commenter and Viewer. Only Owners can delete a project or change its members. Guests can be added as Commenter or Viewer only. Workspace admins can set the default role for new members. Role changes are recorded in the audit log.",
    "attachments": "The maximum attachment size is now 250 MB per file on Enterprise and 50 MB on Team. Image attachments show inline previews. Files are scanned for malware before they can be downloaded. Deleted attachments can be restored for 30 days. Storage usage is shown on the workspace billing page.",
    "automations": "Automations run actions when a task changes status, becomes overdue or gets a label. Each project can have up to 25 active automations on Team and 100 on Enterprise. Automation runs are listed with success or failure status for 30 days. A failing automation is paused after 10 consecutive errors.",
    "recurring-tasks": "Tasks can repeat daily, weekly, monthly or on a custom interval. The next task is created when the current one is completed. Recurring tasks copy the description, assignees, labels and checklist. Comments and attachments are not copied to the next occurrence.",
    "calendar-sync": "Two-way calendar sync is available for Google Calendar and Outlook. Tasks with due dates appear as all-day events. Moving an event in the calendar updates the task due date. Sync runs every 5 minutes. Users connect a calendar from the Integrations page.",
    "slack": "The Slack integration posts task updates to a chosen channel. Users can create a task from any Slack message using the message menu. The /nimbus command searches tasks without leaving Slack. Admins must approve the app before members can connect it. Private project updates are never posted to public channels.",
    "data-residency": "Enterprise workspaces can choose to store data in the EU or the US. The region is selected when the workspace is created. Moving an existing workspace to another region requires a support request and takes up to 5 business days. Backups remain in the same region as the primary data.",
    "backups": "Workspace data is backed up every 6 hours. Backups are encrypted with AES-256 and kept for 35 days. Workspace admins can request a restore of a deleted project within 30 days. Restores do not overwrite newer data; they create a copy of the project.",
    "performance": "Board views with more than 1000 tasks now load about 40 percent faster because cards are rendered only when visible. The timeline view loads dependencies on demand. Browser memory use on large boards has been reduced. Internet Explorer is no longer supported.",
    "billing": "Billing admins can download invoices as PDF files from the billing page. Seats are billed monthly or annually. Adding a member mid-cycle creates a prorated charge on the next invoice. Deactivated members stop being billed at the next renewal. Guests with Viewer access are free.",
}

DEV = [("Rate limit update", "developer", "What changed in API rate limits?"),
       ("Webhook security", "developer", "Announce webhook signing and retries"),
       ("Single sign-on", "admin", "Summarise SSO support for administrators"),
       ("Offline mobile", "end-user", "Explain offline editing in the mobile app"),
       ("Exporting projects", "end-user", "Describe the new CSV and JSON project export")]

EVAL = [("API limits", "developer", "Request limits per token and what happens when exceeded"),
        ("Signed webhooks", "developer", "Webhook signature header, retries and timeout"),
        ("SSO enforcement", "admin", "Requiring single sign-on and session length"),
        ("Audit trail", "admin", "Audit log retention and export options"),
        ("Token expiry", "developer", "New API token expiration and revocation rules"),
        ("Version 1 removed", "developer", "Removal of the v1 REST API and migration"),
        ("Cursor pagination", "developer", "How pagination works in API v2"),
        ("Project exports", "end-user", "Exporting large projects and download links"),
        ("Dark theme", "end-user", "Dark mode choices and printing"),
        ("Work offline", "end-user", "Offline tasks on mobile and sync conflicts"),
        ("Daily digest", "end-user", "Digest emails and notification settings"),
        ("Better search", "end-user", "What search covers and filtering results"),
        ("Project roles", "admin", "Project roles and guest permissions"),
        ("Bigger files", "end-user", "Attachment size limits and restoring files"),
        ("Automation limits", "admin", "Automation limits and failure handling"),
        ("Repeating tasks", "end-user", "Recurring tasks and what gets copied"),
        ("Calendar sync", "end-user", "Syncing due dates with Google Calendar and Outlook"),
        ("Slack app", "end-user", "Creating tasks from Slack messages"),
        ("Data regions", "admin", "Choosing EU or US data storage"),
        ("Backup policy", "admin", "Backup frequency, encryption and restore"),
        ("Faster boards", "end-user", "Performance improvements on large boards"),
        ("Invoices", "admin", "Invoices, seats and prorated billing"),
        ("Webhook failures", "admin", "When a failing webhook endpoint is disabled"),
        ("Token scopes", "admin", "Limiting token scope and maximum lifetime"),
        ("Audit streaming", "developer", "Streaming audit events to a SIEM"),
        ("Guest access", "admin", "What guests can do and whether they are billed"),
        ("Restore data", "end-user", "Restoring deleted projects and attachments"),
        ("Integration approval", "admin", "Approving integrations and private project updates"),
        ("Page sizes", "developer", "Default and maximum page size and cursor lifetime"),
        ("Enterprise plan", "admin", "Capabilities available on the Enterprise plan")]


def main() -> None:
    (ROOT / "corpus").mkdir(exist_ok=True)
    (ROOT / "data").mkdir(exist_ok=True)
    for name, text in DOCS.items():
        (ROOT / "corpus" / f"{name}.txt").write_text(text + "\n")
    for filename, prefix, cases in (("dev_requests.json", "dev", DEV), ("eval_requests.json", "eval", EVAL)):
        rows = [{"id": f"{prefix}-{i:02d}", "title": t, "audience": a, "prompt": p}
                for i, (t, a, p) in enumerate(cases, 1)]
        (ROOT / "data" / filename).write_text(json.dumps(rows, indent=1) + "\n")
    print(f"{len(DOCS)} documents, {len(DEV)} dev and {len(EVAL)} held-out requests")


if __name__ == "__main__":
    main()
