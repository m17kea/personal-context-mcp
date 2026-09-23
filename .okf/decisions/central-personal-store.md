---
type: Decision
title: Central work and agent context with external repository references
description: Keep work and agent knowledge centrally, require the context plugin for operations, and preserve ordinary external references without OS setup integration.
status: draft
tags: [architecture, recovery, continuity, persona]
generated:
  by: codex/okf-memory-v1
  at: 2026-09-21T14:52:52Z
sources:
  - id: central-store-decision
    resource: docs/decisions/0007-central-personal-store.md
    title: Central personal store decision and implementation scope
  - id: agent-owned-direction
    resource: ../context/memory/decisions/agent-owned-context.md
    title: Current routing of repository knowledge and personal project hubs
  - id: plugin-boundary
    resource: docs/decisions/0020-plugin-owned-operations.md
    title: Accepted plugin prerequisite and work/agent scope
  - id: scope-cleanup
    resource: docs/decisions/0021-work-agent-scope-cleanup.md
    title: Requested OS integration cleanup with ordinary projects and repositories preserved
---
# Central work and agent context

Current boundary, 2026-09-21: Personal Context focuses on work and agent use.
The root context `AGENTS.md` declares the Personal Context plugin prerequisite;
executable work/agent business logic belongs in that plugin. Underlying OS
configuration and recovery are outside this product. Ordinary Projects may
concern an OS; external Repository references remain useful without importing
their settings or backups.[^plugin-boundary]

The owner requested removal of dedicated OS integration and clarified that
ordinary Projects and Repository records should remain. The approved cleanup
removed the adapter, special role, generated machine category and setup/backup
artifacts. A neutral `reference` role keeps external sources discoverable without
creating a Project or making them persona/agent configuration. The exact plan
was approved, applied locally and verified. Separate setup sources, installed
skills, live settings and Git history stay intact.[^scope-cleanup]

The root prerequisite has been updated and its export integrity verified.
The approved [plugin-owned recovery migration](../../docs/decisions/0022-plugin-owned-recovery.md)
removed copied runtime and its dedicated legacy source bundle, with a separate
artifact and passive compatibility contract. Local application and recovery
verification are complete; installation and complete onboarding remain planned. Desired agent configuration, repository relationships and
durable choices remain OKF knowledge; local caches stay outside Git and protected
data keeps necessary inventory/format metadata.[^plugin-boundary]

The subsequent [canonical section direction](okf-primary-context.md) makes
Markdown notes the authority for repository membership, agent preferences and
source/name evidence. The plugin now supplies bounded section maintenance and
reviewed export; the existing-store migration is applied and verified locally,
with a complete prior-store backup outside Git and isolated plugin recovery checks.
Minimal protected transport and a passive requirement remain
under `_system/`; duplicate catalogs/graphs/stubs/checkpoints retire from the
current projection, with external recovery copies retained. This does not imply
semantic project/task automation, remote sync or installation is complete.

Continuing work routing: personal-context remains the central Project hub,
repository directory and home for work/agent preferences and agent setup.
The affected repository's `.okf/` owns its implementation-specific intent and
design, committed with the code by the working agent. Shared design has one
explicit authoritative home. Repository-free projects begin centrally; creating
a first or additional repository transfers only relevant knowledge and updates
central links after validation. Readable private content is not automatically
approved for a public repository. These project interactions remain proposed.
See [agent-owned context](../context/memory/decisions/agent-owned-context.md).[^agent-owned-direction]

The earlier central-history migration below remains a record of its requested
scope and implemented recovery tools. Routine transcript ingestion and the later
archive-summary plan are superseded as the ongoing default. Preserve existing
sources and history; concise working-state notes now support continuation.

The owner requested implementation of a private central store for personal
preferences, agent setup, context, chats and projects. Existing repositories
are tracked source components. Skills and settings belong to persona setup rather
than automatically becoming active work projects. Future repositories must be
recorded so voice can reconstruct selected workspaces after pulling the central
repository on another machine.[^central-store-decision]

The migration request explicitly adds available historical local chats to the
earlier open-work scope (PC-028). Initial implementation uses visible-history
adapters, private Markdown, encrypted snapshots, a separately packaged recovery runtime, offline
persona Git bundles and a repository catalog (PC-026–PC-027). It reports cloud/native
state and unsupported-source gaps. Ongoing trusted hooks, source reconciliation and
demonstrated voice continuation remain separate from a successful restore.

The later [readable-default correction](readable-by-default.md) supersedes the
initial blanket-encryption baseline. Ordinary context stays readable in Git;
only sensitive files and revealing metadata are encrypted on export, with local
readable Markdown outside Git. Recovery keys remain separate. See
[migration workflow](../../docs/migration.md) for commands,
tests and remaining boundaries; no data or source identities belong in this public
memory.

[^central-store-decision]: [Central personal store decision](../../docs/decisions/0007-central-personal-store.md), 2026-09-19.
[^agent-owned-direction]: [Working-agent context decision](../context/memory/decisions/agent-owned-context.md), 2026-09-20.
[^plugin-boundary]: [Plugin and context boundary](../../docs/decisions/0020-plugin-owned-operations.md), 2026-09-21.
[^scope-cleanup]: [Work/agent scope cleanup](../../docs/decisions/0021-work-agent-scope-cleanup.md), 2026-09-21.

The approved [metadata refinement](metadata-layout.md) (PC-053) moves current
support files to `.metadata/`, with readable JSON and descriptive inventory and
plugin-requirement names. Earlier `_system` paths above document prior layouts.
