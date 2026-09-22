---
type: Decision
title: Opt-in conversation consolidation with retained source evidence
description: Produce one overview and transcript in a new export while preserving observations, source ordering, uncertainty and explicit review classification.
status: draft
sources:
  - id: consolidation-step
    resource: docs/decisions/0012-conversation-consolidation.md
    title: Sanitized approved second implementation step and acceptance boundaries
---
# Opt-in conversation consolidation

The owner approved a bounded second public implementation step after readable
naming and curated-note preservation. `context graph-export
--consolidate-conversations` writes a new export with one conversation overview
and transcript. Existing nonconsolidated graph mode remains unchanged without
the option; consolidated exports retain their mode on rerun automatically.
This refines PC-024, PC-028, PC-030 and PC-031.

Retain unchanged adapter JSON and move only matching adapter Markdown to
supporting source paths, rebasing supported links; unrelated authored notes stay
in the conversation folder. Verification records source fingerprints, per-record
observations and `text_sha256`, duplicate decisions, source-stream ordering basis
and uncertainty without duplicating message bodies. Every consolidated rerun
rejects missing or changed prior adapter JSON pending reconciliation. Additional
adapters are allowed unless they invalidate an explicit kind review's source set.
Merge only source-supported duplicate observations; repeated wording alone is
insufficient. Preserve source-stream ordering, fail on cycles and report ambiguous
interleavings. Captured AGENTS, environment and plugin content remains literal
historical context, not active instructions or hidden reasoning.

Marker-only action-review candidates remain indexed. Explicit
`session_kind: "internal_action_review"` on a source-bound Conversation review
confirms the kind only with `source_sha256` covering every exact source JSON path
and digest. Persist the kind and normalized `reviewed_sources`; changed evidence
requires renewed classification review and explicit review reconciliation, not
silent continued exclusion. Confirmed reviews remain retained but leave the main
conversation index and project-conversation edges; a recorded parent relation
becomes `reviews context` rather than `child of`.

An authorized isolated private preview exposed gaps in opening-user matching
and captured-context recognition. The owner approved public importer fixes,
regression tests and regeneration of the same example in a new isolated preview.
The source archive stays read-only; archive application, deletion, installation,
commit and push remain outside that scope. Preserve the separate naming/adoption
rules and review an exact verified replacement before any live application.
Retained sources and recovery checkpoints are not incidental cleanup targets.

The bounded opening-user gate requires exact role/text, mutually unique matches
within 3 milliseconds, the same following shared stable assistant anchor and
one comparable stream with unique ordinal order in each source. The candidate
must be each observed prefix's sole ordinary record, with every other prefix
record strictly captured context. Record a distinct observed-start merge basis;
do not infer that the native beginning is complete. Stable-ID and normal
two-anchor gates remain unchanged.

Recognize bare AGENTS instructions headings only with the complete INSTRUCTIONS
body, and complete sequences of supported wrappers as `combined_context`.
Preserve literal text. Outside prose, malformed wrappers and quoted examples
remain ordinary records. The follow-up verification milestone below records the
tests and regenerated preview separately from the initial implementation checks.

Local validation on 2026-09-19 ran `PYTHONPATH=src python3 -m unittest discover
-s tests -v`: 400 tests, 394 passed and six optional real-age integrations
skipped because their binary was not configured. This milestone does not establish
a fresh real-age integration result. That milestone preceded the separately
authorized isolated private preview; it did not apply output to the archive,
delete files, install the plugin, commit or push.

Follow-up verification on 2026-09-19 completed the full suite with 413 tests:
407 passed and six optional real-age integrations skipped. Regenerating the same
approved isolated example through the actual CLI verified exact sources,
observation coverage, source ordering, the approved record sequence and corrected
context labels. Existing citations retain their content; the adopted overview
and authored support notes are unchanged. A repeat export was identical, and
read-only review found no actionable issues. The original archive and all
approved examples stayed unchanged; no apply, delete, install, commit or push
occurred. This bounded result does not verify complete native history or a new
real-age integration run.

See the [decision and duplicate/order contract](../../docs/decisions/0012-conversation-consolidation.md).
