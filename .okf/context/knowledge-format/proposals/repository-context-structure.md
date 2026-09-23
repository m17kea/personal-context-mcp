---
type: Reference
title: Repository OKF structure proposal
status: stable
---
# Repository OKF structure proposal

Requirements PC-058 and PC-059. **Disposition: structure approved on 2026-09-23;
representative memory topic authorized; remaining migration awaits review.**
The owner also requested retaining proposals with their implementation commits.

This file preserves the reviewed proposal below, including its original
pre-approval wording. The implementation section records what this step actually
delivers. Approval of the structure does not mean every destination already exists.

## Representative implementation

- Added the repository [Project](../../../project.md) and topic navigation.
- Moved three memory guides and four detailed Decisions into the
  [memory topic](../../memory/index.md), consolidating three overlapping summaries.
- Preserved the earlier capture design and cleanup evidence as explicitly dated
  history; linked current policy and corrected stale publication/refresh claims.
- Rebased incoming Markdown links and source locators. The private store,
  remaining documentation topics and historical proposal runtime paths are outside
  this representative migration.
- Added the [proposal-retention rule](../../memory/decisions/retain-proposals-with-work.md)
  to the repository instructions and packaged memory skill. This is agent guidance,
  not a newly implemented commit gate.

Validation for this representative step:

- All 817 existing tests passed without skips, using real age encryption.
- Minimal generic OKF validation checked 30 Markdown files with no errors or
  warnings; the updated skill and standalone plugin passed their validators.
- A link/source regression check inspected 409 references with no introduced
  broken targets or headings. Twenty pre-existing issues remain in unmigrated
  material; this step does not claim full-repository link conformance.
- Independent content review checked the ten original source files against Git
  and confirmed unique meaning is retained or linked to its existing authority.
- The standalone package ran in isolated mode. Its full manifest, exact upstream
  resources and installed skill bytes were verified. The local installed plugin
  was refreshed with the new guidance; earlier package recovery was retained
  outside Git. Future tasks pick up the refreshed skill.

This step's commit includes the reviewed proposal, the representative migration
and the proposal-retention guidance together. No push is part of this step. The
representative layout still needs the owner's review before broader application.

## Reviewed proposal, retained from before approval

# Proposed repository OKF structure

This is a proposal for the public plugin source repository, not an approved migration. No repository files have been moved or changed. The private personal-context store is outside this change.

## Recommendation

Use the existing `.okf/` as the only authority for this repository's project knowledge. Retire `docs/` after its unique content has been reconciled and verified. Organise context by the capability it describes, with decisions beside that context. Keep readable paths and genuine Markdown links.

Use the concepts already handled by the plugin: **Project**, **Reference**, **Decision**, **Task** and **Agent Instructions**. Generic repository OKF permits these typed Markdown notes without introducing a new runtime schema. Do not copy the private personal store's five-section profile, `pc_id` fields, export metadata or section-maintenance workflow into the public code repository.

```text
.okf/
  index.md
  project.md                      # Project: purpose, goals, scope and success
  specification.md                # Reference: requirement IDs and acceptance
  plan.md                         # Reference: current delivery order and gaps
  context/
    index.md
    project/                      # Overall scope and project-wide decisions
    memory/                       # Routing, agent-owned knowledge and onboarding
    knowledge-format/             # OKF application profile and metadata
    privacy-and-storage/          # Selective encryption, retention, key boundaries
    recovery/                     # Plugin/context recovery and future continuity
    prioritisation/               # Work candidates and pairwise preference learning
    email/                        # Provider boundary, OAuth and Gmail design
    delivery/                     # Contribution, testing, releases and bounded builds
    legacy-imports/                # Explicit compatibility tools and earlier designs
  tasks/
    index.md
    <readable-task-name>.md        # Task: confirmed next work, not every requirement
```

Create a task note only for real, confirmed work. Do not add empty placeholder folders or manufacture new commitments during a documentation migration. Topic folders use an index and only the notes they need; no rigid requirement to create every possible filename.

For example:

```text
.okf/context/memory/
  index.md
  agent-owned-context.md           # Reference: how and where knowledge is maintained
  onboarding.md                   # Reference: desired and implemented experience
  routing.md                      # Reference: current routing contract
  decisions/
    memory-before-email.md        # Decision: why this delivery order was chosen
    agent-owned-context.md        # Decision: why background ingestion was superseded
```

A current design explains the contract; a Decision preserves the choice and rationale. Indexes link to them without restating their contents. Small task-specific rationale remains in its Task unless a separate Decision is useful.

## Metadata and links

- Every concept has `type`; title/description are optional when useful. Use `status: draft`, `stable` or `deprecated` when a lifecycle marker helps.
- Design acceptance and implementation progress belong in explicit prose; neither follows from `status: stable`. Existing `status: accepted` needs deliberate conversion with acceptance preserved in the body.
- Retain requirement IDs and independently useful evidence. Git records subsequent committed evolution; it does not prove factual accuracy or approval.
- Use relative links among requirements, relevant design, decisions, actual code and meaningful tests. Avoid mechanically linking every note to every other note.
- Keep `index.md` for navigation. Only the bundle-root index needs `okf_version: "0.2"`.
- Generic OKF's identity is its path: record the old-to-new mapping and rewrite inbound references when moving notes. Do not claim path identity remains unchanged.

## Current documentation mapping

Paths below are relative to the repository root. A split means preserve useful material under its proper authority, not copy the entire original into several files.

| Current source | Proposed authority / disposition |
| --- | --- |
| `docs/plan.md` | Split into `.okf/project.md` and `.okf/plan.md`; link to detailed contracts. Preserve unique historical qualifications with their topic Decisions. |
| `docs/specification.md` | `.okf/specification.md`; retain requirement IDs and acceptance. Reduce duplicated explanations through links only after checking substantive coverage. |
| `docs/agent-context.md` | `.okf/context/memory/agent-owned-context.md` |
| `docs/plugin-memory.md` | `.okf/context/memory/onboarding.md`; current requirements distinguished from planned interactions. |
| `docs/memory-takeover.md` | `.okf/context/memory/routing.md`; reference the packaged skill's actual operating procedure instead of duplicating it. |
| `docs/canonical-context.md` | `.okf/context/knowledge-format/personal-context-profile.md`; historical migration instructions under compatibility where appropriate. |
| `docs/context-format.md` | Split current format/relationships into `.okf/context/knowledge-format/context-format.md` and legacy import contracts into `.okf/context/legacy-imports/conversation-exports.md`. Link to the existing packaged upstream specification. |
| `docs/metadata-layout.md` | `.okf/context/knowledge-format/export-metadata.md` |
| `docs/privacy-and-storage.md` | `.okf/context/privacy-and-storage/privacy.md` |
| `docs/backups.md` | Current recovery principles into `.okf/context/privacy-and-storage/backups.md`; superseded blanket-encryption recommendations retained only as explicitly historical rationale. |
| `docs/plugin-recovery.md` | `.okf/context/recovery/plugin-recovery.md` |
| `docs/migration.md` | Split current contract into `.okf/context/recovery/context-recovery.md` and retained legacy operations into `.okf/context/legacy-imports/migration.md`. |
| `docs/continuity.md` | `.okf/context/recovery/cross-machine-continuity.md`; voice launch remains planned. |
| `docs/tasks-and-priorities.md` | `.okf/context/prioritisation/design.md`; product ranking design, distinct from this repository's development Task notes. |
| `docs/email-design.md` | `.okf/context/email/design.md`; clearly planned. |
| `docs/conversation-and-gitops.md` | Split into `.okf/context/delivery/automation-and-releases.md` and `.okf/context/legacy-imports/capture-research.md`. |
| `docs/project-memory.md` | `.okf/context/legacy-imports/project-memory.md`; explicit opt-in compatibility, not the current onboarding milestone. |
| `docs/proposals/project-memory-controls.md` | `.okf/context/legacy-imports/proposals/project-memory-controls.md`; keep draft/unaccepted state, reserved PC-017/PC-018 and historical baseline fingerprint. |

## Decisions: consolidate the two current collections

There are 32 detailed records in `docs/decisions/` and 18 typed summaries in `.okf/decisions/`. Preserve each distinct decision, merge unique summary material into the appropriate detailed concept, and use indexes for summaries. This is not a blind deletion of the shorter files. Remove numeric filename prefixes; retain any meaningful historical dates and identifiers in the content.

Proposed destinations below are under `.okf/context/`. Preserve distinct earlier choices as historical Decisions when they explain the current contract or supported compatibility behavior. Where a decision was superseded, link its successor rather than presenting it as current policy.

| Existing detailed decision | Proposed destination |
| --- | --- |
| `0001-initial-brief.md` | `project/decisions/initial-brief.md` |
| `0002-project-memory-storage.md` | `legacy-imports/decisions/project-memory-storage.md` |
| `0003-archive-backups.md` | `privacy-and-storage/decisions/archive-backups.md` |
| `0004-git-history-recovery.md` | `privacy-and-storage/decisions/git-history-recovery.md` |
| `0005-memory-first-plugin.md` | `memory/decisions/memory-before-email.md` |
| `0006-cross-machine-continuity.md` | `recovery/decisions/cross-machine-continuity.md` |
| `0007-central-personal-store.md` | `project/decisions/central-personal-store.md` |
| `0008-okf-primary-context.md` | `knowledge-format/decisions/okf-primary-context.md` |
| `0009-readable-by-default.md` | `privacy-and-storage/decisions/readable-by-default.md` |
| `0010-readable-names-linked-context.md` | `knowledge-format/decisions/readable-names-and-links.md` |
| `0011-reviewed-context-names.md` | `knowledge-format/decisions/reviewed-context-names.md` |
| `0012-conversation-consolidation.md` | `legacy-imports/decisions/conversation-consolidation.md` |
| `0013-full-context-refresh.md` | `recovery/decisions/verified-context-refresh.md` |
| `0014-nested-conversation-support.md` | `legacy-imports/decisions/conversation-supporting-material.md` |
| `0015-summaries-on-archive.md` | `legacy-imports/decisions/archive-summaries.md` |
| `0016-agent-owned-context.md` | `memory/decisions/agent-owned-context.md` |
| `0017-tasks-and-priorities.md` | `prioritisation/decisions/tasks-and-priorities.md` |
| `0018-pairwise-preference-learning.md` | `prioritisation/decisions/pairwise-preference-learning.md` |
| `0019-conversation-retention-cleanup.md` | `memory/decisions/distilled-context-retention.md` |
| `0020-plugin-owned-operations.md` | `project/decisions/plugin-owned-operations.md` |
| `0021-work-agent-scope-cleanup.md` | `project/decisions/work-and-agent-scope.md` |
| `0022-plugin-owned-recovery.md` | `recovery/decisions/plugin-owned-recovery.md` |
| `0023-canonical-section-context.md` | `knowledge-format/decisions/canonical-section-context.md` |
| `0024-project-folders.md` | `knowledge-format/decisions/project-folders.md` |
| `0025-distilled-context.md` | `knowledge-format/decisions/distilled-context.md` |
| `0026-owned-decisions.md` | `knowledge-format/decisions/owned-decisions.md` |
| `0027-plugin-memory-takeover.md` | `memory/decisions/plugin-memory-takeover.md` |
| `0028-readable-metadata-layout.md` | `knowledge-format/decisions/readable-metadata-layout.md` |
| `0029-visible-source-references.md` | `knowledge-format/decisions/visible-source-references.md` |
| `0030-concise-concept-metadata.md` | `knowledge-format/decisions/concise-concept-metadata.md` |
| `0031-plugin-owned-offline-format.md` | `knowledge-format/decisions/plugin-owned-offline-format.md` |
| `0032-optional-source-evidence.md` | `knowledge-format/decisions/optional-source-evidence.md` |

The unique `.okf/decisions/initial-public-source-publication.md` moves to `.okf/context/delivery/decisions/initial-public-source-publication.md`. Other existing `.okf/decisions/` concepts merge into the matching topic Decision(s); multi-decision summaries require content-level review before retirement.

## Markdown that remains outside the knowledge bundle

The goal is one authority for project context, not relocating host entrypoints or product assets in ways that break discovery.

| File(s) | Why retained / relationship to OKF |
| --- | --- |
| Root `README.md` | Public landing page and Python package readme; short introduction, quick start and link to `.okf/index.md`. |
| Root `AGENTS.md` | Agent discovery entrypoint; brief instructions to retrieve `.okf` and links to authoritative development guidance. |
| Root `CONTRIBUTING.md`, `SECURITY.md` | Public contribution/reporting entrypoints. Keep essential actions there; link detailed development/privacy design into OKF. |
| Root `CHANGELOG.md` | Short release entrypoint linking `.okf/context/delivery/releases.md`. Reconcile stale unreleased claims; do not invent tagged releases. |
| The two packaged `SKILL.md` files | Operational plugin assets discovered by the host, with skill-specific frontmatter. They are executable agent instructions, not duplicate project design. An OKF Reference can identify each capability and link its source. |
| Packaged `references/memory-format.md` and `references/sync.md` | Authoritative product instructions that must work in the independently installed plugin. OKF concepts describe their contract and link them; do not maintain a second copy of these procedures in `.okf`. |
| Packaged upstream `references/okf/specification.md` and `LICENSE.md` | Byte-exact third-party dependency and license with pinned hashes. Represent them through a typed OKF Reference; do not rewrite, retype or duplicate them. |

Consequently all repository design, specifications, plans, decisions and durable development context live in OKF. The remaining Markdown is public entrypoints or independently distributed product/dependency material.

A stricter future option could generate packaged authoring/sync references from OKF source. The builder does not support that today. It would require an explicit source mapping, link projection and isolated-package tests; it is not required for this proposed consolidation, and symlinks would violate the current package contract.

## Implementation and validation after approval

1. Prepare a candidate with the proposed Project and one capability's design/Decision notes, showing the consolidation and links. Review the representative shape before applying it across the repository if further shaping is needed.
2. Build an explicit old-to-new path/content map. Preserve unique rationale, requirement IDs, meaningful dated evidence, unknown metadata and draft status. Reconcile historical claims instead of silently treating them as current.
3. Move and consolidate remaining notes, add useful navigation, update root entrypoints, and retire redundant `docs/` and old Decision paths. Update Markdown links, fragments and YAML path-valued metadata, including currently repository-relative `docs/...` source paths. Remove self-citations created by consolidation through the reviewed diff.
4. Update the legacy proposal workflow that currently reads `docs/specification.md` and previews/publishes `docs/proposals/`. Route it to the new specification and scoped proposal location, using readable filenames while retaining candidate identity internally. Preserve create-only publication, exact-content/baseline checks and no-symlink protections. Update its fixtures and meaningful tests.
5. Validate generic OKF, requirement/content coverage, destinations, fragments and remaining stale-path references. The existing minimal validator does not validate all links or duplicate authority; those need separate migration checks.
6. Run affected proposal/memory tests and the required full implementation suite. Build the plugin in a separate directory and verify offline reference hashes and standalone operation. Do not change the installed plugin merely to propose a repository structure.
7. Present the final diff and validation results. No migration, deletion, commit or push is authorized by this proposal alone.
