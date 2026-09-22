# Canonical section context

Status: implemented; the existing-store migration is applied and verified locally
on 2026-09-21. The subsequent PC-049 project-folder migration and plugin skill
updates are also applied and verified locally, with recovery backups outside Git. No
release, installation, commit or push was performed. Requirements: PC-029–PC-031,
PC-045, PC-047–PC-051. The six-section refinement and empty-conversation retirement
are applied and verified locally. The subsequent owner-based decision migration
and skill update are also applied and verified locally.

PC-055 adds the approved `concise-metadata-v1` refinement described below.
Its implementation, existing-store migration and installed-plugin refresh are
applied and verified locally. All 815 tests passed without skips, including real
age encryption. This later verification is separate from the earlier migrations
recorded below.

Each piece of durable context has one authoritative Markdown home. The plugin
reads and writes the sections directly. Repository metadata, project membership,
agent preferences, naming decisions and source provenance belong in those notes.
A separate JSON catalog or graph registry must not override an authored concept.
This is the Personal Context profile of OKF v0.2, not an upstream OKF taxonomy.

Verification passed all 662 tests without skips, including isolated packaged-plugin
restoration and re-export. Schema, identities, project membership and links were
checked after application. A complete prior-store recovery backup remains outside
Git; old checkpoint/source-bundle copies are historical recovery material there
and in earlier Git history, not competing current records. Git heads and indexes
were unchanged.

## Store shape

| Section | Durable contents |
| --- | --- |
| `persona/` | Work preferences and personal work context. |
| `agents/` | Agent instructions, preferences, capability/source observations and setup intent. |
| `projects/` | Actual work Projects, project facts, continuation material and clearly typed source evidence. |
| `repositories/` | Repository concepts with portable origins, roles, recorded revisions and project membership. |
| `tasks/` | Standalone commitments and source-linked project task records. |

`owned-decisions-v1` declares these five authoritative roots. Typed Decisions
live in their owning scope as described below. This application profile does not
define an upstream OKF taxonomy. Earlier six/seven-section stores remain readable
through compatibility support until explicitly migrated.

The root `index.md` declares `okf_version: "0.2"`. Each section has an `index.md`;
additional nested indexes and logs are navigation. Root `README.md` and `AGENTS.md`
are typed guides. The latter declares the plugin prerequisite. Names are readable
and retain reviewed spelling; stable source identities live in metadata.

`.metadata/` contains only passive `plugin-requirements.json`, optional typed
guidance/navigation, and `export/` transport. Export metadata consists of a
small manifest, its inventory and any necessary ciphertext. Generated JSON uses
two-space indentation and stable ordering; the inventory is `inventory.json`
when ordinary and `inventory.age` when sensitive. See [metadata layout](metadata-layout.md). Sensitive Markdown stays
readable in the private editable vault outside Git. Rebuildable indexes, runtime,
local caches and recovery backups live outside the context checkout.

Legacy catalog/graph/import JSON, source stubs, naming registries, migration
receipts, `LATEST.json` and snapshot copies are retired from the canonical
projection after their useful information is reconciled into section notes.
Historical Git objects and separate backups are not erased. An external backup
is recovery evidence, not a second current authority or proof of a successful push.

## Source policy and presentation

PC-057 makes `sources` optional. Ordinary preferences, goals and decisions need
no blanket citations or repeated change-history source blocks. Keep material
that supports a claim or helps someone verify, understand or revisit it, and
preserve genuine graph links. Git records committed file evolution; it does not
prove a claim or retain uncommitted changes.

When sources are useful, PC-054 uses visible `Source:` lines or short `Sources:`
lists beside the supported text. Retain relevant YAML source records and use
ordinary links to real destinations. An honest source description is useful when
the source cannot be linked. Avoid footnotes and do not invent evidence or human
verification. See [the presentation convention](decisions/0029-visible-source-references.md).

The owner authorized the skill update and preparation of existing-note cleanup,
then approved applying the exact verified candidate with a durable backup. Prepare exact before/after source previews and retain
recovery material before eventual application. Preserve substantive context,
identities, operational metadata, useful evidence, unknown data, sensitivity and
real relationships. Do not automatically delete all sources. The updated skill
is installed and verified. The approved cleanup is applied through section apply
and exact refresh; all bodies, other metadata, links, identities, catalog and
protection remain intact. Live vault and export agree, installed-plugin
validation passes and a fresh restore is exact. A durable external backup was
verified before writes; original uncommitted source snapshots remain private.
Git HEAD/index are unchanged, with no commit or push. This changes neither the schema/capabilities nor the
pinned upstream specification.
See [decision 0032](decisions/0032-optional-source-evidence.md).

## Decision ownership

PC-051 removes the central root `decisions/` collection while preserving Decision
concepts, their identities and evidence. Choose the owner by what the choice governs:

| Scope | Authoritative home |
| --- | --- |
| Repository implementation intent, code design or rationale | The affected repository's OKF |
| Enduring project-wide choice | A typed Decision in `projects/<slug>/context/`, with `pc_project_id` matching the Project identifier derived from its `pc_id` |
| Small task rationale | Inline in the Task; optionally a separate Decision whose `pc_task_id` matches the actual Task's `pc_id` |
| Personal work policy | A typed note in `persona/` |
| Agent-use policy | A typed note in `agents/` |

Keep one authority and genuine links from other scopes. Avoid a cross-project
catchall or invented Project. Preserve `type: Decision`, stable `pc_id`, authored
content, unknown metadata, provenance and sensitivity. The path identifies the
owning root; concise notes do not repeat it as `pc_section`. Repository-local
`.okf/decisions/` remains a valid convention because
it already has a repository owner. This profile changes the private store's roots.
Persona and agent-policy Decisions need no invented additional owner ID. The
existing-store migration uses an exact reviewed movement/replacement plan and
prepares a separate candidate. The approved local migration is applied and
verified. All 732 tests passed without skips; the five-section repository
export and editable vault validate with identities, provenance, catalog values
and protection preserved. Recovery backups remain outside Git. No commit,
push or plugin installation was performed. See
[decision 0026](decisions/0026-owned-decisions.md).

## Distil conversation outcomes

PC-050 retires the empty root `conversations/` section from the current profile.
The agent doing the work records useful outcomes where they belong; a chat's
existence does not create another Project, Task or transcript bucket.

| Outcome | Authoritative home |
| --- | --- |
| Implementation intent, code design and verification | The affected repository's OKF |
| Project-wide or repository-free goals, background and continuation context | The known Project's `projects/<slug>/context/` notes |
| A commitment or next action | An appropriate `tasks/` concept |
| Accepted rationale and alternatives | The relevant owner under [Decision ownership](#decision-ownership) |
| Stated work preferences or agent behavior | `persona/` or `agents/`, according to ownership |

Update existing concepts instead of duplicating their state. Keep useful source
IDs, dates, uncertainty and genuine references in those notes. Historical source
metadata can identify a chat without retaining its text or inventing a live link.
The profile has no new `Conversation` concept or alternative transcript section.
Existing historical capture/import readers remain opt-in compatibility tools;
their output is not a current-store destination. Dated earlier layout decisions
remain historical evidence and are refined by [decision 0025](decisions/0025-distilled-context.md).

The approved migration removes only a reviewed, recognized empty conversation
index and its standard root navigation line. Populated or authored material needs
separate semantic reconciliation; this command does not automatically distil it.
All other concepts, source metadata, identity and sensitivity must be preserved.
The migration and skill update are applied and verified locally. All 703 tests
passed without skips, including the legacy-write guards. The repository export
and editable vault were validated as six-section stores at that migration; all existing concepts,
repository rows and protected records were preserved. Recovery backups remain
outside Git. No commit, push or plugin installation was performed. See
[the retirement command](#retire-an-empty-conversation-section).

## Project folders and context ownership

PC-049 adds `project-folders-v1` to the passive capability requirement. Each typed
Project has this readable layout; identities remain in metadata:

```text
projects/
  index.md
  example-project/
    index.md
    project.md
    context/
      index.md
      goals-and-constraints.md
```

`project.md` is the single typed Project record for that folder. It owns
`pc_project` and the existing stable identity; indexes only navigate. The
`context/` folder holds descriptive typed notes for project-wide knowledge and
work that has no code repository. Its presence does not require invented context
notes, a repository, or a second Project record.

| Knowledge | Authoritative home |
| --- | --- |
| Project identity, overall goals and repository membership | `projects/<readable-name>/project.md` |
| Project-wide goals, constraints, background and continuation context | Typed notes in `projects/<readable-name>/context/` |
| Repository-specific code intent, implementation design and validation | That repository's OKF, linked from the central Project |
| Central tasks | The `tasks/` section, linked from the Project |
| Enduring project decisions | Typed Decision notes in the Project's `context/` |

A Project can have an empty `repository_ids` list. Adding its first or another
repository does not move all its knowledge: project-wide material stays central,
while only the repository-specific portion belongs with the code. Maintain one
authoritative home for each fact and point readers to it. The higher-level
repository-creation and context-transfer workflows remain planned.

An optional explicit `pc_project_id` on a related context concept identifies its
owning Project identifier: `pc_id: project:example` gives `pc_project_id: example`.
The earlier profile stored this identifier again in `pc_project.id`. Use verified
associations; title overlap, an
old host-project ID or placement in a legacy folder is insufficient evidence.
Existing context groups without a typed Project are retained without inventing
membership. Their later association or promotion to Projects is a separate
semantic choice. Historical source References remain evidence, not extra Projects.

An existing-store organisation prepares a separate candidate, preserves source
IDs, reviewed readable names, catalog values, authored prose, unknown metadata
and sensitivity, and updates genuine Markdown/source/relation links. It must not
silently merge conflicting destinations or change a Task or Decision's type.
PC-051 now places enduring project Decisions in that Project's `context/` while
preserving their type. See [decision 0024](decisions/0024-project-folders.md).
The approved folder migration is applied and verified locally. All 684 tests
passed without skips. Exact standalone-plugin restore/export and organisation
idempotence passed; existing concept identities, repository catalog values,
authored context and sensitivity were preserved. Prior store, editable vault and
plugin source copies remain in recovery backups outside Git. No commit, push or
plugin installation was performed.

## Concept profile

The approved `concise-metadata-v1` capability requires `canonical-okf-v1` and
declares this form for section concepts. The store declares its profile once in
`.metadata/plugin-requirements.json`; a note's path determines its section.
Keep metadata that identifies the concept, describes it usefully, or supports
an operation or source relationship:

```yaml
type: Preference
title: Review preferences
pc_id: persona:review-preferences
```

`type` and a stable unique `pc_id` identify a section concept. Keep a useful
`title` or `description` without repeating the body unnecessarily. Omit
`pc_schema_version`, `pc_section` and ordinary sensitivity. An explicitly
sensitive note retains `pc_sensitivity: sensitive`; omission does not override
content review, inherited protection or credential exclusion. Type names
remain descriptive. Project, Repository and Task concepts belong in their
matching sections; Decision concepts follow their owning scope under PC-051. `distilled-context-v1` does not accept new Conversation
concepts; conversation outcomes follow the ownership rules above. Reference evidence does not become an
additional Project merely because it mentions an observed host project ID.
Indexes, logs and root/support guides follow their separate bundle rules.
Unknown portable metadata and authored Markdown bodies survive parsing/rendering.

A Repository uses its full `pc_id` as the catalog identity. Its `pc_repository`
keeps `role`, `name`, `origin`, `project_id`, `branch`, `commit`, `dirty_count` and
`untracked_count`. These recorded Git values still support recovery; their dates
and limitations remain source evidence. The disposable catalog derives `id`
from `pc_id` and `kind` from `role`. Do not duplicate them as `pc_repository_id`,
`pc_repository.id` or `pc_repository.kind`.

A Project has `pc_id: project:example` and `pc_project` containing only
`repository_ids`. Its project identifier is the suffix `example`, used by
Repository `project_id` and related context's `pc_project_id`. Preserve existing
identifiers during conversion; readable filenames do not redefine them.
Repository membership stays reciprocal, and an empty membership list is valid.
Other repository roles are references or agent/persona components, not
automatically Projects.

Preferences, plugin inventories and host observations belong in readable body
sections. Keep useful source evidence, genuine `pc_relations` and context
ownership; `sources` is optional under PC-057. Known import/migration bookkeeping
may be removed through reviewed cleanup when it adds no supporting value.
Preserve unique useful evidence, including meaningful locators, dates or hashes,
before removal. Unknown data must survive; unfamiliar metadata is not automatically
bookkeeping. `sources.resource` may be a usable locator or an honest description
of a historical observation. Descriptive prose mentioning a retired source is
not a live dependency on that source.

Genuine relationships have ordinary Markdown links, visible to Obsidian. Optional
`pc_relations` records use bundle-relative concept targets and descriptive labels;
targets must exist. Source evidence and user-confirmed associations justify links;
shared words alone do not. The plugin validates structure and references, not the
truth of an asserted relationship or the completeness of personal knowledge.

Older canonical notes retain their declared profile until an explicitly reviewed
conversion. Do not remove individual required fields in place and leave a mixed
store. This refinement changes a Personal Context convention, not upstream OKF.

## Simplify existing metadata

PC-055 implements `section simplify-metadata` as a separate-candidate migration.

The input must already declare `project-folders-v1`, preserving recorded Project
ownership before host observations move into the body. The concise capability
itself requires only `canonical-okf-v1`.

```bash
plugin_cli=/private/plugin-package/personal-context/scripts/cli.py
python3 -I "$plugin_cli" section simplify-metadata --repository /private/context \
  --destination /private/concise-metadata-candidate --config /private/context-keys.json \
  --public-root /work/personal-context-mcp
```

Use the usual `--identity`/`--age-binary` options instead of config when needed.
Preparation leaves the source unchanged. Check the complete candidate, compare
stable identities, repository catalog values, membership, source evidence,
authored text, unknown data, links and sensitivity, then rehearse restoration.
Apply only the exact reviewed refresh with an external recovery backup; replace
the readable vault through the same verified migration. Do not infer completion,
publication or a new factual verification from a successful format conversion.
The approved local migration changed 33 notes and the passive capability marker.
It preserves 53 logical files, 33 concepts, four Projects and 12 Repository
records, with identities, catalog values, source evidence and links verified.
Note header bytes fell from 44,389 to 22,266 (49.8%). Restoration and idempotence
passed; the repository export and readable vault agree. The installed plugin
artifact matches its build manifest. Recovery backups remain outside Git, and
Git HEAD/index are unchanged; no commit or push was performed. See
[the implementation decision](decisions/0030-concise-concept-metadata.md).

## Read and edit with the plugin

Build or obtain the reviewed plugin separately; its runtime and YAML dependency
are packaged outside the context store. These commands are implemented. The
paths below are placeholders, not installed locations:

```bash
python3 scripts/build_plugin.py --output /private/plugin-package/personal-context
plugin_cli=/private/plugin-package/personal-context/scripts/cli.py
python3 -I "$plugin_cli" plugin status --requirement /private/context/.metadata/plugin-requirements.json
python3 -I "$plugin_cli" section check --repository /private/context --identity /private/recovered.agekey
python3 -I "$plugin_cli" section list --repository /private/context --section projects --identity /private/recovered.agekey
python3 -I "$plugin_cli" context import-export --export /private/context --identity /private/recovered.agekey --destination /private/editable-context
```

Canonical stores request `canonical-okf-v1` through the passive plugin contract.
`section check` validates the complete logical store, decrypting only in memory
when checking a protected export. `section list` intentionally returns scoped
note identities, titles and hashes, so treat its output as personal context.
Neither operation invokes a model or starts a task. An ordinary-only export
needs no identity. The editable vault has owner-only directories/files and must
remain outside Git.

For one reviewed complete note, use `section put`. Omit `--expected-sha256` only
when creating a previously absent concept; updates require the exact existing
note hash:

```bash
python3 -I "$plugin_cli" section put --vault /private/editable-context \
  --section tasks --path tasks/review-proposal.md --note /private/reviewed/task.md
python3 -I "$plugin_cli" section put --vault /private/editable-context \
  --section tasks --path tasks/review-proposal.md --note /private/reviewed/task-update.md \
  --expected-sha256 SHA256_OF_CURRENT_NOTE
```

Use `section apply` when several notes must change together, such as a Project
and its Repository membership. Its private JSON plan contains 1–64 distinct
concept changes with complete reviewed note files:

```json
{
  "format": "personal-context-section-changes/v1",
  "changes": [
    {"path": "projects/demo/project.md", "note": "/private/reviewed/project.md", "expected_sha256": null},
    {"path": "repositories/demo.md", "note": "/private/reviewed/repository.md", "expected_sha256": null}
  ]
}
```

```bash
python3 -I "$plugin_cli" section apply --vault /private/editable-context \
  --plan /private/reviewed/changes.json --backup /private/backups/reviewed-change
```

Inputs must be private regular files outside Git and outside the vault; note paths
in the plan are absolute. A null hash permits only creation. Existing notes need
their exact SHA256 and cannot silently change identity, section or type. The
complete proposed store is validated before writes, including reciprocal project
membership. Unlisted bytes remain unchanged. Batch application uses a new private
backup and individually atomic replacements with rollback; it is a recoverable
operation, not a whole-directory atomic commit. Pause uncooperative writers.
Conflicting concurrent edits are preserved with a recovery-required report.
These commands do not delete notes, rename identities, edit root instructions,
update indexes, commit, export or push. A Project folder also needs its navigation
indexes; the batch above illustrates concept changes only, not a complete
high-level new-project workflow. Existing project layouts use the dedicated
organisation preparation described below.

## Export and recover

Prepare a separate private export review from the editable vault:

```bash
python3 -I "$plugin_cli" section prepare-export --vault /private/editable-context \
  --output /private/export-review
```

Inspect its plan and frozen readable files locally. Classification is heuristic
and requires review. Explicit sensitivity metadata is a floor; content findings
and protected relationships may require additional encryption. Credentials are
held out, including from frozen copies. A reviewed classification cannot bypass
those protection floors. Changed source bytes, membership or frozen files require
fresh preparation and review.

```bash
python3 -I "$plugin_cli" section export --plan /private/export-review/plan.json \
  --destination /private/new-context-export --config /private/context-keys.json \
  --public-root /work/personal-context-mcp
python3 -I "$plugin_cli" section check --repository /private/new-context-export \
  --config /private/context-keys.json
```

Export requires a new destination and preserves the source vault. Retained
ordinary files keep readable paths and exact bytes; sensitive notes and revealing
inventory mappings use the existing selective-export format. If a held file
would leave an invalid canonical store, export fails rather than publishing a
broken subset. Incorporating a candidate into an existing checkout needs a
separate exact refresh, verification and external recovery backup. No command
here establishes that changes were committed or reached a remote.

`section export-catalog --repository STORE --destination NEW_PRIVATE_DIRECTORY`
derives a disposable `registry/catalog.json` from canonical Repository metadata
for existing catalog/clone helpers. Use the same optional key flags as `section
check` when needed. The adapter belongs outside Git and is never written back as
a competing catalog authority. Catalog clone remains an explicit operation into
a new destination; recorded origins/revisions do not authorize setup execution.

## Organise existing Projects

PC-049 implements `section organise-projects` for an existing
canonical selective export. It writes a new export containing the Project
folders, navigation and `context/index.md` files; its input remains unchanged:

```bash
python3 -I "$plugin_cli" section organise-projects --repository /private/context \
  --destination /private/project-folders-candidate --config /private/context-keys.json \
  --public-root /work/personal-context-mcp
python3 -I "$plugin_cli" section check --repository /private/project-folders-candidate \
  --config /private/context-keys.json
```

Alternatively use `--identity /private/recovered.agekey --age-binary age` instead
of config. Inspect the candidate's Project records, indexes, context ownership
and rewritten links, compare preserved content and metadata, and verify sensitive
recovery. Apply only the exact reviewed refresh with an external recovery backup.
No stage, commit, push, installation, chat ingestion or automatic synchronization
occurs as part of preparation. The approved local folder migration has been
applied and verified separately using exact preimages and external recovery backups.

The command retains unknown or unassigned source collections without inventing
Projects. Historical source evidence may move under an existing Project only
when its recorded repository association proves membership. Optional explicit
`pc_project_id` bindings identify established ownership, not an inferred category.
No extra mapping input or high-level new-project workflow is supplied by this
command. Subsequent reviewed note changes use `section put`/`section apply`, then
the normal prepare/review/export flow; those concept operations do not maintain
navigation indexes.

## Organise existing Decisions

`section organise-decisions` reads a canonical export with the project-folder and
distilled-context contracts, and prepares a separate export requiring
`owned-decisions-v1`. Store its explicit review in a private file outside Git:

```json
{
  "format": "personal-context-decision-layout-review/v1",
  "moves": {
    "decisions/review-policy.md": {
      "destination": "agents/review-policy.md",
      "sha256": "SHA256_OF_CURRENT_NOTE"
    }
  },
  "replacements": {
    "index.md": {
      "sha256": "SHA256_OF_CURRENT_ROOT_INDEX",
      "text": "COMPLETE_REVIEWED_INDEX_MARKDOWN"
    }
  },
  "retire": {
    "decisions/index.md": "SHA256_OF_CURRENT_DECISION_INDEX"
  }
}
```

Replace the placeholders with the actual complete review; include every source
note in the old decision collection. Project destinations require a reviewed
`project_id`; separate Task Decisions require `task_id`, both matching actual
owners. A replacement for a moved typed note uses `body` instead of `text`, preserving its
metadata apart from the owning section/binding and known reference rebasing.
Replacements use OLD path/link coordinates so rebasing occurs once. Each move,
replacement and retirement binds the exact current SHA256. Only a recognized
boilerplate/list index can be retired; authored prose or logs require separate
reconciliation. Incomplete coverage, wrong owners and dangling links fail.

```bash
python3 -I "$plugin_cli" section organise-decisions --repository /private/context \
  --destination /private/owned-decisions-candidate --config /private/context-keys.json \
  --public-root /work/personal-context-mcp --review /private/decision-review.json
python3 -I "$plugin_cli" section check --repository /private/owned-decisions-candidate \
  --config /private/context-keys.json
```

The source stays unchanged. Verify preserved IDs, authored content, metadata,
links, catalog relationships and sensitivity before an authorized exact refresh
with an external backup. Repeating an already conforming owned-decision store
needs no review and is idempotent. This bounded command does not write to external
repository OKF, install the plugin, commit or push. The approved local
migration is applied and verified, with external recovery backups.

## Retire an empty conversation section

`section retire-conversations` prepares a six-section candidate from a canonical
selective export. It requires the exact private review of the root index and the
recognized empty conversation index. Save this review in an owner-only file
outside Git, using the actual SHA256 of each current file:

```json
{
  "format": "personal-context-conversation-retirement-review/v1",
  "replacements": {
    "conversations/index.md": "SHA256_OF_CURRENT_CONVERSATION_INDEX",
    "index.md": "SHA256_OF_CURRENT_ROOT_INDEX"
  }
}
```

```bash
python3 -I "$plugin_cli" section retire-conversations --repository /private/context \
  --destination /private/distilled-candidate --config /private/context-keys.json \
  --public-root /work/personal-context-mcp --review /private/retirement-review.json
python3 -I "$plugin_cli" section check --repository /private/distilled-candidate \
  --config /private/context-keys.json
```

Use `--identity /private/recovered.agekey --age-binary age` instead of config when
appropriate. Preparation leaves the source unchanged. It removes only recognized
empty `conversations/index.md` boilerplate and the standard Conversations line in
the root index, adds `distilled-context-v1` to the passive requirement, and preserves
other logical records. Populated sections, unknown authored content, malformed or
stale reviews, and remaining broken links fail rather than being silently removed.
Custom navigation may require a separately reviewed reconciliation. Repeating the
operation on an already conforming six-section store is idempotent and needs no
retirement review.

Verify preserved logical content, identities, catalog rows, links and sensitivity;
rehearse standalone recovery before applying an authorized exact refresh with an
external backup. The approved local change is applied and verified in both the
repository export and editable vault. No history erasure, plugin installation, commit, push,
background ingestion or automatic synchronization is performed by preparation.

## Migrate existing stores

`section migrate` reads an existing selective export and writes a new canonical
candidate. It preserves recognized source identities, reviewed names, catalog
rows, authored prose and unknown metadata. Host observations remain clearly
historical evidence. Existing generated-block hashes and exact reviewed preimages
protect edits before old representations are retired. Guidance replacement uses
an explicit private review document of format
`personal-context-canonical-migration-review/v1`, with a `replacements` mapping
from existing paths to their exact current SHA256. A changed note invalidates it.

```bash
python3 -I "$plugin_cli" section migrate --repository /private/legacy-context \
  --destination /private/canonical-candidate --config /private/context-keys.json \
  --public-root /work/personal-context-mcp --review /private/migration-review.json
```

Preparation leaves the input unchanged. Check the complete candidate, compare
preserved source/name/catalog evidence, perform a standalone restore rehearsal,
then use the reviewed refresh to apply exact replacements and remove proven
redundant paths with an external backup. Old snapshots may contain historical
source not selected as current knowledge; their removal from the projection is
not a claim of historical erasure or verified off-device durability.

Fresh `context scaffold` output follows this profile. Existing legacy content
requires the explicit migration; scaffolding must not silently mix schemas.
Legacy import/recovery readers remain for deliberately selected old formats.

The section commands are deterministic maintenance primitives. Semantic `new
project`, `new task`, central task distillation, preference learning/Elo, Gmail,
MCP transport and voice continuation remain separate planned workflows.
