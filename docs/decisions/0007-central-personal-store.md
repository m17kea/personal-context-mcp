# Central personal store and workspace recovery

Date: 2026-09-19. Requirements: PC-009, PC-019, PC-020, PC-023–PC-028.

## User choices

The owner requested implementation of the agreed design to move available chats,
skills, context, agent setup and project references to a new machine. The current
work/agent-only scope is clarified by [decision 0020](0020-plugin-owned-operations.md)
and [the scope cleanup](0021-work-agent-scope-cleanup.md).
The private personal-context repository is the central store for personal context
and preferences. Existing source repositories should be tracked from it and brought
onto another machine through voice. Future projects and their repositories must
also be recorded. Configuration, skills and preference sources need not be work
projects. This explicitly extends the earlier open-work bootstrap to available
historical local conversations.

The earlier choices remain: ordinary context can be readable in Git; sensitive
context is encrypted there and readable locally as Markdown outside Git. Recovery
keys stay separate, with a separately managed password-manager recovery copy.
Independent key recovery has not been demonstrated by this change.

## Implementation decisions

Begin with explicit inventory, encrypted snapshots, a portable recovery runtime,
and an outside-Git Markdown restore. Capture visible user/assistant conversation
content from supported local sources. Do not copy application databases as a way
to import native tasks. Publish coverage gaps for cloud-only data, attachments,
unknown formats, excluded credentials and unsupported native state.

Keep canonical source repositories, sanitized origins, roles and observed commits
in a portable catalog. Bundle committed persona/tooling repository history for
offline recovery; work projects can be brought in from their recorded origins.
Dirty files, submodules and unpushed changes require explicit reporting. Project
registration is available explicitly and through a packaged startup hook after
normal installation, configuration and native trust. A skill reinforces updates
at meaningful milestones.

The first broad historical migration cannot infer sensitivity reliably: its
unclassified sources remain encrypted. The snapshot engine accepts explicitly
ordinary files too. Readable stable-path Git synchronization, automatic semantic
curation, authenticated cloud-history adapters and idempotent voice task creation
remain separate acceptance work.

## Evidence

Synthetic tests cover discovery, privacy filtering, repositories, catalog and
round-trip recovery; real age tests exercise encryption and incorrect keys. The
CLI restores only into new destinations, preserving the active machine. Neither
a successful decrypt nor a catalog proves complete workspace recovery. See
[migration workflow](../migration.md) for reproducible commands and limits.
