# Reviewed context formats and safe reimport

Date: 2026-09-19. Requirements: PC-030, PC-031; refines PC-024, PC-027, PC-028
and PC-029; preserves PC-009, PC-019, PC-022 and PC-023 boundaries.

## User decisions

The owner rejected random strings in ordinary file and folder names. The owner
asked to shape one Conversation, Project and Repository example before applying
the format more widely, and approved those separate examples and their genuine
cross-links. Approval of a format does not mean its contents were independently
verified or that the exporter already reproduces it.

The approved Conversation shape has a readable overview and one ordered
`transcript.md` containing captured context. The Project note describes purpose,
scope, dated observed state and the unfinished work needed to resume. The
Repository note describes its source, role, observed checkout state and
restoration limits. Project work and repository storage remain separate concepts;
reusable settings or persona sources do not automatically become work projects.

The owner confirmed that correction should happen through plugin reimport,
verification and removal of superseded generated output, rather than manual
patching of the current archive. The owner requested approval before each proposed
change. The initial authorized implementation step was readable naming and
preservation in the public plugin repository. It does not authorize applying a
replacement to the private archive or deleting its earlier output now.

These choices supersede the short stable-ID suffix convention in
[decision 0010](0010-readable-names-linked-context.md). Stable source identities
remain necessary, but belong in metadata rather than ordinary canonical names.
The existing sensitivity policy and OKF-first structure are unchanged.

## Implementation choices for the first step

Use readable canonical paths for new Conversation, Project and Repository
concepts. Persist path assignments. Reserve established names even when a later
inventory is partial, and stop for review on collisions instead of appending a
hash or arbitrary suffix. Unicode normalization and case folding can cause
collisions, as can shortening long source titles or using a neutral fallback.
Those collisions require a distinct reviewed name. An explicit reviewed name
must already be canonical and bounded; it is not silently shortened or normalized.
An established path or registered title is not changed by a naming review.

The explicit `personal-context-graph-review/v1` input binds a known ordinary
source identity to a canonical `name` and an optional display `title`. Supported
types are Conversation, Project and Repository. The original conversation session
ID is retained in new canonical frontmatter; internal grouping hashes may remain
in registry metadata. Reject unknown or protected source bindings and conflicting
names. A review of a name is not evidence of a new semantic relationship.

Adopting an existing curated note requires its exact reviewed SHA256, matching
type and no conflicting identity field. Preserve its authored prose, unknown
metadata and existing links. Matching a destination path alone is insufficient.
Managed graph sections continue to require their own recorded preimage checks.
The review is recorded as provenance, not silently replayed as new authorization.
An explicitly supplied review that differs from the retained review requires
separate reconciliation; the command does not merge review revisions.

`context graph-export --reviewed-concepts FILE` writes a new destination only.
This makes the proposed output reviewable without altering its source archive.
It does not commit, push, rename established concepts in place or delete files
from the earlier run.

## Follow-up: preserve valid source-list metadata

The owner later approved regenerating only the approved Project example in a
separate private preview, verifying its identity, preserved content and existing
conversation/repository links. That preview exposed a parser compatibility issue:
valid YAML source lists with sequence markers at the same indentation as
`sources:` were rejected during exact-revision adoption.

The owner approved a bounded reader correction, regression tests and regeneration
of that same isolated Project preview. The archive and original approved examples
remain unchanged. This does not authorize live replacement, deletion, installation,
commit or push. The correction does not generate the Project narrative
semantically; the approved prose remains curated input adopted by exact revision.

Accept valid indentless sequences belonging to non-identity metadata such as
`sources`, preserving the complete original metadata bytes. Recognize their
nesting rather than treating each list item as a top-level key. Nested fields
called `type` or identity names remain source metadata; later actual top-level
type and identity fields still undergo all existing checks. Preserve rejection
of duplicate type/identity keys, conflicting identities, ambiguous scalars,
unsupported identity values and malformed top-level structure. Do not accept
arbitrary root sequences or weaken the exact adoption hash requirement.

Synthetic regression acceptance covers the valid Project and Repository forms,
preserved unknown metadata, nested identity-like fields, later conflicting or
duplicate identity fields and malformed sequence placement. The regenerated
Project preview must separately verify source identity, preserved authored content
and existing links.

Review also identified an existing ambiguity: indented continuation text after a
type or identity scalar was ignored. The reader now rejects such continuations
while allowing comments and resetting the guard at unrelated metadata keys.
Regression tests cover all three concept types and identity fields.

Verification on 2026-09-19: the full implementation suite ran 420 tests, with 414
passing and six optional real-age integration tests skipped because their binary
was not configured. Synthetic tests cover the new list syntax and rejection
boundaries, plus catalog-backed Project/Repository adoption through the export
API, preserved bytes, reciprocal links and an identical repeat export. Minimal
OKF validation passed without errors or warnings.

The actual CLI regenerated the same prepared Project input in a new private
preview. The approved Project and Repository note bytes are retained as prefixes
with catalog-backed managed relationships appended. The previously verified
Conversation and its source evidence remain byte-identical. Export integrity,
local-link resolution and repeat-export equality passed. A fresh CLI reimport
with the final scalar-continuation guard was also byte-identical. The live archive,
source checkout, approved examples and earlier previews are unchanged. These
checks establish regeneration and preservation for this selected example.
The owner subsequently accepted the regenerated Project example and authorized
review of the Repository example. Public changes remain uncommitted.

The Repository review reused the output already produced by the plugin; no
generated notes were edited or copied into a second illustrative example.
Exact adoption, registered origin-derived identity, project role, catalog-backed
membership, preserved note bytes and local Markdown targets passed verification.
A fresh read-only Git observation matched the dated branch, commit, cached
upstream and change counts in the note. The note correctly retains its limits:
remote availability and restoration remain untested, and committed history alone
does not recover outstanding working-copy changes. The owner subsequently
accepted the regenerated Repository example. No implementation or live archive
change was needed for its review. This approval does not extend to other concept
formats or authorize broad replacement and cleanup.

Untracked counts have distinct scopes: `git status --untracked-files=normal`
may collapse directories into entries, whereas the catalog counts individual
paths from `git ls-files --others --exclude-standard -z`. A count difference
between those scopes is not itself evidence of missing or newly created work.

## Remaining steps and replacement gate

Conversation consolidation is a separate implementation step described in
[decision 0012](0012-conversation-consolidation.md), with source-supported ordering
and per-record provenance. Proven duplicate
observations can be merged; repeated user statements at different times remain
distinct. Setup/context records remain available and distinct branches remain
identifiable. Internal action-review sessions that quote a chat must not be
presented as additional user conversations. Legacy adapter evidence filenames
and generated narrative summaries also remain outside the naming step.

Prepare the corrected import separately, then verify record coverage, duplicate
provenance, ordering, source identities, sensitivity, authored-note preservation
and relationship targets against retained inputs. Present an exact replacement
and deletion list for the next approval. Before applying it, check that the old
generated files still match the reviewed preimages. New edits, unknown content or
unmatched source records stop cleanup.

Remove only the approved superseded generated output after the replacement is
verified. Retained source records, sensitive material and recovery checkpoints
are not incidental cleanup targets. Neither a passing file/link check nor a new
export proves a successful Obsidian inspection or new-machine restoration.

See [the specification](../specification.md) and
[reviewed naming contract](../context-format.md#reviewed-concept-names-and-curated-notes).
