---
type: Decision
title: Make the private context repository an OKF bundle first
description: Canonical section notes own work/agent state and provenance; the required plugin operates on them with minimal protected transport.
status: draft
generated:
  by: codex/okf-memory-v1
  at: 2026-09-21T14:52:52Z
sources:
  - id: okf-primary-request
    resource: docs/decisions/0008-okf-primary-context.md
    title: Owner request for OKF as the dominant context structure
  - id: plugin-boundary
    resource: docs/decisions/0020-plugin-owned-operations.md
    title: Plugin-owned operations and work/agent scope
  - id: canonical-sections
    resource: docs/decisions/0023-canonical-section-context.md
    title: Owner-authorized canonical section migration and implementation boundary
---
# OKF as the primary context structure

The owner clarified that the private context repository must retain OKF as its
dominant structure. The implementation repository retains a normal code layout.
PC-029 defines a root `index.md`, linked domain indexes and typed Markdown
concepts. The original scaffold placed recovery runtime, ciphertext and checkpoint
pointers under `_system/` as supporting artifacts.[^okf-primary-request]

The accepted 2026-09-21 boundary supersedes embedded runtime as the target:
work/agent operations belong to the required Personal Context plugin. Underlying
OS configuration and recovery are outside this product. Authoritative knowledge
and declarative agent preferences stay in OKF; `_system/` retains necessary
protected storage and integrity metadata. Caches belong in local plugin storage.
The root prerequisite has been updated. The approved [plugin-owned recovery
migration](../../docs/plugin-recovery.md) removed copied runtime and its dedicated
source bundle while preserving work/agent data and capability requirements. Local
application and recovery verification are complete; installation and full onboarding
remain outstanding.[^plugin-boundary]

The [scope cleanup](../../docs/decisions/0021-work-agent-scope-cleanup.md) removed
the dedicated OS category and setup/backup artifacts while preserving ordinary
Project and Repository concepts. An external `reference` repository need not be
a Project or a source of persona/agent setup. The exact plan was approved, applied locally and verified;
it did not rewrite Git history.

All Markdown, including root and support instructions, must be structurally
valid OKF. Domain guides are Reference concepts; the scaffold does not invent
personal facts or imply historical conversations have been distilled. Existing
sensitive material stays encrypted. Local readable views remain outside Git.
The owner subsequently authorized migrating remaining durable supporting
information into its proper OKF section and retiring old representations. PC-047
makes section notes authoritative: complete Repository catalog rows, reciprocal
Project membership, agent preferences, source/name/adoption provenance and genuine
relationships live in typed Markdown. `_system/` is limited to the passive plugin
requirement, optional typed guidance and necessary selective encryption transport.
Profile v2 adds stable `pc_id` and `pc_section` metadata without changing upstream
OKF v0.2 or discarding descriptive types and unknown fields.[^canonical-sections]

PC-048 supplies implemented low-level section check/list, exact-revision note
updates, recoverable multi-note changes, reviewed selective export and disposable
catalog derivation from Repository concepts. Fresh scaffolding follows the same
profile. The existing-store migration is applied and verified locally. Old
aliases/stubs, JSON catalogs/graphs, receipts and checkpoint copies were retired
from the current projection after useful context was reconciled. A complete
prior-store recovery backup remains outside Git. All 662 tests passed without
skips; the isolated packaged plugin restored and re-exported the current store,
and schema, identities, memberships and links were checked. Earlier Git history
and separate backups are not erased. Git heads/indexes remained unchanged; no
commit, push or plugin installation was performed.

The approved PC-049 refinement gives every Project a readable folder containing
`project.md`, navigation `index.md` and `context/index.md`. Project-wide and
repository-free knowledge stays there even when code repositories are added;
repository-specific implementation context stays with the code. Tasks and their
owning Decision notes are linked without duplicating authority. PC-050 below
supersedes conversation-section routing, and PC-051 supersedes central Decision
placement.
Existing unbound context groups and historical References must not be silently
promoted to Projects. The folder migration and plugin skill update are applied
and verified locally. All 684 tests passed without skips, including standalone
exact restore/export and organisation idempotence. Existing identities, catalog
values and sensitivity were preserved; recovery copies remain outside Git. No
commit, push or plugin installation was performed. See the
[project-folder decision](../../docs/decisions/0024-project-folders.md).

The approved PC-050 refinement declared six authoritative sections through
`distilled-context-v1`: persona, agents, projects, repositories, tasks and decisions.
Useful conversation outcomes belong in repository OKF or their owning central
notes; historical source provenance stays in metadata and genuine links, without
a new Conversation concept or transcript bucket. The bounded retirement operation
requires exact review of recognized empty conversation/root indexes and refuses
populated or unknown authored content. The migration and skill update are applied
and verified locally. All 703 tests passed without skips, including legacy-write
guards. At that migration, the six-section repository export and editable vault validated;
existing concepts, repository rows and protected records were preserved, with
recovery backups outside Git. No commit, push or plugin installation was performed.
Historical import readers remain
opt-in compatibility tools. See the
[distilled-context decision](../../docs/decisions/0025-distilled-context.md).

The approved PC-051 refinement declares `owned-decisions-v1` with five roots:
persona, agents, projects, repositories and tasks. Decisions retain their type
within the scope they govern: repository rationale in repository OKF, enduring
Project choices in its `context/`, personal/agent policies in their respective
sections. Small Task rationale stays inline by default; an optional separate
Decision binds to the actual Task through `pc_task_id`. Keep one authority linked
elsewhere, without a cross-project catchall or invented Projects. The migration
and skill update are applied and verified locally. All 732 tests passed
without skips; the five-section repository export and editable vault validate
with identities, provenance, catalog values and protection preserved. Recovery
backups remain outside Git; no commit, push or plugin installation was performed. See
[the owner-based Decision choice](../../docs/decisions/0026-owned-decisions.md).

Semantic project/task commands, task distillation, pairwise preference learning,
email and voice continuation remain planned. See the [canonical context
guide](../../docs/canonical-context.md) for implemented commands and limitations.

[^okf-primary-request]: [OKF-first context decision](../../docs/decisions/0008-okf-primary-context.md).
[^plugin-boundary]: [Plugin and context boundary](../../docs/decisions/0020-plugin-owned-operations.md), 2026-09-21.

[^canonical-sections]: [Canonical section decision](../../docs/decisions/0023-canonical-section-context.md), 2026-09-21.

The approved [metadata refinement](metadata-layout.md) (PC-053) moves current
support files to `.metadata/`, with readable JSON and descriptive inventory and
plugin-requirement names. Earlier `_system` paths above document prior layouts.
