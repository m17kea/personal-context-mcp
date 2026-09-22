---
type: Decision
title: Deliver plugin OKF memory before Gmail
description: Deliver scoped OKF memory before Gmail, with working-agent curation now superseding the earlier all-new-local capture design.
status: draft
tags: [architecture, memory, onboarding, capture]
generated:
  by: codex/okf-memory-v1
  at: 2026-09-20T08:36:29Z
sources:
  - id: memory-first
    resource: "docs/decisions/0005-memory-first-plugin.md"
    title: Memory-first plugin scope and proposed design
  - id: readable-policy
    resource: "docs/decisions/0009-readable-by-default.md"
    title: Owner correction to readable ordinary files and selected sensitive categories
  - id: agent-owned-direction
    resource: docs/decisions/0016-agent-owned-context.md
    title: Working-agent curation supersedes default ingestion and archive summarisation
  - id: plugin-takeover
    resource: docs/decisions/0027-plugin-memory-takeover.md
    title: Approved standalone-memory takeover and verified source retirement
---
# Memory-first milestone

Current direction, 2026-09-20: the working agent curates repository knowledge in
the affected checkout's `.okf/`, alongside every agent-generated code commit.
Explicit project interactions store repository-free ideas in personal-context
and transfer selected knowledge when a repository is created. This supersedes
all-new-local capture and the subsequent archive-summary proposal as the default
workflow. Memory before Gmail and the sensitivity controls remain applicable.
The commit helper, project commands and transfer enforcement are proposed, not
installed. See [agent-owned context](agent-owned-context.md).[^agent-owned-direction]

The approved PC-052 takeover moves the standalone workflow into the plugin:
scoped project/personal recall before substantive work, durable updates at
milestones, actual-worktree routing, stable non-Git mappings and generic OKF
validation. Repository-local memory stays with its checkout. Central writes use
the private vault, selective export and exact reviewed refresh before Git.
Preserve auto/manual policy, but never blanket-stage existing dirty migration or
unreviewed outgoing work; report it as unsynced until reconciled. Source/store
retirement requires verified consolidation/recovery and explicit remote-deletion
authorization. Installed plugin manifest/skill-file verification, routing, consolidation and
source/store retirement are applied and verified, with external recovery retained.
All 780 tests passed without skips; skills-source retirement was committed and
pushed. The private canonical store remains local and unsynced by the owner’s explicit choice.
Fresh-task skill loading remains unverified. Public implementation changes remain local. See
[the guide](../../docs/memory-takeover.md).[^plugin-takeover]

The owner subsequently requested removal of the obsolete memory-store Repository
concept, including its incoming links, rather than retaining a historical record
(PC-052). The reviewed removal preserves migrated memories and recovery; it does
not relax ordinary refresh identity-preservation checks.

## Earlier capture design

The owner selected incorporation of the OKF memory workflow before Gmail,
with onboarding followed by persistence of all new local Codex chats into
the private context repository. This includes projectless chats; it does not
authorize importing older sessions merely because they are resumed.[^memory-first]

The recommended architecture separates the skill's retrieval/curation from
hook-driven source capture and sensitivity-aware storage. The owner clarified
that encryption is for sensitive data; ordinary chats stay readable in private
Git. The later correction supersedes the recommendation to encrypt everything
unclassified: eligible text defaults to ordinary, while explicitly private
content and financial, medical or intimate details require protection. Hold
ambiguous or unreadable sources locally and exclude credentials/private keys,
including from ciphertext. Derived memories and revealing metadata need the same
pre-Git gate.[^readable-policy] The standalone skill's
direct Git writer cannot be reused unchanged. Broad capture does not imply
unrestricted recall or cloud-model processing. Preserve existing skill
configuration and archives until a deliberate migration.[^memory-first]

This remains a design milestone, not a completed installation. Project-owned
skills are packaged; all-new-local enrollment, general MCP, autonomous curation
and automatic sensitivity-aware Git sync still need implementation. See the [design](../../docs/plugin-memory.md)
and [decision](../../docs/decisions/0005-memory-first-plugin.md).

The owner also requires sensitive context to remain readable and editable
locally as Markdown (PC-023). Use a persistent working vault outside Git and
encrypt the sensitive Git representation. Reconcile incoming versions without
overwriting local edits; key locking does not erase local plaintext.[^memory-first]

The later [continuity requirement](cross-machine-continuity.md) adds a bounded
bootstrap and explicit enrollment of existing open work. That extends the
initial new-chat-only scope without permitting unrestricted historical import.
The subsequent explicit machine-migration request separately authorized available
local historical chats; ongoing capture still needs its activation boundary.

[^memory-first]: Memory-first plugin scope and proposed design, 2026-09-19.
[^readable-policy]: [Readable-by-default decision](../../docs/decisions/0009-readable-by-default.md), 2026-09-19.
[^agent-owned-direction]: [Working-agent context decision](../../docs/decisions/0016-agent-owned-context.md), 2026-09-20.
[^plugin-takeover]: [Plugin memory takeover](../../docs/decisions/0027-plugin-memory-takeover.md), 2026-09-21.
