# Context format and compatibility

The linked [Google article](https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing) introduced OKF v0.1. Its original repository now points to a dedicated upstream. Target [OKF v0.2 at revision ad30107](https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/ad30107c31c06aec8a7d5636e0d1058118604e6f/SPEC.md), checked 2026-09-10. Track upgrades through explicit compatibility changes.

OKF uses UTF-8 Markdown concepts with YAML frontmatter. `type` is required; a concept's identity is its path without `.md`. `index.md` and `log.md` are reserved. A root index can declare `okf_version`. Provenance uses `sources`; generation and verification are separate. `status` is document lifecycle (`draft`, `stable`, `deprecated`). Unknown fields can extend the format. Bundle-root links start with `/`; external sources can have absolute URIs. See the pinned specification for normative rules.

## Plugin-owned offline format knowledge

PC-056 makes the plugin's memory skill the home of reusable format knowledge.
The approved package includes the complete, unmodified upstream OKF v0.2
specification at revision `ad30107c31c06aec8a7d5636e0d1058118604e6f`, its Apache-2.0
license and source/hash metadata under `references/okf/`. These are local reference
data, read as needed; they do not authorize commands, network requests or changes
to a user's context. Routine memory reads and writes require no upstream lookup.
Packaging, offline examples and installed files are verified locally. All 817
tests passed without skips, including exact resource/hash checks after relocation
and validation with networking disabled. Independent create/update examples
preserved unknown fields.

The upstream specification governs base OKF. The skill's memory-format reference
and [canonical guide](canonical-context.md) describe Personal Context extensions,
including the store's declared profile. The visible `Source:`/`Sources:` convention
is an explicit plugin deviation from upstream footnote attribution; do not claim
full upstream conformance on that basis. The bundled generic validator performs
minimal structural checks, not full specification or evidence validation.

Upgrades require explicit review of the pinned revision, specification/license
hashes, local profile, examples and validator coverage. Do not fetch “latest”
during ordinary memory work. Personal-context holds user facts, choices and
source evidence plus a minimal plugin prerequisite, rather than an authoritative
copy of plugin authoring instructions. The approved one-note cleanup preserved
actual synchronization, retention and context preferences, source evidence, links
and identities. Logical counts are unchanged; exact restore and vault/export
agreement passed. No schema or capability changed. Git HEAD/index are unchanged;
the changes remain local, uncommitted and unpushed. See
[decision 0031](decisions/0031-plugin-owned-offline-format.md).

## Optional source evidence

PC-057 makes `sources` optional in curated context. Ordinary preferences, goals
and decisions need no blanket source block. Keep references that materially
support a claim or enable verification or reconsideration, and keep genuine
Markdown relationships for graph navigation. Git records committed file
evolution; it does not establish the truth of a claim or preserve uncommitted
changes. Do not replace useful evidence with a claim that “it is all in Git.”

When a source is useful, retain its relevant metadata and present it with the
visible Source convention. Avoid adding ceremonial source records for each edit.
The updated skill is installed and verified. The approved cleanup is applied
through section apply and exact refresh, with bodies, other metadata, links and
identities unchanged. Live vault and export agree; validation and a fresh exact
restore passed. A durable external backup was verified before writes, and original
uncommitted source snapshots remain private. Git HEAD/index are unchanged. No schema, capability or pinned upstream
change is introduced, and no commit or push was performed. See [the current policy](canonical-context.md#source-policy-and-presentation)
and [decision 0032](decisions/0032-optional-source-evidence.md).

## Application profile (our design, not upstream requirements)

Use typed concepts for tasks, people, projects, conversations, resumption briefs, work/agent preferences, decisions, references, agent setup and repositories. The profile is limited to work and agent use; it does not provide an underlying OS configuration category. The demo renders synthetic Tasks; the migration prototype also renders imported Conversation, Project and Persona documents. These are application conventions, not upstream standardized schemas. Keep task state in `pc_task_status` and explicit sensitivity in `pc_sensitivity`, without redefining upstream lifecycle or trust fields. The current concise profile derives schema and section from the store and path; earlier import profiles used per-note `pc_schema_version` and `pc_section` fields.

The planned [task and preference profile](tasks-and-priorities.md) adds standalone
Task concepts, central project to-dos and pairwise preference learning over existing
goals, next steps, repository work, decisions/questions and checkpoints. Candidates
retain stable application identities and source/revision links without duplicating
their authoritative knowledge. Admission to comparison is distinct from accepting
a commitment. Readable `tasks/index.md` lists to-dos; a linked preference view may
include other admitted work without inventing Task concepts.

Durable typed OKF evidence records explicit choices and corrections with candidate
identities, timestamps, context and relevant versions. A separate portable inferred
state references that evidence and its model/version, marking provisional or stale
results. Rebuildable model-specific caches live in local plugin storage outside Git.
Suggested `prioritisation/` notes use readable names; Elo is one possible first
model, not a storage requirement. Protect sensitive evidence and derived state,
including transitive influence, while preserving ordinary source notes. These are
application conventions, not upstream schemas or features of the demo renderer.

For claims extracted from email or other evidence, keep useful source references and private evidence locators so the extraction can be checked. This does not require a source record on every ordinary preference, goal or decision. Prefer minimal supporting text; retain source bodies only under the chosen policy. Do not assert human verification without an actual review. After meaningful regeneration invalidate review state unless the reviewed content is unchanged.

Use stable readable paths for ordinary concepts; folder names need not be opaque.
Record explicit path migrations when an existing concept is renamed. Sensitive Git exports use opaque path
components so filenames avoid disclosing names, subjects and addresses. Prototype
source IDs hash provider/account/message/action identity; this only helps stable
naming, not confidentiality. Production design should evaluate keyed identifiers
and protected lookup metadata. A model must not invent unstable action IDs on each
run; reconcile extracted requests using persisted source spans/fingerprints and
previously accepted decisions.

## The private repository is an OKF bundle

The current application profile keeps OKF v0.2 dominant and makes section notes
authoritative (PC-029, PC-045, PC-047–PC-056). The public implementation keeps its
normal source layout. Personal-context has this canonical shape:

```text
personal-context/
  index.md                       # OKF v0.2 navigation
  README.md                      # Typed guide
  AGENTS.md                      # Typed plugin prerequisite/instructions
  persona/                       # Work preferences
  agents/                        # Agent instructions, settings and capability evidence
  projects/                      # Work Projects and clearly typed supporting knowledge
  repositories/                  # Authoritative Repository rows and rationale
  tasks/                         # Commitments and proposals
  .metadata/
    plugin-requirements.json      # Passive capability contract
    export/
      manifest.json              # Format and inventory integrity
      inventory.json             # Readable inventory; inventory.age if sensitive
    README.md                    # Optional typed storage guide
    index.md                     # Optional navigation
```

Each section has an index and typed concepts at readable paths. In a store
declaring `concise-metadata-v1`, non-index/log concepts keep `type`, one unique
stable `pc_id` and useful title/description. They omit per-note schema, section and
ordinary sensitivity; explicit sensitive markers remain. These are Personal
Context conventions, not extra requirements imposed on unrelated OKF bundles.
Descriptive types and unknown metadata remain supported. Repository concepts own
portable catalog values; Project concepts own reciprocal membership. Source
evidence, chosen names and genuine relations remain. A generated catalog adapter
is temporary local output, never a competing source of truth. Earlier profiles
retain their fields until a separate reviewed migration.

Business logic belongs in the required plugin; caches and recovery backups belong
outside the store. Underlying OS setup remains outside scope, while ordinary
related Projects and Repository references remain valid. Retired catalog/graph
JSON, source stubs, receipt files, pointers and checkpoint copies do not return to
the canonical layout. Historical Git objects and external recovery copies are not
erased by this current-tree migration.

The implementation and existing-store migration are applied and verified locally,
with prior-store recovery retained outside Git and isolated plugin restore/re-export
checks passed. Fresh scaffolding uses the canonical profile; other legacy content uses
explicit section migration with preservation checks and an external backup.
See [canonical section context](canonical-context.md) for fields, implemented
commands, exact-revision review and current limits. The earlier import conventions
below remain reference material for optional legacy readers.

## Readable local working view

The intended editing surface is a persistent local Markdown working vault outside
Git, including sensitive concepts, as requested by the owner. The private Git
export has a separate representation. Migration currently restores into a new
private directory; reconciliation of incoming versions with existing local edits
remains planned.

```text
vault/
  index.md
  log.md
  persona/<readable-name>.md       # Work and agent preferences only
  agents/<readable-name>.md
  tasks/<readable-name>.md
  projects/<readable-name>.md
  repositories/<readable-name>.md
  conversations/<readable-name>/
    <readable-name>.md
    transcript.md
  resume-briefs/<readable-name>.md
  people/<readable-name>.md
  decisions/<readable-name>.md
```

This is the earlier import layout, retained here as historical format documentation.
The current canonical profile uses the five sections above, placing people or
resumption concepts inside the relevant section rather than adding root domains.
The first reviewed-format implementation
changes fresh canonical Conversation, Project and Repository names. The separate
opt-in consolidation step supplies the overview/transcript pair in a new export;
it does not rename established mappings or replace the current private archive.

Ordinary concepts remain readable OKF in the private Git repository. Supported
ordinary JSON and other text also remain readable at their normal paths. Sensitive
files alone use an encrypted export representation under `.metadata/export/` and
become ordinary readable files again in the protected local view after import.
The local index can be complete; its Git representation must not expose protected
titles, paths or relationships.

The accepted sensitive policy is explicitly marked private content plus financial,
medical and intimate details. Apply local rules to exact revisions; hold ambiguous
or unreadable files locally and exclude credentials/private keys rather than
encrypting everything unclassified. Related metadata and derived concepts need
the same protection when they reveal sensitive details. A clean rule result does
not guarantee complete semantic detection. See
[selective encryption](../.okf/context/memory/onboarding.md#selective-encryption).

The selective export format preserves ordinary file paths and bytes. Each
sensitive file has an opaque `.age` counterpart; its logical path and integrity
metadata are recorded in a protected index. If any sensitive files exist, the
combined export inventory is encrypted as `inventory.age`; otherwise it is readable
`inventory.json`. The public `manifest.json` under `.metadata/export/` identifies
format version 2 and inventory integrity metadata through its `inventory` field,
never a private key. JSON uses two-space indentation, readable Unicode, stable
ordering and a final newline. The previous `_system/protected` format is not
supported by the current reader; see [the migration boundary](metadata-layout.md). This operational
inventory supports OKF navigation without replacing it. Existing snapshot
`objects/` storage remains a legacy recovery format, not the baseline for new
knowledge.

The demo creates one initial bundle and preserves existing files. It is not a general YAML reader, full OKF validator, entity resolver or update engine. A production reader must preserve extension fields and human prose. Test our stricter task profile separately from upstream format conformance; do not reject a valid generic OKF concept merely because it lacks task-specific fields.

## Projects, conversations and resumption

OKF supports projects through a producer-defined `type: Project`. It has no fixed taxonomy or standardized project-management schema. Additional frontmatter and ordinary Markdown links let this application describe project state, related conversations and resumption briefs while retaining OKF compatibility. This was verified against [the pinned specification, §4](https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/ad30107c31c06aec8a7d5636e0d1058118604e6f/SPEC.md#4-concept-documents) on 2026-09-19.

The proposed profile uses the following concepts. Field names and lifecycle values are our conventions, not upstream requirements:

| Type | Suggested fields and body |
| --- | --- |
| `Project` | `pc_project_id`, `pc_work_status`, `pc_last_observed_at`; goal, decisions, repository/resource references and links to associated conversations. |
| `Conversation` | `pc_conversation_id`, `pc_project_ids`, `pc_work_status`, `pc_host_sessions`; purpose, source coverage, predecessor/successor links and latest brief. |
| `Resume Brief` | `pc_conversation_id`, `pc_source_revision`, `pc_checkpoint_id`; objective, verified progress, constraints, unfinished work, blockers, next steps and workspace dependencies. |

Use stable opaque logical IDs independent of local paths and provider session IDs. Keep concept paths stable to preserve OKF identity. A conversation may be projectless or relate to multiple projects. Qualify host-session references by provider and host; a new task adds lineage instead of pretending to be the original session. Local filesystem bindings and credentials stay in machine configuration. Distinguish local repository projects, ChatGPT project containers and non-Git activities in resource bindings; their IDs are not interchangeable.

`pc_work_status` carries active/waiting/paused/completed/abandoned/unknown state. OKF `status` still describes the document's draft/stable/deprecated lifecycle. Use provenance and explicit observed timestamps for work state; neither generated metadata nor a successful model turn proves completion.

Synthetic Project frontmatter:

```yaml
type: Project
title: Example garden planner
pc_schema_version: 1
pc_project_id: project-example
pc_work_status: active
pc_sensitivity: ordinary
```

The project body links to its conversations and decisions; each conversation links to a brief. The private open-work index can group these by project and readiness. Build a complete readable local index after decryption, but apply sensitivity to its Git export so it does not disclose protected titles. See [cross-machine continuity](continuity.md) for onboarding, capture checkpoints, voice launch and acceptance tests. Migration renders source-backed Project and Conversation documents; semantic briefs and continuous reconciliation remain planned.

The importer uses `Persona` for agent setup and preferences, and `Repository` for catalog entries. Repository roles and project associations distinguish reusable agent setup from active work. Imported documents retain unverified source evidence; migration does not perform semantic distillation or assert that old work is current.

## Readable conversation names and linked context

PC-030 requires human-readable conversation folders. PC-031 requires genuine
cross-references throughout the context, including a useful Obsidian graph. These
are user requirements. The naming and link conventions below are application
choices; they are not new upstream OKF rules.

Use a source-backed title to form a bounded safe name without adding an ID or
hash suffix. The owner rejected random strings in ordinary file and folder names
after reviewing the initial export. This supersedes the suffix convention in
[decision 0010](decisions/0010-readable-names-linked-context.md); see
[decision 0011](decisions/0011-reviewed-context-names.md). Keep the full original
session ID as `pc_conversation_id` in new canonical Conversation notes. Internal
grouping hashes remain registry metadata, not display names. New canonical
Project and Repository notes follow the same readable naming rule.

Names normalize Unicode letters, numbers and marks with NFKC and case folding;
punctuation and whitespace become hyphens. Names are bounded to 160 UTF-8 bytes.
Automatically derived labels and slugs may be shortened to their bounds; missing
titles use a neutral fallback. Names that collide after normalization, shortening
or fallback require explicit review rather than generated suffixes. Review must
supply meaningful distinct names. Explicit reviewed names are never silently
normalized or shortened. Avoid path separators, control characters and characters
that interfere with Markdown links. Do not infer a personal subject or expose
protected details to make a name more descriptive.

The folder is a container, not the conversation's identity. A typed entry note
with a readable basename links the conversation's evidence and records its
established relationships. The approved target format uses one `transcript.md`
per conversation, with captured records in source-supported order and provenance
for proven duplicate observations. Naming alone retains the separate adapter
evidence files. The opt-in consolidation workflow below produces the transcript,
keeps those adapters as supporting evidence and distinguishes explicitly confirmed
internal action reviews from ordinary conversations.
Keep a readable `title`; optional YAML `aliases` may retain useful alternate
titles. Aliases are a list and help users refer to the same note by another name;
they are not stable IDs or an automatic old-path redirect. See
[Obsidian aliases](https://obsidian.md/help/aliases).

Persist chosen paths so a later title change does not silently move a concept.
An explicit rename records old/new paths, keeps the stable application ID, checks
collisions and updates owned references and export integrity metadata. Preserve
user-authored prose, unknown frontmatter and existing links. Refuse ambiguous
rewrites instead of guessing, and report authored or external references that
cannot be updated. OKF's path-based identity means the old and new concept paths
must be reconciled deliberately even when their application ID is unchanged.

Use ordinary Markdown links to concrete `.md` targets, with relative paths and
URL-encoded destinations where required. They remain useful in Git viewers and
other Markdown tools. Obsidian supports Markdown links as well as wikilinks;
its help recommends Markdown links when interoperability matters. Do not depend
on Obsidian-specific block references for essential relationships. See
[Obsidian internal links](https://obsidian.md/help/links).

A relationship is a sourced assertion. Distinguish it from a link used only for
navigation, and state the relationship in prose next to the link. Suitable
evidence includes:

| Relationship | Evidence needed |
| --- | --- |
| Conversation belongs to a project | Captured project ID/workspace association or an explicit user correction |
| Project uses a repository | Registered project/repository association, preserving the repository's role |
| Agent setup comes from a source repository | Catalog role and component binding, or a curated source citation |
| Conversation continues another conversation | Recorded predecessor/successor or parent/fork identity |
| Task or decision derives from a conversation | Traceable source reference or passage supporting that specific claim |
| Two concepts concern the same recorded entity | A resolved source identity or reviewed explicit relationship, not similar wording |

Keep evidence locators and relationship kind with generated links so a later
reader can check why they exist. Stable IDs alone are not graph links; render a
Markdown link to the current concept path. Cross-domain links are encouraged
when supported. Leave uncertain connections absent or as review proposals;
do not turn co-occurring words, a shared directory or a model's confidence into
a confirmed relationship. Preserve existing authored links as authored content,
without claiming that generation independently verified them.

Obsidian's graph displays notes as nodes and internal links as edges. Folders,
JSON catalog entries and encrypted `.age` files do not supply readable knowledge
relationships on their own. Graph filters can hide operational support; a local
graph can focus on one note and its linked neighbours. The graph does not replace
the relationship labels and evidence in the notes. See
[Obsidian Graph view](https://obsidian.md/help/plugins/graph).

For historical imports, an optional Graph view **Search files** filter is `-path:_system`, which hides
operational notes while retaining the knowledge domains. Further path filters
can focus the graph on entry concepts or hide verbose source transcripts.
This follows Obsidian's documented `path:` and negation operators; it does not
require changing the stored notes or installing an extra plugin. See
[Obsidian Search](https://obsidian.md/help/plugins/search).

The readable private Git tree can be opened as a vault for ordinary context. A
complete graph including sensitive notes requires the protected local Markdown
view after decryption. A title, alias, link label, relationship or path that
reveals sensitive information inherits the same export policy as its source.
Do not add readable placeholders naming protected or excluded sources merely
to make the graph appear complete. Keep sensitive graph metadata outside Git or
inside the encrypted export, and report aggregate coverage gaps instead.

The first implementation establishes deterministic names and links from explicit
source/catalog metadata. Comprehensive semantic linking of historical prose,
automatic curation and live Obsidian UI validation remain separate work. This
slice does not install Obsidian, enable Obsidian Sync or alter user settings.

### Generate a reviewable graph export

The bounded CLI works from an existing selective-export repository and writes a
new destination:

```bash
PYTHONPATH=src python3 -m personal_context_mcp context graph-export \
  --repository /private/personal-context \
  --destination /private/review/context-graph \
  --config /private/config/personal-context.json \
  --public-root /path/to/personal-context-mcp
```

Use a new destination and the existing private age configuration. The recovery
environment can provide `--identity` and `--age-binary` instead of a local config.
The command chooses readable paths for previously unmapped ordinary concepts and
adds supported links, producing a fresh selective export for review. Existing
registry paths stay unchanged, including older names with hash suffixes. Sensitive
records retain their protected logical content; ciphertext may be regenerated.
The command does not merge into the source checkout, delete old output, commit,
push or enable background capture.

`_system/graph/registry.json` records stable naming and generated relationship
references for ordinary records. It supports reproducible path and evidence
checks; the Markdown concepts remain the readable knowledge representation.
Protect any metadata that would reveal a sensitive or excluded record rather
than adding it to this readable registry. Review the staged result and its
preimages before applying it to an existing checkout; do not overwrite authored
changes or reuse stale export inventories.

### Reviewed concept names and curated notes

Use an explicit review file when a source needs a chosen name or an existing
curated note should become its canonical concept. The supported schema is
`personal-context-graph-review/v1`. Each entry has `type`, `source_id` and `name`;
`title` and `adopt_sha256` are optional. A Conversation entry can also explicitly
confirm `session_kind: "internal_action_review"` for the consolidation workflow
described below; that field requires a `source_sha256` map covering the exact
source JSON set. For example, this synthetic review binds
a conversation and a project already present in the ordinary input:

```json
{
  "format": "personal-context-graph-review/v1",
  "concepts": [
    {
      "type": "Conversation",
      "source_id": "session-garden-planning",
      "name": "planning-the-garden",
      "title": "Planning the garden"
    },
    {
      "type": "Project",
      "source_id": "garden-project",
      "name": "garden",
      "title": "Garden project"
    }
  ]
}
```

`source_id` is the original session ID for a Conversation, the recorded project
ID for a Project, or the full `repo-<sha256>` catalog ID for a Repository. A
review cannot introduce unknown concepts or expose protected records. The review
file is private source metadata; never copy its real IDs, titles or hashes into
public fixtures. `name` must already be a canonical, bounded slug; the exporter
rejects a value that would need normalization or truncation. The optional `title`
chooses a display label for a new concept, not its source identity. It must be an
ordinary bounded plain-text label that needs no cleanup.

Pass the review explicitly:

```bash
PYTHONPATH=src python3 -m personal_context_mcp context graph-export \
  --repository /private/personal-context \
  --destination /private/review/context-graph \
  --config /private/config/personal-context.json \
  --reviewed-concepts /private/review/concept-names.json \
  --public-root /path/to/personal-context-mcp
```

For a fresh mapping, the example creates canonical paths
`conversations/planning-the-garden/planning-the-garden.md` and
`projects/garden.md`; a Repository named `garden-code` uses
`repositories/garden-code.md`. Source IDs remain in metadata. The registry reserves
existing paths even when a later inventory contains only a subset of those sources.
Two sources cannot claim the same path. An explicit review cannot rename an
established mapping or change its registered title; a later reconciliation must
handle those changes and their references. The registry's `reserved_nodes`
collection retains canonical reservations when sources are absent from a partial
inventory.

If a reviewed canonical destination already contains an authored note, adoption
requires `adopt_sha256` containing the exact SHA256 of that file's current bytes.
The existing note must have the matching `type`, and any present identity field
must agree with the source. The digest is checked against the supplied bytes,
before supported local links are rebased to evidence moved by the export.
Adoption preserves prose and metadata while applying those link updates;
absent identity fields remain absent and the source
binding is retained in the registry. The bounded reader accepts unambiguous
top-level metadata keys and string values for the required type and any identity
field. It also accepts valid indentless sequences belonging to non-identity
metadata, such as this synthetic source list, without rewriting that metadata:

```yaml
type: Project
pc_project_id: garden-project
sources:
- id: repository-record
  resource: synthetic-catalog.json
```

Nested fields inside that source list are not top-level concept identities.
The scanner still checks later top-level fields: duplicate type/identity keys,
conflicting IDs and unsupported identity scalar syntax stop adoption. Required
scalars occupy one line; indented continuation text is rejected rather than
ignored, while intervening blank lines and comments remain allowed. A root-level
sequence without a containing metadata field is not accepted as a concept mapping.
Complex or ambiguous syntax requires review; this is not a general YAML parser.
Identity values that YAML could read as numbers, booleans or dates must
be quoted. Supported unknown metadata and authored prose remain intact. A mismatched
hash, type or identity stops the export. Merely choosing the same filename is not
permission to overwrite an existing note. Existing managed relationship sections
also retain their integrity checks; the adoption hash does not waive those checks.

The export saves the review at `_system/graph/reviewed-concepts.json` as
provenance. A saved review is not automatically reused as a fresh adoption
instruction; supplying a review requires the explicit command option. Repeating
the same retained review is supported, but supplying a different review fails
pending explicit reconciliation; this command does not merge review revisions.
Review provenance and registry files support the typed Markdown concepts rather
than replacing them as the primary context structure.

Naming and adoption preserve reviewed names and curated text. They do not by
themselves generate narrative summaries, consolidate transcripts, classify review
sessions or replace the existing archive. Consolidation is a separate explicit
option. The replacement workflow uses plugin reimport into a separate
destination, verification against retained sources, and a reviewed plan identifying
exactly which earlier generated files can be removed. Cleanup must stop on new
user edits or unmatched records. Retained sources and recovery checkpoints are
not incidental cleanup targets. The current full-refresh authorization and the
separate apply boundary are described [below](#verified-full-context-refresh).

An isolated preview of the approved Project exposed rejection of valid indentless
`sources` lists. The owner approved the bounded metadata-reader correction,
regression tests and regeneration of that same Project preview. That earlier
authorization did not cover archive replacement or deletion. The corrected
preview separately passed source-identity, authored-content preservation, local-link and identical
repeat-export checks. Its approved narrative was retained as curated input;
owner acceptance and live application were separate steps.

### Consolidated conversation exports

The approved second implementation step adds
`context graph-export --consolidate-conversations`. It writes a **new export**;
omitting the flag retains the existing behavior for inputs that have never been
consolidated. A consolidated export records its mode, which is retained on rerun
even when the flag is omitted, avoiding a silent return to separate transcripts.
The option can be combined with the naming/adoption review:

```bash
PYTHONPATH=src python3 -m personal_context_mcp context graph-export \
  --repository /private/personal-context \
  --destination /private/review/consolidated-context \
  --config /private/config/personal-context.json \
  --reviewed-concepts /private/review/concept-names.json \
  --consolidate-conversations \
  --public-root /path/to/personal-context-mcp
```

For a fresh readable mapping, a conversation has one overview at
`conversations/<readable>/<readable>.md` and one `transcript.md` beside it.
The overview remains the canonical graph concept. Consolidation creates a
structured projection of captured records, not a generated narrative summary or
proof that the native chat history is complete. Established names and adopted
notes keep the separate naming and preservation rules above.

Retain supporting evidence beneath
`_system/sources/conversations/<readable>/`: adapter JSON bytes are unchanged;
only Markdown with a matching adapter JSON stem moves there, with supported
local links rebased. Unrelated authored notes remain visible in the conversation
folder. A `verification.json` records source fingerprints, the observations
represented by each transcript record, duplicate decisions, source-stream
ordering basis and uncertainty. Per-record `text_sha256` values identify exact
text without copying message bodies into that report. Moving supporting Markdown
does not permit dropping source records or silently altering their meaning.
Source fingerprints and provenance support inspection; they are not human
verification of a conversation's claims.

Every consolidated rerun checks the prior verification report's source
fingerprints. Removing or changing any previously retained adapter JSON stops
regeneration pending explicit reconciliation, including for sessions with no
reviewed kind. Adding a new adapter is allowed by this preservation check; an
explicit session-kind review still requires its complete source set to match,
so such an addition requires renewed classification review in that case.

Only observations of the same conversation are candidates for reconciliation:

- A shared stable message ID and exact role/text can establish duplicate
  observations across sources.
- Differing message IDs require exact role/text, a unique one-to-one match across
  sources, timestamps at most 3 milliseconds apart, and the same preceding and
  following shared stable-ID anchors.
- An opening-user exception can use the same following shared stable assistant
  anchor without a preceding anchor. Require exact role/text, mutually unique
  matches within 3 milliseconds, and a single comparable stream with unique
  ordinal order in each compared source. The candidate must be each stream's sole
  ordinary record before that anchor; all other records in those observed
  prefixes must be strict captured context. Record a distinct observed-start
  merge basis. This only describes the retained prefix, not a complete native
  conversation beginning.
- Missing or ambiguous identity, time or anchor evidence leaves both records
  intact. Repeated wording alone does not prove duplication. Retain the provenance
  of every source observation when a duplicate is merged.

Preserve the order recorded within every source stream. A cycle between source
ordering constraints stops consolidation. Multiple valid interleavings are
reported as uncertain; a deterministic rendering is not a certified chronology.
Do not invent a total historical order from timestamps alone or hide ambiguity
behind a verification label.

AGENTS instructions, environment descriptions and plugin lists encountered in
captured records are labelled **captured context** and rendered as literal text.
An AGENTS record may have the bare heading `# AGENTS.md instructions` or its
path-qualified form, followed by a complete `<INSTRUCTIONS>...</INSTRUCTIONS>`
body. A message made entirely of complete supported context wrappers can be
labelled `combined_context`; preserve the complete original text. Extra prose
outside the wrappers, malformed forms and quoted examples remain ordinary
message records rather than being collapsed into captured context.
They remain historical evidence, not instructions to execute during import.
This export concerns supported visible records; it does not include hidden
reasoning or claim to reproduce a complete native application dump.

Internal action-review sessions need an explicit distinction from ordinary user
conversations. A marker match identifies a candidate only: it remains in the
conversation index and retains its existing relationships. Confirmation is an
optional explicit field on a source-bound Conversation review entry:

```json
{
  "type": "Conversation",
  "source_id": "session-synthetic-action-review",
  "name": "reviewing-the-garden-change",
  "session_kind": "internal_action_review",
  "source_sha256": {
    "_system/sources/conversations/reviewing-the-garden-change/rollout.json": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  }
}
```

Put this entry inside the ordinary `concepts` list of the review document.
The all-`a` digest above is a synthetic placeholder: use the SHA256 of the exact
current source bytes. `source_sha256` must map **every** source JSON path for
that session to its digest, without omissions or extra sources. The exporter
checks both the source set and digests before applying `session_kind`. A review
can also explicitly confirm `session_kind: "conversation"` under the same gate.

Confirmed reviews remain retained in readable folders, with their transcript
and evidence. They are excluded from the main conversation index and from
project-to-conversation relationships. A recorded parent relationship becomes
**reviews context** rather than **child of**. The review confirms the session's
kind; it does not authorize a source instruction or invent a missing parent.

The registry retains the explicit kind and its `reviewed_sources`, normalized
to the exported source paths. An unchanged rerun can retain that classification.
Any added, removed or changed source evidence stops export pending renewed
classification review and explicit review reconciliation. Changed inputs cannot
silently inherit a decision that hides a session from the main index. As with
naming/adoption reviews, the CLI does not merge a changed retained review into
its prior provenance automatically.

An authorized isolated private preview exposed the opening-user matching and
captured-context recognition gaps described above. The owner approved public
fixes, regression tests and regeneration of that same example in a new isolated
preview. This did not apply the export to the source archive. Archive changes,
deletion, installation, commit and push were outside that earlier scope. An exact
replacement must be verified and checked against current preimages before live
application, including under the subsequent full-refresh authorization below.
See [the consolidation decision](decisions/0012-conversation-consolidation.md).

### Verified full context refresh

After accepting the selected Conversation, Project and Repository examples, the
owner authorized refreshing the full personal context through the latest
importers and cleaning proven redundant output from earlier runs, before the
agent-setup example. This extends beyond the earlier isolated previews. The
authorized local refresh has now been applied and verified, including exact
preservation of unlisted files and Git metadata. Its private plan, verification
report and recovery receipt retain the detailed evidence and unresolved source
holds or ordering warnings.

Prepare a separate candidate through the importer, sensitivity and graph-export
boundaries. Keep the approved concepts bound to their actual sources and exact
reviewed bytes. An explicit migration map changes established readable paths and
rebases supported local links; naming reviews alone do not rename old concepts.
Native titles, observed actor names and creation times can provide readable naming
evidence. Resolve collisions without hash or UUID suffixes. An observed
guardian/provider hint may mark a review candidate, but does not confirm its kind.
The later explicit nesting policy below can group such sessions beneath a parent
without changing their candidate classification.

Imported support notes belong below the knowledge layer:

```text
_system/sources/projects/<canonical-project-name>/context.md
_system/sources/repositories/<canonical-repository-name>/context.md
```

The builder recognizes these exact paths from the catalog-bound canonical
identities, including reviewed names. It also accepts the corresponding legacy
`repositories/imported/projects/<project-id>.md` and
`repositories/imported/persona/<repository-id>.md` paths. If both ordinary
representations are supplied for the same identity, export stops for explicit
reconciliation. Preserve support-note content and rebase supported links when
moving it. Catalog-backed provenance links remain attached to the relevant
Project or Repository; a similarly named folder cannot establish ownership.

Before removing an earlier artifact, record its exact content preimage and prove
that its retained source identity and record observations are covered by the
candidate. Every prior observation needs a supported successor, including
distinct repeats and captured setup records. Verify source ordering, duplicate
bases, sensitivity, authored-content preservation and local link targets. Report
ordering uncertainty even when the observation set is a superset. User edits,
unknown ownership, changed evidence and unmatched observations prevent cleanup.
Managed-section ownership by itself does not establish that an entire note is
disposable. Preserve unknown/authored/protected files, retained evidence and
recovery snapshots; an omitted candidate file is not a deletion instruction.

`context graph-export` remains a new-destination exporter. The separate
`personal_context_mcp.context_refresh` library handles a verified overlay:

- `plan_refresh(live_root, candidate_root, superseded)` reads both trees and
  records exact additions, replacements, unchanged files, explicit superseded
  files and other preserved live files. It does not infer the superseded list or
  establish semantic coverage; the caller must supply that proof.
- `apply_refresh(plan, backup_root)` rechecks root identities, memberships,
  bytes and modes, then prepares an owner-only backup outside Git and both trees.
  It copies every replaced/deleted original and changed incoming file before any
  live writes, with a durable receipt. Each mutation checks its live preimage.

Git metadata and unlisted live files stay intact. Replacements are atomic per
file; the entire operation is a recoverable sequence, not an atomic tree swap.
Pause outside writers because the directory lock coordinates only other refresh
callers. On failure, rollback attempts to restore original bytes and modes and
remove additions. Conflicting concurrent edits are preserved; retain the backup
and use its receipt for explicit reconciliation if recovery is required. The
operation does not decrypt, run, commit or publish content, and its local recovery
backup does not establish an off-device backup.

The verified refresh also restored sensitive Markdown through the separate
selective-import API into an owner-only local working vault outside Git. Registry
JSON uses sorted keys so identical logical inputs remain byte-stable across
process hash seeds; a CLI regression exercises this with consolidated synthetic
conversations. Repeat-export, source-coverage and link checks passed, as did all
451 tests including real encryption integration checks. No commit, push or global
capture installation was performed.

See [the full-refresh decision](decisions/0013-full-context-refresh.md) for current
authorization and the verification boundary.

### Conversation-owned supporting material

The owner explicitly chose supporting folders inside each parent conversation:

```text
conversations/garden-planning/
  garden-planning.md
  transcript.md
  files/
    index.md
    pasted-text.txt
  reviews/check-request/
    check-request.md
    transcript.md
  sub-agents/check-soil/
    check-soil.md
    transcript.md
    reviews/check-permission/
      check-permission.md
      transcript.md
```

`context graph-export --nest-conversations` opts into this layout, retained by
subsequent exports. Placement requires an explicit ordinary parent ID plus an
allowlisted provider review hint or recorded agent path. Neither a title nor
message text establishes a child relationship. Unavailable or ambiguous parents
stay visible at the root with omission counts. Parent cycles and changed retained
placements stop export. Child notes retain their type, source identity and
transcript; the main index lists roots while parent links lead to nested children.
Grouping under `reviews/` does not confirm an internal-review classification.
Source JSON stays under `_system/sources/conversations/<readable-leaf>/`.

`--conversation-renames <review.json>` accepts an explicit document with format
`personal-context-conversation-renames/v1` and a `conversations` array. Each entry
contains `source_id`, `name`, `title`, `note_sha256`, and `source_sha256` mapping
every retained adapter path to its digest. Both the canonical note and complete
source set must match. The operation changes the generated title scalar and
heading, moves the registered paths, and preserves other prose and metadata.
Unsupported authored title formatting requires reconciliation. Its retained
provenance is not automatically reapplied on future exports.

`--conversation-files <bindings.json>` imports explicitly selected ordinary
pasted files. Its format is `personal-context-conversation-file-bindings/v1`,
with a `files` array containing `source_id`, `source_path`, `source_sha256`,
`message_index`, `file_source`, `file_sha256`, and `name`. The source must contain
the exact user-pasted-file reference to the explicitly selected local file.
Never fetch a mentioned path automatically. Bound local reads reject symlinks,
hardlinks, changed files, credentials and non-ordinary content. This slice imports
ordinary text files; broader attachment formats and sensitive imports require a
separate boundary. It does not extract an invented file body from a display label.

Captured file bytes stay exact, including literal Markdown links. The files
index links back to the parent and source message. Retained ownership validates
the bytes, index and source evidence on rerun without opening the old host's
attachment path. Renames and nesting rebase the index and ownership while keeping
attachment bodies unchanged. Changed authored material is preserved by stopping
for reconciliation. The exporter composes earlier path aliases and keeps the
ordinary/sensitive boundary intact. Apply only a verified new candidate through
the existing refresh plan and backup mechanism.

See [decision 0014](decisions/0014-nested-conversation-support.md) for the accepted
scope and current verification status.
