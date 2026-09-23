---
type: Decision
title: Withdraw bulk conversation exports from current personal context
status: stable
tags: [retention, memory, recovery, migration]
---
# Withdraw bulk conversation exports from current personal context

Date: 2026-09-20. Requirements: PC-019, PC-024, PC-028–PC-031, PC-034–PC-044.

## User direction

The owner requests cleanup of conversations no longer needed in personal-context
and intends to use the future explicit commands to import relevant knowledge.
This follows the move to context curated by the working agent. The supplied
preference-learning summary is handled separately by
[decision 0018](../../../../docs/decisions/0018-pairwise-preference-learning.md).

The earlier request for approval before each proposed change still applies.
The owner explicitly approved the concrete cleanup plan after candidate
verification: 1,813 file removals, 25 replacements, one addition and removal
of 501 directories only if empty, with a private backup and no commit or push.
This approval is specific to that plan, not standing migration authorization.

## Approved cleanup scope

Remove imported conversation notes/transcripts, their adapter/source copies,
protected chat payloads and mixed chat inventory, and obsolete graph/refresh
metadata. Remove conversation records and the old archive-repository bundle
from the current legacy snapshot while preserving other recovery material.
Leave a minimal conversation policy/index note instead of keeping empty imports.

Preserve projects, repositories, tasks, decisions, persona and agent setup
and other curated knowledge. Keep retained protected project source ciphertext
unchanged. Regenerate supported graph relationships and indexes. Where authored
knowledge cites removed conversation evidence, preserve its prose and mark those
citations as historical and withdrawn from the current checkout; do not imply
the evidence remains locally accessible.

Use an exact preimage-bound file plan and owner-only backup outside both repositories.
Remove only explicitly listed files and empty generated directories. Changed
file inputs stop application; newly nonempty directories are retained. Native chat history,
previous Git revisions and external local archives/staging are outside this
cleanup. This is not history erasure, a commit/push, automatic ingestion, or
implementation of the new project/task commands.

## Historical verification on 2026-09-20

The approved cleanup was applied and verified locally on 2026-09-20. It removed
1,813 files and all 501 planned empty directories, replaced 25 files and added
one cleanup record. The live file set, bytes, modes and directory set match the
verified candidate. Four projects, 13 repository records, curated knowledge,
setup material and three protected project sources remain. Git HEAD and index
are unchanged; nothing was committed or pushed.

The active selective export verifies with 113 logical files, and the reduced
legacy snapshot verifies with 39 records. Before application, the snapshot and
active export were restored into new directories; the four retained repository
bundles restored offline without activating settings. A repeated graph export
contained no conversations and retained project/repository relationships.
Markdown/source targets and authored prose preservation were checked. The
owner-only recovery backup and detailed application receipts remain outside Git.

Review found that the recovery repository index has a strict top-level schema.
Keep cleanup provenance in coverage or gap records rather than adding unsupported
keys to that index. Content integrity checks alone do not prove a valid repository
restore; the successful restore exercise is separate evidence.

Two application attempts failed verification because a reused root directory
descriptor omitted recently replaced root files on the local Btrfs filesystem.
Fresh reads verified that rollback restored the original tree exactly after
each attempt. A synthetic same-filesystem reproduction confirmed the enumeration
issue. The successful application used a fresh descriptor for each snapshot,
checked against the still-locked root identity; the exact approved plan and all
content checks were retained. Earlier failure receipts and recovery backups
remain intact. At that milestone the correction was application-local. The current
[refresh implementation](../../../../src/personal_context_mcp/context_refresh.py)
now opens a fresh snapshot descriptor while checking it against the still-locked
root identity. The incident is historical evidence, not an outstanding claim
that the reusable module still lacks this correction.

At that milestone the older nested-conversation candidate was unapplied and
external staging and earlier Git history were retained. These are dated recovery
observations, not the current repository inventory. The later
[source publication](../../../decisions/initial-public-source-publication.md)
does not broaden this cleanup's original approval boundary.
