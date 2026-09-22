# Conversation-owned reviews, subagents and pasted files

Date: 2026-09-19. Requirements: PC-024, PC-028–PC-032; retains PC-022 and
PC-023 sensitivity boundaries.

## User decisions

The owner requested `reviews/`, `sub-agents/` and `files/` inside each actual
parent conversation, explicitly choosing this over shared category folders.
Preserve separate supporting transcripts and genuine parent relationships,
including reviews of subagents and recursively delegated work. Regenerate the
layout through the plugin, verify it and replace superseded output.

Two misleading attachment-derived conversation names were investigated through
explicit references and native task metadata. They represent independent tasks;
shared references or workspace mentions do not establish a different parent.
The owner approved replacing their names with verified native task titles.
Their original pasted files remain available locally and belong in each task's
own `files/` folder. Private names, source paths and exact review manifests stay
outside this public implementation repository.

## Implementation boundaries

An explicit nesting option establishes a retained layout policy using recorded
parent IDs plus allowlisted provider-role or agent-path metadata. This changes
navigation and storage; a guardian hint remains a candidate classification and
does not silently become a confirmed action review. Attached children leave the
main conversation index and remain linked from their parents. Missing or
ambiguous ordinary parents remain visible with omissions; do not guess parentage
from topics, folders or inherited text. Cycles and changed established parent
placements require reconciliation. Protected parents are not exposed.

Keep globally unique readable leaf names and stable source identities. Nest
visible notes and transcripts recursively while retaining source evidence under
`_system/sources/conversations/`. Source-bound, exact-preimage rename reviews may
change an established name and title. Preserve other authored bytes, rebase
supported links, update ownership and compose earlier path aliases. Retained
rename provenance is not an instruction to repeat the mutation.

Pasted-file import requires explicit bindings to an ordinary source conversation,
its exact adapter bytes, a user-message reference, the chosen local file, its
digest and a safe filename. Never open arbitrary paths solely because imported
text mentions them. Preserve attachment bytes exactly. Reject unsupported,
ambiguous, sensitive or credential-bearing imports at this ordinary-file boundary;
do not declassify them. Keep an index and checksummed provenance. Reruns validate
the retained copy without requiring the original machine's attachment path.
Changed user files or index notes require reconciliation rather than overwrite.

The live operation uses a new private candidate, exact file plan and recovery
backup. Preserve snapshots, unlisted content, Git metadata and protected payloads.
No commit, push, capture installation or machine setup change is part of this step.

## Verification status

The implementation passed all 533 tests, including real encryption checks. An
independent integration review and private candidate verification passed source
byte preservation, complete observation coverage and order, authored-note
preservation, exact pasted-file bytes, protected-content checks, local links,
recovery runtime checksums and identical logical bytes on repeat export.

The candidate remains in private staging and has not replaced the live context.
During verification, the owner proposed storing curated summaries on archive
instead of routine raw chat exports. That new storage direction is recorded in
[decision 0015](0015-summaries-on-archive.md). No cleanup, commit, push or hook
installation was performed for this nested candidate.
