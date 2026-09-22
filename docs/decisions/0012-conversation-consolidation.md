# Opt-in conversation consolidation

Date: 2026-09-19. Requirements: PC-024, PC-028, PC-030 and PC-031; preserves
PC-009, PC-019, PC-022, PC-023 and PC-029 boundaries.

## User decision and authorized scope

The owner approved the second bounded implementation step toward the reviewed
Conversation format: a readable overview and one transcript of captured context.
This follows [readable naming and curated-note preservation](0011-reviewed-context-names.md).
The implementation belongs in the public plugin, with synthetic validation.
The existing graph-export mode remains unchanged for nonconsolidated inputs.
Consolidated exports retain their recorded mode on rerun even when the option
is omitted, preventing an implicit downgrade.

The initial approval covered public implementation and synthetic validation;
a subsequent approval covered an isolated private preview, leaving its source
archive unchanged. The follow-up below authorizes importer corrections and a
regenerated preview of that same example. None of these approvals covers archive
application, deletion, installation, commit or push. Naming/adoption remains a
separate contract. A later
replacement must be prepared independently, reviewed as an exact set of changes
and checked against current preimages before it is applied. Retained source
records and recovery checkpoints remain protected from incidental cleanup.

## Bounded implementation contract

`context graph-export --consolidate-conversations` is opt-in and writes a new
destination only. For a fresh readable mapping, the knowledge-facing files are
`conversations/<readable>/<readable>.md` and its sibling `transcript.md`. Preserve
the overview's canonical identity and any reviewed authored content.

Supporting evidence stays under `_system/sources/conversations/<readable>/`.
Keep adapter JSON bytes unchanged and retain matching adapter Markdown there,
rebasing supported local links. Only a Markdown file with a matching adapter
JSON stem is relocated; unrelated authored notes stay in the conversation
folder. A `verification.json` records source fingerprints, per-record observation
provenance, duplicate decisions, source-stream ordering basis and uncertainty.
It stores each record's `text_sha256` without duplicating message bodies. It is
supporting evidence for inspection, not a claim of human verification or complete
native application recovery.

For every consolidated session, compare retained adapter JSON against the prior
verification report's fingerprints on rerun. Removal or modification stops
regeneration pending reconciliation. An additional adapter is allowed by this
preservation gate, but changes the complete source set of any explicit kind
review and therefore requires renewed classification review in that case.

Merge observations only within the same conversation and across sources:

- The same stable message ID and exact role/text establish the first duplicate
  gate.
- Differing IDs require exact role/text, a unique one-to-one cross-source match,
  timestamps at most 3 milliseconds apart, and the same preceding and following
  shared stable-ID anchors.
- The bounded observed-prefix exception below can reconcile an opening user
  observation using the same following shared stable assistant anchor, under
  additional prefix and stream-order constraints.
- Missing or ambiguous evidence retains both records. Preserve every source
  observation's provenance when a duplicate is merged; repeated text alone does
  not establish identity.

Preserve the sequence recorded by each source stream. Fail on cycles. When more
than one interleaving satisfies the known ordering, report the uncertainty;
deterministic output order is not proof of an exact historical chronology.

Captured AGENTS instructions, environment descriptions and plugin lists remain
labelled captured context with literal text preserved. They are historical data,
not build or import instructions. Consolidation covers supported visible records,
not hidden reasoning or a full native application dump. It does not generate the
approved narrative summaries or infer unrecorded facts.

## Follow-up: observed opening and captured setup

An authorized isolated preview exposed two importer gaps. The owner approved
fixes in the public plugin, regression tests and a new isolated preview of the
same example. The private source archive is read-only for this work. This section
records the approved scope and implementation gates; the later verification
milestone below records the observed results.

The first correction adds a narrowly scoped opening-user match when no preceding
shared anchor is present in the captured sources. Require all of the following:

- Exact role/text, with the role `user`, and mutually unique cross-source matches
  whose timestamps differ by at most 3 milliseconds.
- The same following shared stable assistant anchor.
- One comparable stream in each compared source, with unique ordinal order.
- In each observed prefix before the anchor, the candidate is the sole ordinary
  record; every other prefix record is strictly recognized captured context.

Record a distinct observed-start merge basis and retain both observations'
provenance. This establishes identity only for the observed prefix; it never
claims that a source contains the complete beginning of the native conversation.
The normal stable-ID and two-anchor gates remain unchanged. Missing, ambiguous
or competing prefix evidence retains separate records.

The second correction recognizes the bare `# AGENTS.md instructions` heading
with a complete `<INSTRUCTIONS>...</INSTRUCTIONS>` body as well as the existing
path-qualified heading. Recognize complete sequences of supported context
wrappers as `combined_context` only when they occupy the complete message.
Keep the exact source text literal. Outside prose, malformed wrappers and quoted
examples remain ordinary records rather than being collapsed into captured
context. These labels do not authorize execution or remove the records.

Regression acceptance must cover the valid opening case and nearby nonmatches,
including additional ordinary prefix records, competing matches, ambiguous
ordering, missing anchors and unsupported context. Context fixtures must cover
the bare AGENTS form, complete combinations and rejection of outside prose,
malformed wrappers and quotes. Verify the regenerated isolated example against
its retained sources without applying it to the archive.

## Internal action-review sessions

A marker identifies a review candidate only. Keep such a candidate indexed and
retain its normal graph relationships unless an explicit source-bound review
confirms its kind. Add the optional field
`session_kind: "internal_action_review"` only to a Conversation entry in the
existing `personal-context-graph-review/v1` document. This requires a
`source_sha256` map from every exact source JSON path for that session to its
current SHA256. Check equality of the complete source set and every digest;
missing, additional or changed evidence cannot reuse that review. Explicitly
confirming `session_kind: "conversation"` uses the same gate.

Confirmed internal action reviews keep readable folders, transcripts and retained
evidence. Exclude them from the main conversation index and project-conversation
edges. When a recorded parent exists, use the relationship `reviews context`
instead of `child of`. Do not fabricate a parent or silently treat a marker match
as a user decision. The classification does not authorize executing its contents.

Persist the explicit kind and `reviewed_sources` in the registry, with source
paths normalized to their exported locations. Reuse only when the exact source
set and bytes still match. Changed evidence stops export pending renewed
classification review and explicit review reconciliation; it must not silently
retain an exclusion from the main index. The command does not automatically
merge revisions of a retained review document.

## Acceptance and remaining work

Synthetic acceptance covers duplicate/nonduplicate fixtures, record-observation
coverage, literal captured setup, source ordering and cycle rejection, explicit
ordering ambiguity, marker-only versus confirmed review behavior, unchanged
adapter JSON and supported link rebasing. Confirm review bindings reject changed
source sets or bytes and that consolidated reruns retain their mode. Preserve
the existing nonconsolidated graph mode and
reviewed-note protections. Implementation and isolated-preview validation are
recorded below; neither establishes a live archive replacement.

Validation milestone, 2026-09-19: `PYTHONPATH=src python3 -m unittest discover
-s tests -v` completed with 400 tests: 394 passed and six optional real-age
integration tests skipped because the test binary was not configured. This
records local implementation validation, not a new real-age integration result.
This milestone preceded the separately authorized private preview. It did not
perform installation, archive application, deletion, commit or push. Results for
the later importer corrections and regenerated preview follow below.

Follow-up verification milestone, 2026-09-19: the same full-suite command
completed with 413 tests: 407 passed and six optional real-age integration tests
skipped. A new isolated preview of the same approved example was regenerated
through the actual CLI. Verification confirmed exact retained sources, complete
observation coverage, source ordering, the approved record sequence and corrected
captured-context labels. Existing citations still resolve to the same content;
the adopted overview and supporting authored notes remain unchanged. Repeating
the export produced identical output. A separate read-only review found no
actionable issues.

The original archive and all approved examples remained unchanged. No archive
application, deletion, installation, commit or push occurred. This verifies the
bounded example and importer fixes; it does not establish complete native
history, a fresh real-age integration result or readiness to replace all output.

Later work includes semantic overview generation, any explicit migration of
established names, broader private reimport and exact reviewed replacement. See
[the specification](../specification.md) and
[the consolidation workflow](../context-format.md#consolidated-conversation-exports).
