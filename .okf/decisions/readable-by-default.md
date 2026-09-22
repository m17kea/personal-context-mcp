---
type: Decision
title: Keep ordinary context readable and encrypt only sensitive Git exports
description: Apply the accepted file sensitivity policy without treating the legacy encrypted snapshot as the baseline for all context.
status: draft
tags: [storage, privacy, okf, export]
generated:
  by: codex/okf-memory-v1
  at: 2026-09-19T14:04:44Z
sources:
  - id: readable-policy
    resource: docs/decisions/0009-readable-by-default.md
    title: Owner correction to the storage baseline and confirmed sensitivity categories
---
# Readable context is the baseline

The owner corrected the baseline: ordinary readable files should remain readable
in the private personal-context repository. Only sensitive files are encrypted on
their way into Git. Sensitive means explicitly marked private content, plus
financial, medical and intimate details. Credentials and private keys never enter
Git, including encrypted exports.[^readable-policy]

PC-009, PC-019, PC-022, PC-023 and PC-029 govern this refinement. Ordinary OKF
concepts remain at stable category paths; ordinary JSON and supporting text remain
readable too. Sensitive exports use `_system/protected/`, including revealing
metadata. Local sensitive Markdown remains readable outside Git.

Use local rules and review bound to exact file revisions. Hold unsupported or
ambiguous inputs locally; do not turn every unclassified source into ciphertext.
Related representations carrying the same details inherit protection. Pattern
matching has incomplete coverage and is not a semantic privacy guarantee.

Preserve the older encrypted checkpoint for recovery. Being stored in that
checkpoint does not label every original file sensitive. Selective export is a
separate manual workflow; do not claim automatic capture/sync, remote publication
or complete historical conversion from a successful preparation or export.

[^readable-policy]: [Readable-by-default decision](../../docs/decisions/0009-readable-by-default.md), 2026-09-19.

The approved [metadata refinement](metadata-layout.md) (PC-053) moves current
support files to `.metadata/`, with readable JSON and descriptive inventory and
plugin-requirement names. Earlier `_system` paths above document prior layouts.
