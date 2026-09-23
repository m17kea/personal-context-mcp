---
type: Decision
title: Integrate OKF memory before Gmail
status: stable
tags: [architecture, memory, onboarding, capture]
---
# Integrate OKF memory before Gmail

Date: 2026-09-19. Requirements: PC-002, PC-008–PC-010, PC-019–PC-023.
The memory-before-email order remains accepted. The capture recommendations below
record the 2026-09-19 design, not the current default. The later
[agent-owned decision](agent-owned-context.md) supersedes blanket new-chat
persistence and archive summarisation; [plugin takeover](plugin-memory-takeover.md)
records the delivered scoped memory workflow.

## Choices recorded on 2026-09-19

- Incorporate the `okf-memory` workflow into the plugin before integrating Gmail.
- Aim for install → onboard → automatic private persistence into `personal-context`.
- After onboarding, cover all new local Codex chats, rather than only projects enabled individually.
- Apply encryption to sensitive data; ordinary chats need not be encrypted.
- Keep sensitive context readable and editable locally as Markdown; encrypt its Git/export representation (PC-023).

Previously selected archive retention (until explicitly deleted), local storage and separate key recovery continue to apply. Selective encryption replaces the earlier blanket-encryption design for future private Git output. These choices do not establish a model-processing policy for every captured chat, historical import, or completed runtime activation.

## Earlier recommended capture design

Package a project-owned adaptation of the skill for retrieval and durable OKF curation, backed by the context service. Use trusted lifecycle hooks and a local worker for capture, independent of whether the model invokes the skill. Keep ordinary readable source records/concepts and encrypted sensitive records/concepts in the same private repository, with Git history providing retained versions. Classify before Git object creation; keep uncertain records encrypted pending classification. Apply sensitivity to derived content and metadata as well as source bodies.

The existing standalone skill writes readable Markdown to its configured memory stores. Reusing that storage behavior unchanged, or simply redirecting its configuration, would omit the sensitivity gate for protected content. Preserve that installation and existing memories until a deliberate handoff or import is reviewed. Reclassifying previously readable content cannot retract its earlier Git history; do not silently decrypt or rewrite existing archives.

Record a verified new-session enrollment boundary, including projectless chats. Do not interpret resume, compaction or a recent message as permission to import older chats. Capture breadth and recall scope are separate: every task must not automatically receive every stored personal memory.

See [the memory-first design](../onboarding.md) for onboarding, component responsibilities, coexistence and acceptance gates. PC-020–PC-023 record this planned milestone. Gmail remains the first email provider after the memory workflow is usable.

## Implementation evidence at that milestone

For PC-023, use a persistent working vault outside Git plus a separate sensitivity-aware Git export, with conflict-aware reconciliation on restore or pull. Local plaintext is intentional and needs device/file protection; key locking alone does not remove it.

The existing single-project capture and manual encrypted snapshot tools are foundations. The plugin manifest remains a scaffold. No global capture was enabled, standalone skill changed, private history imported, key moved, or repository migrated by this design update.

## Subsequent corrections and scope

The [readable-by-default choice](../../../../docs/decisions/0009-readable-by-default.md)
superseded encryption of everything unclassified: eligible ordinary context stays
readable; explicitly private content and financial, medical or intimate details
require protection. Hold ambiguous or unreadable sources locally. Exclude
credentials/private keys from Git even when encrypted; apply the same gate to
derived knowledge and revealing metadata. Ordinary classification does not
permit unrestricted recall, cloud processing or public publication.

Sensitive Markdown remains editable in a persistent vault outside Git (PC-023).
Reconciliation must preserve authored local edits; locking a key does not remove
local plaintext. Earlier archives and standalone configuration required a reviewed
migration; their later retirement is recorded in the takeover decision.

The [continuity request](../../../../docs/decisions/0006-cross-machine-continuity.md)
subsequently extended the original new-chat boundary with bounded bootstrap and
explicit enrollment of existing open work. A later machine-migration request
separately authorized available local historical chats. None of those historical
choices authorizes continuing automatic capture under the current workflow.
