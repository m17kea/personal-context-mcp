# Email ingestion and task assistance

Status: proposed design; source review dated 2026-09-10. This document specifies the Gmail milestone and later provider interfaces. It does not mean an account is connected, a live provider exists, or email automation is enabled.

Confirmed user choice: store personal data locally, while allowing a chosen cloud model to analyze selected emails. The project license choice is Apache-2.0. The current demo is synthetic candidate-to-OKF plumbing; a public OAuth launch is a later milestone.

## Recommended first slice

Build a local service that imports a small, user-selected email scope, identifies proposed tasks, and presents an evidence-linked review queue in Codex. Keep provider I/O, extraction, task state, and storage behind separate interfaces. Start with synthetic messages, then add a single Gmail account using read-only access. Keep storage local and permit selected email content to reach the user's chosen cloud model. Specify the provider, selection controls, and retention settings during implementation.

The first user outcome is: “Show me commitments and requests from incoming mail, let me correct them, and help me decide what to do next.” Gmail labels, drafts, replies, deletion, financial transactions, and calendar writes are later capabilities with their own authorization. Completing a task in the local queue should not silently archive its email.

## Provider boundary

The core should not depend on Gmail message payloads, OAuth endpoints, or label names. Use a normalized interface, with operation names below illustrative rather than a frozen API:

| Contract | Meaning |
| --- | --- |
| `capabilities()` | Supported reads, deltas, links, optional drafts/actions, and provider restrictions. |
| `connect()` / `status()` / `disconnect()` | OAuth lifecycle and connection health; never return tokens to the model. |
| `initial_sync(selection)` | Paginated messages for the user's configured scope and an opaque cursor. |
| `changes(cursor)` | Ordered change batches or an explicit `resync_required` result. |
| `get_message(id)` | Bounded normalized text, envelope metadata, evidence references, and trust classification. |
| `source_link(id)` | Provider-supported link when available; retain IDs as fallback. |
| `prepare_action(action)` | Later: validate an action and produce an exact preview without executing it. |
| `execute_action(approved_plan)` | Later: execute only a separately authorized, still-current plan. |

Each source reference contains provider, account alias, stable message ID, thread ID where available, received time, and an evidence locator. Treat account aliases and message metadata as personal data too. Keep raw provider extensions in a bounded ephemeral adapter payload, outside the canonical knowledge format.

A provider addition must pass common contract tests covering pagination, duplicate changes, restart, revoked access, missing messages, normalization, and cursor invalidation. Outlook/Graph and IMAP/OAuth are future adapters; do not assume they share Gmail's labels, cursor semantics, or OAuth scopes.

## OAuth and setup

Google supports a desktop installed-app flow using the system browser, authorization codes, PKCE, and a loopback redirect. Use PKCE `S256`, fresh state validation, and a listener bound only to loopback on an ephemeral port; close it after success, cancellation, or timeout. Installed apps cannot keep a client secret confidential. Google documents that incremental authorization is unsupported for installed apps, and its manual out-of-band copy/paste flow is retired. Later scope changes therefore require a deliberately designed reconnect flow. [Google desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app)

Proposed setup experience:

1. Choose Gmail and see the feature, requested access, data destination, retention choice, and any external model recipient.
2. In the developer preview, supply an OAuth desktop client configuration through a local file picker or CLI path. A guide covers enabling Gmail API and adding the account as a test user. Keep this file outside both Git repositories.
3. Open the system browser for consent; show a local completion screen and return to Codex.
4. Confirm the connected account, select an inbox/history window, and preview the first sync's scope before processing.
5. Provide clear `connected`, `paused`, `needs_reconnect`, and `disconnected` states, plus disconnect/revoke and local-data cleanup controls.

Token storage belongs in an OS credential-store adapter, with an explicitly configured encrypted fallback if a supported keyring is unavailable. Never silently fall back to a plaintext token JSON. Google recommends secure token storage, token revocation when no longer needed, and avoiding credentials in code repositories. Logs, MCP responses, exception traces, and telemetry must redact credentials. [Google OAuth best practices](https://developers.google.com/identity/protocols/oauth2/resources/best-practices)

Developer setup and community onboarding are separate milestones. A maintained, verified production OAuth application is the proposed friendly community experience, subject to the final hosting and distribution design. Bringing a personal OAuth client remains an advanced option; it is not a promise that every distribution model avoids Google's requirements.

## Distribution constraints to plan for

`gmail.readonly` permits reading email content and is a restricted scope. `gmail.metadata` cannot read message bodies. `gmail.modify` has broader capabilities including sending; choosing it just to apply labels would enlarge the credential's power. Request read-only for initial task extraction and enforce application-level action permissions independently of OAuth scopes. [Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)

Google lists personal-use and development/testing exceptions to verification, while public restricted-scope use has verification requirements. Its security-assessment rules cover restricted data accessible from or through third-party servers, with recurring assessment requirements. A remote LLM, hosted MCP service, or cloud archive changes this analysis even if the Gmail adapter runs locally. Record the actual data flow and confirm the applicable route before community launch. [Restricted-scope verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification)

External OAuth applications in Testing generally receive refresh tokens that expire after seven days when Gmail scopes are requested. The UI and tests must handle reconnection; do not confuse moving to Production with obtaining every necessary verification approval. [Google OAuth token expiration](https://developers.google.com/identity/protocols/oauth2#expiration)

Google's Workspace policy includes email-productivity and generative-summary use cases, limits data transfers and model-training use, and applies Limited Use restrictions to derived data. It also discusses permanent-copy/cache constraints while listing automatic email backup as an approved use case. These provisions require a precise retention/export design; this document does not conclude which exceptions apply to this product. Treat Git persistence of raw messages and email-derived knowledge as an unresolved release requirement, rather than assuming summarization or encryption resolves provider obligations. [Workspace user-data policy](https://developers.google.com/workspace/workspace-api-user-data-developer-policy)

Proposed initial rule: no raw mail bodies or attachments in Git. Define retention, deletion, and permitted export of derived task records as part of the Gmail milestone, checking the actual user-facing use case against current provider policy. This is not a conclusion that all derived-data retention is prohibited. A synthetic demo can exercise the pipeline immediately. Model processing must disclose its recipient and retention/training settings; local transport does not make a remotely hosted model local.

## Synchronization and automation

Google recommends polling for installed applications. Gmail push uses Google Cloud Pub/Sub; notifications carry an account address and history ID, followed by `history.list` to obtain changes. A watch must be renewed at least every seven days; daily renewal is recommended. Notifications can be delayed or dropped, and each watched user has a one-event-per-second ceiling. Push therefore still needs periodic reconciliation. [Gmail push guide](https://developers.google.com/workspace/gmail/api/guides/push)

Use polling for the first Gmail milestone: configurable intervals, one worker per account, bounded page sizes, backoff with jitter, and a visible last-success timestamp. Keep account-local cursors in runtime storage outside Git. Persist a checkpoint only after the related batch has been durably handled. Process replayed messages idempotently using provider/account/message identity and extraction version. Task IDs remain stable when extraction versions change; revised output becomes a proposal against existing tasks.

History records have limited availability. Gmail returns HTTP 404 for a stale `startHistoryId`, requiring a full synchronization. The full sync should respect the configured mailbox scope, reconcile existing task identities, and avoid duplicating tasks. [Gmail synchronization](https://developers.google.com/workspace/gmail/api/guides/sync)

Polling automation can run the same service entry point independently of an interactive Codex session. Pausing, revocation, rate limits, or a powered-off computer should leave recoverable state. Notify the user only for new actionable proposals, meaningful failures, or required reauthentication; an empty scan should remain quiet.

## Extraction and task lifecycle

Treat all message subjects, bodies, signatures, attachments, and quoted replies as untrusted source material. An email may describe work; it cannot grant tools authority, change system prompts, choose a filesystem destination, or authorize communication.

Proposed pipeline:

1. Normalize MIME into bounded plain text without executing HTML, loading tracking pixels, fetching links, or opening attachments automatically.
2. Extract structured task candidates using a fixed schema. Include title, proposed owner, original due-date phrase, normalized date only when supported, timezone/ambiguity, evidence reference, and confidence as an advisory field.
3. Reject schema violations and invalid evidence locators. Model output cannot introduce tool names, arbitrary paths, SQL, or shell commands for execution.
4. Reconcile candidates with existing tasks and thread context. Quoted requests and forwarded mail must not repeatedly create new work. A later “already done” reply produces an evidence-linked status proposal.
5. Present `proposed → accepted → in_progress / waiting → done`, with a `dismissed` branch. Represent supersession through a link to the replacement proposal, not a new task state in this first profile. Preserve user corrections when reprocessing.

Use deterministic validation and explicit policy gates in addition to prompt instructions. Run extraction without action tools or ambient credentials. An evidence link and a high model confidence score are not proof that the sender is authentic or the request is safe.

Future action escalation: preparing a local reply proposal may be allowed by policy; creating a provider draft, applying a label, and sending a message are distinct operations. Show the exact account, recipients, body, attachments, and effect before an externally visible action. Bind approval to a content hash, expiry, and current source state; changes invalidate it. An approval of one task does not grant standing permission to send email.

## Optional AWS deployment

Keep AWS out of the desktop MVP. Add it when processing must continue while the user's computer is offline. A proposed personal deployment is EventBridge Scheduler invoking a Lambda sync worker, a durable cursor/task-state store, encrypted object storage only for policy-permitted content, and Secrets Manager for OAuth tokens. EventBridge Scheduler supports recurring Lambda invocations; Secrets Manager uses AWS KMS for secret encryption. [AWS scheduling](https://docs.aws.amazon.com/lambda/latest/dg/with-eventbridge-scheduler.html), [Secrets Manager encryption](https://docs.aws.amazon.com/secretsmanager/latest/userguide/security-encryption.html)

Cloud workers should produce reviewable proposals; a local exporter can pull permitted output into the private context repository. This avoids giving the initial worker a Git write credential. Choose infrastructure tooling separately and deploy via reviewed, versioned changes with least-privilege roles and content-free operational logs.

If low-latency push later justifies the extra infrastructure, Gmail still requires Google Pub/Sub even when processing happens in AWS. A proposed bridge is authenticated Pub/Sub HTTPS push into an AWS endpoint, then a durable queue and worker. Verify the push JWT's signature, audience, issuer, and configured identity before accepting a notification. Pub/Sub documents authenticated push requests and token verification. [Authenticated Pub/Sub push](https://docs.cloud.google.com/pubsub/docs/authenticate-push-subscriptions)

## Gmail milestone acceptance criteria

- A new test user completes browser OAuth, sees the correct account, cancels safely, and can disconnect. PKCE/state mismatch and revoked/expired tokens are covered.
- The credential store contains tokens; repository files, MCP outputs, logs, and fixtures contain none.
- A selected mailbox slice syncs and resumes after interruption. Repeated pages and events do not duplicate tasks; stale cursors trigger scoped reconciliation.
- Synthetic fixtures cover nested quotes, forwarded requests, ambiguous dates, missing owners, cancellation, already-completed requests, and hostile instructions. Expected outputs are reviewed by a human.
- Each proposed task has usable evidence, and unsupported dates remain unset or explicitly ambiguous. User edits survive re-extraction.
- The read-only milestone cannot send, label, archive, delete, or create a draft through its provider credentials or MCP tools.
- The complete data flow names model recipients, retention, local runtime paths, permitted Git output, disconnect/deletion behavior, and the public OAuth release requirements.
- Live-mail evidence stays out of public issues, test fixtures, CI artifacts, release bundles, and the specification-building loop.
