# Track open work and resume it on a new machine

Date: 2026-09-19. Requirements: PC-020, PC-021, PC-023–PC-025.
Status: requested product behavior; implementation design proposed.

## User request

The private context repository should track all open projects and conversations so that, after moving to a new machine, the owner can use ChatGPT voice to create fresh tasks for each and continue the work. Sensitive context remains locally readable Markdown, with sensitive Git exports encrypted.

## Design response

Add portable OKF `Project`, `Conversation` and `Resume Brief` concepts, linked by stable logical IDs. These are application-defined types supported by OKF's extensible format, not a standardized project-management schema. Maintain open-work state, source coverage, checkpoints, current goals, decisions, blockers, next steps and workspace dependencies. Keep OKF document lifecycle separate from work lifecycle.

The new all-open-work requirement extends onboarding with a bounded bootstrap of existing open projects/conversations. Explicitly enroll those sessions for continuation; keep ordinary automatic discovery scoped to new local chats and avoid unrestricted historical imports. No existing unrelated chat content was inspected or imported for this design change.

A new-machine flow restores the context vault, maps local workspaces, selects open work and creates fresh tasks through a capability-checked host adapter. Use scoped briefs, preserve old/new lineage and make retries idempotent. One successor per selected open conversation is the recommended default; project-level grouping is available when requested.

ChatGPT voice is the desired control surface. Its ability to access this plugin and create tasks must be demonstrated on the selected client; generic MCP availability alone is insufficient. Provide a text/manual-brief fallback where the capability is absent. Context recovery does not recover unpushed code or local-only files; track that readiness separately.

See [the continuity design](../continuity.md) for the concrete flow and acceptance tests. PC-024 and PC-025 remain planned; no registry, task launch, global capture or migration was activated by this change.
