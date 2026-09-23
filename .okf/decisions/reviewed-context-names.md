---
type: Decision
title: Reviewed context formats and verified reimport
description: Preserve readable curated concepts and refresh through verified imports, exact preimages and explicit cleanup within the owner's authorized scope.
status: draft
sources:
  - id: reviewed-context
    resource: docs/decisions/0011-reviewed-context-names.md
    title: Sanitized owner decisions and the first implementation boundary
  - id: full-context-refresh
    resource: docs/decisions/0013-full-context-refresh.md
    title: Current authorization and preservation gates for the full refresh
  - id: agent-owned-direction
    resource: ../context/memory/decisions/agent-owned-context.md
    title: Current working-agent curation and repository knowledge routing
---
# Reviewed formats and reimport

Current direction, 2026-09-20: [agent-owned context](../context/memory/decisions/agent-owned-context.md)
supersedes routine raw ingestion and archive-triggered summarisation as the
default workflow. The working agent maintains repository `.okf` knowledge with
its implementation; personal-context retains Project hubs and personal context.
Readable names, genuine links, sensitivity controls and preservation remain
required. The historical refresh and later candidate below are separate states:
the full refresh was applied; the nested candidate remains unapplied. This design
change authorizes no source deletion, history rewriting or further migration.

The owner approved separate Conversation, Project and Repository examples with
genuine Markdown cross-links, and rejected random strings in ordinary file and
folder names. The Conversation target includes a readable overview and a single
ordered transcript. Projects describe the work; repositories describe its source
and restoration limits. IDs belong in metadata. See PC-024, PC-027–PC-031.

The owner wants the plugin to regenerate corrected output from retained sources,
verify it, then remove superseded generated files. Do not manually patch the
archive as the migration strategy. The initial naming/preservation step required
separate approval for each proposed change and did not authorize applying or
deleting private output. The later full-refresh authorization below supersedes
that preview-only limit for this refresh.

The first step uses readable new canonical paths, explicit reviews bound to known
ordinary source IDs, and exact-file hashes for adopting curated notes. Preserve
prose, unknown metadata and links. Reserve existing paths across partial inventories
and refuse collisions; do not silently append hashes or rename established notes.
The export writes a new destination. Transcript reconciliation and internal-review
classification were separate implementation steps; semantic summaries remain
separate work. Established path migration and live replacement require the
explicit full-refresh workflow below, not a naming-review side effect.

An authorized isolated Project preview exposed rejection of valid YAML indentless
source lists. The owner approved a bounded adoption-reader fix, regression tests
and regeneration of the same Project preview. Accept sequences belonging to
non-identity metadata such as `sources` without rewriting bytes. Nested list
fields are not top-level identities; actual type/identity scalars, duplicate keys
and conflicting identities retain strict checks. Exact adoption hashes and
authored-content preservation remain required. The preview uses the approved
Project prose as curated input; it does not demonstrate semantic generation.
The corrected CLI reimport passed source binding, byte preservation, local-link
and repeat-export checks in a new isolated preview. The previously verified
Conversation and source evidence are unchanged. Synthetic adoption and export
regressions pass; the full suite ran 420 tests, with 414 passing and six optional
real-age checks skipped. The owner then accepted the regenerated Project example
and authorized review of the Repository example. Its retained authored bytes,
origin-derived source binding, project relationship and local links passed checks;
dated Git observations matched a fresh read-only check. The owner subsequently
accepted the regenerated Repository example too. These approvals concern the
selected examples; they did not themselves approve other concept formats or live
replacement. No live replacement, deletion, installation, commit or push was
authorized by that follow-up.

Reject indented non-comment continuation after a required scalar: ignoring it can
misread a YAML type or identity as a shorter value. Comments remain accepted, and
unrelated metadata keys reset that guard so their nested values stay supported.

Verify replacement coverage, ordering, provenance, sensitivity and preserved edits
before presenting an exact cleanup list. Check reviewed preimages again before
removal; changed or unmatched content stops cleanup. Retained sources and recovery
checkpoints are not incidental deletion targets.

The owner subsequently requested a full personal-context refresh through the
latest importers and cleanup of proven redundant earlier output, before the
agent-setup example. This authorizes the current refresh beyond the earlier
isolated previews. Preserve the accepted concepts; explicitly migrate readable
paths and rebase supported links. An observed guardian/provider hint remains
candidate evidence only and cannot confirm a review kind or suppress indexing.
Imported support notes move only through exact catalog-bound Project/Repository
paths beneath `_system/sources/`; simultaneous legacy and relocated ordinary
representations require reconciliation.

Prove each superseded artifact's exact preimage and the candidate's coverage of
every prior record observation, preserving source ordering, duplicate provenance,
sensitivity and authored content. An observation superset does not certify
ambiguous chronology. Unknown ownership, changed evidence or unmatched records
stop cleanup. Preserve unknown/authored/protected files, retained sources and
snapshots; absence from the candidate never authorizes deletion.

The separate `context_refresh` library applies an already verified candidate from
an exact private plan, with a new owner-only backup outside Git and both trees.
It rechecks inputs, retains unlisted live files and Git metadata, and attempts
rollback on failure without overwriting conflicting edits. A recovery-required
receipt and retained backup support reconciliation. It does not prove semantic
supersession or provide a whole-tree atomic transaction.

The authorized full refresh was applied and verified locally. Earlier record
observations, approved prose and citations, unlisted files and snapshots were
preserved; the complete final file inventory matched the exact plan. Git HEAD and
index bytes were unchanged. Sensitive Markdown was restored separately to an
owner-only working vault outside Git. Source holds and ordering warnings remain
reported, and provider-role candidates remain unconfirmed. All 451 tests passed,
including real encryption checks. Repeat-export logical bytes were identical;
registry JSON explicitly sorts keys, with a cross-process hash-seed regression.
Private evidence and a recovery backup were retained. No commit, push or global
capture installation was performed.

See the [decision and implementation contract](../../docs/decisions/0011-reviewed-context-names.md).
See also the [current full-refresh decision](../../docs/decisions/0013-full-context-refresh.md).

The owner subsequently chose `reviews/`, `sub-agents/` and `files/` inside each
actual parent conversation, including recursive delegated work. Imported titles
derived from pasted-file wrappers do not establish attachment ownership or
parentage. Reference tracing identified independent tasks with recoverable
original files; the owner approved their verified native titles. Implement the
layout through source-backed parent metadata, explicit note/source-bound rename
reviews, and file/source-bound attachment import. Preserve classification
uncertainty, missing-parent gaps, raw file bytes and sensitivity boundaries.
The new step's verification status is recorded in
[decision 0014](../../docs/decisions/0014-nested-conversation-support.md).

The nested candidate and all 533 tests (including real encryption) passed. It
remains unapplied: during verification the owner proposed concise summaries on
archive instead of routine raw conversation storage in Git. Preserve the
candidate and current sources while revising this workflow. The installed local
App Server exposes archive/unarchive notifications; SessionEnd is broader and
requires a subsequent archived-state check. Neither a universal notification
subscription nor automatic summarisation is implemented. Keep open-work handoff
notes in the design to preserve the original cross-machine goal. Retention,
source deletion, cloud-model processing and history rewriting remain separate
decisions. See [the archive-summary direction](../../docs/decisions/0015-summaries-on-archive.md).

That archive-summary direction was subsequently superseded by the owner's
working-agent proposal on 2026-09-20. Use concise, curated intent/design and
working-state notes rather than requiring another model to process saved chats.
The proposed project interactions and staged commit validation are not yet
implemented. Preserve the verified candidate and existing sources; see
[decision 0016](../context/memory/decisions/agent-owned-context.md).
