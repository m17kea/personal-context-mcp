# Integrate OKF memory before Gmail

Date: 2026-09-19. Requirements: PC-002, PC-008–PC-010, PC-019–PC-023.
Status: user-confirmed scope and delivery order; implementation architecture proposed.

## User choices

- Incorporate the `okf-memory` workflow into the plugin before integrating Gmail.
- Aim for install → onboard → automatic private persistence into `personal-context`.
- After onboarding, cover all new local Codex chats, rather than only projects enabled individually.
- Apply encryption to sensitive data; ordinary chats need not be encrypted.
- Keep sensitive context readable and editable locally as Markdown; encrypt its Git/export representation (PC-023).

Previously selected archive retention (until explicitly deleted), local storage and separate key recovery continue to apply. Selective encryption replaces the earlier blanket-encryption design for future private Git output. These choices do not establish a model-processing policy for every captured chat, historical import, or completed runtime activation.

## Recommended design

Package a project-owned adaptation of the skill for retrieval and durable OKF curation, backed by the context service. Use trusted lifecycle hooks and a local worker for capture, independent of whether the model invokes the skill. Keep ordinary readable source records/concepts and encrypted sensitive records/concepts in the same private repository, with Git history providing retained versions. Classify before Git object creation; keep uncertain records encrypted pending classification. Apply sensitivity to derived content and metadata as well as source bodies.

The existing standalone skill writes readable Markdown to its configured memory stores. Reusing that storage behavior unchanged, or simply redirecting its configuration, would omit the sensitivity gate for protected content. Preserve that installation and existing memories until a deliberate handoff or import is reviewed. Reclassifying previously readable content cannot retract its earlier Git history; do not silently decrypt or rewrite existing archives.

Record a verified new-session enrollment boundary, including projectless chats. Do not interpret resume, compaction or a recent message as permission to import older chats. Capture breadth and recall scope are separate: every task must not automatically receive every stored personal memory.

See [the memory-first design](../plugin-memory.md) for onboarding, component responsibilities, coexistence and acceptance gates. PC-020–PC-023 record this planned milestone. Gmail remains the first email provider after the memory workflow is usable.

## Implementation evidence

For PC-023, use a persistent working vault outside Git plus a separate sensitivity-aware Git export, with conflict-aware reconciliation on restore or pull. Local plaintext is intentional and needs device/file protection; key locking alone does not remove it.

The existing single-project capture and manual encrypted snapshot tools are foundations. The plugin manifest remains a scaffold. No global capture was enabled, standalone skill changed, private history imported, key moved, or repository migrated by this design update.
