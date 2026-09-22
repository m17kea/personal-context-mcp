---
type: Decision
title: Withdraw bulk conversation exports from current personal context
description: Approved current-tree conversation cleanup applied and verified, preserving curated knowledge and non-chat recovery assets.
status: stable
tags: [retention, memory, recovery, migration]
generated:
  by: codex/okf-memory-v1
  at: 2026-09-20T17:47:57Z
sources:
  - id: cleanup-direction
    resource: docs/decisions/0019-conversation-retention-cleanup.md
    title: Requested conversation cleanup, preservation boundaries and verification
---
# Conversation retention cleanup

The owner requested removal of unneeded stored conversations and will use future
explicit commands to save relevant knowledge. After candidate verification, the
owner approved the exact cleanup plan. It was applied and verified locally:
1,813 files and 501 empty directories removed, 25 files replaced and one added.
Four projects, 13 repository records, curated knowledge, persona and setup remain.
Git HEAD/index and native history are unchanged; no commit or push occurred.
The prior approval-before-changes instruction still applies to future changes.
[^cleanup-direction]

The approved scope includes readable and protected conversation exports, source
copies and mixed chat indexes, obsolete graph evidence, legacy snapshot chat
objects and the old archive repo bundle. Retain non-chat recovery material and
unchanged protected project sources. Convert withdrawn authored citations to
honest historical provenance while preserving distilled prose. Remove only
listed files and generated directories that are empty after application.
Back up originals outside Git and recheck exact inputs before changing live data.
Native history, old Git revisions and external local archives are excluded.
No commit/push, capture installation or new command implementation is implied.
[^cleanup-direction]

The result matches the verified candidate. It passes active-export/snapshot
integrity checks with 113 and 39 logical records respectively. Candidate checks included offline restoration
of the four retained repository bundles, zero-conversation repeat export and
link/prose checks. Preserve the strict repository-index schema: cleanup metadata
belongs in coverage/gaps. Integrity alone was insufficient; actual restore
verification caught that compatibility issue before any live application.
[^cleanup-direction]

On the local Btrfs filesystem, a reused directory descriptor omitted root files
after atomic replacement. Fresh reads verified exact rollback after two failed
attempts. A synthetic reproduction confirmed the cause; application succeeded
using a fresh snapshot descriptor checked against the still-locked root identity.
The private recovery backups and receipts remain outside Git. The reusable refresh
module still needs a reviewed fix; the correction was confined to this application.
[^cleanup-direction]

[^cleanup-direction]: [Decision 0019](../../docs/decisions/0019-conversation-retention-cleanup.md), 2026-09-20.
