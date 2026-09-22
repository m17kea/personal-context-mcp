# Verified full context refresh

Date: 2026-09-19. Requirements: PC-024, PC-027–PC-031; preserves PC-009,
PC-019, PC-022 and PC-023 boundaries.

## User decision and scope

After accepting the separate Conversation, Project and Repository examples, the
owner explicitly requested a full update of personal-context through the latest
importers and cleanup of proven redundant output from earlier runs. This work
comes before reviewing the agent-setup example. That instruction authorizes this
refresh and its verified cleanup; it supersedes the preview-only limit for this
step. The narrower approvals recorded in
[decision 0011](0011-reviewed-context-names.md) and
[decision 0012](0012-conversation-consolidation.md) remain accurate accounts of
those earlier steps.

The authorization does not make every missing candidate file redundant. Preserve
approved curated concepts, authored changes, unknown files, protected material,
retained source evidence and recovery snapshots. Do not turn a refresh into
installation, live machine configuration, semantic rewriting, commit or push.

## Implementation choices and evidence gates

Prepare the replacement in a separate private candidate using the current
importers, sensitivity gate, reviewed names and graph/consolidation code. Preserve
the accepted examples by their exact source bindings and reviewed bytes. Migrate
established paths explicitly, with a recorded old-to-new path map and supported
local-link rebasing. Recheck adopted prose and unknown metadata after rebasing;
do not use a fresh title as permission to rename an existing note silently.

Ordinary conversation names use readable source evidence, such as native titles,
observed agent names and creation times. Review collisions after normalization
and shortening; do not append hashes or UUIDs. Source IDs remain in metadata.
An observed guardian/provider hint can identify an internal-review candidate,
but cannot confirm its kind or remove it from the conversation index. Confirmed
classification still requires the explicit review bound to the exact source JSON
set and digests.

Before superseding an earlier generated artifact, establish both its exact
preimage and the replacement's coverage. Check the retained source identity and
content against the new importer input, then prove that the replacement covers
every retained record observation, including distinct repeated turns and captured
setup context. Source ordering and duplicate decisions must remain attributable;
an observation superset does not certify an otherwise ambiguous total chronology.
Changed evidence, unmatched observations or unexplained ownership stop cleanup.
Generated-section ownership alone is not permission to delete the whole file.

Imported Project and Repository support notes may move out of the concept
folders to `_system/sources/projects/<readable-project>/context.md` and
`_system/sources/repositories/<readable-repository>/context.md`. Recognize only
the exact paths derived from the catalog-bound canonical identities, retain
compatibility with the earlier imported paths, and reject simultaneous old and
new representations rather than guess which is authoritative. Preserve their
content, rebase supported links, and retain catalog-backed provenance edges.

Verify sensitivity, complete observation coverage, source ordering, source
identity, curated-content preservation, evidence links and repeat-export
consistency before applying the candidate. An exact private change plan separates
additions, replacements, explicit superseded files and retained files. Absence
from the candidate is never automatic deletion evidence. Unknown or authored
content, protected exports and snapshots remain unless separately proven and
authorized for a specific change.

## Apply and recovery boundary

`context graph-export` continues to write a new destination. The separate
`context_refresh` library plans and applies an already verified local candidate;
it treats files as opaque bytes and does not establish semantic supersession or
classification on the caller's behalf. Its plan binds live and candidate roots,
file membership, bytes and modes. Recheck those exact preimages before mutation
and before each replacement or deletion. Retain Git metadata and live files not
explicitly listed for removal.

Before live writes, copy replaced/deleted originals and changed incoming files
to a new owner-only private backup outside Git and both trees, with a durable
receipt. Apply uses recoverable per-file replacements, not an atomic whole-tree
transaction. Pause external writers; the directory lock only coordinates other
refresh callers. On failure, attempt rollback, retain the backup and preserve
conflicting concurrent edits. A `recovery-required` receipt requires explicit
reconciliation from that backup rather than overwriting the conflict. This local
backup supports the operation; it is not a claim of off-device disaster recovery.

## Verified outcome

The authorized local refresh was applied successfully after candidate verification.
Every earlier ordinary record observation was retained, the accepted concepts and
their citations passed preservation checks, and local links resolved against the
final tree. A repeated export produced identical logical bytes. Registry JSON now
sorts keys explicitly; a CLI regression across process hash seeds protects that
property without relying on set iteration order.

The exact plan's replacements and superseded files were applied with a private
recovery backup. Post-application checks matched the complete expected file
inventory, bytes and modes, retained unlisted files and snapshots, and confirmed
that Git HEAD and index bytes were unchanged. Only empty ancestors of explicitly
superseded files were removed. Sensitive content remains encrypted in the Git
export and was separately restored as readable Markdown in an owner-only local
working vault outside Git.

All 451 tests passed, including real encryption integration checks. Detailed
source coverage, plan and application receipts remain private. Source sessions
held by content checks, unconfirmed provider-role candidates and transcript
ordering warnings remain visible; this refresh does not resolve them by inference.
No commit, push, global capture installation, native UI restoration or cloud
history import was performed.

See [the specification](../specification.md) and
[the refresh contract](../context-format.md#verified-full-context-refresh).
