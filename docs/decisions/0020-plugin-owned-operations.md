# Plugin-owned operations and the work/agent context boundary

Date: 2026-09-21. Requirements: PC-020–PC-021, PC-023–PC-029, PC-044–PC-046.

## User decision

The owner accepts personal-context depending on the Personal Context plugin.
The root `AGENTS.md` declares that prerequisite. Executable business logic stays
in the plugin; the context repository stores knowledge and durable data.

Personal Context focuses on work and agent use: projects, tasks, goals, design,
decisions, repository relationships, agent instructions/preferences/capabilities
and the evidence needed to continue work. Underlying OS configuration and
backup/restore belong to their existing separate owner, outside this product.
An ordinary Project can concern an OS, and an ordinary Repository reference can
identify an external component without importing its configuration or backup.

This refines the earlier broad central-store scope and supersedes the requirement
to restore using runtime code embedded in personal-context. It does not change
portable OKF or selective encryption. Personal work and preferences relevant to
agent use remain in scope.

## Implementation recommendations

- Personal Context skills guide retrieval, curation, project/task interactions,
  comparison questions and work/agent-context recovery. Its tools implement
  validation, preservation, encryption, reconciliation, Git operations, ranking
  and storage-format migrations. Generic workflows ship with the plugin.
- OKF concepts and structured metadata own repository identities, roles,
  membership, reviewed names, relationships and explicit preferences. Preserve
  identity and edit-protection guarantees when moving existing JSON state.
  Rebuildable indexes and model caches live in local plugin storage outside Git.
- Keep ciphertext plus necessary format/inventory/integrity metadata with the
  personal data. Credentials and private keys remain outside Git. Reading ordinary
  Markdown does not depend on the plugin; operational writes and recovery do.
- Root instructions identify the plugin prerequisite. New-machine operation checks
  a compatible installed release and store format before mutation. Missing features
  are reported, rather than recreated as private scripts in the context repo.
  Record a concrete release/version when available; no public release or installed
  feature is asserted now. Offline recovery needs a separately available release.
- Use ordinary project and repository semantics for retained external references.
  The neutral `reference` repository role does not create a work Project or link
  that source into persona/agent setup. Do not add an OS-specific adapter or copy
  its setup data, preferences or dedicated backup into this store.

## Transition and status

The root prerequisite has been updated. Plugin-only work/agent onboarding and
recovery, and broader migration of existing support artifacts, remain planned.
The owner subsequently requested removal of the dedicated OS integration from
this implementation and its private output, while explicitly retaining ordinary
Projects and Repository references. The approved cleanup preserved those
records and unrelated work/agent state. It was applied locally and verified against
the exact plan; see [the scope cleanup](0021-work-agent-scope-cleanup.md).

The separate setup repository and installed skills remain in their existing owner.
This cleanup does not apply live settings, uninstall tools or rewrite Git history.
Retained work/agent compatibility runtime and checkpoints need a separate migration
before retirement. See [plugin responsibilities](../../.okf/context/memory/onboarding.md),
[migration and recovery](../migration.md) and [the context format](../context-format.md).
